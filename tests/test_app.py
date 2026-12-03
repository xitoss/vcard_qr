"""Tests for QR Contact.

Run from the repository root:
    python -m pip install -r requirements.txt
    python -m unittest discover -s tests -v
"""

import base64
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from qrcontact import create_app  # noqa: E402
from qrcontact import photo as photo_mod  # noqa: E402
from qrcontact import vcard as vc  # noqa: E402
from qrcontact.ratelimit import RateLimiter  # noqa: E402
from qrcontact.storage import Storage, valid_id  # noqa: E402
from qrcontact.validation import ValidationError, check_text, normalize_text, validate_contact  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
IPHONE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1")
IPHONE_CHROME_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
                    "(KHTML, like Gecko) CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1")
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")


def jpeg_b64(size=(500, 500), color=(200, 30, 60), exif=None):
    buf = io.BytesIO()
    kwargs = {"exif": exif} if exif else {}
    Image.new("RGB", size, color).save(buf, "JPEG", quality=85, **kwargs)
    return base64.b64encode(buf.getvalue()).decode()


def contact(**overrides):
    data = {"name": "Ada Lovelace", "phone": "+44 20 7946 0958", "email": "ada@example.com",
            "org": "Analytical Engines, Ltd.", "title": "Engineer"}
    data.update(overrides)
    return data


# --------------------------------------------------------------------------- units

class Validation(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_text("  Jose\u0301 \t\n  Mari\u0301a  "), "José María")

    def test_forbidden_characters(self):
        for bad in ("Eve\u202eliam", "a\u200bb", "x\u0007y", "\ufeffname"):
            with self.assertRaises(ValidationError):
                check_text("name", "Full name", bad, True)

    def test_zero_width_joiner_allowed(self):
        self.assertEqual(check_text("name", "Full name", "র\u200dয", True), "র\u200dয")

    def test_lengths_count_code_points(self):
        check_text("name", "Full name", "\U0001F600" * 100, True)
        with self.assertRaises(ValidationError):
            check_text("name", "Full name", "a" * 101, True)

    def test_phone(self):
        for ok in ("+44 20 7946 0958", "(555) 123-4567", "+8801711000000", "030.1234.5678"):
            self.assertEqual(validate_contact(contact(phone=ok))["phone"], ok)
        for bad in ("12345", "+1 234 567 890 123 456", "call me", "12+3456789", "+1;234567", ""):
            with self.assertRaises(ValidationError) as ctx:
                validate_contact(contact(phone=bad))
            self.assertEqual(ctx.exception.field, "phone")

    def test_email(self):
        self.assertEqual(validate_contact(contact(email=""))["email"], "")
        for bad in ("plain", "a@b", "a@-b.com", "a b@c.com", "a@b.com;x", "a,b@c.com"):
            with self.assertRaises(ValidationError):
                validate_contact(contact(email=bad))

    def test_required_and_types(self):
        with self.assertRaises(ValidationError):
            validate_contact(contact(name="   "))
        with self.assertRaises(ValidationError):
            validate_contact(contact(name=["x"]))


class VCardFormat(unittest.TestCase):
    def test_escaping_and_split(self):
        self.assertEqual(vc.escape_text("a;b,c\\d\ne"), "a\\;b\\,c\\\\d\\ne")
        self.assertEqual(vc.split_name("Ada"), ("Ada", ""))
        self.assertEqual(vc.split_name("Md Aminul Islam"), ("Md Aminul", "Islam"))

    def test_folding(self):
        line = "NOTE:" + "é漢\U0001F600" * 60
        folded = vc.fold_line(line)
        for i, part in enumerate(folded.split("\r\n")):
            self.assertLessEqual(len(part.encode("utf-8")), 75)
            if i:
                self.assertTrue(part.startswith(" "))
        self.assertEqual(folded.replace("\r\n ", ""), line)

    def test_fixture_byte_identical(self):
        spec = json.loads((FIXTURES / "contact.json").read_text(encoding="utf-8"))
        text = vc.build_vcard(validate_contact(spec["payload"]), spec["uid"], spec["photo"])
        self.assertEqual(text, (FIXTURES / "expected.vcf").read_bytes().decode("utf-8"))

    def test_read_round_trip(self):
        c = validate_contact(contact(name="Zoë O'Brien, Jr.", org="A; B, C", title="CEO \\ CTO"))
        photo = base64.b64encode(b"\xff\xd8\xff" + bytes(range(256)) * 4).decode()
        parsed = vc.read_vcard(vc.build_vcard(c, "u", photo))
        for key in ("name", "phone", "email", "org", "title"):
            self.assertEqual(parsed[key], c[key])
        self.assertEqual(parsed["photo"], photo)


class Photos(unittest.TestCase):
    def test_reencode_and_strip_exif(self):
        exif = Image.Exif()
        exif[0x010F] = "SecretCamera"
        raw = base64.b64decode(jpeg_b64(exif=exif.tobytes()))
        self.assertIn(b"SecretCamera", raw)
        out = photo_mod.process_photo(base64.b64encode(raw).decode())
        self.assertNotIn(b"SecretCamera", out)
        self.assertEqual(Image.open(io.BytesIO(out)).size, (500, 500))

    def test_data_url_prefix_accepted(self):
        self.assertTrue(photo_mod.process_photo("data:image/jpeg;base64," + jpeg_b64()))

    def test_rejections(self):
        png = io.BytesIO()
        Image.new("RGB", (100, 100)).save(png, "PNG")
        for case in (base64.b64encode(png.getvalue()).decode(),
                     base64.b64encode(b"\xff\xd8\xff" + b"junk" * 100).decode(),
                     "!!!notbase64!!!", jpeg_b64((2000, 100)), jpeg_b64((20, 20)),
                     "A" * (photo_mod.MAX_B64_CHARS + 4), 12345):
            with self.assertRaises(ValidationError):
                photo_mod.process_photo(case)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Storage(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_create_read_delete(self):
        cid, token = self.store.create("BEGIN:VCARD\r\nEND:VCARD\r\n")
        self.assertTrue(valid_id(cid))
        self.assertEqual(len(cid), 8)
        self.assertTrue((Path(self.tmp) / "contacts" / (cid + ".vcf")).exists())
        self.assertNotIn(token, (Path(self.tmp) / "meta" / (cid + ".json")).read_text())
        self.assertFalse(self.store.delete(cid, "wrong"))
        self.assertTrue(self.store.delete(cid, token))
        self.assertIsNone(self.store.read(cid))

    def test_unique_ids(self):
        ids = {self.store.create("x")[0] for _ in range(500)}
        self.assertEqual(len(ids), 500)
        self.assertEqual(self.store.count(), 500)

    def test_rejects_traversal(self):
        for bad in ("../etc", "a/b", "", "ABCDEFGH", "x" * 40):
            self.assertIsNone(self.store.read(bad))
        with self.assertRaises(ValueError):
            self.store.vcf_path("../../x")

    def test_rate_limiter(self):
        rl = RateLimiter(3)
        self.assertEqual([rl.allow("ip") for _ in range(4)], [True, True, True, False])
        self.assertTrue(rl.allow("other"))


# ---------------------------------------------------------------------------- HTTP

class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.app = create_app({"DATA_DIR": self.tmp, "PUBLIC_BASE_URL": "https://qrcontact.top",
                               "RATE_LIMIT_PER_HOUR": 50, "TRUST_PROXY": False, "TESTING": True})
        self.client = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def create(self, **overrides):
        body = dict(contact(), photo=jpeg_b64(), consent=True)
        body.update(overrides)
        return self.client.post("/api/contacts", json=body)

    def test_index_and_health(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"QR Contact", r.data)
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        self.assertEqual(self.client.get("/healthz").json["status"], "ok")
        self.assertEqual(self.client.get("/assets/js/app.js").status_code, 200)

    def test_create_and_serve_per_platform(self):
        r = self.create(name="Zoë Ångström")
        self.assertEqual(r.status_code, 201, r.json)
        data = r.json
        cid = data["id"]
        self.assertEqual(data["url"], "https://qrcontact.top/c/" + cid)
        self.assertEqual(data["vcf_url"], "https://qrcontact.top/c/%s.vcf" % cid)
        self.assertTrue(data["delete_token"])
        self.assertEqual(r.headers["Cache-Control"], "no-store")

        # iPhone Safari: the QR link returns the vCard itself (contact card with photo).
        ios = self.client.get("/c/" + cid, headers={"User-Agent": IPHONE_UA})
        self.assertEqual(ios.headers["Content-Type"], "text/x-vcard; charset=utf-8")
        self.assertTrue(ios.headers["Content-Disposition"].startswith("inline"))
        text = ios.data.decode("utf-8")
        self.assertIn("FN:Zoë Ångström", text)
        self.assertIn("PHOTO;ENCODING=b;TYPE=JPEG:", text)
        self.assertEqual(ios.headers["Vary"], "User-Agent")

        # Android / desktop / in-app iOS browsers: contact page with photo and save button.
        for ua in (ANDROID_UA, IPHONE_CHROME_UA, ""):
            page = self.client.get("/c/" + cid, headers={"User-Agent": ua})
            self.assertEqual(page.mimetype, "text/html")
            html = page.data.decode("utf-8")
            self.assertIn("Zoë Ångström", html)
            self.assertIn('src="data:image/jpeg;base64,', html)
            self.assertIn('href="/c/%s.vcf"' % cid, html)
            self.assertIn("default-src 'none'", page.headers["Content-Security-Policy"])

        dl = self.client.get("/c/%s.vcf?download=1" % cid)
        self.assertEqual(dl.headers["Content-Type"], "text/x-vcard; charset=utf-8")
        self.assertIn('attachment; filename="Zoe-Angstrom.vcf"', dl.headers["Content-Disposition"])
        self.assertTrue(self.client.get("/c/%s.vcf" % cid).headers["Content-Disposition"].startswith("inline"))

        stored = Path(self.tmp) / "contacts" / (cid + ".vcf")
        self.assertEqual(stored.read_bytes(), dl.data)

    def test_html_is_escaped(self):
        cid = self.create(name="<script>alert(1)</script>", org='"><img src=x>').json["id"]
        html = self.client.get("/c/" + cid, headers={"User-Agent": ANDROID_UA}).data.decode()
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('"><img src=x>', html)

    def test_without_photo(self):
        r = self.create(photo="")
        self.assertEqual(r.status_code, 201)
        text = self.client.get("/c/%s.vcf" % r.json["id"]).data.decode()
        self.assertNotIn("PHOTO", text)

    def test_validation_errors(self):
        cases = [
            ({"phone": "abc"}, "phone"),
            ({"email": "bad@"}, "email"),
            ({"name": ""}, "name"),
            ({"photo": "!!!"}, "photo"),
            ({"consent": False}, "consent"),
        ]
        for override, field in cases:
            r = self.create(**override)
            self.assertEqual(r.status_code, 400, override)
            self.assertEqual(r.json.get("field"), field)
        self.assertEqual(self.client.post("/api/contacts", data="nope").status_code, 400)
        self.assertEqual(self.create(website="http://spam").status_code, 400)   # honeypot
        self.assertEqual(len(list((Path(self.tmp) / "contacts").iterdir())), 0)

    def test_body_size_limit(self):
        r = self.client.post("/api/contacts", data="x" * (600 * 1024), content_type="application/json")
        self.assertEqual(r.status_code, 413)
        self.assertIn("error", r.json)

    def test_rate_limit(self):
        app = create_app({"DATA_DIR": self.tmp, "RATE_LIMIT_PER_HOUR": 2, "TRUST_PROXY": False})
        client = app.test_client()
        body = dict(contact(), consent=True)
        codes = [client.post("/api/contacts", json=body).status_code for _ in range(3)]
        self.assertEqual(codes, [201, 201, 429])

    def test_delete(self):
        data = self.create().json
        cid = data["id"]
        self.assertEqual(self.client.delete("/api/contacts/" + cid, json={"token": "nope"}).status_code, 404)
        self.assertEqual(self.client.delete("/api/contacts/" + cid, json={"token": data["delete_token"]}).status_code, 200)
        self.assertEqual(self.client.get("/c/" + cid).status_code, 404)
        self.assertEqual(self.client.get("/c/%s.vcf" % cid).status_code, 404)

    def test_unknown_and_bad_ids(self):
        for path in ("/c/abcdefgh", "/c/..%2F..%2Fetc%2Fpasswd", "/c/ABC", "/c/abcdefgh.vcf"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 404, path)
        self.assertIn(b"Card not found", self.client.get("/c/abcdefgh").data)

    def test_migrated_github_id_is_served(self):
        (Path(self.tmp) / "contacts" / "9ed767eef9.vcf").write_text(
            vc.build_vcard(validate_contact(contact()), "u", None), encoding="utf-8")
        self.assertEqual(self.client.get("/c/9ed767eef9.vcf").status_code, 200)


if __name__ == "__main__":
    unittest.main()
