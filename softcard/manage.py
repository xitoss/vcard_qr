"""Administration commands (the admin panel at admin.<your domain> does the same and more).

On the VPS (from the infra directory):
  docker compose exec app python -m softcard.manage users
  docker compose exec app python -m softcard.manage set-plan someone@company.com premium
  docker compose exec app python -m softcard.manage set-plan someone@company.com free
  docker compose exec app python -m softcard.manage admins
  docker compose exec app python -m softcard.manage create-admin
  docker compose exec app python -m softcard.manage admin-password you@company.com
  docker compose exec app python -m softcard.manage verify-email someone@company.com
  docker compose exec app python -m softcard.manage forget-visitor someone@company.com

create-admin creates a manager (full access, including other admins). It asks
for the email (unless given) and the password; admin-password
asks for a new password. Passwords are typed at a hidden prompt, so they never
appear on the command line, in shell history or in any file. Use
admin-password if you are locked out of the admin panel. verify-email confirms
a user's email by hand (for someone who can't receive the code).
forget-visitor deletes the details that somebody shared on profiles ("Share your
details") or gave when joining an event, by their email address or phone number,
when they ask for it.
deploy.sh runs create-admin by itself when no admin exists yet
("has-admin" exits with 0 if there is at least one admin, 1 if there is none).
"""

import getpass
import os
import sys

from werkzeug.security import generate_password_hash

from . import repo
from .admin import check_admin_password
from .auth import clean_email
from .db import Database
from .plans import PLANS
from .validation import ValidationError


def ask_password(email: str) -> str:
    first = getpass.getpass("Password for %s (at least 10 characters, hidden while typing): " % email)
    check_admin_password(first, email)
    if getpass.getpass("Repeat the password: ") != first:
        raise ValidationError("The passwords do not match.")
    return first


def main(argv) -> int:
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    db = Database(url, min_size=1, max_size=1)
    try:
        db.migrate()
        command, args = argv[0], argv[1:]
        if command == "users":
            print("%-6s %-40s %-8s %-9s %-8s %s" % ("id", "email", "plan", "status", "profiles", "created"))
            for u in repo.list_users(db):
                print("%-6s %-40s %-8s %-9s %-8s %s" % (u["id"], u["email"], u["plan"],
                                                        "suspended" if u["disabled_at"] else "active",
                                                        u["profiles"], u["created_at"].strftime("%Y-%m-%d")))
            return 0
        if command == "set-plan" and len(args) == 2 and args[1] in PLANS:
            if repo.set_plan_by_email(db, args[0].strip().lower(), args[1]):
                print("%s is now on the %s plan." % (args[0], args[1]))
                return 0
            print("No account with the email %s." % args[0], file=sys.stderr)
            return 1
        if command == "verify-email" and len(args) == 1:
            user = repo.get_user_by_email(db, args[0].strip().lower())
            if not user:
                print("No account with the email %s." % args[0], file=sys.stderr)
                return 1
            repo.mark_email_verified(db, user["id"])
            print("%s is verified." % user["email"])
            return 0
        if command == "forget-visitor" and args:
            print("Deleted %d shared contact(s) and event guest(s)." % repo.forget_visitor(db, " ".join(args)))
            return 0
        if command == "admins":
            for a in repo.list_admins(db):
                print("%-6s %-8s %s" % (a["id"], a["role"], a["email"]))
            return 0
        if command == "has-admin":
            return 0 if repo.count_admins(db) else 1
        if (command == "create-admin" and len(args) <= 1) or (command == "admin-password" and len(args) == 1):
            try:
                email = clean_email(args[0] if args else input("Admin email: "))
            except ValidationError as exc:
                print(exc.message, file=sys.stderr)
                return 1
            admin = repo.get_admin_by_email(db, email)
            if command == "create-admin" and admin:
                print("%s is already an admin." % email, file=sys.stderr)
                return 1
            if command == "admin-password" and not admin:
                print("No admin with the email %s." % email, file=sys.stderr)
                return 1
            for attempt in range(3):
                try:
                    password_hash = generate_password_hash(ask_password(email))
                    break
                except ValidationError as exc:
                    print(exc.message + (" Try again." if attempt < 2 else ""), file=sys.stderr)
            else:
                return 1
            if admin:
                repo.set_admin_password(db, admin["id"], password_hash)
                print("Password changed for %s. Their other sessions were logged out." % email)
            else:
                if not repo.create_admin(db, email, password_hash, "manager"):
                    print("%s is already an admin." % email, file=sys.stderr)
                    return 1
                print("Admin account created: %s can now log in to the admin panel." % email)
            return 0
        print(__doc__, file=sys.stderr)
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
