"""SQL for users, profiles and admins. Every profile query for an owner is
scoped by user_id, so one account can never read or change another account's
data. Admin queries (the ADMIN section) are used only by the admin panel."""

import secrets
from typing import Any, Callable, Dict, List, Optional, Tuple

from psycopg.types.json import Jsonb

from .addresses import EARLIER_KEPT, GRACE_DAYS, SLUG_ALPHABET, SLUG_LENGTH
from .db import Database, UniqueViolation

USER_COLUMNS = ("id, email, password_hash, plan, session_epoch, email_verified_at, created_at, last_login_at, "
                "disabled_at, google_sub, totp_on_at, avatar_at")
PROFILE_COLUMNS = ("p.id, p.user_id, p.slug, p.label, p.data, p.premium, p.view_count, p.save_count, p.created_at, p.updated_at, "
                   "p.qr_design, p.listed, p.share_back, p.address, p.premium_ended_at, p.photo IS NOT NULL AS has_photo, p.logo IS NOT NULL AS has_logo")
ADMIN_COLUMNS = "id, email, password_hash, role, session_epoch, created_by, created_at, last_login_at, totp_on_at"


class LimitReached(Exception):
    """The account already has its plan's maximum number of profiles."""


def new_slug() -> str:
    """A random permanent address. It always has a digit, so it can't be somebody's custom address (addresses.py)."""
    while True:
        slug = "".join(secrets.choice(SLUG_ALPHABET) for _ in range(SLUG_LENGTH))
        if any(c.isdigit() for c in slug):
            return slug


# ------------------------------------------------------------------- users

def create_user(db: Database, email: str, password_hash: Optional[str],
                google_sub: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Create an account (the user has accepted the terms). Returns None if the
    email (or Google account) is already registered.

    Password accounts start unverified; Google accounts are verified by Google."""
    try:
        return db.one("INSERT INTO users (email, password_hash, google_sub, email_verified_at, last_login_at, "
                      "terms_accepted_at) VALUES (%s, %s, %s, CASE WHEN %s THEN now() END, now(), now()) "
                      "RETURNING " + USER_COLUMNS, (email, password_hash, google_sub, google_sub is not None))
    except UniqueViolation:
        return None


def restart_unverified(db: Database, user_id: int, password_hash: str) -> Optional[Dict[str, Any]]:
    """Someone registers again with the email of an account that was never verified:
    the new registration takes it over (new password, other sessions logged out),
    so nobody can reserve an email address they don't control."""
    return db.one("UPDATE users SET password_hash = %s, session_epoch = session_epoch + 1, terms_accepted_at = now(), "
                  "updated_at = now() WHERE id = %s AND email_verified_at IS NULL RETURNING " + USER_COLUMNS,
                  (password_hash, user_id))


def get_user_by_google_sub(db: Database, sub: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + USER_COLUMNS + " FROM users WHERE google_sub = %s", (sub,))


def mark_email_verified(db: Database, user_id: int) -> None:
    with db.transaction() as conn:
        conn.execute("UPDATE users SET email_verified_at = coalesce(email_verified_at, now()), updated_at = now() "
                     "WHERE id = %s", (user_id,))
        conn.execute("DELETE FROM email_tokens WHERE user_id = %s AND purpose = 'verify'", (user_id,))


def link_google(db: Database, user_id: int, sub: str) -> Dict[str, Any]:
    """Attach a Google account to an existing account with the same email.

    Google has proved the email belongs to this person. If the account was
    never verified, its password may have been set by someone else to take the
    account over later ("pre-hijacking"), so it is removed and every session
    is ended; the owner can set a new password with "Forgot password"."""
    return db.one("""
        UPDATE users SET google_sub = %s,
               password_hash = CASE WHEN email_verified_at IS NULL THEN NULL ELSE password_hash END,
               session_epoch = session_epoch + CASE WHEN email_verified_at IS NULL THEN 1 ELSE 0 END,
               email_verified_at = coalesce(email_verified_at, now()), updated_at = now()
        WHERE id = %s RETURNING """ + USER_COLUMNS, (sub, user_id))


def get_user(db: Database, user_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + USER_COLUMNS + " FROM users WHERE id = %s", (user_id,))


def get_user_by_email(db: Database, email: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + USER_COLUMNS + " FROM users WHERE email = %s", (email,))


def record_login(db: Database, user_id: int) -> None:
    db.run("UPDATE users SET last_login_at = now() WHERE id = %s", (user_id,))


def set_password(db: Database, user_id: int, password_hash: str) -> Dict[str, Any]:
    """Change the password and invalidate every existing session."""
    return db.one("UPDATE users SET password_hash = %s, session_epoch = session_epoch + 1, updated_at = now() "
                  "WHERE id = %s RETURNING " + USER_COLUMNS, (password_hash, user_id))


def reset_password(db: Database, user_id: int, password_hash: str) -> Dict[str, Any]:
    """Set a password from an emailed link: proves the email too. Ends every session
    and uses up every outstanding link and code, except the links that undo a change
    of the email address: whoever took an account over must not be able to remove them."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM email_tokens WHERE user_id = %s AND purpose <> 'email_undo'", (user_id,))
        return conn.execute("UPDATE users SET password_hash = %s, session_epoch = session_epoch + 1, "
                            "email_verified_at = coalesce(email_verified_at, now()), updated_at = now() "
                            "WHERE id = %s RETURNING " + USER_COLUMNS, (password_hash, user_id)).fetchone()


def _set_email(conn, user_id: int, email: str, more: str = "") -> Optional[Dict[str, Any]]:
    """The address has just been proved to belong to this person, so an account
    that was registered with it but never confirmed gives way. Ends every session.
    Google is disconnected: that Google account has the other address, and may
    belong to somebody else later (a former employer). Signing in with the
    Google account of this address connects it."""
    conn.execute("DELETE FROM users WHERE email = %s AND id <> %s AND email_verified_at IS NULL AND disabled_at IS NULL",
                 (email, user_id))
    return conn.execute("UPDATE users SET email = %s, google_sub = NULL, session_epoch = session_epoch + 1, " + more +
                        "updated_at = now() WHERE id = %s RETURNING " + USER_COLUMNS, (email, user_id)).fetchone()


def change_email(db: Database, user_id: int, old_email: str, new_email: str, undo_hash: str,
                 undo_seconds: int) -> Optional[Dict[str, Any]]:
    """Switch to a confirmed new address, and store the link that undoes it. None if
    another account has the address. Links sent to the old address stop working."""
    try:
        with db.transaction() as conn:
            user = _set_email(conn, user_id, new_email)
            conn.execute("DELETE FROM email_tokens WHERE user_id = %s AND purpose <> 'email_undo'", (user_id,))
            conn.execute("INSERT INTO email_tokens (user_id, purpose, token_hash, new_email, expires_at) "
                         "VALUES (%s, 'email_undo', %s, %s, now() + make_interval(secs => %s))",
                         (user_id, undo_hash, old_email, undo_seconds))
            return user
    except UniqueViolation:
        return None


def email_undo(db: Database, token_hash: str) -> Optional[Dict[str, Any]]:
    """What a valid link to undo a change of address belongs to: {id, email, old_email}."""
    return db.one("SELECT u.id, u.email, t.new_email AS old_email FROM email_tokens t JOIN users u ON u.id = t.user_id "
                  "WHERE t.token_hash = %s AND t.purpose = 'email_undo' AND t.expires_at > now() AND u.disabled_at IS NULL",
                  (token_hash,))


def undo_email(db: Database, token_hash: str, reset_hash: str, reset_seconds: int) -> Optional[Dict[str, Any]]:
    """Bring the earlier address back and remove the password, which somebody else
    may know. reset_hash is a new link to choose one. Links that undo an earlier
    change stay valid. None if the link isn't, or another account has the address."""
    try:
        with db.transaction() as conn:
            token = conn.execute("SELECT id, user_id, new_email FROM email_tokens WHERE token_hash = %s AND "
                                 "purpose = 'email_undo' AND expires_at > now() FOR UPDATE", (token_hash,)).fetchone()
            if not token:
                return None
            user = _set_email(conn, token["user_id"], token["new_email"], "password_hash = NULL, ")
            conn.execute("DELETE FROM email_tokens WHERE user_id = %s AND (purpose <> 'email_undo' OR id >= %s)",
                         (token["user_id"], token["id"]))
            conn.execute("INSERT INTO email_tokens (user_id, purpose, token_hash, expires_at) "
                         "VALUES (%s, 'reset', %s, now() + make_interval(secs => %s))",
                         (token["user_id"], reset_hash, reset_seconds))
            return user
    except UniqueViolation:
        return None


# ------------------------------------------------------------ email tokens

def create_email_token(db: Database, user_id: int, purpose: str, token_hash: str, ttl_seconds: int,
                       new_email: Optional[str] = None) -> None:
    """Store a new code or link; it replaces any earlier one for the same purpose."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM email_tokens WHERE (user_id = %s AND purpose = %s) OR expires_at < now() - interval '1 day'",
                     (user_id, purpose))
        conn.execute("INSERT INTO email_tokens (user_id, purpose, token_hash, new_email, expires_at) "
                     "VALUES (%s, %s, %s, %s, now() + make_interval(secs => %s))",
                     (user_id, purpose, token_hash, new_email, ttl_seconds))


def get_email_token(db: Database, user_id: int, purpose: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT id, token_hash, new_email, attempts, expires_at, created_at, expires_at <= now() AS expired, "
                  "extract(epoch FROM now() - created_at)::int AS age FROM email_tokens "
                  "WHERE user_id = %s AND purpose = %s", (user_id, purpose))


def delete_email_tokens(db: Database, user_id: int, purpose: str) -> None:
    db.run("DELETE FROM email_tokens WHERE user_id = %s AND purpose = %s", (user_id, purpose))


def count_token_attempt(db: Database, token_id: int) -> None:
    db.run("UPDATE email_tokens SET attempts = attempts + 1 WHERE id = %s", (token_id,))


def user_for_reset_token(db: Database, token_hash: str) -> Optional[Dict[str, Any]]:
    """The account a valid (unexpired) reset link belongs to."""
    return db.one("SELECT " + ", ".join("u." + c.strip() for c in USER_COLUMNS.split(",")) +
                  " FROM email_tokens t JOIN users u ON u.id = t.user_id "
                  "WHERE t.token_hash = %s AND t.purpose = 'reset' AND t.expires_at > now()", (token_hash,))


ACTIVE_SUBSCRIPTION = "status IN ('trialing', 'active', 'past_due')"
PAID_SUBSCRIPTION = "status = 'active'"      # paid: no credits and no end date (plans.plan_info "unlimited")


def _sync_premium(conn, user_id: int) -> None:
    """Make the account's profiles follow its current Premium status: a
    complimentary grant (users.plan) or an active subscription. Premium content
    is never deleted; it is hidden while the account is not Premium."""
    conn.execute("UPDATE profiles p SET premium = now_premium, premium_ended_at = CASE WHEN now_premium THEN NULL "
                 "WHEN p.premium THEN now() ELSE p.premium_ended_at END "
                 "FROM (SELECT u.plan = 'premium' OR EXISTS (SELECT 1 FROM subscriptions s "
                 "WHERE s.user_id = u.id AND s." + ACTIVE_SUBSCRIPTION + ") AS now_premium FROM users u WHERE u.id = %s) AS owner "
                 "WHERE p.user_id = %s", (user_id, user_id))
    # Paid Premium has no end: what was made on Basic or during the trial stays live from now on.
    for table in ("events", "invitations"):
        conn.execute("UPDATE " + table + " SET live_until = NULL WHERE user_id = %s AND live_until IS NOT NULL AND EXISTS ("
                     "SELECT 1 FROM users u WHERE u.id = %s AND (u.plan = 'premium' OR EXISTS (SELECT 1 FROM subscriptions s "
                     "WHERE s.user_id = u.id AND s." + PAID_SUBSCRIPTION + ")))", (user_id, user_id))


def set_plan(db: Database, user_id: int, plan: str) -> bool:
    """Grant ("premium") or remove ("free") complimentary Premium.

    An active paid subscription keeps the account Premium either way."""
    with db.transaction() as conn:
        done = conn.execute("UPDATE users SET plan = %s, updated_at = now() WHERE id = %s",
                            (plan, user_id)).rowcount == 1
        if done:
            _sync_premium(conn, user_id)
    return done


def set_plan_by_email(db: Database, email: str, plan: str) -> bool:
    user = get_user_by_email(db, email)
    return bool(user) and set_plan(db, user["id"], plan)


def set_disabled(db: Database, user_id: int, disabled: bool) -> bool:
    """Suspend (also ends every session) or reactivate an account."""
    if disabled:
        sql = ("UPDATE users SET disabled_at = coalesce(disabled_at, now()), session_epoch = session_epoch + 1, "
               "updated_at = now() WHERE id = %s")
    else:
        sql = "UPDATE users SET disabled_at = NULL, updated_at = now() WHERE id = %s"
    return db.run(sql, (user_id,)) == 1


def delete_user(db: Database, user_id: int, block_reason: Optional[str] = None,
                admin_id: Optional[int] = None) -> None:
    """Delete an account and its profiles. With block_reason (even ""), also put
    its email on the block list, so it cannot be used to register again."""
    with db.transaction() as conn:
        row = conn.execute("DELETE FROM users WHERE id = %s RETURNING email", (user_id,)).fetchone()  # profiles cascade
        if row and block_reason is not None:
            _block(conn, row["email"], block_reason, admin_id)


# ------------------------------------------------------------- block list

def _block(conn, email: str, reason: str, admin_id: Optional[int]) -> None:
    conn.execute("INSERT INTO blocked_emails (email, reason, blocked_by) VALUES (%s, %s, %s) "
                 "ON CONFLICT (email) DO UPDATE SET reason = EXCLUDED.reason, blocked_by = EXCLUDED.blocked_by, "
                 "created_at = now()", (email, reason, admin_id))


def is_email_blocked(db: Database, email: str) -> bool:
    return db.one("SELECT 1 AS x FROM blocked_emails WHERE email = %s", (email,)) is not None


def block_email(db: Database, email: str, reason: str, admin_id: Optional[int]) -> None:
    with db.transaction() as conn:
        _block(conn, email, reason, admin_id)


def unblock_email(db: Database, email: str) -> bool:
    return db.run("DELETE FROM blocked_emails WHERE email = %s", (email,)) == 1


def list_blocked_emails(db: Database, q: str = "") -> List[Dict[str, Any]]:
    return db.all("SELECT b.email, b.reason, b.created_at, a.email AS blocked_by_email "
                  "FROM blocked_emails b LEFT JOIN admins a ON a.id = b.blocked_by "
                  "WHERE %(q)s = '' OR b.email LIKE '%%' || %(q)s || '%%' "
                  "ORDER BY b.created_at DESC LIMIT 500", {"q": q.lower()})


def list_users(db: Database) -> List[Dict[str, Any]]:
    return db.all("SELECT u.id, u.email, u.plan, u.disabled_at, u.created_at, u.last_login_at, count(p.id) AS profiles "
                  "FROM users u LEFT JOIN profiles p ON p.user_id = u.id GROUP BY u.id ORDER BY u.id")


# ---------------------------------------------------------------- profiles

def count_profiles(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM profiles WHERE user_id = %s", (user_id,))["n"]


def list_profiles(db: Database, user_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT " + PROFILE_COLUMNS + " FROM profiles p WHERE p.user_id = %s "
                  "ORDER BY p.created_at DESC, p.id DESC", (user_id,))


def get_own_profile(db: Database, user_id: int, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + PROFILE_COLUMNS + " FROM profiles p WHERE p.user_id = %s AND p.slug = %s",
                  (user_id, slug))


def get_public_profile(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    """A profile for the public page (None if missing or its owner is suspended)."""
    return db.one("SELECT " + PROFILE_COLUMNS + " FROM profiles p JOIN users u ON u.id = p.user_id "
                  "WHERE p.slug = %s AND u.disabled_at IS NULL", (slug,))


def get_profile_by_address(db: Database, address: str) -> Optional[Dict[str, Any]]:
    """The public profile with this custom address, now or earlier (then row["address"] is another one).
    None if its owner hasn't been Premium for GRACE_DAYS."""
    return db.one("SELECT " + PROFILE_COLUMNS + " FROM profile_addresses a JOIN profiles p ON p.id = a.profile_id "
                  "JOIN users u ON u.id = p.user_id "
                  "WHERE a.address = %s AND (p.premium OR p.premium_ended_at > now() - make_interval(days => %s)) "
                  "AND u.disabled_at IS NULL", (address, GRACE_DAYS))


def set_address(db: Database, user_id: int, slug: str, address: str) -> str:
    """Give a profile its own address: "ok", "taken", "yours" (another profile of this account has it)
    or "missing" (no such profile). The profile's last EARLIER_KEPT addresses stay reserved for it."""
    with db.transaction() as conn:
        profile = conn.execute("SELECT id FROM profiles WHERE user_id = %s AND slug = %s FOR UPDATE",
                               (user_id, slug)).fetchone()
        if not profile:
            return "missing"
        if conn.execute("SELECT 1 FROM profiles WHERE slug = %s", (address,)).fetchone():
            return "taken"
        # Of two requests for the same address at the same time, the second one waits here and gets no row.
        mine = conn.execute("INSERT INTO profile_addresses AS a (address, profile_id) VALUES (%s, %s) "
                            "ON CONFLICT (address) DO UPDATE SET chosen_at = now() WHERE a.profile_id = EXCLUDED.profile_id "
                            "RETURNING address", (address, profile["id"])).fetchone()
        if not mine:
            other = conn.execute("SELECT 1 FROM profile_addresses a JOIN profiles p ON p.id = a.profile_id "
                                 "WHERE a.address = %s AND p.user_id = %s", (address, user_id)).fetchone()
            return "yours" if other else "taken"
        conn.execute("UPDATE profiles SET address = %s WHERE id = %s", (address, profile["id"]))
        conn.execute("DELETE FROM profile_addresses WHERE profile_id = %s AND address NOT IN "
                     "(SELECT address FROM profile_addresses WHERE profile_id = %s ORDER BY chosen_at DESC LIMIT %s)",
                     (profile["id"], profile["id"], EARLIER_KEPT + 1))
    return "ok"


def remove_address(db: Database, user_id: int, slug: str) -> bool:
    """Back to the permanent address only. The custom ones, also earlier ones, become free for everyone."""
    with db.transaction() as conn:
        profile = conn.execute("UPDATE profiles SET address = NULL WHERE user_id = %s AND slug = %s RETURNING id",
                               (user_id, slug)).fetchone()
        if profile:
            conn.execute("DELETE FROM profile_addresses WHERE profile_id = %s", (profile["id"],))
    return profile is not None


def get_photo(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT p.photo, p.updated_at, p.listed FROM profiles p JOIN users u ON u.id = p.user_id "
                  "WHERE p.slug = %s AND p.photo IS NOT NULL AND u.disabled_at IS NULL", (slug,))


def get_logo(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT p.logo, p.updated_at, p.listed FROM profiles p JOIN users u ON u.id = p.user_id "
                  "WHERE p.slug = %s AND p.logo IS NOT NULL AND u.disabled_at IS NULL", (slug,))


def create_profile(db: Database, user_id: int, max_profiles: int, label: str,
                   data: Dict[str, Any], photo: Optional[bytes], premium: bool,
                   logo: Optional[bytes] = None) -> Dict[str, Any]:
    """Insert a profile with a fresh random slug, enforcing the plan's limit."""
    with db.transaction() as conn:
        # Lock the owner's row so two parallel requests cannot both pass the limit check.
        conn.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))
        count = conn.execute("SELECT count(*) AS n FROM profiles WHERE user_id = %s", (user_id,)).fetchone()["n"]
        if count >= max_profiles:
            raise LimitReached()
        for _ in range(20):
            slug = new_slug()
            if conn.execute("SELECT 1 FROM profiles WHERE slug = %s", (slug,)).fetchone():
                continue
            row = conn.execute(
                "INSERT INTO profiles (user_id, slug, label, data, photo, premium, logo) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING " + PROFILE_COLUMNS.replace("p.", ""),
                (user_id, slug, label, Jsonb(data), photo, premium, logo)).fetchone()
            return row
    raise RuntimeError("could not allocate a unique profile slug")


def set_listed(db: Database, user_id: int, slug: str, listed: bool) -> bool:
    """Whether search engines may show this profile."""
    return db.run("UPDATE profiles SET listed = %s WHERE user_id = %s AND slug = %s", (listed, user_id, slug)) == 1


# ------------------------------------------------------- received contacts

def set_share_back(db: Database, user_id: int, slug: str, on: bool) -> bool:
    """Whether visitors can share their details with the owner on this profile."""
    return db.run("UPDATE profiles SET share_back = %s WHERE user_id = %s AND slug = %s", (on, user_id, slug)) == 1


def add_received(db: Database, user_id: int, profile_id: int, d: Dict[str, str], kept_max: int) -> str:
    """Store what a visitor sent: "added", "again" (the same was sent in the last day) or "full"."""
    with db.transaction() as conn:
        conn.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))      # one at a time, for the checks
        values = (user_id, profile_id, d["name"], d["phone"], d["email"], d["note"])
        if conn.execute("SELECT 1 FROM received_contacts WHERE user_id = %s AND profile_id = %s AND name = %s AND phone = %s "
                        "AND email = %s AND note = %s AND created_at > now() - interval '1 day'", values).fetchone():
            return "again"
        if conn.execute("SELECT count(*) AS n FROM received_contacts WHERE user_id = %s", (user_id,)).fetchone()["n"] >= kept_max:
            return "full"
        conn.execute("INSERT INTO received_contacts (user_id, profile_id, name, phone, email, note) VALUES (%s, %s, %s, %s, %s, %s)",
                     values)
        return "added"


def count_received(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM received_contacts WHERE user_id = %s", (user_id,))["n"]


def count_new_received(db: Database, user_id: int, shown: Optional[int]) -> int:
    """Not seen yet, among the newest `shown` (None = all)."""
    return db.one("SELECT count(*) AS n FROM (SELECT seen FROM received_contacts WHERE user_id = %s ORDER BY id DESC LIMIT %s) c "
                  "WHERE NOT seen", (user_id, shown))["n"]


def received_contacts(db: Database, user_id: int, limit: int, offset: int) -> List[Dict[str, Any]]:
    """Newest first, with the profile's label and data (None if it was deleted)."""
    return db.all("SELECT c.id, c.name, c.phone, c.email, c.note, c.seen, c.created_at, p.label, p.data FROM received_contacts c "
                  "LEFT JOIN profiles p ON p.id = c.profile_id WHERE c.user_id = %s ORDER BY c.id DESC LIMIT %s OFFSET %s",
                  (user_id, limit, offset))


def received_contact(db: Database, user_id: int, contact_id: int, shown: Optional[int]) -> Optional[Dict[str, Any]]:
    """One contact, if it is among the newest `shown` (None = all)."""
    return db.one("SELECT * FROM (SELECT id, name, phone, email, note FROM received_contacts WHERE user_id = %s ORDER BY id DESC "
                  "LIMIT %s) c WHERE id = %s", (user_id, shown, contact_id))


def mark_received_seen(db: Database, user_id: int, ids: List[int]) -> None:
    if ids:
        db.run("UPDATE received_contacts SET seen = true WHERE user_id = %s AND id = ANY(%s)", (user_id, ids))


def delete_received(db: Database, user_id: int, contact_id: Optional[int] = None) -> int:
    """Delete one, or all without contact_id. Returns how many."""
    return db.run("DELETE FROM received_contacts WHERE user_id = %s AND (%s::bigint IS NULL OR id = %s)",
                  (user_id, contact_id, contact_id))


def forget_visitor(db: Database, phone_or_email: str) -> int:
    """Delete what a visitor sent to any profile or event, found by their email address or phone number (digits only are compared)."""
    digits = "".join(c for c in phone_or_email if c.isdigit())
    if "@" in phone_or_email:
        return (db.run("DELETE FROM received_contacts WHERE lower(email) = lower(%s)", (phone_or_email.strip(),))
                + db.run("DELETE FROM event_guests WHERE lower(email) = lower(%s)", (phone_or_email.strip(),)))
    if len(digits) < 7:
        return 0
    return (db.run("DELETE FROM received_contacts WHERE regexp_replace(phone, '[^0-9]', '', 'g') = %s", (digits,))
            + db.run("DELETE FROM event_guests WHERE regexp_replace(phone, '[^0-9]', '', 'g') = %s", (digits,)))


def listed_profiles(db: Database, limit: int) -> List[Dict[str, Any]]:
    """For the sitemap: the address each listed profile is shown at (as urls()["link"]), and its last change."""
    return db.all("SELECT CASE WHEN p.premium THEN coalesce(p.address, p.slug) ELSE p.slug END AS name, p.updated_at "
                  "FROM profiles p JOIN users u ON u.id = p.user_id WHERE p.listed AND u.disabled_at IS NULL "
                  "ORDER BY p.updated_at DESC LIMIT %s", (limit,))


KEEP_PHOTO = object()


def set_qr_design(db: Database, user_id: int, slug: str, design: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return db.one("UPDATE profiles SET qr_design = %s, updated_at = now() WHERE user_id = %s AND slug = %s "
                  "RETURNING " + PROFILE_COLUMNS.replace("p.", ""), (Jsonb(design), user_id, slug))


def update_profile(db: Database, user_id: int, slug: str, label: str, data: Dict[str, Any],
                   premium: bool, photo: Any = KEEP_PHOTO, logo: Any = KEEP_PHOTO) -> Optional[Dict[str, Any]]:
    """Update an owned profile. photo / logo: KEEP_PHOTO, None (remove) or image bytes."""
    sets, params = ["label = %s", "data = %s", "premium = %s"], [label, Jsonb(data), premium]
    if photo is not KEEP_PHOTO:
        sets.append("photo = %s")
        params.append(photo)
    if logo is not KEEP_PHOTO:
        sets.append("logo = %s")
        params.append(logo)
    return db.one("UPDATE profiles SET " + ", ".join(sets) + ", updated_at = now() WHERE user_id = %s AND slug = %s "
                  "RETURNING " + PROFILE_COLUMNS.replace("p.", ""), tuple(params + [user_id, slug]))


def delete_profile(db: Database, user_id: int, slug: str) -> bool:
    return db.run("DELETE FROM profiles WHERE user_id = %s AND slug = %s", (user_id, slug)) == 1


def count_visit(db: Database, profile_id: int, saved: bool = False) -> None:
    """Count a view, or a saved contact: the total and today's number."""
    views, saves = (0, 1) if saved else (1, 0)
    db.run("WITH counted AS (UPDATE profiles SET view_count = view_count + %(v)s, save_count = save_count + %(s)s "
           "WHERE id = %(id)s RETURNING id) "
           "INSERT INTO profile_daily AS d (profile_id, day, views, saves) "
           "SELECT id, (now() AT TIME ZONE 'UTC')::date, %(v)s, %(s)s FROM counted "
           "ON CONFLICT (profile_id, day) DO UPDATE SET views = d.views + EXCLUDED.views, saves = d.saves + EXCLUDED.saves",
           {"id": profile_id, "v": views, "s": saves})


def daily_stats(db: Database, profile_id: int, days: int) -> List[Dict[str, Any]]:
    """[{"day", "views", "saves"}] for each of the last days, today last (UTC)."""
    return db.all("SELECT s::date AS day, coalesce(d.views, 0) AS views, coalesce(d.saves, 0) AS saves "
                  "FROM generate_series((now() AT TIME ZONE 'UTC')::date - %s, (now() AT TIME ZONE 'UTC')::date, "
                  "interval '1 day') AS s LEFT JOIN profile_daily d ON d.profile_id = %s AND d.day = s::date ORDER BY s",
                  (days - 1, profile_id))


def daily_totals(db: Database, user_id: int, days: int) -> List[Dict[str, Any]]:
    """daily_stats for all the account's profiles together."""
    return db.all("SELECT s::date AS day, coalesce(sum(d.views), 0)::int AS views, coalesce(sum(d.saves), 0)::int AS saves "
                  "FROM generate_series((now() AT TIME ZONE 'UTC')::date - %s, (now() AT TIME ZONE 'UTC')::date, interval '1 day') AS s "
                  "LEFT JOIN profile_daily d ON d.day = s::date AND d.profile_id IN (SELECT id FROM profiles WHERE user_id = %s) "
                  "GROUP BY s ORDER BY s", (days - 1, user_id))


def set_avatar(db: Database, user_id: int, jpeg: Optional[bytes]) -> None:
    """The account picture (None removes it). Only the account itself sees it, in the header."""
    db.run("UPDATE users SET avatar = %s, avatar_at = CASE WHEN %s THEN now() END, updated_at = now() WHERE id = %s",
               (jpeg, jpeg is not None, user_id))


def get_avatar(db: Database, user_id: int) -> Optional[bytes]:
    row = db.one("SELECT avatar FROM users WHERE id = %s", (user_id,))
    return bytes(row["avatar"]) if row and row["avatar"] is not None else None


def daily_stats_since(db: Database) -> Any:
    """The day this installation began to count per day, and to count saved contacts (migration 015)."""
    return db.one("SELECT (applied_at AT TIME ZONE 'UTC')::date AS day FROM schema_migrations WHERE version = 15")["day"]


# =================================================================== ADMIN

# The account is Premium now: a complimentary grant or an active subscription (u = users).
PREMIUM_EXPR = ("(u.plan = 'premium' OR EXISTS (SELECT 1 FROM subscriptions s WHERE s.user_id = u.id "
                "AND s.status IN ('trialing', 'active', 'past_due')))")


def stats(db: Database) -> Dict[str, Any]:
    return db.one("""
        SELECT
          (SELECT count(*) FROM users)                                                AS users,
          (SELECT count(*) FROM users u WHERE """ + PREMIUM_EXPR + """)                 AS premium,
          (SELECT count(*) FROM subscriptions WHERE """ + ACTIVE_SUBSCRIPTION + """)  AS subscribers,
          (SELECT count(*) FROM users WHERE disabled_at IS NOT NULL)                  AS suspended,
          (SELECT count(*) FROM users WHERE created_at > now() - interval '7 days')   AS new_7d,
          (SELECT count(*) FROM users WHERE created_at > now() - interval '30 days')  AS new_30d,
          (SELECT count(*) FROM users WHERE last_login_at > now() - interval '30 days') AS active_30d,
          (SELECT count(*) FROM profiles)                                             AS profiles,
          (SELECT count(*) FROM profiles WHERE premium)                               AS premium_profiles,
          (SELECT coalesce(sum(view_count), 0) FROM profiles)                         AS views,
          (SELECT coalesce(sum(save_count), 0) FROM profiles)                         AS saves
    """)


_USER_FILTER = """
    WHERE (%(q)s::text = '' OR u.email ILIKE %(like)s::text)
      AND (%(plan)s::text = '' OR (%(plan)s::text = 'premium') = """ + PREMIUM_EXPR + """)
      AND (%(status)s::text = ''
           OR (%(status)s::text = 'active' AND u.disabled_at IS NULL)
           OR (%(status)s::text = 'suspended' AND u.disabled_at IS NOT NULL))
"""


def _user_filter_params(q: str, plan: str, status: str) -> Dict[str, Any]:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return {"q": q, "like": "%" + escaped + "%", "plan": plan, "status": status}


def search_users(db: Database, q: str = "", plan: str = "", status: str = "",
                 limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    params = dict(_user_filter_params(q, plan, status), limit=limit, offset=offset)
    return db.all("""
        SELECT u.id, u.email, u.plan, """ + PREMIUM_EXPR + """ AS premium, u.disabled_at, u.created_at,
               u.last_login_at, count(p.id) AS profiles, count(p.id) FILTER (WHERE p.premium) AS premium_profiles,
               coalesce(sum(p.view_count), 0) AS views, max(p.updated_at) AS last_edit
        FROM users u LEFT JOIN profiles p ON p.user_id = u.id
    """ + _USER_FILTER + """
        GROUP BY u.id ORDER BY u.created_at DESC, u.id DESC
        LIMIT %(limit)s OFFSET %(offset)s
    """, params)


def count_users(db: Database, q: str = "", plan: str = "", status: str = "") -> int:
    return db.one("SELECT count(*) AS n FROM users u" + _USER_FILTER, _user_filter_params(q, plan, status))["n"]


def user_summary(db: Database, user_id: int) -> Optional[Dict[str, Any]]:
    return db.one("""
        SELECT u.id, u.email, u.plan, """ + PREMIUM_EXPR + """ AS premium, u.disabled_at, u.created_at,
               u.updated_at, u.last_login_at, u.totp_on_at,
               u.email_verified_at, u.password_hash IS NOT NULL AS has_password, u.google_sub IS NOT NULL AS has_google,
               count(p.id) AS profiles, count(p.id) FILTER (WHERE p.premium) AS premium_profiles,
               coalesce(sum(p.view_count), 0) AS views, max(p.updated_at) AS last_edit,
               (SELECT count(*) FROM events e WHERE e.user_id = u.id) AS events, u.events_created,
               u.signup_source, u.signup_detail, u.signup_page, u.referred_by,
               (SELECT r.email FROM users r WHERE r.id = u.referred_by) AS referred_by_email
        FROM users u LEFT JOIN profiles p ON p.user_id = u.id
        WHERE u.id = %s GROUP BY u.id
    """, (user_id,))


def count_admins(db: Database) -> int:
    return db.one("SELECT count(*) AS n FROM admins")["n"]


def create_admin(db: Database, email: str, password_hash: str, role: str,
                 created_by: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Returns None if the email is already an admin."""
    try:
        return db.one("INSERT INTO admins (email, password_hash, role, created_by) VALUES (%s, %s, %s, %s) "
                      "RETURNING " + ADMIN_COLUMNS, (email, password_hash, role, created_by))
    except UniqueViolation:
        return None


def get_admin(db: Database, admin_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + ADMIN_COLUMNS + " FROM admins WHERE id = %s", (admin_id,))


def get_admin_by_email(db: Database, email: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + ADMIN_COLUMNS + " FROM admins WHERE email = %s", (email,))


def list_admins(db: Database) -> List[Dict[str, Any]]:
    return db.all("SELECT a.id, a.email, a.role, a.created_at, a.last_login_at, a.totp_on_at, c.email AS created_by_email "
                  "FROM admins a LEFT JOIN admins c ON c.id = a.created_by ORDER BY a.id")


def record_admin_login(db: Database, admin_id: int) -> None:
    db.run("UPDATE admins SET last_login_at = now() WHERE id = %s", (admin_id,))


def set_admin_password(db: Database, admin_id: int, password_hash: str) -> Optional[Dict[str, Any]]:
    return db.one("UPDATE admins SET password_hash = %s, session_epoch = session_epoch + 1 WHERE id = %s "
                  "RETURNING " + ADMIN_COLUMNS, (password_hash, admin_id))


def create_admin_token(db: Database, admin_id: int, purpose: str, token_hash: str, ttl_seconds: int,
                       new_email: Optional[str] = None) -> None:
    """Store a new emailed link; it replaces any earlier one for the same purpose."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM admin_tokens WHERE admin_id = %s AND purpose = %s", (admin_id, purpose))
        conn.execute("INSERT INTO admin_tokens (admin_id, purpose, token_hash, new_email, expires_at) "
                     "VALUES (%s, %s, %s, %s, now() + make_interval(secs => %s))",
                     (admin_id, purpose, token_hash, new_email, ttl_seconds))


def delete_admin_tokens(db: Database, admin_id: int, purpose: str) -> None:
    db.run("DELETE FROM admin_tokens WHERE admin_id = %s AND purpose = %s", (admin_id, purpose))


def admin_token_age(db: Database, admin_id: int, purpose: str) -> Optional[int]:
    """Seconds since the current link of this purpose was sent (None: there is none)."""
    row = db.one("SELECT extract(epoch FROM now() - created_at)::int AS age FROM admin_tokens "
                 "WHERE admin_id = %s AND purpose = %s", (admin_id, purpose))
    return row["age"] if row else None


def admin_pending_email(db: Database, admin_id: int) -> Optional[Dict[str, Any]]:
    """An unconfirmed email change still waiting for its link to be used."""
    return db.one("SELECT new_email, expires_at FROM admin_tokens WHERE admin_id = %s AND purpose = 'email' "
                  "AND expires_at > now()", (admin_id,))


def admin_for_token(db: Database, token_hash: str, purpose: str) -> Optional[Dict[str, Any]]:
    """The admin a valid (unexpired) link belongs to, with the link's new_email."""
    return db.one("SELECT " + ", ".join("a." + c.strip() for c in ADMIN_COLUMNS.split(",")) + ", t.new_email "
                  "FROM admin_tokens t JOIN admins a ON a.id = t.admin_id "
                  "WHERE t.token_hash = %s AND t.purpose = %s AND t.expires_at > now()", (token_hash, purpose))


def reset_admin_password(db: Database, admin_id: int, password_hash: str) -> Optional[Dict[str, Any]]:
    """Set a password from an emailed link: ends every session and uses up the link."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM admin_tokens WHERE admin_id = %s AND purpose = 'reset'", (admin_id,))
        return conn.execute("UPDATE admins SET password_hash = %s, session_epoch = session_epoch + 1 "
                            "WHERE id = %s RETURNING " + ADMIN_COLUMNS, (password_hash, admin_id)).fetchone()


def change_admin_email(db: Database, admin_id: int, new_email: str) -> Optional[Dict[str, Any]]:
    """Switch to a confirmed new email and end every session. None if another admin has it."""
    try:
        with db.transaction() as conn:
            conn.execute("DELETE FROM admin_tokens WHERE admin_id = %s", (admin_id,))
            return conn.execute("UPDATE admins SET email = %s, session_epoch = session_epoch + 1 "
                                "WHERE id = %s RETURNING " + ADMIN_COLUMNS, (new_email, admin_id)).fetchone()
    except UniqueViolation:
        return None


def _change_admin(db: Database, admin_id: int, sql: str, params: tuple, demotes_manager) -> str:
    """Run a change to one admin unless it would leave no manager.

    Returns "ok", "missing" or "last_manager". The table lock makes two
    managers demoting or removing each other at the same moment safe.
    """
    with db.transaction() as conn:
        conn.execute("LOCK TABLE admins IN SHARE ROW EXCLUSIVE MODE")
        target = conn.execute("SELECT role FROM admins WHERE id = %s", (admin_id,)).fetchone()
        if not target:
            return "missing"
        if target["role"] == "manager" and demotes_manager:
            managers = conn.execute("SELECT count(*) AS n FROM admins WHERE role = 'manager'").fetchone()["n"]
            if managers <= 1:
                return "last_manager"
        conn.execute(sql, params)
        return "ok"


def set_admin_role(db: Database, admin_id: int, role: str) -> str:
    return _change_admin(db, admin_id, "UPDATE admins SET role = %s WHERE id = %s", (role, admin_id),
                         demotes_manager=role != "manager")


def delete_admin(db: Database, admin_id: int) -> str:
    """Delete an admin, but never the last manager."""
    return _change_admin(db, admin_id, "DELETE FROM admins WHERE id = %s", (admin_id,), demotes_manager=True)


# ----------------------------------------------------------- subscriptions

SUBSCRIPTION_COLUMNS = ("id, user_id, paddle_subscription_id, paddle_customer_id, status, price_id, price_label, billing_interval, "
                        "current_period_end, scheduled_cancel_at, last_event_at, created_at, updated_at")


def current_subscription(db: Database, user_id: int) -> Optional[Dict[str, Any]]:
    """The account's active subscription, if any (the newest one)."""
    return db.one("SELECT " + SUBSCRIPTION_COLUMNS + " FROM subscriptions WHERE user_id = %s AND "
                  + ACTIVE_SUBSCRIPTION + " ORDER BY created_at DESC LIMIT 1", (user_id,))


def latest_subscription(db: Database, user_id: int) -> Optional[Dict[str, Any]]:
    """The account's newest subscription, active or not."""
    return db.one("SELECT " + SUBSCRIPTION_COLUMNS + " FROM subscriptions WHERE user_id = %s "
                  "ORDER BY created_at DESC LIMIT 1", (user_id,))


def subscription_exists(db: Database, paddle_id: str) -> bool:
    return db.one("SELECT 1 AS x FROM subscriptions WHERE paddle_subscription_id = %s", (paddle_id,)) is not None


def open_subscription_ids(db: Database) -> List[str]:
    """Paddle's ids of the subscriptions that aren't over."""
    return [r["id"] for r in db.all("SELECT paddle_subscription_id AS id FROM subscriptions WHERE status <> 'canceled' ORDER BY id")]


def user_existed(db: Database, user_id: int, at: str) -> bool:
    return db.one("SELECT 1 AS x FROM users WHERE id = %s AND created_at <= %s::timestamptz", (user_id, at)) is not None


def apply_subscription_event(db: Database, event_id: str, event_type: str, occurred_at: str,
                             fields: Dict[str, Any], user_hint: Optional[int]) -> str:
    """Store a subscription webhook. Returns "ok", "duplicate", "stale" or "unknown-user".

    Events can arrive twice or out of order: each event id is applied once,
    and an event older than the last one applied to the subscription is ignored."""
    with db.transaction() as conn:
        if conn.execute("INSERT INTO paddle_events (event_id, event_type) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (event_id, event_type)).rowcount == 0:
            return "duplicate"
        existing = conn.execute("SELECT user_id, last_event_at > %s::timestamptz AS newer FROM subscriptions "
                                "WHERE paddle_subscription_id = %s FOR UPDATE",
                                (occurred_at, fields["paddle_subscription_id"])).fetchone()
        if existing and existing["newer"]:
            return "stale"
        user_id = existing["user_id"] if existing else None
        if user_id is None and user_hint is not None:
            row = conn.execute("SELECT id FROM users WHERE id = %s", (user_hint,)).fetchone()
            user_id = row["id"] if row else None
        if user_id is None:
            row = conn.execute("SELECT user_id FROM subscriptions WHERE paddle_customer_id = %s AND user_id IS NOT NULL "
                               "ORDER BY created_at DESC LIMIT 1", (fields["paddle_customer_id"],)).fetchone()
            user_id = row["user_id"] if row else None
        if user_id is None and not existing:
            return "unknown-user"
        conn.execute("""
            INSERT INTO subscriptions (user_id, paddle_subscription_id, paddle_customer_id, status, price_id,
                                       billing_interval, current_period_end, scheduled_cancel_at, last_event_at,
                                       price_label)
            VALUES (%(user_id)s, %(paddle_subscription_id)s, %(paddle_customer_id)s, %(status)s, %(price_id)s,
                    %(billing_interval)s, %(current_period_end)s::timestamptz, %(scheduled_cancel_at)s::timestamptz,
                    %(occurred_at)s::timestamptz, %(price_label)s)
            ON CONFLICT (paddle_subscription_id) DO UPDATE SET
                user_id = COALESCE(subscriptions.user_id, EXCLUDED.user_id), status = EXCLUDED.status,
                price_id = EXCLUDED.price_id, price_label = EXCLUDED.price_label,
                billing_interval = EXCLUDED.billing_interval,
                current_period_end = EXCLUDED.current_period_end, scheduled_cancel_at = EXCLUDED.scheduled_cancel_at,
                last_event_at = EXCLUDED.last_event_at, updated_at = now()
            """, dict(fields, user_id=user_id, occurred_at=occurred_at))
        if user_id is not None:
            _sync_premium(conn, user_id)
    return "ok"


# ======================================================== BACKGROUND CHECKS

def claim_job(db: Database, name: str) -> bool:
    """True if the job is due, and then it counts as started: once a day, or an
    hour after a run that failed or never finished."""
    return db.one("""
        INSERT INTO jobs (name, started_at) VALUES (%s, now())
        ON CONFLICT (name) DO UPDATE SET started_at = now(), finished_at = NULL
            WHERE jobs.started_at < now() - interval '23 hours 30 minutes'
               OR (jobs.started_at < now() - interval '50 minutes'
                   AND (jobs.finished_at IS NULL OR jsonb_array_length(jobs.result->'errors') > 0))
        RETURNING name""", (name,)) is not None


def finish_job(db: Database, name: str, result: Dict[str, Any]) -> None:
    db.run("INSERT INTO jobs (name, started_at, finished_at, result) VALUES (%s, now(), now(), %s) "
           "ON CONFLICT (name) DO UPDATE SET finished_at = now(), result = EXCLUDED.result", (name, Jsonb(result)))


def job(db: Database, name: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT started_at, finished_at, result FROM jobs WHERE name = %s", (name,))


# =================================================== PRICES (see pricing.py)

BILLING_SETTINGS_LOCK = 7_301_002          # advisory lock: one save at a time


def billing_settings(db: Database, environment: str) -> Optional[Dict[str, Any]]:
    """The settings in use: the newest save, or None."""
    return db.one("SELECT id, data FROM billing_settings WHERE environment = %s ORDER BY id DESC LIMIT 1", (environment,))


def billing_settings_history(db: Database, environment: str, limit: int = 20) -> List[Dict[str, Any]]:
    return db.all("SELECT s.id, s.data, s.from_env, s.created_at, a.email AS admin_email FROM billing_settings s "
                  "LEFT JOIN admins a ON a.id = s.admin_id WHERE s.environment = %s ORDER BY s.id DESC LIMIT %s",
                  (environment, limit))


def saved_price_ids(db: Database, environment: str, kind: str) -> set:
    return {row["id"] for row in db.all("SELECT DISTINCT data->%s::text->>'id' AS id FROM billing_settings "
                                        "WHERE environment = %s", (kind, environment))}


def saved_pack_credits(db: Database, environment: str, packs: Tuple[str, ...]) -> Dict[str, int]:
    """price id -> credits of every credit pack ever saved here; the newest save of a price counts."""
    found: Dict[str, int] = {}
    for row in db.all("SELECT b.data->k->>'id' AS id, b.data->k->>'credits' AS credits FROM billing_settings b, "
                      "unnest(%s::text[]) AS k WHERE b.environment = %s AND b.data ? k ORDER BY b.id DESC",
                      (list(packs), environment)):
        if row["id"] and str(row["credits"] or "").isdigit() and int(row["credits"]) > 0:
            found.setdefault(row["id"], int(row["credits"]))
    return found


def save_billing_settings(db: Database, environment: str, data: Dict[str, Any], admin_id: int, base_id: int,
                          env_data: Dict[str, Any]) -> bool:
    """Add a row, which is then in use. base_id is the row the admin was looking
    at (0 for none): False if somebody else saved since then. The first save
    also records the settings that were in use before, from .env."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (BILLING_SETTINGS_LOCK,))
        row = conn.execute("SELECT max(id) AS id FROM billing_settings WHERE environment = %s", (environment,)).fetchone()
        if (row["id"] or 0) != base_id:
            return False
        if not base_id:
            conn.execute("INSERT INTO billing_settings (environment, data, from_env) VALUES (%s, %s, true)",
                         (environment, Jsonb(env_data)))
        conn.execute("INSERT INTO billing_settings (environment, data, admin_id) VALUES (%s, %s, %s)",
                     (environment, Jsonb(data), admin_id))
    return True


# ===================================================================== ADS

AD_SETTINGS_LOCK = 7_301_003               # advisory lock: one save at a time


def ad_settings(db: Database) -> Optional[Dict[str, Any]]:
    """The settings in use: the newest save, or None."""
    return db.one("SELECT id, data FROM ad_settings ORDER BY id DESC LIMIT 1")


def ad_settings_history(db: Database, limit: int = 20) -> List[Dict[str, Any]]:
    return db.all("SELECT s.data, s.created_at, a.email AS admin_email FROM ad_settings s "
                  "LEFT JOIN admins a ON a.id = s.admin_id ORDER BY s.id DESC LIMIT %s", (limit,))


def save_ad_settings(db: Database, data: Dict[str, Any], admin_id: int, base_id: int) -> bool:
    """Add a row, which is then in use. base_id is the row the admin was looking
    at (0 for none): False if somebody else saved since then."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (AD_SETTINGS_LOCK,))
        if (conn.execute("SELECT max(id) AS id FROM ad_settings").fetchone()["id"] or 0) != base_id:
            return False
        conn.execute("INSERT INTO ad_settings (data, admin_id) VALUES (%s, %s)", (Jsonb(data), admin_id))
    return True


# =================================================================== USAGE

USAGE_SETTINGS_LOCK = 7_301_004            # advisory lock: one save at a time


def usage_settings(db: Database) -> Optional[Dict[str, Any]]:
    """The settings in use: the newest save, or None."""
    return db.one("SELECT id, data FROM usage_settings ORDER BY id DESC LIMIT 1")


def usage_settings_history(db: Database, limit: int = 20) -> List[Dict[str, Any]]:
    return db.all("SELECT s.data, s.created_at, a.email AS admin_email FROM usage_settings s "
                  "LEFT JOIN admins a ON a.id = s.admin_id ORDER BY s.id DESC LIMIT %s", (limit,))


def save_usage_settings(db: Database, data: Dict[str, Any], admin_id: int, base_id: int) -> bool:
    """Add a row, which is then in use. base_id is the row the admin was looking
    at (0 for none): False if somebody else saved since then."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (USAGE_SETTINGS_LOCK,))
        if (conn.execute("SELECT max(id) AS id FROM usage_settings").fetchone()["id"] or 0) != base_id:
            return False
        conn.execute("INSERT INTO usage_settings (data, admin_id) VALUES (%s, %s)", (Jsonb(data), admin_id))
    return True


def credit_totals(db: Database, user_id: int) -> Dict[str, int]:
    """Credits added (gifts, purchases) and used (new events, invitations) by an account."""
    return db.one("SELECT coalesce(sum(delta) FILTER (WHERE delta > 0), 0)::int AS added, "
                  "coalesce(-sum(delta) FILTER (WHERE delta < 0), 0)::int AS used FROM credit_entries WHERE user_id = %s",
                  (user_id,))


def credit_history(db: Database, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    return db.all("SELECT c.delta, c.reason, c.ref, c.created_at, a.email AS admin_email FROM credit_entries c "
                  "LEFT JOIN admins a ON a.id = c.admin_id WHERE c.user_id = %s ORDER BY c.id DESC LIMIT %s", (user_id, limit))


def own_credit_history(db: Database, user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    """An account's credit entries for its own Account page, newest first, with the title of the event,
    invitation, job or wish card (None once deleted). No admin details: a gift's note is only for admins."""
    return db.all("SELECT c.delta, c.reason, c.created_at, coalesce(e.title, i.title, j.title, 'For ' || (w.content->>'to')) AS title, "
                  "(e.id IS NOT NULL OR i.id IS NOT NULL OR j.id IS NOT NULL OR w.id IS NOT NULL) AS live FROM credit_entries c "
                  "LEFT JOIN events e ON c.reason = 'event' AND e.slug = c.ref AND e.user_id = c.user_id "
                  "LEFT JOIN invitations i ON c.reason = 'invitation' AND i.slug = c.ref AND i.user_id = c.user_id "
                  "LEFT JOIN job_posts j ON c.reason = 'job' AND j.number::text = c.ref AND j.user_id = c.user_id "
                  "LEFT JOIN wishes w ON c.reason = 'wish' AND w.code = c.ref AND w.user_id = c.user_id "
                  "WHERE c.user_id = %s ORDER BY c.id DESC LIMIT %s", (user_id, limit))


def has_purchase(db: Database, user_id: int, ref: str) -> bool:
    return db.one("SELECT 1 AS x FROM credit_entries WHERE user_id = %s AND reason = 'purchase' AND ref = %s",
                  (user_id, ref)) is not None


def add_credits(db: Database, user_id: int, n: int, reason: str, ref: str = "", admin_id: Optional[int] = None) -> bool:
    """Give an account n credits. False if this purchase was already counted."""
    row = db.one("INSERT INTO credit_entries (user_id, delta, reason, ref, admin_id) VALUES (%s, %s, %s, %s, %s) "
                 "ON CONFLICT (ref) WHERE reason = 'purchase' DO NOTHING RETURNING id", (user_id, n, reason, ref, admin_id))
    return row is not None


def _take_credits(conn: Any, user_id: int, cost: Optional[int], free: int) -> None:
    """Inside a transaction, before creating something: QuotaReached if the account has fewer than `cost`
    credits left. cost None (Premium) costs nothing. Locks the account, so two tabs can't both spend the last one."""
    if cost is None:
        return
    conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
    have = conn.execute("SELECT coalesce(sum(delta), 0)::int AS n FROM credit_entries WHERE user_id = %s",
                        (user_id,)).fetchone()["n"]
    if free + have < cost:
        raise QuotaReached()


def _spend_credits(conn: Any, user_id: int, cost: Optional[int], reason: str, ref: str) -> None:
    if cost:
        conn.execute("INSERT INTO credit_entries (user_id, delta, reason, ref) VALUES (%s, %s, %s, %s)",
                     (user_id, -cost, reason, ref))


# ================================================================ SPONSORS

SPONSOR_COLUMNS = ("id, name, website, email, status, hidden, paddle_transaction_id, starts_at, ends_at, "
                   "manual, created_at, updated_at")
SPONSOR_LOCK = 7_301_001          # advisory lock: one admin at a time takes the last free spot
ACTIVE_SPONSOR = "status = 'active' AND NOT hidden AND ends_at > now()"


def create_sponsor(db: Database, name: str, website: str, email: str, logo: bytes) -> Dict[str, Any]:
    """A sponsor waiting for payment. Unpaid ones are removed here after a week:
    Paddle can confirm a payment days later, and reconcile.py looks back as long."""
    token = secrets.token_urlsafe(24)
    with db.transaction() as conn:
        conn.execute("DELETE FROM sponsors WHERE status = 'pending' AND created_at < now() - interval '8 days'")
        return conn.execute("INSERT INTO sponsors (token, name, website, email, logo) VALUES (%s, %s, %s, %s, %s) "
                            "RETURNING token, " + SPONSOR_COLUMNS, (token, name, website, email, logo)).fetchone()


def add_sponsor(db: Database, name: str, website: str, email: str, logo: bytes, duration: str,
                admin_id: int, limit: int) -> Optional[Dict[str, Any]]:
    """A sponsor added by an admin: live at once, for `duration` (a PostgreSQL interval).
    Returns None when `limit` sponsors are already live (0 = no limit)."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (SPONSOR_LOCK,))
        if limit and conn.execute("SELECT count(*) AS n FROM sponsors WHERE " + ACTIVE_SPONSOR).fetchone()["n"] >= limit:
            return None
        return conn.execute(
            "INSERT INTO sponsors (token, name, website, email, logo, status, starts_at, ends_at, added_by, manual) "
            "VALUES (%s, %s, %s, %s, %s, 'active', now(), now() + %s::interval, %s, true) RETURNING " + SPONSOR_COLUMNS,
            (secrets.token_urlsafe(24), name, website, email, logo, duration, admin_id)).fetchone()


def sponsor_by_token(db: Database, token: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + SPONSOR_COLUMNS + " FROM sponsors WHERE token = %s", (token,))


def activate_sponsor(db: Database, event_id: str, event_type: str, token: str, transaction_id: str,
                     duration: str) -> str:
    """Apply a paid sponsorship. Returns "ok", "duplicate", "already-active" or "unknown-sponsor"."""
    with db.transaction() as conn:
        if conn.execute("INSERT INTO paddle_events (event_id, event_type) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (event_id, event_type)).rowcount == 0:
            return "duplicate"
        row = conn.execute("SELECT id, status FROM sponsors WHERE token = %s FOR UPDATE", (token,)).fetchone()
        if not row:
            return "unknown-sponsor"
        if row["status"] == "active":
            return "already-active"
        conn.execute("UPDATE sponsors SET status = 'active', paddle_transaction_id = %s, starts_at = now(), "
                     "ends_at = now() + %s::interval, updated_at = now() WHERE id = %s",
                     (transaction_id, duration, row["id"]))
        return "ok"


def active_sponsors(db: Database) -> List[Dict[str, Any]]:
    return db.all("SELECT id, name, website, updated_at FROM sponsors WHERE " + ACTIVE_SPONSOR +
                  " ORDER BY starts_at, id")


def sponsor_slots(db: Database) -> Dict[str, Any]:
    """How many sponsors are live, and when the next one ends."""
    return db.one("SELECT count(*) AS live, min(ends_at) AS next_end FROM sponsors WHERE " + ACTIVE_SPONSOR)


def sponsor_logo(db: Database, sponsor_id: int, public: bool = True) -> Optional[Dict[str, Any]]:
    where = " AND " + ACTIVE_SPONSOR if public else ""
    return db.one("SELECT logo, updated_at FROM sponsors WHERE id = %s" + where, (sponsor_id,))


def list_sponsors(db: Database) -> List[Dict[str, Any]]:
    """For the admin panel: paid sponsors (newest first), then unpaid ones from the last week."""
    return db.all("SELECT " + SPONSOR_COLUMNS + ", (" + ACTIVE_SPONSOR + ") AS live, "
                  "(SELECT a.email FROM admins a WHERE a.id = sponsors.added_by) AS added_by_email FROM sponsors "
                  "ORDER BY (status = 'active') DESC, coalesce(starts_at, created_at) DESC LIMIT 500")


def set_sponsor_hidden(db: Database, sponsor_id: int, hidden: bool) -> bool:
    return db.run("UPDATE sponsors SET hidden = %s, updated_at = now() WHERE id = %s", (hidden, sponsor_id)) == 1


def delete_sponsor(db: Database, sponsor_id: int) -> bool:
    return db.run("DELETE FROM sponsors WHERE id = %s", (sponsor_id,)) == 1


# ---------------------------------------------------------------- articles

ARTICLE_COLUMNS = "a.id, a.slug, a.draft, a.live, a.published_at, a.updated_at, a.saved_at"
ARTICLE_LOCK = 0x51C0_0A47          # one article is saved at a time, so that two can't take the same address


def live_articles(db: Database, limit: int = 1000) -> List[Dict[str, Any]]:
    return db.all("SELECT a.slug, a.live, a.published_at, a.updated_at FROM articles a WHERE a.live IS NOT NULL "
                  "ORDER BY a.published_at DESC, a.id DESC LIMIT %s", (limit,))


def live_article(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    """The published article at this address, now or earlier (then row["slug"] is another one)."""
    return db.one("SELECT " + ARTICLE_COLUMNS + " FROM article_addresses d JOIN articles a ON a.id = d.article_id "
                  "WHERE d.slug = %s AND a.live IS NOT NULL", (slug,))


def list_articles(db: Database) -> List[Dict[str, Any]]:
    return db.all("SELECT " + ARTICLE_COLUMNS + ", m.email AS saved_by_email FROM articles a "
                  "LEFT JOIN admins m ON m.id = a.saved_by ORDER BY a.saved_at DESC, a.id DESC")


def get_article(db: Database, article_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + ARTICLE_COLUMNS + " FROM articles a WHERE a.id = %s", (article_id,))


def _article_slug_taken(conn, slug: str, article_id: int) -> bool:
    return bool(conn.execute("SELECT 1 FROM article_addresses WHERE slug = %s AND article_id <> %s UNION ALL "
                             "SELECT 1 FROM articles WHERE draft->>'slug' = %s AND id <> %s LIMIT 1",
                             (slug, article_id, slug, article_id)).fetchone())


def create_article(db: Database, title: str, slug: str, admin_id: int) -> Dict[str, Any]:
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (ARTICLE_LOCK,))
        free, n = slug, 1
        while _article_slug_taken(conn, free, 0):
            n += 1
            free = "%s-%d" % (slug, n)
        draft = {"title": title, "slug": free, "description": "", "body": "", "cover": ""}
        return conn.execute("INSERT INTO articles (draft, saved_by) VALUES (%s, %s) RETURNING id",
                            (Jsonb(draft), admin_id)).fetchone()


def save_article(db: Database, article_id: int, draft: Dict[str, str], admin_id: int, seen: str, publish: bool,
                 small: bool) -> str:
    """Save the draft, and with publish also show it to visitors. small: keep the date of the last change.
    Returns "ok", "missing", "taken" (the address) or "changed" (saved by someone since `seen`)."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (ARTICLE_LOCK,))
        row = conn.execute("SELECT saved_at FROM articles WHERE id = %s FOR UPDATE", (article_id,)).fetchone()
        if not row:
            return "missing"
        if row["saved_at"].isoformat() != seen:
            return "changed"
        if _article_slug_taken(conn, draft["slug"], article_id):
            return "taken"
        conn.execute("UPDATE articles SET draft = %s, saved_at = now(), saved_by = %s WHERE id = %s",
                     (Jsonb(draft), admin_id, article_id))
        if publish:
            conn.execute("INSERT INTO article_addresses (slug, article_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                         (draft["slug"], article_id))
            conn.execute("UPDATE articles SET live = draft, slug = draft->>'slug', published_at = coalesce(published_at, now()), "
                         "updated_at = CASE WHEN %s AND updated_at IS NOT NULL THEN updated_at ELSE now() END WHERE id = %s",
                         (small, article_id))
    return "ok"


def unpublish_article(db: Database, article_id: int) -> None:
    db.run("UPDATE articles SET live = NULL WHERE id = %s", (article_id,))


def discard_article_draft(db: Database, article_id: int, admin_id: int) -> None:
    db.run("UPDATE articles SET draft = live, saved_at = now(), saved_by = %s WHERE id = %s AND live IS NOT NULL",
           (admin_id, article_id))


def delete_article(db: Database, article_id: int) -> None:
    db.run("DELETE FROM articles WHERE id = %s", (article_id,))


def article_images(db: Database, article_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT name FROM article_images WHERE article_id = %s ORDER BY created_at, name", (article_id,))


def article_image(db: Database, name: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT image, preview FROM article_images WHERE name = %s", (name,))


def add_article_image(db: Database, article_id: int, name: str, image: bytes, preview: bytes) -> None:
    db.run("INSERT INTO article_images (name, article_id, image, preview) VALUES (%s, %s, %s, %s)",
           (name, article_id, image, preview))


def delete_article_image(db: Database, article_id: int, name: str) -> None:
    db.run("DELETE FROM article_images WHERE name = %s AND article_id = %s", (name, article_id))


# =============================================== EMAILS TO ALL USERS (see mailings.py)

# Who gets an email of a kind (u: users).
MAILING_AUDIENCE = {
    "notice": "u.email_verified_at IS NOT NULL",
    "news": "u.email_verified_at IS NOT NULL AND u.news_at IS NOT NULL AND u.disabled_at IS NULL",
}
MAILING_LOCK = 7_301_003                   # advisory lock: one claim at a time, also while a new version starts
# Emails handed to the mail server in the last 24 hours.
_MAILED = "(SELECT count(*) FROM mailing_recipients WHERE at > now() - interval '24 hours' AND status <> 'skipped')"


def set_news(db: Database, user_id: int, on: bool) -> None:
    """Emails about new features, on or off. Remembers when they were switched on."""
    db.run("UPDATE users SET news_at = CASE WHEN %s THEN coalesce(news_at, now()) END WHERE id = %s", (on, user_id))


def wants_news(db: Database, user_id: int) -> bool:
    return db.one("SELECT news_at IS NOT NULL AS wants FROM users WHERE id = %s", (user_id,))["wants"]


def count_mailing_audience(db: Database, kind: str) -> int:
    return db.one("SELECT count(*) AS n FROM users u WHERE " + MAILING_AUDIENCE[kind])["n"]


def list_mailings(db: Database) -> List[Dict[str, Any]]:
    return db.all("""
        SELECT m.id, m.kind, m.subject, m.status, m.saved_at, m.started_at, m.problem, a.email AS started_by_email,
               count(r.user_id) AS total, count(r.user_id) FILTER (WHERE r.status = 'sent') AS sent
        FROM mailings m LEFT JOIN admins a ON a.id = m.started_by LEFT JOIN mailing_recipients r ON r.mailing_id = m.id
        GROUP BY m.id, a.email ORDER BY m.status = 'draft' DESC, coalesce(m.started_at, m.saved_at) DESC""")


def get_mailing(db: Database, mailing_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT m.*, a.email AS started_by_email FROM mailings m LEFT JOIN admins a ON a.id = m.started_by "
                  "WHERE m.id = %s", (mailing_id,))


def create_mailing(db: Database, kind: str, subject: str) -> int:
    return db.one("INSERT INTO mailings (kind, subject) VALUES (%s, %s) RETURNING id", (kind, subject))["id"]


def _seen_draft(conn, mailing_id: int, seen: str) -> Optional[Dict[str, Any]]:
    """The draft, locked, if nobody saved or started it since `seen` (its saved_at)."""
    row = conn.execute("SELECT * FROM mailings WHERE id = %s FOR UPDATE", (mailing_id,)).fetchone()
    return row if row and row["status"] == "draft" and row["saved_at"].isoformat() == seen else None


def save_mailing(db: Database, mailing_id: int, subject: str, body: str, seen: str) -> bool:
    with db.transaction() as conn:
        row = _seen_draft(conn, mailing_id, seen)
        if row and (row["subject"], row["body"]) != (subject, body):
            conn.execute("UPDATE mailings SET subject = %s, body = %s, saved_at = now() WHERE id = %s", (subject, body, mailing_id))
    return row is not None


def mailing_tested(db: Database, mailing_id: int) -> None:
    db.run("UPDATE mailings SET tested_at = now() WHERE id = %s", (mailing_id,))


def delete_mailing_draft(db: Database, mailing_id: int) -> None:
    db.run("DELETE FROM mailings WHERE id = %s AND status = 'draft'", (mailing_id,))


def start_mailing(db: Database, mailing_id: int, seen: str, admin_id: int, base_url: str) -> Optional[int]:
    """Fix the list of recipients and start. Returns how many, or None if the draft isn't the one the admin saw."""
    with db.transaction() as conn:
        row = _seen_draft(conn, mailing_id, seen)
        if not row:
            return None
        people = conn.execute("INSERT INTO mailing_recipients (mailing_id, user_id) SELECT %s, u.id FROM users u WHERE "
                              + MAILING_AUDIENCE[row["kind"]], (mailing_id,)).rowcount
        if people:
            conn.execute("UPDATE mailings SET status = 'sending', started_at = now(), started_by = %s, base_url = %s WHERE id = %s",
                         (admin_id, base_url, mailing_id))
    return people


def mailing_counts(db: Database, mailing_id: int) -> Dict[str, int]:
    counts = dict.fromkeys(("waiting", "sending", "sent", "failed", "unsure", "skipped"), 0)
    counts.update({r["status"]: r["n"] for r in db.all(
        "SELECT status, count(*) AS n FROM mailing_recipients WHERE mailing_id = %s GROUP BY status", (mailing_id,))})
    return counts


def change_mailing(db: Database, mailing_id: int, action: str) -> None:
    """pause, continue, cancel (the rest) or retry (the refused addresses)."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (MAILING_LOCK,))
        if action == "pause":
            conn.execute("UPDATE mailings SET status = 'paused', problem = '' WHERE id = %s AND status = 'sending'", (mailing_id,))
            return
        if action == "cancel":
            conn.execute("UPDATE mailing_recipients SET status = 'skipped', at = NULL WHERE mailing_id = %s AND status = 'waiting'",
                         (mailing_id,))
            conn.execute("UPDATE mailings SET status = 'done', finished_at = now(), problem = '' WHERE id = %s", (mailing_id,))
            return
        if action == "retry":
            conn.execute("UPDATE mailing_recipients SET status = 'waiting', at = NULL WHERE mailing_id = %s AND status = 'failed'",
                         (mailing_id,))
        # retry_at = now: earlier failures don't pause it again (see mailing_failures_in_a_row).
        conn.execute("UPDATE mailings SET status = 'sending', problem = '', retry_at = now(), finished_at = NULL WHERE id = %s",
                     (mailing_id,))


def mailing_limit(db: Database) -> int:
    return db.one("SELECT per_day FROM mailing_settings")["per_day"]


def set_mailing_limit(db: Database, per_day: int) -> None:
    db.run("UPDATE mailing_settings SET per_day = %s", (per_day,))


def mailing_last_day(db: Database) -> int:
    return db.one("SELECT " + _MAILED + " AS n")["n"]


def claim_mailing_recipient(db: Database) -> Optional[Dict[str, Any]]:
    """The next recipient, marked as "sending", with the email and the address
    (None: the person shouldn't get it any more). None if there is nothing to
    do now. The mark is saved before the email is sent: if the server stops in
    between, the person is left out rather than written to twice."""
    with db.transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (MAILING_LOCK,))
        conn.execute("UPDATE mailing_recipients SET status = 'unsure' WHERE status = 'sending' AND at < now() - interval '10 minutes'")
        conn.execute("UPDATE mailings SET status = 'done', finished_at = now(), problem = '' WHERE status = 'sending' AND NOT EXISTS "
                     "(SELECT 1 FROM mailing_recipients r WHERE r.mailing_id = mailings.id AND r.status IN ('waiting', 'sending'))")
        row = conn.execute("""
            SELECT m.id, m.kind, m.subject, m.body, m.base_url, r.user_id
            FROM mailings m JOIN mailing_recipients r ON r.mailing_id = m.id AND r.status = 'waiting'
            WHERE m.status = 'sending' AND (m.retry_at IS NULL OR m.retry_at <= now())
              AND """ + _MAILED + """ < (SELECT per_day FROM mailing_settings)
            ORDER BY m.kind = 'notice' DESC, m.started_at, r.user_id LIMIT 1""").fetchone()
        if not row:
            return None
        conn.execute("UPDATE mailing_recipients SET status = 'sending', at = now() WHERE mailing_id = %s AND user_id = %s",
                     (row["id"], row["user_id"]))
        user = conn.execute("SELECT u.email FROM users u WHERE u.id = %s AND " + MAILING_AUDIENCE[row["kind"]],
                            (row["user_id"],)).fetchone()
    return dict(row, email=user["email"] if user else None)


def finish_mailing_recipient(db: Database, mailing_id: int, user_id: int, status: str) -> None:
    """After the try. "waiting" means again later, unless the rest was cancelled in this moment."""
    with db.transaction() as conn:
        mailing = conn.execute("SELECT status FROM mailings WHERE id = %s FOR UPDATE", (mailing_id,)).fetchone()
        if status == "waiting" and mailing["status"] == "done":
            status = "skipped"
        conn.execute("UPDATE mailing_recipients SET status = %s, at = CASE WHEN %s THEN NULL ELSE now() END "
                     "WHERE mailing_id = %s AND user_id = %s AND status = 'sending'",
                     (status, status in ("waiting", "skipped"), mailing_id, user_id))
        if status == "sent":
            conn.execute("UPDATE mailings SET problem = '' WHERE id = %s AND status = 'sending' AND problem <> ''", (mailing_id,))


def delay_mailing(db: Database, mailing_id: int, problem: str, minutes: int) -> None:
    db.run("UPDATE mailings SET problem = %s, retry_at = now() + %s * interval '1 minute' WHERE id = %s AND status = 'sending'",
           (problem, minutes, mailing_id))


def pause_mailing(db: Database, mailing_id: int, problem: str) -> None:
    db.run("UPDATE mailings SET status = 'paused', problem = %s WHERE id = %s AND status = 'sending'", (problem, mailing_id))


def mailing_failures_in_a_row(db: Database, mailing_id: int, n: int) -> bool:
    """Were the last n all refused, since the sending was started or continued?"""
    rows = db.all("""SELECT r.status FROM mailing_recipients r JOIN mailings m ON m.id = r.mailing_id
                     WHERE r.mailing_id = %s AND r.status IN ('sent', 'failed') AND r.at > coalesce(m.retry_at, m.started_at)
                     ORDER BY r.at DESC LIMIT %s""", (mailing_id, n))
    return len(rows) == n and all(r["status"] == "failed" for r in rows)


# ---------------------------------------------------------------- Google Wallet

def save_wallet_pass(db: Database, object_id: str, profile_id: int, content_hash: str) -> None:
    db.run("INSERT INTO wallet_passes (object_id, profile_id, content_hash) VALUES (%s, %s, %s) "
           "ON CONFLICT (object_id) DO UPDATE SET profile_id = EXCLUDED.profile_id, content_hash = EXCLUDED.content_hash, "
           "checked_at = now(), problem = ''", (object_id, profile_id, content_hash))


def wallet_passes_to_check(db: Database, limit: int) -> List[Dict[str, Any]]:
    """Passes of deleted profiles first, then those looked at longest ago. Suspended owners are left alone."""
    return db.all("SELECT w.object_id, w.profile_id, w.content_hash, " + PROFILE_COLUMNS + " FROM wallet_passes w "
                  "LEFT JOIN profiles p ON p.id = w.profile_id LEFT JOIN users u ON u.id = p.user_id "
                  "WHERE w.profile_id IS NULL OR u.disabled_at IS NULL "
                  "ORDER BY w.profile_id IS NOT NULL, w.checked_at LIMIT %s", (limit,))


def wallet_pass_synced(db: Database, object_id: str, content_hash: str, problem: str) -> None:
    db.run("UPDATE wallet_passes SET content_hash = %s, checked_at = now(), problem = %s WHERE object_id = %s",
           (content_hash, problem, object_id))


def delete_wallet_pass(db: Database, object_id: str) -> None:
    db.run("DELETE FROM wallet_passes WHERE object_id = %s", (object_id,))


# ------------------------------------------------------- two-step sign-in (twofactor.py)
# For users and admins alike: `table` is "users" or "admins".

def _two_factor_table(table: str) -> str:
    if table not in ("users", "admins"):
        raise ValueError(table)
    return table


def two_factor_state(db: Database, table: str, row_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT totp_secret, totp_on_at, totp_last_step, totp_recovery FROM " + _two_factor_table(table) +
                  " WHERE id = %s", (row_id,))


def two_factor_start(db: Database, table: str, row_id: int, secret: str) -> bool:
    """Keep a new secret until the first code confirms it (only while 2FA is off)."""
    return db.one("UPDATE " + _two_factor_table(table) + " SET totp_secret = %s, totp_last_step = 0 "
                  "WHERE id = %s AND totp_on_at IS NULL RETURNING id", (secret, row_id)) is not None


def two_factor_enable(db: Database, table: str, row_id: int, step: int, recovery: List[str]) -> Optional[int]:
    """Switch it on and sign out other devices. Returns the new session epoch."""
    row = db.one("UPDATE " + _two_factor_table(table) + " SET totp_on_at = now(), totp_last_step = %s, "
                 "totp_recovery = %s, session_epoch = session_epoch + 1 "
                 "WHERE id = %s AND totp_on_at IS NULL AND totp_secret IS NOT NULL RETURNING session_epoch",
                 (step, Jsonb(recovery), row_id))
    return row["session_epoch"] if row else None


def two_factor_use_step(db: Database, table: str, row_id: int, step: int) -> bool:
    return db.one("UPDATE " + _two_factor_table(table) + " SET totp_last_step = %s "
                  "WHERE id = %s AND totp_on_at IS NOT NULL AND totp_last_step < %s RETURNING id",
                  (step, row_id, step)) is not None


def two_factor_use_recovery(db: Database, table: str, row_id: int, hashed: str) -> bool:
    return db.one("UPDATE " + _two_factor_table(table) + " SET totp_recovery = totp_recovery - %s "
                  "WHERE id = %s AND totp_on_at IS NOT NULL AND totp_recovery ? %s RETURNING id",
                  (hashed, row_id, hashed)) is not None


def two_factor_recovery_left(db: Database, table: str, row_id: int) -> int:
    row = db.one("SELECT jsonb_array_length(totp_recovery) AS n FROM " + _two_factor_table(table) +
                 " WHERE id = %s", (row_id,))
    return row["n"] if row else 0


def two_factor_new_codes(db: Database, table: str, row_id: int, recovery: List[str]) -> bool:
    return db.one("UPDATE " + _two_factor_table(table) + " SET totp_recovery = %s "
                  "WHERE id = %s AND totp_on_at IS NOT NULL RETURNING id", (Jsonb(recovery), row_id)) is not None


def two_factor_disable(db: Database, table: str, row_id: int) -> Optional[int]:
    """Switch it off and sign out every device. Returns the new session epoch, or None if it was off."""
    row = db.one("UPDATE " + _two_factor_table(table) + " SET totp_secret = NULL, totp_on_at = NULL, "
                 "totp_last_step = 0, totp_recovery = '[]', session_epoch = session_epoch + 1 "
                 "WHERE id = %s AND totp_on_at IS NOT NULL RETURNING session_epoch", (row_id,))
    return row["session_epoch"] if row else None


# ------------------------------------------------------------------ events

EVENT_COLUMNS = ("e.id, e.user_id, e.slug, e.title, e.host, e.starts_at, e.ends_at, e.utc_offset, e.place, e.online_url, "
                 "e.description, e.max_people, e.closes_at, e.notify, e.edits, e.past_people, e.created_at, e.updated_at, e.live_until, "
                 "e.kind, e.venue, e.price, e.agenda, e.info, e.questions, e.phone_required, e.contact, e.profile_id, "
                 "e.design, e.logo IS NOT NULL AS has_logo, "
                 "e.cover IS NOT NULL AS has_cover, "
                 "(SELECT count(*) FROM event_guests g WHERE g.event_id = e.id) AS guests, "
                 "(SELECT coalesce(sum(g.people), 0) FROM event_guests g WHERE g.event_id = e.id) AS people")
EVENT_FIELDS = ("title", "host", "starts_at", "ends_at", "utc_offset", "place", "online_url", "description", "max_people", "closes_at",
                "kind", "venue", "price", "agenda", "info", "questions", "phone_required", "contact", "profile_id")
EVENT_JSON = ("agenda", "info", "questions", "contact")


def _event_values(d: Dict[str, Any]) -> List[Any]:
    return [Jsonb(d[k]) if k in EVENT_JSON else d[k] for k in EVENT_FIELDS]


class QuotaReached(Exception):
    """The account hasn't enough credits left for something new (usage.py)."""


def list_events(db: Database, user_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT " + EVENT_COLUMNS + " FROM events e WHERE e.user_id = %s ORDER BY e.starts_at DESC, e.id DESC",
                  (user_id,))


def count_events(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM events WHERE user_id = %s", (user_id,))["n"]


def get_own_event(db: Database, user_id: int, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + EVENT_COLUMNS + " FROM events e WHERE e.user_id = %s AND e.slug = %s", (user_id, slug))


def get_public_event(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    """An event for its page, with the owner's plan (None if missing or the owner is suspended)."""
    return db.one("SELECT " + EVENT_COLUMNS + ", " + PREMIUM_EXPR + " AS premium FROM events e JOIN users u ON u.id = e.user_id "
                  "WHERE e.slug = %s AND u.disabled_at IS NULL", (slug,))


def event_profile(db: Database, user_id: int, profile_id: Optional[int]) -> Optional[Dict[str, Any]]:
    """The owner's profile that an event links to (None if it was deleted)."""
    if not profile_id:
        return None
    return db.one("SELECT " + PROFILE_COLUMNS + " FROM profiles p WHERE p.id = %s AND p.user_id = %s", (profile_id, user_id))


def get_event_cover(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT e.cover, e.updated_at FROM events e JOIN users u ON u.id = e.user_id "
                  "WHERE e.slug = %s AND e.cover IS NOT NULL AND u.disabled_at IS NULL", (slug,))


def create_event(db: Database, user_id: int, cost: Optional[int], free: int, d: Dict[str, Any],
                 cover: Optional[bytes]) -> Dict[str, Any]:
    """A new event with a random slug. It costs `cost` credits of an account with `free` free credits
    (usage.py); None costs nothing (Premium). QuotaReached if there aren't enough left."""
    with db.transaction() as conn:
        _take_credits(conn, user_id, cost, free)
        for _ in range(20):
            slug = new_slug()
            if conn.execute("SELECT 1 FROM events WHERE slug = %s", (slug,)).fetchone():
                continue
            conn.execute("INSERT INTO events (user_id, slug, cover, live_until, " + ", ".join(EVENT_FIELDS) + ") VALUES (%s, %s, %s, %s, "
                         + ", ".join(["%s"] * len(EVENT_FIELDS)) + ")", [user_id, slug, cover, d.get("live_until")] + _event_values(d))
            conn.execute("UPDATE users SET events_created = events_created + 1 WHERE id = %s", (user_id,))
            _spend_credits(conn, user_id, cost, "event", slug)
            return conn.execute("SELECT " + EVENT_COLUMNS + " FROM events e WHERE e.slug = %s", (slug,)).fetchone()
    raise RuntimeError("could not allocate a unique event slug")


def update_event(db: Database, user_id: int, slug: str, edit_limit: int, d: Dict[str, Any], cover: Any) -> Any:
    """Change the details: the row, "limit" (no changes left) or None (no such event). cover: bytes, None or KEEP_PHOTO."""
    sets = [k + " = %s" for k in EVENT_FIELDS] + ["edits = edits + 1", "updated_at = now()"]
    params: List[Any] = _event_values(d)
    if cover is not KEEP_PHOTO:
        sets.append("cover = %s")
        params.append(cover)
    with db.transaction() as conn:
        row = conn.execute("SELECT edits FROM events WHERE user_id = %s AND slug = %s FOR UPDATE", (user_id, slug)).fetchone()
        if not row:
            return None
        if row["edits"] >= edit_limit:
            return "limit"
        conn.execute("UPDATE events SET " + ", ".join(sets) + " WHERE user_id = %s AND slug = %s", params + [user_id, slug])
        return conn.execute("SELECT " + EVENT_COLUMNS + " FROM events e WHERE e.slug = %s", (slug,)).fetchone()


def set_event_design(db: Database, user_id: int, slug: str, design: Dict[str, Any], logo: Any) -> Optional[Dict[str, Any]]:
    """The Premium design and logo (bytes, None or KEEP_PHOTO). Not counted as a change of the details."""
    sets, params = ["design = %s", "updated_at = now()"], [Jsonb(design)]
    if logo is not KEEP_PHOTO:
        sets.append("logo = %s")
        params.append(logo)
    db.run("UPDATE events SET " + ", ".join(sets) + " WHERE user_id = %s AND slug = %s", params + [user_id, slug])
    return get_own_event(db, user_id, slug)


def get_event_logo(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT e.logo, e.updated_at FROM events e JOIN users u ON u.id = e.user_id "
                  "WHERE e.slug = %s AND e.logo IS NOT NULL AND u.disabled_at IS NULL", (slug,))


def set_event_notify(db: Database, user_id: int, slug: str, on: bool) -> bool:
    return db.run("UPDATE events SET notify = %s WHERE user_id = %s AND slug = %s", (on, user_id, slug)) == 1


def delete_event(db: Database, user_id: int, slug: str) -> bool:
    return db.run("DELETE FROM events WHERE user_id = %s AND slug = %s", (user_id, slug)) == 1


def event_guests(db: Database, event_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT id, name, email, phone, people, note, answers, created_at FROM event_guests WHERE event_id = %s "
                  "ORDER BY id DESC",
                  (event_id,))


def add_guest(db: Database, event_id: int, g: Dict[str, Any], cancel_hash: str, kept_max: int, pass_hash: Optional[str] = None) -> str:
    """Join: "added", "again" (this email has already joined), "full" (not enough places) or "kept_max"."""
    with db.transaction() as conn:
        event = conn.execute("SELECT max_people FROM events WHERE id = %s FOR UPDATE", (event_id,)).fetchone()
        if not event:
            return "full"
        if conn.execute("SELECT 1 FROM event_guests WHERE event_id = %s AND lower(email) = lower(%s)",
                        (event_id, g["email"])).fetchone():
            return "again"
        taken = conn.execute("SELECT count(*) AS n, coalesce(sum(people), 0) AS people FROM event_guests WHERE event_id = %s",
                             (event_id,)).fetchone()
        if taken["n"] >= kept_max:
            return "kept_max"
        if event["max_people"] is not None and taken["people"] + g["people"] > event["max_people"]:
            return "full"
        conn.execute("INSERT INTO event_guests (event_id, name, email, phone, people, note, answers, cancel_hash, pass_hash) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                     (event_id, g["name"], g["email"], g["phone"], g["people"], g["note"], Jsonb(g.get("answers", [])), cancel_hash,
                      pass_hash))
        return "added"


def guest_by_pass(db: Database, pass_hash: str) -> Optional[Dict[str, Any]]:
    """A guest and their event, from the link to the guest's event card (None if missing or the owner is suspended)."""
    row = db.one("SELECT g.id AS guest_id, g.name AS guest_name, g.people AS guest_people, " + EVENT_COLUMNS + ", "
                 + PREMIUM_EXPR + " AS premium FROM event_guests g JOIN events e ON e.id = g.event_id JOIN users u ON u.id = e.user_id "
                 "WHERE g.pass_hash = %s AND u.disabled_at IS NULL", (pass_hash,))
    return row


def guest_by_cancel(db: Database, cancel_hash: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT g.id, g.name, g.people, e.slug, e.title FROM event_guests g JOIN events e ON e.id = g.event_id "
                  "WHERE g.cancel_hash = %s", (cancel_hash,))


def cancel_guest(db: Database, cancel_hash: str) -> bool:
    return db.run("DELETE FROM event_guests WHERE cancel_hash = %s", (cancel_hash,)) == 1


def delete_guest(db: Database, user_id: int, slug: str, guest_id: int) -> bool:
    """The owner removes one guest."""
    return db.run("DELETE FROM event_guests g USING events e WHERE g.event_id = e.id AND e.user_id = %s AND e.slug = %s "
                  "AND g.id = %s", (user_id, slug, guest_id)) == 1


def forget_old_guests(db: Database, days: int) -> int:
    """Delete the guests of events that ended more than `days` ago, keeping how many people came."""
    with db.transaction() as conn:
        old = ("SELECT id FROM events WHERE coalesce(ends_at, starts_at) < now() - make_interval(days => %s) "
               "AND EXISTS (SELECT 1 FROM event_guests g WHERE g.event_id = events.id)")
        conn.execute("UPDATE events e SET past_people = coalesce(e.past_people, 0) + "
                     "(SELECT coalesce(sum(people), 0) FROM event_guests g WHERE g.event_id = e.id) WHERE e.id IN (" + old + ")",
                     (days,))
        return conn.execute("DELETE FROM event_guests WHERE event_id IN (SELECT id FROM events WHERE "
                            "coalesce(ends_at, starts_at) < now() - make_interval(days => %s))", (days,)).rowcount


# ------------------------------------------------------------- invitations

INVITE_COLUMNS = ("i.id, i.user_id, i.slug, i.kind, i.title, i.content, i.starts_at, i.ends_at, i.closes_at, i.utc_offset, "
                  "i.palette, i.scenes, i.replies_on, i.notify, i.edits, i.past_coming, i.created_at, i.updated_at, i.live_until, "
                  "(SELECT count(*) FROM invitation_replies r WHERE r.invitation_id = i.id) AS replies, "
                  "(SELECT count(*) FROM invitation_replies r WHERE r.invitation_id = i.id AND NOT r.coming) AS declined, "
                  "(SELECT coalesce(sum(r.people), 0) FROM invitation_replies r WHERE r.invitation_id = i.id AND r.coming) AS coming")
INVITE_FIELDS = ("kind", "title", "content", "starts_at", "ends_at", "closes_at", "utc_offset")
STAGED_PHOTOS_MAX = 40          # photos uploaded but not saved with an invitation yet, per account


def _invite_values(d: Dict[str, Any]) -> List[Any]:
    return [Jsonb(d[k]) if k == "content" else d[k] for k in INVITE_FIELDS]


def list_invitations(db: Database, user_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT " + INVITE_COLUMNS + " FROM invitations i WHERE i.user_id = %s ORDER BY i.starts_at DESC, i.id DESC",
                  (user_id,))


def count_invitations(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM invitations WHERE user_id = %s", (user_id,))["n"]


def get_own_invitation(db: Database, user_id: int, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + INVITE_COLUMNS + " FROM invitations i WHERE i.user_id = %s AND i.slug = %s", (user_id, slug))


def get_public_invitation(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    """An invitation for its page, with the owner's plan (None if missing or the owner is suspended)."""
    return db.one("SELECT " + INVITE_COLUMNS + ", " + PREMIUM_EXPR + " AS premium FROM invitations i "
                  "JOIN users u ON u.id = i.user_id WHERE i.slug = %s AND u.disabled_at IS NULL", (slug,))


def _photo_keys(content: Dict[str, Any]) -> List[str]:
    keys = [content.get("photo") or ""] + [s.get("photo") or "" for s in content.get("story") or []]
    keys += [s.get("photo") or "" for s in content.get("photos") or []] + [content.get("logo") or ""]
    return [k for k in keys if k]


def usable_photo_keys(db: Database, user_id: int, invitation_id: Optional[int], keys: List[str]) -> set:
    """Of these photo keys, the ones the owner may use: uploaded by them and not saved yet, or already in this invitation."""
    if not keys:
        return set()
    rows = db.all("SELECT key FROM invitation_photos WHERE key = ANY(%s) AND user_id = %s AND "
                  "(invitation_id IS NULL OR invitation_id = %s)", (keys, user_id, invitation_id or 0))
    return {r["key"] for r in rows}


def _attach_photos(conn: Any, user_id: int, invitation_id: int, content: Dict[str, Any]) -> None:
    """Attach the uploaded photos the invitation uses, and delete its photos that it doesn't use any more."""
    keys = _photo_keys(content)
    conn.execute("UPDATE invitation_photos SET invitation_id = %s WHERE key = ANY(%s) AND user_id = %s AND invitation_id IS NULL",
                 (invitation_id, keys, user_id))
    conn.execute("DELETE FROM invitation_photos WHERE invitation_id = %s AND NOT (key = ANY(%s))", (invitation_id, keys))


def create_invitation(db: Database, user_id: int, cost: Optional[int], free: int, d: Dict[str, Any]) -> Dict[str, Any]:
    """A new invitation with a random slug. Costs credits like create_event."""
    with db.transaction() as conn:
        _take_credits(conn, user_id, cost, free)
        for _ in range(20):
            slug = new_slug()
            if conn.execute("SELECT 1 FROM invitations WHERE slug = %s", (slug,)).fetchone():
                continue
            row = conn.execute("INSERT INTO invitations (user_id, slug, palette, live_until, " + ", ".join(INVITE_FIELDS) + ") VALUES (%s, %s, %s, %s, "
                               + ", ".join(["%s"] * len(INVITE_FIELDS)) + ") RETURNING id",
                               [user_id, slug, d.get("palette", ""), d.get("live_until")] + _invite_values(d)).fetchone()
            _attach_photos(conn, user_id, row["id"], d["content"])
            conn.execute("UPDATE users SET invitations_created = invitations_created + 1 WHERE id = %s", (user_id,))
            _spend_credits(conn, user_id, cost, "invitation", slug)
            return conn.execute("SELECT " + INVITE_COLUMNS + " FROM invitations i WHERE i.id = %s", (row["id"],)).fetchone()
    raise RuntimeError("could not allocate a unique invitation slug")


def update_invitation(db: Database, user_id: int, slug: str, edit_limit: int, d: Dict[str, Any]) -> Any:
    """Change the details: the row, "limit" (no changes left) or None (no such invitation). The kind stays."""
    fields = [k for k in INVITE_FIELDS if k != "kind"]
    with db.transaction() as conn:
        row = conn.execute("SELECT id, edits FROM invitations WHERE user_id = %s AND slug = %s FOR UPDATE", (user_id, slug)).fetchone()
        if not row:
            return None
        if row["edits"] >= edit_limit:
            return "limit"
        conn.execute("UPDATE invitations SET " + ", ".join(k + " = %s" for k in fields) + ", edits = edits + 1, updated_at = now() "
                     "WHERE id = %s", [Jsonb(d[k]) if k == "content" else d[k] for k in fields] + [row["id"]])
        _attach_photos(conn, user_id, row["id"], d["content"])
        return conn.execute("SELECT " + INVITE_COLUMNS + " FROM invitations i WHERE i.id = %s", (row["id"],)).fetchone()


def set_invitation_design(db: Database, user_id: int, slug: str, palette: str, scenes: List[str]) -> Optional[Dict[str, Any]]:
    """The palette and the scenes in the middle: not counted as a change."""
    db.run("UPDATE invitations SET palette = %s, scenes = %s, updated_at = now() WHERE user_id = %s AND slug = %s",
           (palette, Jsonb(scenes), user_id, slug))
    return get_own_invitation(db, user_id, slug)


def set_invitation_flag(db: Database, user_id: int, slug: str, flag: str, on: bool) -> bool:
    """notify (email the owner about replies) or replies_on (guests can reply)."""
    assert flag in ("notify", "replies_on")
    return db.run("UPDATE invitations SET " + flag + " = %s WHERE user_id = %s AND slug = %s", (on, user_id, slug)) == 1


def delete_invitation(db: Database, user_id: int, slug: str) -> bool:
    return db.run("DELETE FROM invitations WHERE user_id = %s AND slug = %s", (user_id, slug)) == 1


def add_invitation_photo(db: Database, user_id: int, photo: bytes) -> Optional[str]:
    """Keep an uploaded photo until the invitation is saved: its key, or None if the account has too many waiting."""
    with db.transaction() as conn:
        conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
        waiting = conn.execute("SELECT count(*) AS n FROM invitation_photos WHERE user_id = %s AND invitation_id IS NULL",
                               (user_id,)).fetchone()["n"]
        if waiting >= STAGED_PHOTOS_MAX:
            return None
        key = secrets.token_hex(8)
        conn.execute("INSERT INTO invitation_photos (key, user_id, photo) VALUES (%s, %s, %s)", (key, user_id, photo))
        return key


def get_own_invitation_photo(db: Database, user_id: int, key: str) -> Optional[bytes]:
    row = db.one("SELECT photo FROM invitation_photos WHERE key = %s AND user_id = %s", (key, user_id))
    return bytes(row["photo"]) if row else None


def get_public_invitation_photo(db: Database, slug: str, key: str) -> Optional[Dict[str, Any]]:
    """A photo of an invitation for its page, with the invitation's end (None if missing or the owner is suspended)."""
    return db.one("SELECT p.photo, i.ends_at FROM invitation_photos p JOIN invitations i ON i.id = p.invitation_id "
                  "JOIN users u ON u.id = i.user_id WHERE p.key = %s AND i.slug = %s AND u.disabled_at IS NULL", (key, slug))


def invitation_replies(db: Database, invitation_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT id, name, coming, people, message, company, job_title, diet, vehicle, created_at "
                  "FROM invitation_replies WHERE invitation_id = %s "
                  "ORDER BY created_at DESC, id DESC", (invitation_id,))


def add_invitation_reply(db: Database, invitation_id: int, r: Dict[str, Any], kept_max: int) -> str:
    """ok, or kept_max (too many replies, against abuse)."""
    with db.transaction() as conn:
        if not conn.execute("SELECT 1 FROM invitations WHERE id = %s FOR UPDATE", (invitation_id,)).fetchone():
            return "gone"
        if conn.execute("SELECT count(*) AS n FROM invitation_replies WHERE invitation_id = %s",
                        (invitation_id,)).fetchone()["n"] >= kept_max:
            return "kept_max"
        conn.execute("INSERT INTO invitation_replies (invitation_id, name, coming, people, message, company, job_title, diet, vehicle) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                     (invitation_id, r["name"], r["coming"], r["people"], r["message"], r.get("company", ""),
                      r.get("job_title", ""), r.get("diet", ""), r.get("vehicle", "")))
        return "ok"


def delete_invitation_reply(db: Database, user_id: int, slug: str, reply_id: int) -> bool:
    return db.run("DELETE FROM invitation_replies r USING invitations i WHERE r.invitation_id = i.id AND i.user_id = %s "
                  "AND i.slug = %s AND r.id = %s", (user_id, slug, reply_id)) == 1


# ================================================================ WISH CARDS

WISH_COLUMNS = ("w.id, w.user_id, w.code, w.occasion, w.palette, w.cover, w.content, w.photo IS NOT NULL AS has_photo, "
                "w.preview IS NOT NULL AS has_preview, w.opens, w.ends_at, w.created_at, w.updated_at")
WISH_CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
WISH_CODE_LENGTH = 12


def create_wish(db: Database, user_id: int, cost: Optional[int], free: int, d: Dict[str, Any], days: int) -> Dict[str, Any]:
    """A new wish card with a long random code, live for `days`. Costs credits like create_event."""
    with db.transaction() as conn:
        _take_credits(conn, user_id, cost, free)
        for _ in range(20):
            code = "".join(secrets.choice(WISH_CODE_ALPHABET) for _ in range(WISH_CODE_LENGTH))
            if conn.execute("SELECT 1 FROM wishes WHERE code = %s", (code,)).fetchone():
                continue
            row = conn.execute("INSERT INTO wishes (user_id, code, occasion, palette, cover, content, ends_at) "
                               "VALUES (%s, %s, %s, %s, %s, %s, now() + make_interval(days => %s)) RETURNING id",
                               (user_id, code, d["occasion"], d["palette"], d["cover"], Jsonb(d["content"]), days)).fetchone()
            _spend_credits(conn, user_id, cost, "wish", code)
            return conn.execute("SELECT " + WISH_COLUMNS + " FROM wishes w WHERE w.id = %s", (row["id"],)).fetchone()
    raise RuntimeError("could not allocate a unique wish card code")


def update_wish(db: Database, user_id: int, code: str, d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Change a live wish card (as often as the owner likes; the end stays). None if missing or ended."""
    return db.one("UPDATE wishes w SET occasion = %s, palette = %s, cover = %s, content = %s, updated_at = now() "
                  "WHERE user_id = %s AND code = %s AND ends_at > now() RETURNING " + WISH_COLUMNS,
                  (d["occasion"], d["palette"], d["cover"], Jsonb(d["content"]), user_id, code))


def set_wish_picture(db: Database, user_id: int, code: str, column: str, data: Optional[bytes]) -> bool:
    """The photo or the link preview picture of a live wish card (None removes it)."""
    assert column in ("photo", "preview")
    return db.run("UPDATE wishes SET " + column + " = %s, updated_at = now() WHERE user_id = %s AND code = %s AND ends_at > now()",
                  (data, user_id, code)) == 1


def get_own_wish(db: Database, user_id: int, code: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + WISH_COLUMNS + " FROM wishes w WHERE w.user_id = %s AND w.code = %s", (user_id, code))


def list_wishes(db: Database, user_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT " + WISH_COLUMNS + " FROM wishes w WHERE w.user_id = %s ORDER BY w.created_at DESC, w.id DESC", (user_id,))


def count_wishes(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM wishes WHERE user_id = %s", (user_id,))["n"]


def get_public_wish(db: Database, code: str) -> Optional[Dict[str, Any]]:
    """A wish card for its page (None if missing or the owner is suspended)."""
    return db.one("SELECT " + WISH_COLUMNS + " FROM wishes w JOIN users u ON u.id = w.user_id "
                  "WHERE w.code = %s AND u.disabled_at IS NULL", (code,))


def wish_picture(db: Database, code: str, column: str, owner_id: Optional[int] = None) -> Optional[bytes]:
    """The photo or preview of a wish card: for its page only while it's live, for its owner always."""
    assert column in ("photo", "preview")
    if owner_id is not None:
        row = db.one("SELECT " + column + " AS b FROM wishes WHERE code = %s AND user_id = %s", (code, owner_id))
    else:
        row = db.one("SELECT w." + column + " AS b FROM wishes w JOIN users u ON u.id = w.user_id "
                     "WHERE w.code = %s AND w.ends_at > now() AND u.disabled_at IS NULL", (code,))
    return bytes(row["b"]) if row and row["b"] is not None else None


def count_wish_open(db: Database, wish_id: int) -> None:
    db.run("UPDATE wishes SET opens = opens + 1 WHERE id = %s", (wish_id,))


def delete_wish(db: Database, user_id: int, code: str) -> bool:
    return db.run("DELETE FROM wishes WHERE user_id = %s AND code = %s", (user_id, code)) == 1


def forget_old_wishes(db: Database, days: int) -> int:
    """Delete wish cards (with their photo) that ended more than `days` ago."""
    return db.run("DELETE FROM wishes WHERE ends_at < now() - make_interval(days => %s)", (days,))


def forget_old_invitations(db: Database, days: int) -> int:
    """Delete the replies and photos of invitations that ended more than `days` ago (keeping how many came), and photos
    that were uploaded more than a day ago but never saved with an invitation. Returns how many replies were deleted."""
    with db.transaction() as conn:
        old = "SELECT id FROM invitations WHERE ends_at < now() - make_interval(days => %s)"
        conn.execute("UPDATE invitations i SET past_coming = coalesce(i.past_coming, 0) + (SELECT coalesce(sum(people), 0) "
                     "FROM invitation_replies r WHERE r.invitation_id = i.id AND r.coming) WHERE i.id IN (" + old + ") "
                     "AND EXISTS (SELECT 1 FROM invitation_replies r WHERE r.invitation_id = i.id)", (days,))
        removed = conn.execute("DELETE FROM invitation_replies WHERE invitation_id IN (" + old + ")", (days,)).rowcount
        conn.execute("DELETE FROM invitation_photos WHERE invitation_id IN (" + old + ")", (days,))
        conn.execute("DELETE FROM invitation_photos WHERE invitation_id IS NULL AND created_at < now() - interval '1 day'")
        return removed


# ==================================================================== JOBS

JOB_FIELDS = ("title", "company", "company_site", "company_about", "job_type", "workplace", "city", "country", "remote_from",
              "vacancies", "salary_kind", "salary_min", "salary_max", "currency", "salary_period", "experience", "education",
              "duties", "requirements", "benefits", "hours", "apply_until", "utc_offset", "contact", "profile_id", "form", "listed")
JOB_JSON = ("contact", "form")
JOB_COLUMNS = ("j.id, j.number, j.user_id, j.status, " + ", ".join("j." + f for f in JOB_FIELDS) + ", "
               "j.logo IS NOT NULL AS has_logo, j.approved_at, j.hidden_at, j.edits, j.live_until, j.published_at, "
               "j.closed_at, j.created_at, j.updated_at, "
               "(SELECT count(*) FROM job_applications a WHERE a.job_id = j.id AND a.confirmed_at IS NOT NULL) AS applicants, "
               "(SELECT count(*) FROM job_applications a WHERE a.job_id = j.id AND a.confirmed_at IS NOT NULL "
               "AND a.seen_at IS NULL) AS unseen")
DRAFTS_MAX = 20


def _job_values(d: Dict[str, Any]) -> List[Any]:
    return [Jsonb(d[k]) if k in JOB_JSON else d[k] for k in JOB_FIELDS]


def list_jobs(db: Database, user_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.user_id = %s ORDER BY j.id DESC", (user_id,))


def count_jobs(db: Database, user_id: int) -> int:
    return db.one("SELECT count(*) AS n FROM job_posts WHERE user_id = %s", (user_id,))["n"]


def get_own_job(db: Database, user_id: int, number: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.user_id = %s AND j.number = %s", (user_id, number))


def get_public_job(db: Database, number: int) -> Optional[Dict[str, Any]]:
    """A job for its page, with the owner's plan (None if missing or the owner is suspended). Drafts too: the page
    shows them only to their owner."""
    return db.one("SELECT " + JOB_COLUMNS + ", " + PREMIUM_EXPR + " AS premium FROM job_posts j JOIN users u ON u.id = j.user_id "
                  "WHERE j.number = %s AND u.disabled_at IS NULL", (number,))


def get_job_logo(db: Database, number: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT j.logo, j.updated_at FROM job_posts j JOIN users u ON u.id = j.user_id "
                  "WHERE j.number = %s AND j.logo IS NOT NULL AND j.status <> 'draft' AND u.disabled_at IS NULL", (number,))


def get_own_job_logo(db: Database, user_id: int, number: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT logo, updated_at FROM job_posts WHERE user_id = %s AND number = %s AND logo IS NOT NULL", (user_id, number))


def create_job(db: Database, user_id: int, d: Dict[str, Any], logo: Optional[bytes]) -> Any:
    """A new draft: the row, or "drafts" when the account already has DRAFTS_MAX drafts."""
    with db.transaction() as conn:
        conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
        if conn.execute("SELECT count(*) AS n FROM job_posts WHERE user_id = %s AND status = 'draft'",
                        (user_id,)).fetchone()["n"] >= DRAFTS_MAX:
            return "drafts"
        row = conn.execute("INSERT INTO job_posts (user_id, logo, " + ", ".join(JOB_FIELDS) + ") VALUES (%s, %s, "
                           + ", ".join(["%s"] * len(JOB_FIELDS)) + ") RETURNING number",
                           [user_id, logo] + _job_values(d)).fetchone()
        return conn.execute("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.number = %s", (row["number"],)).fetchone()


def update_job(db: Database, user_id: int, number: int, edit_limit: int, d: Dict[str, Any], logo: Any) -> Any:
    """Change the details: the row, "limit" (no changes left) or None. Changes count only once the job was
    published. logo: bytes, None or KEEP_PHOTO."""
    sets = [k + " = %s" for k in JOB_FIELDS] + ["edits = edits + (published_at IS NOT NULL)::int", "updated_at = now()"]
    params: List[Any] = _job_values(d)
    if logo is not KEEP_PHOTO:
        sets.append("logo = %s")
        params.append(logo)
    with db.transaction() as conn:
        row = conn.execute("SELECT edits, published_at FROM job_posts WHERE user_id = %s AND number = %s FOR UPDATE",
                           (user_id, number)).fetchone()
        if not row:
            return None
        if row["published_at"] is not None and row["edits"] >= edit_limit:
            return "limit"
        conn.execute("UPDATE job_posts SET " + ", ".join(sets) + " WHERE user_id = %s AND number = %s", params + [user_id, number])
        return conn.execute("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.number = %s", (number,)).fetchone()


def publish_job(db: Database, user_id: int, number: int, cost: Optional[int], free: int, live_until: Any) -> Any:
    """Draft -> open. The first time, it costs `cost` credits (QuotaReached), sets the posting date and, on
    Basic, live_until; an account with an approved job gets this one approved too. Returns the row or None."""
    with db.transaction() as conn:
        row = conn.execute("SELECT status, published_at FROM job_posts WHERE user_id = %s AND number = %s FOR UPDATE",
                           (user_id, number)).fetchone()
        if not row:
            return None
        if row["published_at"] is None:
            _take_credits(conn, user_id, cost, free)
            trusted = conn.execute("SELECT 1 FROM job_posts WHERE user_id = %s AND approved_at IS NOT NULL LIMIT 1",
                                   (user_id,)).fetchone() is not None
            conn.execute("UPDATE job_posts SET status = 'open', published_at = now(), live_until = %s, closed_at = NULL, "
                         "approved_at = CASE WHEN %s THEN now() END, updated_at = now() WHERE user_id = %s AND number = %s",
                         (live_until, trusted, user_id, number))
            _spend_credits(conn, user_id, cost, "job", str(number))
        else:
            conn.execute("UPDATE job_posts SET status = 'open', closed_at = NULL, updated_at = now() "
                         "WHERE user_id = %s AND number = %s", (user_id, number))
        return conn.execute("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.number = %s", (number,)).fetchone()


def set_job_status(db: Database, user_id: int, number: int, status: str) -> Optional[Dict[str, Any]]:
    """Pause or close a published job (opening again goes through publish_job)."""
    db.run("UPDATE job_posts SET status = %s, closed_at = CASE WHEN %s = 'closed' THEN now() END, updated_at = now() "
           "WHERE user_id = %s AND number = %s AND published_at IS NOT NULL", (status, status, user_id, number))
    return get_own_job(db, user_id, number)


def set_job_listed(db: Database, user_id: int, number: int, listed: bool) -> bool:
    return db.run("UPDATE job_posts SET listed = %s, updated_at = now() WHERE user_id = %s AND number = %s",
                  (listed, user_id, number)) == 1


def delete_job(db: Database, user_id: int, number: int) -> bool:
    return db.run("DELETE FROM job_posts WHERE user_id = %s AND number = %s", (user_id, number)) == 1


JOB_HIDE_REPORTS = 3                 # reports from different visitors that hide a job until an admin checks it


def add_job_report(db: Database, job_id: int, visitor: str, reason: str, details: str) -> bool:
    """False if this visitor already reported the job. The third open report hides the job from Find jobs."""
    with db.transaction() as conn:
        added = conn.execute("INSERT INTO job_reports (job_id, visitor, reason, details) VALUES (%s, %s, %s, %s) "
                             "ON CONFLICT (job_id, visitor) DO NOTHING RETURNING id", (job_id, visitor, reason, details)).fetchone()
        if added:
            conn.execute("UPDATE job_posts SET hidden_at = now() WHERE id = %s AND hidden_at IS NULL AND "
                         "(SELECT count(*) FROM job_reports WHERE job_id = %s AND reviewed_at IS NULL) >= %s",
                         (job_id, job_id, JOB_HIDE_REPORTS))
        return added is not None


# ----------------------------------------------------------- applications

APPLICATION_COLUMNS = ("a.id, a.job_id, a.seq, a.confirmed_at, a.email_checked, a.resends, a.name, a.email, a.phone, a.city, "
                       "a.experience, a.details, a.answers, a.status, a.rating, a.notes, a.seen_at, a.created_at, a.updated_at")
UNCONFIRMED_HOURS = 48


def get_job_by_id(db: Database, job_id: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + JOB_COLUMNS + " FROM job_posts j WHERE j.id = %s", (job_id,))


def _add_status(conn: Any, application_id: int, status: str, by_owner: bool, detail: str = "") -> None:
    conn.execute("INSERT INTO job_events (application_id, kind, status, by_owner, detail) VALUES (%s, 'status', %s, %s, %s)",
                 (application_id, status, by_owner, detail))


def add_application(db: Database, job_id: int, a: Dict[str, Any], token_hash: Callable[[int, int], str], confirmed: bool,
                    kept_max: int) -> Any:
    """A new application: its row, "again" (this email already applied to the job) or "kept_max". Confirmed at
    once when no email is sent; otherwise it waits for the applicant's click. An earlier unconfirmed application
    from the same email for the same job is replaced."""
    with db.transaction() as conn:
        if not conn.execute("SELECT 1 FROM job_posts WHERE id = %s FOR UPDATE", (job_id,)).fetchone():
            return None
        if conn.execute("SELECT 1 FROM job_applications WHERE job_id = %s AND lower(email) = lower(%s) "
                        "AND confirmed_at IS NOT NULL", (job_id, a["email"])).fetchone():
            return "again"
        conn.execute("DELETE FROM job_applications WHERE job_id = %s AND lower(email) = lower(%s) AND confirmed_at IS NULL",
                     (job_id, a["email"]))
        n = conn.execute("SELECT count(*) AS n, coalesce(max(seq), 0) AS last FROM job_applications WHERE job_id = %s",
                         (job_id,)).fetchone()
        if n["n"] >= kept_max:
            return "kept_max"
        row = conn.execute(
            "INSERT INTO job_applications (job_id, seq, token_hash, confirmed_at, name, email, phone, city, experience, "
            "details, answers) VALUES (%s, %s, %s, CASE WHEN %s THEN now() END, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (job_id, n["last"] + 1, "pending-" + secrets.token_hex(16), confirmed, a["name"], a["email"], a["phone"], a["city"], a["experience"],
             Jsonb(a["details"]), Jsonb(a["answers"]))).fetchone()
        conn.execute("UPDATE job_applications SET token_hash = %s WHERE id = %s", (token_hash(row["id"], 0), row["id"]))
        if confirmed:
            _add_status(conn, row["id"], "new", False)
        return conn.execute("SELECT " + APPLICATION_COLUMNS + " FROM job_applications a WHERE a.id = %s", (row["id"],)).fetchone()


def application_by_token(db: Database, token_hash: str) -> Optional[Dict[str, Any]]:
    """An application by the hash of its tracking code (None if missing, or the job's owner is suspended)."""
    return db.one("SELECT " + APPLICATION_COLUMNS + " FROM job_applications a JOIN job_posts j ON j.id = a.job_id "
                  "JOIN users u ON u.id = j.user_id WHERE a.token_hash = %s AND u.disabled_at IS NULL", (token_hash,))


def confirm_application(db: Database, application_id: int) -> str:
    """The applicant clicked the link in their email: "ok", "done" (already confirmed) or "again" (this email
    has meanwhile been used for another confirmed application to the job)."""
    with db.transaction() as conn:
        row = conn.execute("SELECT job_id, email, confirmed_at FROM job_applications WHERE id = %s FOR UPDATE",
                           (application_id,)).fetchone()
        if not row:
            return "gone"
        if row["confirmed_at"]:
            return "done"
        conn.execute("SELECT 1 FROM job_posts WHERE id = %s FOR UPDATE", (row["job_id"],))
        if conn.execute("SELECT 1 FROM job_applications WHERE job_id = %s AND lower(email) = lower(%s) "
                        "AND confirmed_at IS NOT NULL", (row["job_id"], row["email"])).fetchone():
            return "again"
        conn.execute("UPDATE job_applications SET confirmed_at = now(), email_checked = true, updated_at = now() WHERE id = %s",
                     (application_id,))
        _add_status(conn, application_id, "new", False)
        return "ok"


def resend_application(db: Database, application_id: int, token_hash: Callable[[int, int], str],
                       most: int) -> Optional[Dict[str, Any]]:
    """A new tracking code for an unconfirmed application, at most `most` times (None otherwise)."""
    with db.transaction() as conn:
        row = conn.execute("SELECT resends FROM job_applications WHERE id = %s AND confirmed_at IS NULL AND resends < %s "
                           "FOR UPDATE", (application_id, most)).fetchone()
        if not row:
            return None
        return conn.execute("UPDATE job_applications SET token_hash = %s, resends = resends + 1, updated_at = now() "
                            "WHERE id = %s RETURNING " + APPLICATION_COLUMNS.replace("a.", ""),
                            (token_hash(application_id, row["resends"] + 1), application_id)).fetchone()


def withdraw_application(db: Database, application_id: int) -> bool:
    with db.transaction() as conn:
        done = conn.execute("UPDATE job_applications SET status = 'withdrawn', updated_at = now() WHERE id = %s "
                            "AND confirmed_at IS NOT NULL AND status NOT IN ('withdrawn', 'hired')", (application_id,)).rowcount
        if done:
            _add_status(conn, application_id, "withdrawn", False)
        return bool(done)


def application_events(db: Database, application_id: int) -> List[Dict[str, Any]]:
    return db.all("SELECT id, kind, status, detail, by_owner, created_at FROM job_events WHERE application_id = %s ORDER BY id",
                  (application_id,))


def job_emails_last_day(db: Database) -> int:
    """Confirmation emails sent to applicants in the last 24 hours (for the reserve of the daily email limit)."""
    return db.one("SELECT coalesce(sum(1 + resends), 0)::int AS n FROM job_applications WHERE created_at > now() - interval '24 hours' "
                  "AND (confirmed_at IS NULL OR email_checked)")["n"]


def forget_job_applications(db: Database, keep_days: int) -> Tuple[int, int]:
    """Delete applications that were never confirmed (after UNCONFIRMED_HOURS), and every application of a job
    that closed more than keep_days ago. Returns (unconfirmed, old)."""
    with db.transaction() as conn:
        unconfirmed = conn.execute("DELETE FROM job_applications WHERE confirmed_at IS NULL "
                                   "AND created_at < now() - make_interval(hours => %s)", (UNCONFIRMED_HOURS,)).rowcount
        old = conn.execute("DELETE FROM job_applications a USING job_posts j WHERE a.job_id = j.id AND j.published_at IS NOT NULL "
                           "AND " + JOB_ENDED + " < now() - make_interval(days => %s)", (keep_days,)).rowcount
        return unconfirmed, old


# When a published job stopped taking applications: closed by the owner, or its last date (or its end on Basic).
JOB_ENDED = ("CASE WHEN j.status = 'closed' THEN coalesce(j.closed_at, j.updated_at) "
             "ELSE least(j.apply_until, coalesce(j.live_until, j.apply_until)) END")


def list_applications(db: Database, job_id: int) -> List[Dict[str, Any]]:
    """The confirmed applications of a job, with their latest interview (None if none or cancelled)."""
    return db.all("SELECT " + APPLICATION_COLUMNS + ", i.starts_at AS interview_at, i.utc_offset AS interview_offset, "
                  "i.response AS interview_response FROM job_applications a LEFT JOIN LATERAL (SELECT starts_at, utc_offset, "
                  "response FROM job_interviews WHERE application_id = a.id AND cancelled_at IS NULL ORDER BY id DESC LIMIT 1) i "
                  "ON true WHERE a.job_id = %s AND a.confirmed_at IS NOT NULL ORDER BY a.id DESC", (job_id,))


def get_application(db: Database, job_id: int, seq: int) -> Optional[Dict[str, Any]]:
    return db.one("SELECT " + APPLICATION_COLUMNS + " FROM job_applications a WHERE a.job_id = %s AND a.seq = %s "
                  "AND a.confirmed_at IS NOT NULL", (job_id, seq))


def mark_application_seen(db: Database, application_id: int) -> None:
    db.run("UPDATE job_applications SET seen_at = now() WHERE id = %s AND seen_at IS NULL", (application_id,))


def update_application(db: Database, job_id: int, seq: int, changes: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The owner's status, rating (or None) and notes; a new status is added to the history."""
    with db.transaction() as conn:
        row = conn.execute("SELECT id, status FROM job_applications WHERE job_id = %s AND seq = %s AND confirmed_at IS NOT NULL "
                           "FOR UPDATE", (job_id, seq)).fetchone()
        if not row:
            return None
        if row["status"] == "withdrawn":                      # the applicant's own choice stays
            changes = {k: v for k, v in changes.items() if k != "status"}
        sets, params = ["updated_at = now()"], []
        for key in ("status", "rating", "notes"):
            if key in changes:
                sets.append(key + " = %s")
                params.append(changes[key])
        conn.execute("UPDATE job_applications SET " + ", ".join(sets) + " WHERE id = %s", params + [row["id"]])
        if "status" in changes and changes["status"] != row["status"]:
            _add_status(conn, row["id"], changes["status"], True)
        return conn.execute("SELECT " + APPLICATION_COLUMNS + " FROM job_applications a WHERE a.id = %s", (row["id"],)).fetchone()


def set_applications_status(db: Database, job_id: int, seqs: List[int], status: str) -> int:
    """Change the status of several applications at once (withdrawn ones stay withdrawn). Returns how many changed."""
    with db.transaction() as conn:
        rows = conn.execute("UPDATE job_applications SET status = %s, updated_at = now() WHERE job_id = %s AND seq = ANY(%s) "
                            "AND confirmed_at IS NOT NULL AND status NOT IN (%s, 'withdrawn') RETURNING id",
                            (status, job_id, seqs, status)).fetchall()
        for r in rows:
            _add_status(conn, r["id"], status, True)
        return len(rows)


def delete_application(db: Database, job_id: int, seq: int) -> bool:
    return db.run("DELETE FROM job_applications WHERE job_id = %s AND seq = %s", (job_id, seq)) == 1


# Interviews: one current invitation per application (a changed time updates it; a cancelled one stays in the history).
INTERVIEW_COLUMNS = ("i.id, i.application_id, i.starts_at, i.utc_offset, i.kind, i.place, i.link, i.note, i.response, "
                     "i.responded_at, i.cancelled_at, i.created_at, i.updated_at")


def latest_interview(db: Database, application_id: int) -> Optional[Dict[str, Any]]:
    """The newest interview of an application, also a cancelled one."""
    return db.one("SELECT " + INTERVIEW_COLUMNS + " FROM job_interviews i WHERE i.application_id = %s ORDER BY i.id DESC LIMIT 1",
                  (application_id,))


def interview_defaults(db: Database, job_id: int) -> Optional[Dict[str, Any]]:
    """Type, place, link, note and time zone of the job's last interview invitation, for the next one."""
    return db.one("SELECT i.kind, i.place, i.link, i.note, i.utc_offset FROM job_interviews i "
                  "JOIN job_applications a ON a.id = i.application_id WHERE a.job_id = %s ORDER BY i.id DESC LIMIT 1", (job_id,))


def interview_clashes(db: Database, job_id: int, starts_at: Any, application_id: int, minutes: int) -> List[str]:
    """Names of other applicants of the job with an interview less than `minutes` from this time."""
    rows = db.all("SELECT a.name FROM job_interviews i JOIN job_applications a ON a.id = i.application_id "
                  "WHERE a.job_id = %s AND a.id <> %s AND i.cancelled_at IS NULL AND a.status <> 'withdrawn' "
                  "AND i.id = (SELECT max(id) FROM job_interviews WHERE application_id = a.id) "
                  "AND abs(extract(epoch FROM i.starts_at - %s)) < %s ORDER BY i.starts_at",
                  (job_id, application_id, starts_at, minutes * 60))
    return [r["name"] for r in rows]


def save_interview(db: Database, job_id: int, seq: int, d: Dict[str, Any], detail: str) -> Any:
    """Invite to an interview, or change the current invitation. Sets the status to Invited.
    Returns (application, interview, "new" | "changed"), or "withdrawn", or None."""
    with db.transaction() as conn:
        a = conn.execute("SELECT id, status FROM job_applications WHERE job_id = %s AND seq = %s AND confirmed_at IS NOT NULL "
                         "FOR UPDATE", (job_id, seq)).fetchone()
        if not a:
            return None
        if a["status"] == "withdrawn":
            return "withdrawn"
        current = conn.execute("SELECT id, starts_at FROM job_interviews WHERE application_id = %s AND cancelled_at IS NULL "
                               "ORDER BY id DESC LIMIT 1", (a["id"],)).fetchone()
        values = (d["starts_at"], d["utc_offset"], d["kind"], d["place"], d["link"], d["note"])
        if current:
            moved = current["starts_at"] != d["starts_at"]
            conn.execute("UPDATE job_interviews SET starts_at = %s, utc_offset = %s, kind = %s, place = %s, link = %s, note = %s, "
                         "response = CASE WHEN %s THEN NULL ELSE response END, "
                         "responded_at = CASE WHEN %s THEN NULL ELSE responded_at END, updated_at = now() WHERE id = %s",
                         values + (moved, moved, current["id"]))
            how, iid = "changed", current["id"]
        else:
            iid = conn.execute("INSERT INTO job_interviews (application_id, starts_at, utc_offset, kind, place, link, note) "
                               "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id", (a["id"],) + values).fetchone()["id"]
            how = "new"
        conn.execute("INSERT INTO job_events (application_id, kind, detail) VALUES (%s, 'interview', %s)",
                     (a["id"], ("Interview changed: " if how == "changed" else "Invited to an interview: ") + detail))
        if a["status"] != "invited":
            conn.execute("UPDATE job_applications SET status = 'invited', updated_at = now() WHERE id = %s", (a["id"],))
            _add_status(conn, a["id"], "invited", True)
        app_row = conn.execute("SELECT " + APPLICATION_COLUMNS + " FROM job_applications a WHERE a.id = %s", (a["id"],)).fetchone()
        iv = conn.execute("SELECT " + INTERVIEW_COLUMNS + " FROM job_interviews i WHERE i.id = %s", (iid,)).fetchone()
        return app_row, iv, how


def cancel_interview(db: Database, job_id: int, seq: int) -> Optional[Dict[str, Any]]:
    """Cancel the current interview (the application keeps its status). Returns the cancelled interview."""
    with db.transaction() as conn:
        iv = conn.execute("UPDATE job_interviews i SET cancelled_at = now(), updated_at = now() FROM job_applications a "
                          "WHERE a.id = i.application_id AND a.job_id = %s AND a.seq = %s AND i.cancelled_at IS NULL "
                          "RETURNING " + INTERVIEW_COLUMNS, (job_id, seq)).fetchone()
        if iv:
            conn.execute("INSERT INTO job_events (application_id, kind, detail) VALUES (%s, 'interview', 'Interview cancelled')",
                         (iv["application_id"],))
        return iv


def answer_interview(db: Database, application_id: int, response: str, label: str) -> str:
    """The applicant's answer to the current invitation: "ok", "none" (no invitation), "past" or "withdrawn"."""
    with db.transaction() as conn:
        a = conn.execute("SELECT status FROM job_applications WHERE id = %s AND confirmed_at IS NOT NULL FOR UPDATE",
                         (application_id,)).fetchone()
        if not a:
            return "none"
        if a["status"] == "withdrawn":
            return "withdrawn"
        iv = conn.execute("SELECT id, starts_at FROM job_interviews WHERE application_id = %s AND cancelled_at IS NULL "
                          "ORDER BY id DESC LIMIT 1", (application_id,)).fetchone()
        if not iv:
            return "none"
        if not conn.execute("SELECT %s > now() AS ok", (iv["starts_at"],)).fetchone()["ok"]:
            return "past"
        conn.execute("UPDATE job_interviews SET response = %s, responded_at = now(), updated_at = now() WHERE id = %s",
                     (response, iv["id"]))
        conn.execute("INSERT INTO job_events (application_id, kind, detail, by_owner) VALUES (%s, 'answer', %s, false)",
                     (application_id, label))
        return "ok"


def log_application_message(db: Database, job_id: int, seq: int, label: str) -> bool:
    """"Email opened" in the owner's history (Softcard can't know whether it was sent)."""
    return db.run("INSERT INTO job_events (application_id, kind, detail) SELECT id, 'message', %s FROM job_applications "
                  "WHERE job_id = %s AND seq = %s AND confirmed_at IS NOT NULL", (label, job_id, seq)) == 1


# Find jobs: the public list. A job is listed when it is open, the owner left "Show in Find jobs" on, it is
# approved (the first job of an account is checked by an admin) and not hidden after reports.
JOB_LISTED = ("j.status = 'open' AND j.listed AND j.approved_at IS NOT NULL AND j.hidden_at IS NULL AND u.disabled_at IS NULL "
              "AND j.apply_until > now() AND (j.live_until IS NULL OR j.live_until > now())")
LIST_COLUMNS = ("j.number, j.title, j.company, j.city, j.country, j.workplace, j.job_type, j.remote_from, j.salary_kind, "
                "j.salary_min, j.salary_max, j.currency, j.salary_period, j.experience, j.education, j.published_at, "
                "j.apply_until, j.updated_at, j.utc_offset, j.logo IS NOT NULL AS has_logo, "
                "left(j.duties, 3000) AS duties, left(j.requirements, 3000) AS requirements")


def listed_jobs(db: Database, limit: int) -> List[Dict[str, Any]]:
    """Every job in Find jobs, newest first."""
    return db.all("SELECT " + LIST_COLUMNS + " FROM job_posts j JOIN users u ON u.id = j.user_id WHERE " + JOB_LISTED +
                  " ORDER BY j.published_at DESC, j.number DESC LIMIT %s", (limit,))


def job_is_listed(db: Database, number: int) -> bool:
    return db.one("SELECT 1 AS x FROM job_posts j JOIN users u ON u.id = j.user_id WHERE j.number = %s AND " + JOB_LISTED,
                  (number,)) is not None


def listed_jobs_for_sitemap(db: Database, limit: int) -> List[Dict[str, Any]]:
    return db.all("SELECT j.number, j.title, j.company, j.city, j.workplace, j.updated_at FROM job_posts j "
                  "JOIN users u ON u.id = j.user_id WHERE " + JOB_LISTED + " ORDER BY j.updated_at DESC LIMIT %s", (limit,))


# Admin: the first public job of an account waits for a check; reported jobs.
ADMIN_JOB_COLUMNS = ("j.number, j.title, j.company, j.city, j.country, j.workplace, j.status, j.listed, j.approved_at, "
                     "j.hidden_at, j.published_at, j.updated_at, j.apply_until, j.utc_offset, j.salary_kind, j.salary_min, "
                     "j.salary_max, j.currency, j.salary_period, j.remote_from, j.duties, j.user_id, u.email, "
                     "u.disabled_at, j.logo IS NOT NULL AS has_logo, "
                     "(SELECT count(*) FROM job_reports r WHERE r.job_id = j.id AND r.reviewed_at IS NULL)::int AS open_reports")


def admin_jobs_to_check(db: Database, limit: int = 200) -> List[Dict[str, Any]]:
    return db.all("SELECT " + ADMIN_JOB_COLUMNS + " FROM job_posts j JOIN users u ON u.id = j.user_id "
                  "WHERE j.status IN ('open', 'paused') AND j.listed AND j.approved_at IS NULL AND j.hidden_at IS NULL "
                  "AND u.disabled_at IS NULL ORDER BY j.published_at LIMIT %s", (limit,))


def admin_reported_jobs(db: Database, limit: int = 200) -> List[Dict[str, Any]]:
    rows = db.all("SELECT " + ADMIN_JOB_COLUMNS + ", j.id FROM job_posts j JOIN users u ON u.id = j.user_id "
                  "WHERE j.status <> 'draft' AND (j.hidden_at IS NOT NULL OR EXISTS (SELECT 1 FROM job_reports r "
                  "WHERE r.job_id = j.id AND r.reviewed_at IS NULL)) ORDER BY j.hidden_at DESC NULLS LAST, j.updated_at DESC LIMIT %s",
                  (limit,))
    for r in rows:
        r["reports"] = db.all("SELECT reason, details, created_at, reviewed_at FROM job_reports WHERE job_id = %s "
                              "ORDER BY id DESC LIMIT 20", (r["id"],))
    return rows


def admin_job_action(db: Database, number: int, action: str) -> Optional[Dict[str, Any]]:
    """approve: show in Find jobs (also after reports); hide: keep out of Find jobs. Open reports count as checked."""
    with db.transaction() as conn:
        if action == "approve":
            row = conn.execute("UPDATE job_posts SET approved_at = coalesce(approved_at, now()), hidden_at = NULL "
                               "WHERE number = %s AND status <> 'draft' RETURNING id, user_id", (number,)).fetchone()
        else:
            row = conn.execute("UPDATE job_posts SET hidden_at = coalesce(hidden_at, now()) WHERE number = %s "
                               "AND status <> 'draft' RETURNING id, user_id", (number,)).fetchone()
        if row:
            conn.execute("UPDATE job_reports SET reviewed_at = now() WHERE job_id = %s AND reviewed_at IS NULL", (row["id"],))
        return row


def admin_job_counts(db: Database) -> Dict[str, int]:
    return db.one("SELECT (SELECT count(*) FROM job_posts j JOIN users u ON u.id = j.user_id WHERE j.status IN ('open', 'paused') "
                  "AND j.listed AND j.approved_at IS NULL AND j.hidden_at IS NULL AND u.disabled_at IS NULL)::int AS to_check, "
                  "(SELECT count(DISTINCT job_id) FROM job_reports WHERE reviewed_at IS NULL)::int AS reported")


# ======================================================= ANALYTICS (V3) AND REFERRALS (V4)

def set_signup_source(db: Database, user_id: int, source: str, detail: str, page: str, referred_by: Optional[int]) -> None:
    db.run("UPDATE users SET signup_source = %s, signup_detail = %s, signup_page = %s, referred_by = %s WHERE id = %s",
           (source, detail, page, referred_by, user_id))


def user_exists(db: Database, user_id: int) -> bool:
    return db.one("SELECT 1 AS x FROM users WHERE id = %s", (user_id,)) is not None


def subscription_interval(db: Database, paddle_id: str) -> str:
    row = db.one("SELECT billing_interval FROM subscriptions WHERE paddle_subscription_id = %s", (paddle_id,))
    return row["billing_interval"] if row else ""


def subscription_user(db: Database, paddle_id: str) -> Optional[int]:
    row = db.one("SELECT user_id FROM subscriptions WHERE paddle_subscription_id = %s", (paddle_id,))
    return row["user_id"] if row else None


def customer_ids(db: Database, user_id: int) -> List[str]:
    """Paddle customers that have paid for this account."""
    return [r["c"] for r in db.all("SELECT paddle_customer_id AS c FROM subscriptions WHERE user_id = %s UNION "
                                   "SELECT paddle_customer_id FROM payments WHERE user_id = %s AND paddle_customer_id <> ''",
                                   (user_id, user_id))]


PAYMENT_FIELDS = ("paddle_transaction_id", "user_id", "kind", "paddle_subscription_id", "paddle_customer_id", "currency",
                  "total", "tax", "fee", "earnings", "country", "paid_at")


def add_payment(db: Database, p: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Save a payment once (by its transaction). The new row, or None if it was saved before."""
    return db.one("INSERT INTO payments (" + ", ".join(PAYMENT_FIELDS) + ") VALUES (" + ", ".join(["%s"] * len(PAYMENT_FIELDS))
                  + ") ON CONFLICT (paddle_transaction_id) DO NOTHING RETURNING " + ", ".join(PAYMENT_FIELDS),
                  tuple(p[k] for k in PAYMENT_FIELDS))


def mark_payment_refunded(db: Database, transaction_id: str) -> bool:
    return db.one("UPDATE payments SET refunded_at = coalesce(refunded_at, now()) WHERE paddle_transaction_id = %s "
                  "RETURNING id", (transaction_id,)) is not None


def ensure_referral_code(db: Database, user_id: int, code: str) -> Optional[str]:
    """The account's invite code; `code` is used if it has none yet. None when `code` is taken (try another)."""
    try:
        row = db.one("UPDATE users SET referral_code = coalesce(referral_code, %s) WHERE id = %s RETURNING referral_code",
                     (code, user_id))
    except UniqueViolation:
        return None
    return row["referral_code"] if row else None


def user_by_referral_code(db: Database, code: str) -> Optional[int]:
    row = db.one("SELECT id FROM users WHERE referral_code = %s AND disabled_at IS NULL", (code,))
    return row["id"] if row else None


def referred_by(db: Database, user_id: int) -> Optional[int]:
    row = db.one("SELECT referred_by FROM users WHERE id = %s", (user_id,))
    return row["referred_by"] if row else None


def add_referral_credits(db: Database, user_id: int, n: int, transaction_id: str) -> bool:
    return db.one("INSERT INTO credit_entries (user_id, delta, reason, ref) VALUES (%s, %s, 'referral', %s) "
                  "ON CONFLICT (reason, ref) WHERE reason IN ('referral', 'referral_back') DO NOTHING RETURNING id",
                  (user_id, n, transaction_id)) is not None


def referral_entry(db: Database, transaction_id: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT user_id, delta FROM credit_entries WHERE reason = 'referral' AND ref = %s", (transaction_id,))


def credit_balance(db: Database, user_id: int) -> int:
    """The sum of the account's credit entries (without the free credits)."""
    return db.one("SELECT coalesce(sum(delta), 0)::int AS n FROM credit_entries WHERE user_id = %s", (user_id,))["n"]


def take_back_referral(db: Database, user_id: int, n: int, transaction_id: str) -> bool:
    return db.one("INSERT INTO credit_entries (user_id, delta, reason, ref) VALUES (%s, %s, 'referral_back', %s) "
                  "ON CONFLICT (reason, ref) WHERE reason IN ('referral', 'referral_back') DO NOTHING RETURNING id",
                  (user_id, -n, transaction_id)) is not None


def referral_stats(db: Database, user_id: int) -> Dict[str, int]:
    """How many accounts joined with the link, how many of them have paid, and the credits earned."""
    return db.one("SELECT (SELECT count(*) FROM users WHERE referred_by = %(u)s)::int AS joined, "
                  "(SELECT count(DISTINCT p.user_id) FROM payments p JOIN users f ON f.id = p.user_id "
                  " WHERE f.referred_by = %(u)s AND p.kind IN ('month', 'year') AND p.refunded_at IS NULL)::int AS paying, "
                  "(SELECT coalesce(sum(delta), 0) FROM credit_entries WHERE user_id = %(u)s "
                  " AND reason IN ('referral', 'referral_back'))::int AS credits", {"u": user_id})


def analytics_months(db: Database, months: int = 6) -> List[Dict[str, Any]]:
    """One row per calendar month (newest first): sign-ups, those who made something, trials, first payments,
    income (per currency: a list of {currency, gross, earnings, refunds})."""
    rows = db.all("""
        WITH m AS (SELECT generate_series(date_trunc('month', now()) - make_interval(months => %s - 1),
                                          date_trunc('month', now()), interval '1 month') AS start)
        SELECT m.start,
          (SELECT count(*) FROM users u WHERE u.created_at >= m.start AND u.created_at < m.start + interval '1 month')::int AS signups,
          (SELECT count(*) FROM users u WHERE u.created_at >= m.start AND u.created_at < m.start + interval '1 month' AND (
              EXISTS (SELECT 1 FROM profiles x WHERE x.user_id = u.id) OR EXISTS (SELECT 1 FROM events x WHERE x.user_id = u.id)
              OR EXISTS (SELECT 1 FROM invitations x WHERE x.user_id = u.id) OR EXISTS (SELECT 1 FROM job_posts x WHERE x.user_id = u.id)))::int AS made,
          (SELECT count(*) FROM subscriptions s WHERE s.created_at >= m.start AND s.created_at < m.start + interval '1 month')::int AS trials,
          (SELECT count(*) FROM (SELECT user_id, min(paid_at) AS first FROM payments WHERE kind IN ('month', 'year')
                                 AND user_id IS NOT NULL GROUP BY user_id) f
             WHERE f.first >= m.start AND f.first < m.start + interval '1 month')::int AS first_paid,
          (SELECT count(*) FROM payments p WHERE p.kind = 'credits' AND p.paid_at >= m.start AND p.paid_at < m.start + interval '1 month')::int AS packs,
          (SELECT count(*) FROM subscriptions s WHERE s.status = 'canceled' AND s.updated_at >= m.start
             AND s.updated_at < m.start + interval '1 month')::int AS cancelled
        FROM m ORDER BY m.start DESC""", (months,))
    money = db.all("SELECT date_trunc('month', paid_at) AS start, currency, sum(total)::bigint AS gross, "
                   "sum(earnings)::bigint AS earnings, coalesce(sum(total) FILTER (WHERE refunded_at IS NOT NULL), 0)::bigint AS refunds "
                   "FROM payments WHERE paid_at >= date_trunc('month', now()) - make_interval(months => %s - 1) "
                   "GROUP BY 1, 2 ORDER BY 2", (months,))
    for r in rows:
        r["money"] = [x for x in money if x["start"] == r["start"]]
    return rows


def analytics_month(db: Database, start: Any) -> Dict[str, Any]:
    """The details of one month (start = its first day): sign-ups and income per source, income per product and
    per country, and the steps of the accounts that signed up that month."""
    end = "(%(s)s::timestamptz + interval '1 month')"
    p = {"s": start}
    sources = db.all("""
        SELECT coalesce(nullif(u.signup_source, ''), 'unknown') AS source, count(*)::int AS signups,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.user_id = u.id))::int AS trials,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM payments x WHERE x.user_id = u.id AND x.kind IN ('month', 'year')))::int AS paying
        FROM users u WHERE u.created_at >= %(s)s AND u.created_at < """ + end + """ GROUP BY 1 ORDER BY 2 DESC, 1""", p)
    income_sources = db.all("""
        SELECT coalesce(nullif(u.signup_source, ''), 'unknown') AS source, x.currency, count(*)::int AS payments,
               sum(x.total)::bigint AS gross, sum(x.earnings)::bigint AS earnings
        FROM payments x LEFT JOIN users u ON u.id = x.user_id
        WHERE x.paid_at >= %(s)s AND x.paid_at < """ + end + """ GROUP BY 1, 2 ORDER BY 4 DESC""", p)
    products = db.all("SELECT kind, currency, count(*)::int AS payments, sum(total)::bigint AS gross, sum(fee)::bigint AS fee, "
                      "sum(tax)::bigint AS tax, sum(earnings)::bigint AS earnings FROM payments WHERE paid_at >= %(s)s AND paid_at < "
                      + end + " GROUP BY 1, 2 ORDER BY 4 DESC", p)
    countries = db.all("SELECT coalesce(nullif(country, ''), '?') AS country, currency, count(*)::int AS payments, "
                       "sum(total)::bigint AS gross FROM payments WHERE paid_at >= %(s)s AND paid_at < " + end
                       + " GROUP BY 1, 2 ORDER BY 4 DESC LIMIT 30", p)
    pages = db.all("SELECT coalesce(nullif(signup_page, ''), 'unknown') AS page, count(*)::int AS signups FROM users "
                   "WHERE created_at >= %(s)s AND created_at < " + end + " GROUP BY 1 ORDER BY 2 DESC", p)
    steps = db.one("""
        SELECT count(*)::int AS signups,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM profiles x WHERE x.user_id = u.id))::int AS profile,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM events x WHERE x.user_id = u.id))::int AS event,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM invitations x WHERE x.user_id = u.id))::int AS invitation,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM job_posts x WHERE x.user_id = u.id))::int AS job,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.user_id = u.id))::int AS trial,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM payments x WHERE x.user_id = u.id AND x.kind IN ('month', 'year')))::int AS paid,
          count(*) FILTER (WHERE (SELECT x.kind FROM payments x WHERE x.user_id = u.id AND x.kind IN ('month', 'year')
                                  ORDER BY x.paid_at LIMIT 1) = 'year')::int AS yearly,
          count(*) FILTER (WHERE EXISTS (SELECT 1 FROM payments x WHERE x.user_id = u.id AND x.kind = 'credits'))::int AS packs,
          count(*) FILTER (WHERE u.referred_by IS NOT NULL)::int AS invited
        FROM users u WHERE u.created_at >= %(s)s AND u.created_at < """ + end, p)
    return {"sources": sources, "income_sources": income_sources, "products": products, "countries": countries,
            "pages": pages, "steps": steps}


def analytics_now(db: Database) -> Dict[str, Any]:
    """Premium customers now, and the monthly recurring revenue from their latest payments (per currency)."""
    counts = db.one("SELECT count(*) FILTER (WHERE status = 'trialing')::int AS trial, "
                    "count(*) FILTER (WHERE status IN ('active', 'past_due') AND billing_interval = 'month')::int AS monthly, "
                    "count(*) FILTER (WHERE status IN ('active', 'past_due') AND billing_interval = 'year')::int AS yearly, "
                    "count(*) FILTER (WHERE status IN ('active', 'past_due') AND scheduled_cancel_at IS NOT NULL)::int AS ending, "
                    "(SELECT count(*) FROM users WHERE plan = 'premium')::int AS complimentary FROM subscriptions")
    mrr = db.all("""
        SELECT currency, sum(CASE WHEN kind = 'year' THEN total / 12.0 ELSE total END)::bigint AS gross,
               sum(CASE WHEN kind = 'year' THEN earnings / 12.0 ELSE earnings END)::bigint AS earnings
        FROM (SELECT DISTINCT ON (p.paddle_subscription_id) p.* FROM payments p
              JOIN subscriptions s ON s.paddle_subscription_id = p.paddle_subscription_id
              WHERE s.status IN ('active', 'past_due') AND p.kind IN ('month', 'year') AND p.refunded_at IS NULL
              ORDER BY p.paddle_subscription_id, p.paid_at DESC) last GROUP BY 1 ORDER BY 1""")
    return {"counts": counts, "mrr": mrr}
