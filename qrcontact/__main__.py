"""Local development server: python -m qrcontact  (http://127.0.0.1:8000)."""

import os

from . import create_app

if __name__ == "__main__":
    os.environ.setdefault("DATA_DIR", os.path.join(os.getcwd(), "data"))
    os.environ.setdefault("TRUST_PROXY", "0")
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)), debug=False)
