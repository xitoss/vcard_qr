"""Local development server: python -m qrcontact  (http://127.0.0.1:8000).

Needs PostgreSQL. The quickest way:
  docker run -d --name qrc-db -p 5432:5432 -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=qrcontact postgres:17-alpine
and then DATABASE_URL defaults to postgresql://postgres:dev@127.0.0.1:5432/qrcontact.
"""

import os

from . import create_app, dev_secret

if __name__ == "__main__":
    os.environ.setdefault("DATA_DIR", os.path.join(os.getcwd(), "data"))
    os.environ.setdefault("TRUST_PROXY", "0")
    os.environ.setdefault("DATABASE_URL", "postgresql://postgres:dev@127.0.0.1:5432/qrcontact")
    os.environ.setdefault("SECRET_KEY", dev_secret())   # sessions reset on restart; set SECRET_KEY to keep them
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)), debug=False)
