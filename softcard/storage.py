"""File storage: one .vcf per contact in <DATA_DIR>/contacts/.

A small sidecar in <DATA_DIR>/meta/<id>.json holds the creation time and a
SHA-256 hash of the private delete token (the token itself is never stored).
"""

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
from pathlib import Path
from typing import Optional, Tuple

ID_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alike characters
ID_LENGTH = 8
# Also accepts the 10-character hex IDs of cards migrated from the GitHub Pages version.
ID_RE = re.compile(r"^[a-z0-9]{8,12}$")


def valid_id(cid: str) -> bool:
    return bool(ID_RE.match(cid or ""))


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Storage:
    def __init__(self, data_dir: str):
        self.root = Path(data_dir).resolve()
        self.contacts = self.root / "contacts"
        self.meta = self.root / "meta"
        self.contacts.mkdir(parents=True, exist_ok=True)
        self.meta.mkdir(parents=True, exist_ok=True)

    def _path(self, directory: Path, cid: str, ext: str) -> Path:
        if not valid_id(cid):
            raise ValueError("invalid contact id")
        path = (directory / (cid + ext)).resolve()
        if path.parent != directory:
            raise ValueError("path outside storage")
        return path

    def vcf_path(self, cid: str) -> Path:
        return self._path(self.contacts, cid, ".vcf")

    def create(self, vcf_text: str) -> Tuple[str, str]:
        """Store a new contact. Returns (id, private delete token)."""
        data = vcf_text.encode("utf-8")
        for _ in range(20):
            cid = "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))
            path = self.vcf_path(cid)
            try:
                # 'x' = exclusive create: an existing contact is never overwritten.
                with open(path, "xb") as handle:
                    handle.write(data)
            except FileExistsError:
                continue
            token = secrets.token_urlsafe(24)
            meta = {
                "created": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "delete_token_sha256": _hash(token),
            }
            with open(self._path(self.meta, cid, ".json"), "x", encoding="utf-8") as handle:
                json.dump(meta, handle)
            return cid, token
        raise RuntimeError("could not allocate a unique contact id")

    def read(self, cid: str) -> Optional[str]:
        if not valid_id(cid):
            return None
        try:
            # Bytes, not read_text(): universal newlines would turn CRLF into LF.
            return self.vcf_path(cid).read_bytes().decode("utf-8")
        except FileNotFoundError:
            return None

    def delete(self, cid: str, token: str) -> bool:
        """Delete a contact if the token matches. Returns False otherwise."""
        if not valid_id(cid) or not isinstance(token, str) or not token:
            return False
        meta_path = self._path(self.meta, cid, ".json")
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return False
        if not hmac.compare_digest(meta.get("delete_token_sha256", ""), _hash(token)):
            return False
        for path in (self.vcf_path(cid), meta_path):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        return True

    def count(self) -> int:
        return sum(1 for _ in self.contacts.glob("*.vcf"))
