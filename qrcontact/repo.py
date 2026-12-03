"""SQL for users and profiles. Every profile query for an owner is scoped by
user_id, so one account can never read or change another account's data."""

import secrets
from typing import Any, Dict, List, Optional

from psycopg.types.json import Jsonb

from .db import Database, UniqueViolation

SLUG_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alike characters
SLUG_LENGTH = 8

USER_COLUMNS = "id, email, password_hash, plan, session_epoch, email_verified_at, created_at, last_login_at"
PROFILE_COLUMNS = ("p.id, p.user_id, p.slug, p.label, p.data, p.view_count, p.created_at, p.updated_at, "
                   "p.photo IS NOT NULL AS has_photo")


class LimitReached(Exception):
    """The account already has its plan's maximum number of profiles."""


def new_slug() -> str:
    return "".join(secrets.choice(SLUG_ALPHABET) for _ in range(SLUG_LENGTH))


# ------------------------------------------------------------------- users

def create_user(db: Database, email: str, password_hash: str) -> Optional[Dict[str, Any]]:
    """Create an account. Returns None if the email is already registered."""
    try:
        return db.one("INSERT INTO users (email, password_hash, last_login_at) VALUES (%s, %s, now()) "
                      "RETURNING " + USER_COLUMNS, (email, password_hash))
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


def set_plan(db: Database, email: str, plan: str) -> bool:
    return db.run("UPDATE users SET plan = %s, updated_at = now() WHERE email = %s", (plan, email)) == 1


def delete_user(db: Database, user_id: int) -> None:
    db.run("DELETE FROM users WHERE id = %s", (user_id,))   # profiles cascade


def list_users(db: Database) -> List[Dict[str, Any]]:
    return db.all("SELECT u.id, u.email, u.plan, u.created_at, u.last_login_at, count(p.id) AS profiles "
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
    """A profile with its owner's plan, for the public page."""
    return db.one("SELECT " + PROFILE_COLUMNS + ", u.plan FROM profiles p JOIN users u ON u.id = p.user_id "
                  "WHERE p.slug = %s", (slug,))


def get_photo(db: Database, slug: str) -> Optional[Dict[str, Any]]:
    return db.one("SELECT photo, updated_at FROM profiles WHERE slug = %s AND photo IS NOT NULL", (slug,))


def create_profile(db: Database, user_id: int, max_profiles: int, label: str,
                   data: Dict[str, Any], photo: Optional[bytes]) -> Dict[str, Any]:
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
                "INSERT INTO profiles (user_id, slug, label, data, photo) VALUES (%s, %s, %s, %s, %s) "
                "RETURNING " + PROFILE_COLUMNS.replace("p.", ""),
                (user_id, slug, label, Jsonb(data), photo)).fetchone()
            return row
    raise RuntimeError("could not allocate a unique profile slug")


KEEP_PHOTO = object()


def update_profile(db: Database, user_id: int, slug: str, label: str, data: Dict[str, Any],
                   photo: Any = KEEP_PHOTO) -> Optional[Dict[str, Any]]:
    """Update an owned profile. photo: KEEP_PHOTO, None (remove) or JPEG bytes."""
    returning = " RETURNING " + PROFILE_COLUMNS.replace("p.", "")
    if photo is KEEP_PHOTO:
        return db.one("UPDATE profiles SET label = %s, data = %s, updated_at = now() "
                      "WHERE user_id = %s AND slug = %s" + returning, (label, Jsonb(data), user_id, slug))
    return db.one("UPDATE profiles SET label = %s, data = %s, photo = %s, updated_at = now() "
                  "WHERE user_id = %s AND slug = %s" + returning, (label, Jsonb(data), photo, user_id, slug))


def delete_profile(db: Database, user_id: int, slug: str) -> bool:
    return db.run("DELETE FROM profiles WHERE user_id = %s AND slug = %s", (user_id, slug)) == 1


def count_view(db: Database, profile_id: int) -> None:
    db.run("UPDATE profiles SET view_count = view_count + 1 WHERE id = %s", (profile_id,))
