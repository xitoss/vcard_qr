"""Unit and integration tests for scripts/vcard_publisher.py.

Run from the repository root:
    python -m pip install -r scripts/requirements.txt
    python -m unittest discover -s tests -v
"""

import base64
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import vcard_publisher as vp  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

FIXTURES = ROOT / "tests" / "fixtures"
NONCE = "0123456789abcdef0123456789abcdef"


def jpeg_b64(size=(500, 500), color=(200, 30, 60)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def payload(**overrides):
    data = {"v": 1, "nonce": NONCE, "name": "Ada Lovelace", "phone": "+44 20 7946 0958",
            "email": "ada@example.com", "org": "Analytical Engines, Ltd.", "title": "Engineer",
            "photo": "", "consent": True}
    data.update(overrides)
    return data


def issue_body(data, consent=True):
    """Mimic the Markdown GitHub generates from the issue form."""
    code = "%s\n%s\n%s" % (vp.BEGIN_MARKER, json.dumps(data, ensure_ascii=True), vp.END_MARKER)
    tick = "X" if consent else " "
    return ("### Submission code\r\n\r\n```text\r\n%s\r\n```\r\n\r\n### Consent\r\n\r\n"
            "- [%s] I confirm that I want these contact details, including the photo, published "
            "publicly on the internet, and that I have the right to publish them." % (code, tick))


class TextRules(unittest.TestCase):
    def test_normalize_collapses_whitespace_and_nfc(self):
        self.assertEqual(vp.normalize_text("  Jose\u0301 \t\n  Mari\u0301a  "), "José María")

    def test_forbidden_characters(self):
        for bad in ("Eve\u202eliam", "a\u200bb", "x\u0007y", "\ufeffname"):
            with self.assertRaises(vp.Rejection):
                vp.check_text("Full name", bad, 100, True)

    def test_zero_width_joiners_allowed(self):
        self.assertEqual(vp.check_text("Full name", "র\u200dয", 100, True), "র\u200dয")

    def test_length_limit_counts_code_points(self):
        vp.check_text("Full name", "😀" * 100, 100, True)
        with self.assertRaises(vp.Rejection):
            vp.check_text("Full name", "a" * 101, 100, True)

    def test_phone(self):
        for ok in ("+44 20 7946 0958", "(555) 123-4567", "+8801711000000", "030.1234.5678"):
            self.assertEqual(vp.validate_phone(ok), ok)
        for bad in ("12345", "+1 234 567 890 123 456", "call me", "12+3456789", "+1;234567",
                    "1234567\n", ""):
            with self.assertRaises(vp.Rejection, msg=bad):
                vp.validate_phone(bad)

    def test_email(self):
        self.assertEqual(vp.validate_email(""), "")
        self.assertEqual(vp.validate_email("first.last+tag@sub.example.co.uk"),
                         "first.last+tag@sub.example.co.uk")
        for bad in ("plain", "a@b", "a@-b.com", "a b@c.com", "a@b.com;x", "a,b@c.com"):
            with self.assertRaises(vp.Rejection, msg=bad):
                vp.validate_email(bad)


class PayloadParsing(unittest.TestCase):
    def test_round_trip_from_issue_body(self):
        body = issue_body(payload(name="Zoë Ångström"))
        vp.check_consent(body)
        clean = vp.validate_payload(vp.extract_payload(body))
        self.assertEqual(clean["name"], "Zoë Ångström")
        self.assertEqual(clean["nonce"], NONCE)

    def test_missing_markers(self):
        with self.assertRaises(vp.Rejection):
            vp.extract_payload("### Submission code\n\nhello")

    def test_two_codes_rejected(self):
        body = issue_body(payload()) + "\n" + issue_body(payload())
        with self.assertRaises(vp.Rejection):
            vp.extract_payload(body)

    def test_corrupted_json(self):
        body = issue_body(payload()).replace('"name"', '"name')
        with self.assertRaises(vp.Rejection):
            vp.extract_payload(body)

    def test_consent_required(self):
        with self.assertRaises(vp.Rejection):
            vp.check_consent(issue_body(payload(), consent=False))
        with self.assertRaises(vp.Rejection):
            vp.validate_payload(payload(consent=False))

    def test_bad_nonce_and_unknown_fields(self):
        for bad in (payload(nonce="../../etc/passwd"), payload(nonce="ABC"), payload(extra=1),
                    payload(v=2), payload(name=["x"]), "string"):
            with self.assertRaises(vp.Rejection):
                vp.validate_payload(bad)

    def test_required_fields(self):
        with self.assertRaises(vp.Rejection):
            vp.validate_payload(payload(name="   "))
        with self.assertRaises(vp.Rejection):
            vp.validate_payload(payload(phone=""))


class VCardFormat(unittest.TestCase):
    def test_escaping(self):
        self.assertEqual(vp.escape_text("a;b,c\\d\ne"), "a\\;b\\,c\\\\d\\ne")

    def test_split_name(self):
        self.assertEqual(vp.split_name("Ada"), ("Ada", ""))
        self.assertEqual(vp.split_name("Md Aminul Islam"), ("Md Aminul", "Islam"))

    def test_folding_respects_octets_and_characters(self):
        line = "NOTE:" + "é漢😀" * 60
        folded = vp.fold_line(line)
        for i, part in enumerate(folded.split("\r\n")):
            self.assertLessEqual(len(part.encode("utf-8")), 75)
            if i:
                self.assertTrue(part.startswith(" "))
            part.encode("utf-8").decode("utf-8")  # no split characters
        self.assertEqual(folded.replace("\r\n ", ""), line)

    def test_build_vcard_structure(self):
        contact = vp.validate_payload(payload(name="Jean-Luc O'Brien, Jr.", org="Foo; Bar"))
        photo = base64.b64encode(b"\xff\xd8\xff" + b"x" * 3000).decode()
        text = vp.build_vcard(contact, "11111111-2222-4333-8444-555555555555", photo)
        self.assertTrue(text.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\n"))
        self.assertTrue(text.endswith("END:VCARD\r\n"))
        self.assertNotIn("\n\n", text)
        for line in text.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        unfolded = text.replace("\r\n ", "")
        self.assertIn("FN:Jean-Luc O'Brien\\, Jr.\r\n", unfolded)
        self.assertIn("N:Jr.;Jean-Luc O'Brien\\,;;;\r\n", unfolded)
        self.assertIn("ORG:Foo\\; Bar\r\n", unfolded)
        self.assertIn("TEL;TYPE=CELL:+44 20 7946 0958\r\n", unfolded)
        self.assertIn("EMAIL;TYPE=INTERNET:ada@example.com\r\n", unfolded)
        self.assertIn("PHOTO;ENCODING=b;TYPE=JPEG:" + photo + "\r\n", unfolded)
        self.assertIn("UID:urn:uuid:11111111-2222-4333-8444-555555555555\r\n", unfolded)

    def test_optional_fields_omitted(self):
        contact = vp.validate_payload(payload(email="", org="", title=""))
        text = vp.build_vcard(contact, "u", None)
        for prop in ("EMAIL", "ORG", "TITLE", "PHOTO"):
            self.assertNotIn("\r\n%s" % prop, text)

    def test_shared_fixture_matches(self):
        """tests/fixtures/expected.vcf is also checked by tests/browser-tests.html (JS builder)."""
        spec = json.loads((FIXTURES / "contact.json").read_text(encoding="utf-8"))
        contact = vp.validate_payload(dict(spec["payload"], v=1, nonce=NONCE, consent=True, photo=""))
        text = vp.build_vcard(contact, spec["uid"], spec["photo"])
        self.assertEqual(text, (FIXTURES / "expected.vcf").read_bytes().decode("utf-8"))


@unittest.skipIf(Image is None, "Pillow not installed")
class Photos(unittest.TestCase):
    def test_valid_jpeg_is_reencoded(self):
        out = vp.process_photo(jpeg_b64())
        self.assertEqual(out[:3], b"\xff\xd8\xff")
        self.assertEqual(Image.open(io.BytesIO(out)).size, (500, 500))

    def test_exif_is_stripped(self):
        buf = io.BytesIO()
        exif = Image.Exif()
        exif[0x010F] = "SecretCamera"
        Image.new("RGB", (100, 100)).save(buf, "JPEG", exif=exif.tobytes())
        self.assertIn(b"SecretCamera", buf.getvalue())
        out = vp.process_photo(base64.b64encode(buf.getvalue()).decode())
        self.assertNotIn(b"SecretCamera", out)

    def test_rejects_png_garbage_and_sizes(self):
        png = io.BytesIO()
        Image.new("RGB", (100, 100)).save(png, "PNG")
        cases = [
            base64.b64encode(png.getvalue()).decode(),                # not JPEG
            base64.b64encode(b"\xff\xd8\xff" + b"garbage" * 50).decode(),  # fake header
            "!!!notbase64!!!",
            jpeg_b64((2000, 100)),                                     # too large dimension
            jpeg_b64((20, 20)),                                        # too small
            "A" * (vp.MAX_PHOTO_B64_CHARS + 4),                        # too long
        ]
        for case in cases:
            with self.assertRaises(vp.Rejection):
                vp.process_photo(case)


class PublishFlow(unittest.TestCase):
    """Runs the publish/delete commands offline against a temporary directory."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [
            mock.patch.object(vp, "CONTACTS_DIR", self.tmp / "contacts"),
            mock.patch.object(vp, "RECEIPTS_DIR", self.tmp / "receipts"),
            mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(self.tmp / "out.txt")}),
        ]
        for p in self.patches:
            p.start()
        os.environ.pop("VCARD_REQUIRE_APPROVAL", None)
        os.environ.pop("VCARD_PUBLISHING_ENABLED", None)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)

    def run_cmd(self, command, event, *extra):
        event_path = self.tmp / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        out = self.tmp / "out.txt"
        if out.exists():
            out.unlink()
        vp.main([command, "--offline", "--event-file", str(event_path),
                 "--repo", "octo/vcard-studio", "--site-url", "https://octo.github.io/vcard-studio/"] + list(extra))
        return dict(line.split("=", 1) for line in out.read_text().splitlines()) if out.exists() else {}

    def event(self, body, number=1, action="opened", labels=()):
        return {"action": action, "issue": {
            "number": number, "body": body, "labels": [{"name": n} for n in labels],
            "user": {"login": "someone"}, "author_association": "NONE"}}

    @unittest.skipIf(Image is None, "Pillow not installed")
    def test_publish_writes_contact_and_receipt(self):
        out = self.run_cmd("publish", self.event(issue_body(payload(photo=jpeg_b64(), name="Δημήτρης Παπαδόπουλος"))))
        self.assertEqual(out["status"], "published")
        cid = out["id"]
        self.assertRegex(cid, r"^[a-f0-9]{10}$")
        self.assertEqual(out["url"], "https://octo.github.io/vcard-studio/contacts/%s.vcf" % cid)
        vcf = (self.tmp / "contacts" / (cid + ".vcf")).read_text(encoding="utf-8")
        self.assertIn("FN:Δημήτρης Παπαδόπουλος", vcf)
        self.assertIn("PHOTO;ENCODING=b;TYPE=JPEG:", vcf)
        receipt = json.loads((self.tmp / "receipts" / (NONCE + ".json")).read_text())
        self.assertEqual(receipt["id"], cid)
        self.assertEqual(receipt["issue"], 1)

        # Re-running on the same issue is idempotent (no second file).
        again = self.run_cmd("publish", self.event(issue_body(payload(photo=jpeg_b64()))))
        self.assertEqual(again["id"], cid)
        self.assertEqual(len(list((self.tmp / "contacts").iterdir())), 1)

        # Reusing the nonce on another issue is rejected and overwrites nothing.
        other = self.run_cmd("publish", self.event(issue_body(payload(name="Mallory")), number=2))
        self.assertEqual(other["status"], "rejected")
        self.assertEqual(len(list((self.tmp / "contacts").iterdir())), 1)
        self.assertIn("Δημήτρης", (self.tmp / "contacts" / (cid + ".vcf")).read_text(encoding="utf-8"))

        # Delete removes both files.
        deleted = self.run_cmd("delete", {
            "action": "created",
            "issue": {"number": 1, "labels": [{"name": vp.LABEL_PUBLISHED}], "user": {"login": "someone"}},
            "comment": {"body": " /delete ", "user": {"login": "someone"}, "author_association": "NONE"},
        }, "--contact-id", cid, "--nonce", NONCE)
        self.assertEqual(deleted["status"], "deleted")
        self.assertEqual(list((self.tmp / "contacts").iterdir()), [])

    def test_delete_by_stranger_refused(self):
        out = self.run_cmd("delete", {
            "action": "created",
            "issue": {"number": 1, "labels": [{"name": vp.LABEL_PUBLISHED}], "user": {"login": "owner1"}},
            "comment": {"body": "/delete", "user": {"login": "stranger"}, "author_association": "NONE"},
        }, "--contact-id", "abcdef0123", "--nonce", NONCE)
        self.assertEqual(out["status"], "skipped")

    def test_invalid_submission_rejected(self):
        out = self.run_cmd("publish", self.event(issue_body(payload(phone="not a phone"))))
        self.assertEqual(out["status"], "rejected")
        self.assertFalse((self.tmp / "contacts").exists() and any((self.tmp / "contacts").iterdir()))

    def test_paused_and_approval_modes(self):
        with mock.patch.dict(os.environ, {"VCARD_PUBLISHING_ENABLED": "false"}):
            self.assertEqual(self.run_cmd("publish", self.event(issue_body(payload())))["status"], "rejected")
        with mock.patch.dict(os.environ, {"VCARD_REQUIRE_APPROVAL": "true"}):
            self.assertEqual(self.run_cmd("publish", self.event(issue_body(payload())))["status"], "awaiting")
            ev = self.event(issue_body(payload()), action="labeled", labels=[vp.LABEL_AWAITING, "approved"])
            ev["label"] = {"name": "approved"}
            self.assertEqual(self.run_cmd("publish", ev)["status"], "published")
            ev["label"] = {"name": "bug"}
            self.assertEqual(self.run_cmd("publish", ev)["status"], "skipped")

    def test_already_processed_issue_is_skipped(self):
        ev = self.event(issue_body(payload()), labels=[vp.LABEL_PUBLISHED])
        self.assertEqual(self.run_cmd("publish", ev)["status"], "skipped")

    def test_safe_path_blocks_traversal(self):
        with self.assertRaises(RuntimeError):
            vp.safe_path(self.tmp / "contacts", "../evil.vcf")

    def test_ids_are_unique(self):
        (self.tmp / "contacts").mkdir()
        ids = {vp.new_contact_id() for _ in range(2000)}
        self.assertEqual(len(ids), 2000)


if __name__ == "__main__":
    unittest.main()
