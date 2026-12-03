"""Administration commands.

On the VPS (from the infra directory):
  docker compose exec app python -m qrcontact.manage users
  docker compose exec app python -m qrcontact.manage set-plan someone@company.com premium
  docker compose exec app python -m qrcontact.manage set-plan someone@company.com free
"""

import os
import sys

from . import repo
from .db import Database
from .plans import PLANS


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
            print("%-6s %-40s %-8s %-8s %s" % ("id", "email", "plan", "profiles", "created"))
            for u in repo.list_users(db):
                print("%-6s %-40s %-8s %-8s %s" % (u["id"], u["email"], u["plan"], u["profiles"],
                                                   u["created_at"].strftime("%Y-%m-%d")))
            return 0
        if command == "set-plan" and len(args) == 2 and args[1] in PLANS:
            if repo.set_plan(db, args[0].strip().lower(), args[1]):
                print("%s is now on the %s plan." % (args[0], args[1]))
                return 0
            print("No account with the email %s." % args[0], file=sys.stderr)
            return 1
        print(__doc__, file=sys.stderr)
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
