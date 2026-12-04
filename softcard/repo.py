"""SQL for users, profiles and admins. Every profile query for an owner is
scoped by user_id, so one account can never read or change another account's
data. Admin queries (the ADMIN section) are used only by the admin panel."""

import secrets
from typing import Any, Dict, List, Optional

from psycopg.types.json import Jsonb

from .db import Database, UniqueViolation

SLUG_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alike characters
SLUG_LENGTH = 8

USER_COLUMNS = ("id, email, password_hash, plan, session_epoch, email_verified_at, created_at, last_login_at, "
                "disabled_at")
PROFILE_COLUMNS = ("p.id, p.user_id, p.slug, p.label, p.data, p.premium, p.view_count, p.created_at, p.updated_at, "
                   "p.photo IS NOT NULL AS has_photo")
ADMIN_COLUMNS = "id, email, password_hash, role, session_epoch, created_by, created_at, last_login_at"


class LimitReached(Exception):
    """The account already has its plan's maximum number of profiles."""


def new_slug() -> str:
    return "".join(secrets.choice(SLUG_ALPHABET) for _ in range(SLUG_LENGTH))


# ------------------------------------------------------------------- users

def create_user(db: Database, email: str, password_hash: str) -> Optional[Dict[str, Any]]:
    """Create an account (the user has accepted the terms). Returns None if the email is already registered."""
    try:
        return db.one("INSERT INTO users (email, password_hash, last_login_at, terms_accepted_at) "
                      "VALUES (%s, %s, now(), now()) RETURNING " + USER_COLUMNS, (email, password_hash))
    except UniqueViolation:
        return None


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


def set_plan(db: Database, user_id: int, plan: str) -> bool:
    """Change an account's plan.

    Upgrading to Premium also makes every existing profile premium. Moving
    back to Basic leaves existing profiles untouched: they keep their premium
    content and features; only profiles created afterwards are Basic.
    """
    with db.transaction() as conn:
        done = conn.execute("UPDATE users SET plan = %s, updated_at = now() WHERE id = %s",
                            (plan, user_id)).rowcount == 1
        if done and plan == "premium":
            conn.execute("UPDATE profiles SET premium = true WHERE user_id = %s", (user_id,))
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


def get_photo(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT p.photo, p.updated_at FROM profiles p JOIN users u ON u.id = p.user_id "
                  "WHERE p.slug = %s AND p.photo IS NOT NULL AND u.disabled_at IS NULL", (slug,))


def create_profile(db: Database, user_id: int, max_profiles: int, label: str,
                   data: Dict[str, Any], photo: Optional[bytes], premium: bool) -> Dict[str, Any]:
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
                "INSERT INTO profiles (user_id, slug, label, data, photo, premium) VALUES (%s, %s, %s, %s, %s, %s) "
                "RETURNING " + PROFILE_COLUMNS.replace("p.", ""),
                (user_id, slug, label, Jsonb(data), photo, premium)).fetchone()
            return row
    raise RuntimeError("could not allocate a unique profile slug")


KEEP_PHOTO = object()


def update_profile(db: Database, user_id: int, slug: str, label: str, data: Dict[str, Any],
                   premium: bool, photo: Any = KEEP_PHOTO) -> Optional[Dict[str, Any]]:
    """Update an owned profile. photo: KEEP_PHOTO, None (remove) or JPEG bytes."""
    returning = " RETURNING " + PROFILE_COLUMNS.replace("p.", "")
    if photo is KEEP_PHOTO:
        return db.one("UPDATE profiles SET label = %s, data = %s, premium = %s, updated_at = now() "
                      "WHERE user_id = %s AND slug = %s" + returning, (label, Jsonb(data), premium, user_id, slug))
    return db.one("UPDATE profiles SET label = %s, data = %s, premium = %s, photo = %s, updated_at = now() "
                  "WHERE user_id = %s AND slug = %s" + returning,
                  (label, Jsonb(data), premium, photo, user_id, slug))


def delete_profile(db: Database, user_id: int, slug: str) -> bool:
    return db.run("DELETE FROM profiles WHERE user_id = %s AND slug = %s", (user_id, slug)) == 1


def count_view(db: Database, profile_id: int) -> None:
    db.run("UPDATE profiles SET view_count = view_count + 1 WHERE id = %s", (profile_id,))


# =================================================================== ADMIN

def stats(db: Database) -> Dict[str, Any]:
    return db.one("""
        SELECT
          (SELECT count(*) FROM users)                                                AS users,
          (SELECT count(*) FROM users WHERE plan = 'premium')                         AS premium,
          (SELECT count(*) FROM users WHERE disabled_at IS NOT NULL)                  AS suspended,
          (SELECT count(*) FROM users WHERE created_at > now() - interval '7 days')   AS new_7d,
          (SELECT count(*) FROM users WHERE created_at > now() - interval '30 days')  AS new_30d,
          (SELECT count(*) FROM users WHERE last_login_at > now() - interval '30 days') AS active_30d,
          (SELECT count(*) FROM profiles)                                             AS profiles,
          (SELECT count(*) FROM profiles WHERE premium)                               AS premium_profiles,
          (SELECT coalesce(sum(view_count), 0) FROM profiles)                         AS views
    """)


_USER_FILTER = """
    WHERE (%(q)s::text = '' OR u.email ILIKE %(like)s::text)
      AND (%(plan)s::text = '' OR u.plan = %(plan)s::text)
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
        SELECT u.id, u.email, u.plan, u.disabled_at, u.created_at, u.last_login_at,
               count(p.id) AS profiles, count(p.id) FILTER (WHERE p.premium) AS premium_profiles,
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
        SELECT u.id, u.email, u.plan, u.disabled_at, u.created_at, u.updated_at, u.last_login_at,
               u.email_verified_at,
               count(p.id) AS profiles, count(p.id) FILTER (WHERE p.premium) AS premium_profiles,
               coalesce(sum(p.view_count), 0) AS views, max(p.updated_at) AS last_edit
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
    return db.all("SELECT a.id, a.email, a.role, a.created_at, a.last_login_at, c.email AS created_by_email "
                  "FROM admins a LEFT JOIN admins c ON c.id = a.created_by ORDER BY a.id")


def record_admin_login(db: Database, admin_id: int) -> None:
    db.run("UPDATE admins SET last_login_at = now() WHERE id = %s", (admin_id,))


def set_admin_password(db: Database, admin_id: int, password_hash: str) -> Optional[Dict[str, Any]]:
    return db.one("UPDATE admins SET password_hash = %s, session_epoch = session_epoch + 1 WHERE id = %s "
                  "RETURNING " + ADMIN_COLUMNS, (password_hash, admin_id))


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
