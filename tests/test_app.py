"""Tests for Softcard.

Run from the repository root:
    python -m pip install -r requirements.txt
    python -m unittest discover -s tests -v

The HTTP tests need an empty PostgreSQL database they may wipe:
    docker run -d --name qrc-test-db -p 55432:5432 -e POSTGRES_PASSWORD=test postgres:17-alpine
    TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres python -m unittest discover -s tests -v
Without TEST_DATABASE_URL they are skipped.
"""

import base64
import io
import json
from datetime import datetime, timedelta, timezone
import os
import re
import shutil
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from softcard import create_app  # noqa: E402
from softcard import photo as photo_mod  # noqa: E402
from softcard import profile_schema as ps  # noqa: E402
from softcard import vcard as vc  # noqa: E402
from softcard.validation import ValidationError  # noqa: E402
from softcard.ratelimit import RateLimiter  # noqa: E402
from softcard.storage import Storage, valid_id  # noqa: E402
from softcard.validation import ValidationError, check_text, normalize_text, validate_contact  # noqa: E402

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
                check_text("name", "Full name", bad, 100, True)

    def test_zero_width_joiner_allowed(self):
        self.assertEqual(check_text("name", "Full name", "র\u200dয", 100, True), "র\u200dয")

    def test_lengths_count_code_points(self):
        check_text("name", "Full name", "\U0001F600" * 100, 100, True)
        with self.assertRaises(ValidationError):
            check_text("name", "Full name", "a" * 101, 100, True)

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


FULL = dict(
    name="Md Aminul Islam", prefix="Dr.", suffix="PhD", nickname="Amin",
    phone="+60 12-345 6789", phone_work="+60 3 1234 5678", phone_home="+60 3 8765 4321", fax="+60 3 1111 2222",
    email="amin@example.com", email2="amin.home@example.org",
    org="Marico Business Services; Sdn Bhd", department="Consulting, Strategy", title="Director",
    website="example.com/about", linkedin="in/aminul", facebook="https://www.facebook.com/aminul",
    instagram="@aminul.i", x="aminul", youtube="@aminulchannel", tiktok="tiktok.com/@aminul", github="aminul",
    street="Level 5, 1 Jalan Ampang", city="Kuala Lumpur", region="WP", postal_code="50450", country="Malaysia",
    birthday="1985-04-23", note="Think big;\r\n\r\n\r\nact local, start now.",
)


class ContactQr(unittest.TestCase):
    def test_short_contact(self):
        text = vc.contact_qr_text(contact(phone_work="+44 20 7946 0000", website="https://example.com"))
        card = vc.read_vcard(text)
        self.assertEqual((card["name"], card["phone"], card["email"], card["org"], card["title"]),
                         ("Ada Lovelace", "+44 20 7946 0958", "ada@example.com", "Analytical Engines, Ltd.", "Engineer"))
        self.assertIn("N:Lovelace;Ada;;;", text)
        self.assertNotIn("URL:", text)
        self.assertIn("TEL;TYPE=WORK:+44 20 7946 0000", text)
        self.assertNotIn("PHOTO", text)

    def test_long_details_are_left_out(self):
        """Title first, then company; never the name, phone or email."""
        text = vc.contact_qr_text(contact(title="T" * 200))
        self.assertNotIn("TITLE:", text)
        self.assertIn("ORG:", text)
        text = vc.contact_qr_text(contact(title="T", org="\u0985" * 150))
        self.assertNotIn("ORG:", text)
        self.assertLessEqual(len(text.encode("utf-8")), vc.CONTACT_QR_BYTES)
        for part in ("FN:Ada Lovelace", "TEL;TYPE=CELL:", "EMAIL:"):
            self.assertIn(part, text)

    def test_values_cannot_add_lines(self):
        text = vc.contact_qr_text(contact(org="A;B, C\nTEL:+1999"))
        self.assertNotIn("\nTEL:+1999", text)
        self.assertEqual(vc.read_vcard(text)["org"], "A;B, C\nTEL:+1999")


class MoreFields(unittest.TestCase):
    def test_normalisation(self):
        v = validate_contact(FULL)
        self.assertEqual(v["website"], "https://example.com/about")
        self.assertEqual(v["linkedin"], "https://www.linkedin.com/in/aminul")
        self.assertEqual(v["facebook"], "https://www.facebook.com/aminul")
        self.assertEqual(v["instagram"], "https://www.instagram.com/aminul.i")
        self.assertEqual(v["x"], "https://x.com/aminul")
        self.assertEqual(v["youtube"], "https://www.youtube.com/@aminulchannel")
        self.assertEqual(v["tiktok"], "https://tiktok.com/@aminul")
        self.assertEqual(v["github"], "https://github.com/aminul")
        self.assertEqual(v["note"], "Think big;\n\nact local, start now.")
        self.assertEqual(validate_contact(v), v)   # idempotent: the browser sends normalised values

    def test_invalid_extra_fields(self):
        cases = [("website", "not a url"), ("website", "javascript:alert(1)"), ("linkedin", "two words"),
                 ("birthday", "1985-02-30"), ("birthday", "2999-01-01"), ("birthday", "23/04/1985"),
                 ("phone_work", "123"), ("email2", "x@"), ("note", "x" * 501), ("postal_code", "1" * 21),
                 ("nickname", "a\u202eb")]
        for key, value in cases:
            with self.assertRaises(ValidationError, msg=key) as ctx:
                validate_contact(dict(contact(), **{key: value}))
            self.assertEqual(ctx.exception.field, key)

    def test_full_vcard(self):
        text = vc.build_vcard(validate_contact(FULL), "u", None)
        unfolded = text.replace("\r\n ", "")
        for line in ("N:Islam;Md Aminul;;Dr.;PhD", "FN:Md Aminul Islam", "NICKNAME:Amin",
                     "ORG:Marico Business Services\\; Sdn Bhd;Consulting\\, Strategy", "TITLE:Director",
                     "TEL;TYPE=CELL:+60 12-345 6789", "TEL;TYPE=WORK,VOICE:+60 3 1234 5678",
                     "TEL;TYPE=HOME,VOICE:+60 3 8765 4321", "TEL;TYPE=WORK,FAX:+60 3 1111 2222",
                     "EMAIL;TYPE=INTERNET:amin@example.com", "EMAIL;TYPE=INTERNET,HOME:amin.home@example.org",
                     "ADR;TYPE=WORK:;;Level 5\\, 1 Jalan Ampang;Kuala Lumpur;WP;50450;Malaysia",
                     "URL:https://example.com/about", "item1.URL:https://www.linkedin.com/in/aminul",
                     "item1.X-ABLabel:LinkedIn", "item7.X-ABLabel:GitHub", "BDAY:1985-04-23",
                     "NOTE:Think big\\;\\n\\nact local\\, start now."):
            self.assertIn("\r\n" + line + "\r\n", unfolded, line)
        for line in text.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)

    def test_read_back(self):
        v = validate_contact(FULL)
        card = vc.read_vcard(vc.build_vcard(v, "u", None))
        self.assertEqual((card["prefix"], card["suffix"], card["nickname"]), ("Dr.", "PhD", "Amin"))
        self.assertEqual((card["org"], card["department"]), ("Marico Business Services; Sdn Bhd", "Consulting, Strategy"))
        self.assertEqual([p[0] for p in card["phones"]], ["Mobile", "Work", "Home", "Fax"])
        self.assertEqual(len(card["emails"]), 2)
        self.assertEqual(card["urls"][0], ("Website", "https://example.com/about"))
        self.assertIn(("LinkedIn", "https://www.linkedin.com/in/aminul"), card["urls"])
        self.assertEqual(len(card["urls"]), 8)
        self.assertEqual(card["address"], ["Level 5, 1 Jalan Ampang", "Kuala Lumpur", "WP", "50450", "Malaysia"])
        self.assertEqual(card["birthday"], "23 April 1985")
        self.assertEqual(card["note"], "Think big;\n\nact local, start now.")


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

    def test_contact_photo_is_small(self):
        small = base64.b64decode(jpeg_b64())
        self.assertEqual(photo_mod.contact_photo(small), small)
        buf = io.BytesIO()
        Image.frombytes("RGB", (1024, 1024), os.urandom(1024 * 1024 * 3)).save(buf, "JPEG", quality=60)
        out = photo_mod.contact_photo(buf.getvalue())
        self.assertLess(len(base64.b64encode(out)), 20_000)
        self.assertEqual(Image.open(io.BytesIO(out)).format, "JPEG")

    def test_rejections(self):
        png = io.BytesIO()
        Image.new("RGB", (100, 100)).save(png, "PNG")
        for case in (base64.b64encode(png.getvalue()).decode(),
                     base64.b64encode(b"\xff\xd8\xff" + b"junk" * 100).decode(),
                     "!!!notbase64!!!", jpeg_b64((2000, 100)), jpeg_b64((20, 20)),
                     "A" * (photo_mod.MAX_B64_CHARS + 4), 12345):
            with self.assertRaises(ValidationError):
                photo_mod.process_photo(case)

    def test_logo_formats(self):
        for fmt in ("PNG", "JPEG", "WEBP"):
            buf = io.BytesIO()
            Image.new("RGB", (64, 32), (200, 30, 60)).save(buf, fmt)
            with Image.open(io.BytesIO(photo_mod.logo_from_bytes(buf.getvalue()))) as img:
                self.assertEqual((img.format, img.size), ("PNG", (64, 32)))

    def test_other_formats_never_reach_their_parser(self):
        """Uploads are public (sponsor form): only the accepted formats may be parsed at all."""
        from PIL import GifImagePlugin, XbmImagePlugin
        Image.init()
        for fmt, parser in (("GIF", GifImagePlugin.GifImageFile), ("XBM", XbmImagePlugin.XbmImageFile)):
            buf = io.BytesIO()
            Image.new("1", (64, 64)).save(buf, fmt)
            with mock.patch.object(parser, "_open", autospec=True, side_effect=parser._open) as parse:
                with self.assertRaisesRegex(ValidationError, "must be a PNG, JPG or WebP"):
                    photo_mod.logo_from_bytes(buf.getvalue())
                with self.assertRaises(ValidationError):
                    photo_mod.process_photo(base64.b64encode(buf.getvalue()).decode())
            parse.assert_not_called()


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


# ------------------------------------------------------------------ profile schema

PROFILE = {
    "name": "Ada Lovelace", "title": "Engineer", "org": "Analytical Engines", "phone": "+44 20 7946 0958",
    "email": "ada@example.com", "website": "ada.example.com", "linkedin": "adalovelace", "bio": "First programmer.",
    "city": "London", "country": "United Kingdom",
    # premium
    "pronouns": "she/her", "github": "ada", "about": "Para one.\n\n\n\nPara two.", "accent": "indigo",
    "skills": ["Maths", "maths", " Algorithms "],
    "experience": [{"title": "Analyst", "company": "AE", "start": "2019-03", "end": "2018", "current": True},
                   {"title": "", "company": "", "description": "  "}],
    "links": [{"label": "Portfolio", "url": "ada.example.com/work"}],
}


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two #rrggbb colours."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


class Themes(unittest.TestCase):
    ASSETS = Path(__file__).parent.parent / "softcard/web/assets"

    def test_between_10_and_20_and_readable(self):
        self.assertTrue(10 <= len(ps.THEMES) <= 20)
        self.assertEqual(list(ps.THEMES)[:8], ["teal", "blue", "indigo", "violet", "rose", "amber", "emerald", "slate"])  # saved profiles keep theirs
        self.assertEqual(len(set(t["name"] for t in ps.THEMES.values())), len(ps.THEMES))
        for key, t in ps.THEMES.items():
            with self.subTest(key):
                self.assertGreaterEqual(contrast(t["main"], "#ffffff"), 4.5)      # links, and white text on buttons
                self.assertGreaterEqual(contrast(t["main"], t["soft"]), 4.5)      # icons and text on the light tint
                self.assertGreaterEqual(contrast(t["deep"], t["soft"]), 4.5)      # job title, skill tags
                for dark in ("#121a2d", "#111826", "#0b0f17"):                     # the dark designs
                    self.assertGreaterEqual(contrast(t["bright"], dark), 4.5)
                self.assertGreaterEqual(contrast("#0b1220", t["bright"]), 4.5)    # dark text on their buttons
                stack = "#" + "".join("%02x" % round(int(t["partner"][i:i + 2], 16) * .3 + 255 * .7) for i in (1, 3, 5))
                self.assertGreaterEqual(contrast(t["deep"], stack), 4.5)          # the Stack design's text on its background
                self.assertGreaterEqual(contrast("#3f4a5e", stack), 4.5)
                self.assertGreaterEqual(contrast(t["main"], stack), 3)            # its icons

    def test_theme_css(self):
        css = (self.ASSETS / "css/profile.css").read_text(encoding="utf-8")
        app = (self.ASSETS / "css/app.css").read_text(encoding="utf-8")
        for key, t in ps.THEMES.items():
            with self.subTest(key):
                self.assertIn(".accent-%s { --accent: %s; --accent-2: %s; --accent-ink: %s; --accent-soft: %s; --accent-line: %s; --accent-bright: %s; }"
                              % (key.ljust(9), t["main"], t["partner"], t["deep"], t["soft"], t["line"], t["bright"]), css)
                self.assertIn(".chip-%s { background: linear-gradient(135deg, %s 45%%, %s); }" % (key, t["main"], t["partner"]), app)
        self.assertEqual(len(re.findall(r"^\.accent-\w+ +\{", css, re.M)), len(ps.THEMES))
        self.assertEqual(len(re.findall(r"^\.chip-\w+ \{", app, re.M)), len(ps.THEMES))


class Infrastructure(unittest.TestCase):
    def test_caddy_passes_the_visitor_address(self):
        """Behind Cloudflare the app must still see each visitor: its limits count per address."""
        caddy = (Path(__file__).parent.parent / "infra/Caddyfile").read_text(encoding="utf-8")
        self.assertEqual(caddy.count("reverse_proxy app:8000 {"), 2)                 # the site and the admin panel
        self.assertEqual(caddy.count("header_up X-Forwarded-For {client_ip}"), 2)
        self.assertIn("client_ip_headers CF-Connecting-IP", caddy)
        ranges = re.search(r"trusted_proxies static (.+)", caddy).group(1).split()
        self.assertGreaterEqual(len(ranges), 20)
        for r in ranges:                                   # Cloudflare's own, never private or everyone
            self.assertNotRegex(r, r"^(0\.|10\.|127\.|192\.168\.|::/|fc|fd)", r)
            self.assertRegex(r, r"/\d+$")
        deploy = (Path(__file__).parent.parent / "infra/deploy.sh").read_text(encoding="utf-8")
        self.assertIn("cat /etc/caddy/Caddyfile 2>/dev/null | cmp -s - Caddyfile", deploy)   # a changed Caddyfile...
        self.assertIn("caddy validate --config /etc/caddy/Caddyfile", deploy)                 # ...is checked first...
        self.assertIn("up -d --no-deps --force-recreate caddy", deploy)                        # ...then really loaded


class ProfileSchema(unittest.TestCase):
    def test_premium_accepts_everything(self):
        d = ps.validate_profile(PROFILE, premium=True)
        self.assertEqual(d["website"], "https://ada.example.com")
        self.assertEqual(d["linkedin"], "https://www.linkedin.com/in/adalovelace")
        self.assertEqual(d["skills"], ["Maths", "Algorithms"])               # de-duplicated, trimmed
        self.assertEqual(len(d["experience"]), 1)                            # empty entry dropped
        self.assertEqual(d["experience"][0]["end"], "")                      # current -> no end
        self.assertEqual(d["about"], "Para one.\n\nPara two.")
        self.assertEqual(d["links"][0]["url"], "https://ada.example.com/work")
        self.assertEqual(d["accent"], "indigo")

    def test_basic_ignores_premium_and_keeps_previous(self):
        d = ps.validate_profile(PROFILE, premium=False)
        self.assertEqual(d["github"], "")
        self.assertEqual(d["experience"], [])
        self.assertEqual((d["accent"], d["design"]), ("teal", "basic"))
        self.assertEqual(d["linkedin"], "https://www.linkedin.com/in/adalovelace")
        previous = ps.validate_profile(PROFILE, premium=True)
        kept = ps.validate_profile(dict(PROFILE, github="someone-else", experience=[]), premium=False, previous=previous)
        self.assertEqual(kept["github"], previous["github"])
        self.assertEqual(kept["experience"], previous["experience"])

    def test_blood_group(self):
        self.assertEqual(ps.validate_profile(dict(PROFILE, blood_group="ab-"), premium=False)["blood_group"], "AB-")
        self.assertEqual(ps.validate_profile(dict(PROFILE, blood_group=""), premium=False)["blood_group"], "")
        with self.assertRaises(ValidationError) as ctx:
            ps.validate_profile(dict(PROFILE, blood_group="C+"), premium=False)
        self.assertEqual(ctx.exception.field, "blood_group")

    def test_chat_apps(self):
        def check(key, value):
            return ps.validate_profile(dict(PROFILE, **{key: value}), premium=True)[key]
        for value in ("+880 1712-345678", "+88 01712 345678", "008801712345678", "https://wa.me/8801712345678", "wa.me/+8801712345678?text=hi",
                      "https://api.whatsapp.com/send?lang=en&phone=8801712345678&text=x"):
            self.assertEqual(check("whatsapp", value), "+8801712345678", value)
        for value in ("ada_l", "@ada_l", "https://t.me/ada_l", "t.me/ada_l?start=1", "telegram.me/ada_l/"):
            self.assertEqual(check("telegram", value), "ada_l", value)
        self.assertEqual((check("whatsapp", " "), check("telegram", "")), ("", ""))
        for key, value in (("whatsapp", "01712345678"), ("whatsapp", "8801712345678"), ("whatsapp", "+01712345678"), ("whatsapp", "+880 17"),
                           ("whatsapp", "ada"), ("whatsapp", "https://evil.example/wa.me/8801712345678"), ("whatsapp", "javascript:alert(1)"),
                           ("whatsapp", "+" + "1" * 16), ("telegram", "+8801712345678"), ("telegram", "a b"), ("telegram", "abc"),
                           ("telegram", "https://evil.example/ada_l")):
            with self.assertRaises(ValidationError, msg=value) as ctx:
                check(key, value)
            self.assertEqual(ctx.exception.field, key)
        d = ps.validate_profile(dict(PROFILE, whatsapp="+8801712345678", telegram="ada_l"), premium=True)
        view = ps.present(ps.visible_profile(d, premium=True))
        self.assertEqual([(c["label"], c["value"], c["href"]) for c in ps.chats(d)],
                         [("WhatsApp", "+8801712345678", "https://wa.me/8801712345678"), ("Telegram", "@ada_l", "https://t.me/ada_l")])
        self.assertEqual([c["label"] for c in view["contacts"]], ["Mobile", "WhatsApp", "Telegram", "Email", "Website"])
        text = ps.profile_vcard(d, None, "https://softcard.online/p/abcdefgh")
        for line in ("URL:https://wa.me/8801712345678", "X-ABLabel:WhatsApp", "URL:https://t.me/ada_l", "X-ABLabel:Telegram"):
            self.assertIn(line, text)
        # Basic: WhatsApp only. A profile saved before these fields existed still opens.
        self.assertEqual([c["label"] for c in ps.present(ps.visible_profile(d, premium=False))["quick"]], ["Call", "WhatsApp", "Email"])
        self.assertEqual([c["label"] for c in view["quick"]], ["Call", "WhatsApp", "Telegram"])
        self.assertTrue(view["phone_href"].startswith("tel:+"))  # the Android save sheet needs it
        self.assertEqual(ps.present(dict(ps.visible_profile(d, premium=True), phone=""))["phone_href"], "")
        old = {k: v for k, v in d.items() if k not in ps.CHAT_FIELDS}
        self.assertEqual([c["label"] for c in ps.present(ps.visible_profile(old, premium=True))["quick"]], ["Call", "Email", "Website"])

    def test_visible_profile_hides_premium_for_basic(self):
        d = ps.validate_profile(PROFILE, premium=True)
        shown = ps.visible_profile(d, premium=False)
        self.assertEqual(shown["experience"], [])
        self.assertEqual(shown["pronouns"], "")
        self.assertEqual(shown["accent"], "teal")
        self.assertEqual(shown["name"], "Ada Lovelace")

    def test_errors_carry_field_paths(self):
        cases = [
            ({"name": ""}, "name"),
            ({"email": "bad@"}, "email"),
            ({"accent": "neon"}, "accent"),
            ({"design": "neon"}, "design"),
            ({"design": ["pop"]}, "design"),
            ({"profession": "astronaut"}, "profession"),
            ({"profession": ["legal"]}, "profession"),
            ({"experience": [{"title": "x", "company": ""}]}, "experience.0.company"),
            ({"experience": [{"title": "x", "company": "y", "start": "2020", "end": "2019"}]}, "experience.0.end"),
            ({"experience": [{"title": "x", "company": "y", "start": "13/2020"}]}, "experience.0.start"),
            ({"education": [{"school": "S", "start": "1850"}]}, "education.0.start"),
            ({"languages": [{"name": "English", "level": "Godlike"}]}, "languages.0.level"),
            ({"links": [{"label": "x", "url": ""}]}, "links.0.url"),
            ({"skills": ["x" * 41]}, "skills"),
            ({"experience": [{"title": "t", "company": "c"}] * 21}, "experience"),
        ]
        for override, field in cases:
            with self.assertRaises(ValidationError, msg=override) as ctx:
                ps.validate_profile(dict(PROFILE, **override), premium=True)
            self.assertEqual(ctx.exception.field, field, override)

    def test_present_and_vcard(self):
        d = ps.visible_profile(ps.validate_profile(PROFILE, premium=True), premium=True)
        view = ps.present(d)
        self.assertEqual(view["experience"][0]["period"], "Mar 2019 – Present")
        self.assertEqual(view["location"], "London, United Kingdom")
        self.assertEqual(view["initials"], "AL")
        text = ps.profile_vcard(d, None, "https://softcard.online/p/abcdefgh")
        self.assertIn("FN:Ada Lovelace", text)
        self.assertIn("NOTE:First programmer.", text)
        self.assertIn("URL:https://ada.example.com", text)
        self.assertNotIn("softcard.online/p/", text)
        self.assertIn("X-ABLabel:Portfolio", text)
        self.assertIn("UID:urn:uuid:", text)
        self.assertNotIn("PHOTO", text)


# ---------------------------------------------------------------------------- HTTP

TEST_DB = os.environ.get("TEST_DATABASE_URL", "")


@unittest.skipUnless(TEST_DB, "set TEST_DATABASE_URL to run the HTTP tests")
class HttpTestCase(unittest.TestCase):
    """Each test gets an empty database (the public schema is recreated)."""

    @classmethod
    def setUpClass(cls):
        import psycopg
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")

    def setUp(self):
        import psycopg
        with psycopg.connect(TEST_DB, autocommit=True) as conn:
            exists = conn.execute("SELECT to_regclass('public.users') IS NOT NULL").fetchone()[0]
            if exists:
                conn.execute("TRUNCATE users, admins, paddle_events, sponsors, jobs, mailings, alive_job_misses RESTART IDENTITY CASCADE")
        self.tmp = tempfile.mkdtemp()
        self.app = self.make_app()
        self.client = self.app.test_client()

    def make_app(self, **config):
        base = {"DATA_DIR": self.tmp, "PUBLIC_BASE_URL": "https://softcard.online", "TRUST_PROXY": False,
                "TESTING": True, "SECRET_KEY": "test-secret", "DATABASE_URL": TEST_DB, "SMTP_HOST": "",
                "GOOGLE_CLIENT_ID": "test-client.apps.googleusercontent.com", "GOOGLE_CLIENT_SECRET": "test-secret"}
        base.update(config)
        app = create_app(base)
        self.addCleanup(app.extensions["softcard.db"].close)
        return app

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def register(self, client=None, email="ada@example.com", password="correct horse battery", verify=True):
        """Register; unless verify=False, also confirm the email with the code from the outbox."""
        client = client or self.client
        r = client.post("/api/auth/register", json={"email": email, "password": password, "accept_terms": True})
        if verify and r.status_code == 201:
            v = client.post("/api/auth/verify", json={"code": self.code_for(email)})
            assert v.status_code == 200, v.json
        return r

    @property
    def outbox(self):
        return self.app.extensions["softcard.mailer"].outbox

    def last_email(self, to, kind=None):
        """The newest email to `to` (optionally of one type: matched on the subject)."""
        from softcard.mailer import EMAILS
        for msg in reversed(self.outbox):
            if msg["To"] == to.strip().lower() and (
                    kind is None or msg["Subject"] == EMAILS[kind].subject.format(code=msg["Subject"][:6])):
                return msg
        return None

    def code_for(self, email):
        return re.match(r"(\d{6}) is your", self.last_email(email, "verify_email")["Subject"]).group(1)

    def link_token(self, email):
        body = self.last_email(email).get_body(("plain",)).get_content()
        return re.search(r"/reset-password\?token=([A-Za-z0-9_%-]+)", body).group(1)

    def set_plan(self, email, plan):
        from softcard import repo
        repo.set_plan_by_email(self.app.extensions["softcard.db"], email, plan)

    def create_profile(self, client=None, **data):
        body = {"label": "Work", "data": dict(PROFILE, **data), "photo": jpeg_b64()}
        return (client or self.client).post("/api/profiles", json=body)


class PagesTests(HttpTestCase):
    def test_public_pages_and_health(self):
        for path in ("/", "/qr", "/login", "/register"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        health = self.client.get("/healthz").json
        self.assertEqual((health["status"], health["database"]), ("ok", True))
        self.assertEqual(self.client.get("/assets/js/editor.js").status_code, 200)

    def test_landing_page(self):
        html = self.client.get("/").data.decode()
        for part in ('id="everything"', 'id="contacts"', 'Free for your newest 10 contacts', 'id="designs"', 'id="cards"', 'id="events"',
                     '3 free credits</strong> for any feature', 'id="invitations"', 'No Softcard branding, on any plan', 'id="features"', 'id="how"', 'id="paths"',
                     'id="pricing"', 'id="faq"', "What is a live invitation?", 'id="animated"', 'href="/sample"',
                     "What is an Animated Profile?", "An Animated Profile: a 3D character introduces you"):
            self.assertIn(part, html)
        for i, step in enumerate(("Create your profile", "Share it by QR code", "Customize as you need", "Scan the QR, the profile opens",
                     "Save the contact, get theirs", "Cards, signatures and more"), 1):    # the cover tells the profile story
            self.assertIn(f'">{step}</strong>', html)                                # the title shown in the animation
            self.assertIn(f'aria-label="Step {i}: {step}"', html)                    # and its bar, which jumps to it
        for made_up in ("Sara Rahman", "Northwind", "Ismail Hossain"):                # placeholders, not made-up people
            self.assertNotIn(made_up, html)
        self.assertIn("choose from 10 more", html)
        self.assertIn("10 more, including these", html)
        self.assertIn('data-qr="https://softcard.online/"', html)          # the examples lead to a page that exists
        self.assertNotIn("/p/demo2026", html)
        for path in set(re.findall(r'src="(/assets/[^"]+)"', html)):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_legal_pages_and_footer(self):
        for path in ("/privacy", "/terms"):
            html = self.client.get(path).get_data(as_text=True)
            self.assertIn("support@softcard.online", html, path)
            self.assertIn("xitoss", html, path)
        footer = self.client.get("/").get_data(as_text=True)
        for text in ('href="/privacy"', 'href="/terms"', "a product of", "mailto:support@softcard.online"):
            self.assertIn(text, footer)
        self.assertIn('id="accept_terms"', self.client.get("/register").get_data(as_text=True))

    def test_terms_acceptance_recorded(self):
        from softcard import repo
        self.register()
        user = self.app.extensions["softcard.db"].one(
            "SELECT terms_accepted_at FROM users WHERE email = %s", ("ada@example.com",))
        self.assertIsNotNone(user["terms_accepted_at"])
        self.assertFalse(repo.is_email_blocked(self.app.extensions["softcard.db"], "ada@example.com"))

    def test_brand_assets(self):
        html = self.client.get("/").get_data(as_text=True)
        for path in ("/assets/images/brand/logo-light.svg", "/assets/images/favicon.svg", "/site.webmanifest"):
            self.assertIn(path, html)
        for path in ("/favicon.ico", "/assets/images/brand/logo-light.svg", "/assets/images/apple-touch-icon.png"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        manifest = self.client.get("/site.webmanifest")
        self.assertEqual(manifest.mimetype, "application/manifest+json")
        self.assertEqual(manifest.json["name"], "Softcard")
        for icon in manifest.json["icons"]:
            self.assertEqual(self.client.get(icon["src"]).status_code, 200, icon["src"])

    def test_static_qr_page(self):
        r = self.client.get("/vcard")
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers["Location"].endswith("/qr/vcard"))
        html = self.client.get("/qr").get_data(as_text=True)
        for t in ("url", "text", "email", "phone", "sms", "whatsapp", "vcard", "mecard", "location", "facebook", "twitter",
                  "youtube", "wifi", "event", "bitcoin"):
            self.assertIn('data-type="%s"' % t, html, t)
            self.assertIn('data-panel="%s"' % t, html, t)
        self.assertIn("qrd-locked", html)                  # design is Premium only
        self.assertIn('href="/qr"', html)                  # in the navigation
        self.assertNotIn("monkey", html.lower())
        self.register()
        self.assertIn("qrd-locked", self.client.get("/qr").get_data(as_text=True))
        self.set_plan("ada@example.com", "premium")
        html = self.client.get("/qr").get_data(as_text=True)
        self.assertNotIn("qrd-locked", html)
        self.assertIn('"premium": true', html)

    def test_every_qr_type_has_its_own_page(self):
        from softcard.qr_types import OVERVIEW, QR_TYPES
        seen = {}
        for t in QR_TYPES:
            r = self.client.get("/qr/" + t["slug"])
            self.assertEqual(r.status_code, 200, t["slug"])
            html = r.get_data(as_text=True)
            self.assertIn('<link rel="canonical" href="https://softcard.online/qr/%s">' % t["slug"], html)
            self.assertIn('<section data-panel="%s" class="stack">' % t["key"], html)          # only this form is open
            self.assertEqual(len(re.findall(r'<section data-panel="\w+" class="stack">', html)), 1)
            self.assertEqual(re.findall(r'data-type="(\w+)" aria-current', html), [t["key"]])
            self.assertNotIn("&amp;amp;", html)
        for t in QR_TYPES + (OVERVIEW,):
            self.assertLessEqual(len(t["title"] + " · Softcard"), 70, t["title"])
            self.assertLessEqual(len(t["description"]), 165, t["description"])
            for part in ("title", "h1", "description", "intro", "about") + tuple("uses tips questions".split()):
                for text in ([t[part]] if isinstance(t[part], str) else t[part]):
                    self.assertNotIn(text, seen, part)                                         # never the same text twice
                    seen[text] = t["slug"]
        self.assertEqual(self.client.get("/qr/nothing").status_code, 404)

    def test_link_previews(self):
        for path, picture in (("/", "home"), ("/qr", "qr"), ("/qr/wifi", "qr"), ("/register", "home"), ("/privacy", "home")):
            html = self.client.get(path + "?utm_source=x").get_data(as_text=True)
            self.assertIn('<link rel="canonical" href="https://softcard.online%s">' % path, html)
            # the picture's address carries its version, so chat apps fetch it again when it changes
            self.assertRegex(html, r'<meta property="og:image" content="https://softcard\.online/assets/images/previews/%s\.jpg\?v=[0-9a-f]{12}">' % picture)
            title = re.search(r"<title>(.*?)</title>", html).group(1)
            self.assertIn('<meta property="og:title" content="%s">' % title, html)
            self.assertNotIn("noindex", html)
            with Image.open(io.BytesIO(self.client.get("/assets/images/previews/%s.jpg" % picture).data)) as img:
                self.assertEqual(img.size, (1200, 630))
        self.register()
        for path in ("/forgot-password", "/dashboard", "/account"):
            html = self.client.get(path, follow_redirects=True).get_data(as_text=True)
            self.assertIn('<meta name="robots" content="noindex">', html, path)
            self.assertNotIn("canonical", html, path)

    def test_private_pages_redirect_to_login(self):
        for path in ("/dashboard", "/dashboard/new", "/account"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 302, path)
            self.assertIn("/login?next=", r.headers["Location"])
        self.assertEqual(self.client.post("/api/profiles", json={}).status_code, 401)

    def test_unknown_profile_is_404(self):
        for path in ("/p/abcdefgh", "/p/abcdefgh.vcf", "/p/abcdefgh/contact.vcf", "/p/abcdefgh/photo.jpg", "/p/../x", "/p/ABC"):
            self.assertEqual(self.client.get(path).status_code, 404, path)


class CacheTests(HttpTestCase):
    """What browsers and Cloudflare may keep (docs/cloudflare-setup.md)."""
    LONG, PRIVATE, PAGE = "public, max-age=31536000, immutable", "private, no-store", "private, no-cache"

    def versioned_asset(self, html):
        return re.search(r'src="(/assets/[^"]+\?v=[0-9a-f]{12})"', html).group(1)

    def test_anonymous_visitor(self):
        first = self.client.get("/")                                    # the first page only remembers where they came from
        self.assertIn("qrc_from=", first.headers["Set-Cookie"])
        self.assertNotIn("session", first.headers["Set-Cookie"])
        self.assertEqual(first.headers["Cache-Control"], self.PRIVATE)
        home = self.client.get("/")
        self.assertEqual(home.headers["Cache-Control"], self.PAGE)
        self.assertNotIn("Set-Cookie", home.headers)
        asset = self.client.get(self.versioned_asset(home.data.decode()))
        self.assertEqual((asset.status_code, asset.headers["Cache-Control"]), (200, self.LONG))
        self.assertEqual(self.client.get("/assets/js/editor.js").headers["Cache-Control"], "public, max-age=3600")
        for path in ("/login", "/register", "/forgot-password", "/api/account/plan"):
            self.assertEqual(self.client.get(path).headers["Cache-Control"], self.PRIVATE, path)

    def test_signed_in_visitor(self):
        self.register()
        made = self.create_profile().json
        slug = made["slug"]
        for path in ("/", "/dashboard", "/account", "/p/" + slug):
            r = self.client.get(path)
            self.assertIn("Set-Cookie", r.headers, path)                    # the session is refreshed
            self.assertEqual(r.headers["Cache-Control"], self.PRIVATE, path)
        home = self.client.get("/").data.decode()
        photo = self.client.get(made["photo"])
        for r in (self.client.get(self.versioned_asset(home)), photo):
            self.assertEqual(r.headers["Cache-Control"], self.LONG)
            self.assertNotIn("Set-Cookie", r.headers)                       # a shared copy carries nobody's session
            self.assertNotIn("Cookie", r.headers.get("Vary", ""))

    def test_profile_is_counted_on_every_visit(self):
        self.register()
        slug = self.create_profile().json["slug"]
        anon = self.app.test_client()
        anon.get("/p/" + slug, base_url="http://10.0.0.5")              # the first visit sets only the source cookie (no-store)
        page = anon.get("/p/" + slug, base_url="http://10.0.0.5")       # also when reached by the server address
        self.assertEqual(page.headers["Cache-Control"], self.PAGE)
        self.assertNotIn("Set-Cookie", page.headers)
        self.assertIn("https://softcard.online/p/" + slug, page.data.decode())
        self.assertNotIn("10.0.0.5", page.data.decode())
        for path in ("/p/%s/contact.vcf" % slug, "/p/%s.vcf" % slug):
            r = anon.get(path)
            self.assertEqual((r.status_code, r.headers["Cache-Control"]), (200, self.PAGE), path)

    def test_admin_panel(self):
        admin = "https://admin.softcard.online"
        login = self.client.get(admin + "/login")
        self.assertEqual(login.headers["Cache-Control"], self.PRIVATE)
        asset = self.client.get(admin + self.versioned_asset(login.data.decode()))
        self.assertEqual((asset.status_code, asset.headers["Cache-Control"]), (200, self.LONG))
        self.assertNotIn("Set-Cookie", asset.headers)


class AuthTests(HttpTestCase):
    def test_register_login_logout(self):
        r = self.register(email="  Ada@Example.COM ")
        self.assertEqual(r.status_code, 201, r.json)
        cookie = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(self.register().status_code, 409)              # same email, any case
        self.client.post("/api/auth/logout", json={})
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

        bad = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "wrong password"})
        self.assertEqual(bad.status_code, 401)
        unknown = self.client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "whatever1"})
        self.assertEqual(unknown.json["error"], bad.json["error"])      # no account enumeration
        ok = self.client.post("/api/auth/login", json={"email": "ADA@example.com", "password": "correct horse battery",
                                                       "next": "//evil.example"})
        self.assertEqual(ok.json["redirect"], "/dashboard")             # open redirect refused

    def test_registration_validation(self):
        for body, field in (({"email": "nope", "password": "longenough", "accept_terms": True}, "email"),
                            ({"email": "a@b.co", "password": "short", "accept_terms": True}, "password"),
                            ({"email": "abc@example.com", "password": "abc@example.com", "accept_terms": True}, "password"),
                            ({"email": "abc@example.com", "password": "long enough pw"}, "accept_terms"),
                            ({"email": "abc@example.com", "password": "long enough pw", "accept_terms": "yes"},
                             "accept_terms")):
            r = self.client.post("/api/auth/register", json=body)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), body)

    def test_password_change_logs_out_other_sessions(self):
        self.register()
        other = self.app.test_client()
        other.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(other.get("/dashboard").status_code, 200)
        r = self.client.post("/api/account/password", json={"current_password": "correct horse battery",
                                                            "new_password": "an even better phrase"})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)   # this device stays logged in
        self.assertEqual(other.get("/dashboard").status_code, 302)         # the other one is logged out

    def test_delete_account(self):
        self.register()
        slug = self.create_profile().json["slug"]
        self.assertEqual(self.client.delete("/api/account", json={"password": "wrong"}).status_code, 400)
        self.assertEqual(self.client.delete("/api/account", json={"password": "correct horse battery"}).status_code, 200)
        self.assertEqual(self.client.get("/p/" + slug).status_code, 404)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_csrf_guard(self):
        self.register()
        self.assertEqual(self.client.post("/api/profiles", data="label=x").status_code, 415)
        r = self.client.post("/api/profiles", json={}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)

    def test_login_rate_limit(self):
        app = self.make_app(LOGIN_RATE_PER_15MIN=2)
        client = app.test_client()
        codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope"}).status_code
                 for _ in range(3)]
        self.assertEqual(codes, [401, 401, 429])


class EmailAuthTests(HttpTestCase):
    """Email verification, password reset, Google sign-in and the emails they send."""

    def db(self):
        return self.app.extensions["softcard.db"]

    def user(self, email="ada@example.com"):
        from softcard import repo
        return repo.get_user_by_email(self.db(), email)

    def age_tokens(self, seconds=120):
        self.db().run("UPDATE email_tokens SET created_at = created_at - make_interval(secs => %s)", (seconds,))

    def google_login(self, client=None, sub="g-123", email="ada@example.com", verified=True, follow_state=True):
        """Run the Google flow with Google's answer faked."""
        from urllib.parse import parse_qs, urlsplit
        from softcard import google
        client = client or self.client
        r = client.get("/auth/google")
        self.assertEqual(r.status_code, 302)
        query = parse_qs(urlsplit(r.headers["Location"]).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["redirect_uri"], ["https://softcard.online/auth/google/callback"])

        def fake_fetch(code, flow, client_id, secret, redirect_uri):
            claims = {"iss": "https://accounts.google.com", "aud": client_id, "exp": 9999999999, "sub": sub,
                      "email": email, "email_verified": verified, "nonce": flow["nonce"], "name": "Ada L"}
            return google.verify_claims(claims, client_id, flow["nonce"])

        original = google.fetch_identity
        google.fetch_identity = fake_fetch
        try:
            state = query["state"][0] if follow_state else "forged"
            return client.get("/auth/google/callback?code=abc&state=" + state)
        finally:
            google.fetch_identity = original

    # ------------------------------------------------------------ verify

    def test_verification_required(self):
        r = self.register(verify=False)
        self.assertEqual((r.status_code, r.json["redirect"]), (201, "/verify-email"))
        self.assertTrue(self.client.get("/dashboard").headers["Location"].endswith("/verify-email"))
        blocked = self.create_profile()
        self.assertEqual((blocked.status_code, blocked.json["redirect"]), (403, "/verify-email"))
        page = self.client.get("/verify-email").get_data(as_text=True)
        self.assertIn("ada@example.com", page)

        msg = self.last_email("ada@example.com", "verify_email")
        code = self.code_for("ada@example.com")
        self.assertIn(code, msg.get_body(("plain",)).get_content())
        self.assertIn(code, msg.get_body(("html",)).get_content())
        self.assertEqual(msg["Reply-To"], "support@softcard.online")

        wrong = "000000" if code != "000000" else "111111"
        r = self.client.post("/api/auth/verify", json={"code": wrong})
        self.assertEqual((r.status_code, r.json["field"]), (400, "code"))
        self.assertIn("4 attempts left", r.json["error"])
        r = self.client.post("/api/auth/verify", json={"code": code[:3] + " " + code[3:]})   # spaces are fine
        self.assertEqual(r.json["redirect"], "/dashboard")
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/verify-email").status_code, 302)
        self.assertIsNotNone(self.user()["email_verified_at"])

    def test_wrong_codes_and_resend(self):
        self.register(verify=False)
        code = self.code_for("ada@example.com")
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.client.post("/api/auth/verify", json={"code": wrong})
        r = self.client.post("/api/auth/verify", json={"code": code})    # locked after 5 wrong codes
        self.assertIn("Send a new", r.json["error"])
        self.assertEqual(self.client.post("/api/auth/verify/resend", json={}).status_code, 429)   # wait a minute
        self.age_tokens()
        self.assertEqual(self.client.post("/api/auth/verify/resend", json={}).status_code, 200)
        new_code = self.code_for("ada@example.com")
        self.assertEqual(self.client.post("/api/auth/verify", json={"code": new_code}).status_code, 200)

    def test_email_failure_is_shown(self):
        mailer = self.app.extensions["softcard.mailer"]
        working = mailer.send
        mailer.send = lambda *args, **kwargs: False                    # the mail server refuses
        r = self.register(verify=False)
        self.assertEqual(r.status_code, 201)                            # the account exists anyway
        page = self.client.get("/verify-email").get_data(as_text=True)
        self.assertIn("couldn't send the code", page)
        self.assertNotIn('id="verify-form"', page)
        self.assertIn('data-wait="0"', page)                           # may retry at once
        self.assertEqual(self.client.post("/api/auth/verify/resend", json={}).status_code, 503)
        mailer.send = working                                           # the mail server is back
        self.assertEqual(self.client.post("/api/auth/verify/resend", json={}).status_code, 200)
        page = self.client.get("/verify-email").get_data(as_text=True)
        self.assertIn('id="send-warning" role="alert" hidden', page)
        self.assertEqual(self.client.post("/api/auth/verify",
                                          json={"code": self.code_for("ada@example.com")}).status_code, 200)

    def test_expired_code(self):
        self.register(verify=False)
        self.db().run("UPDATE email_tokens SET expires_at = now() - interval '1 second'")
        r = self.client.post("/api/auth/verify", json={"code": self.code_for("ada@example.com")})
        self.assertIn("expired", r.json["error"])

    def test_unverified_email_can_be_registered_again(self):
        self.register(verify=False, password="squatter password")
        owner = self.app.test_client()
        self.assertEqual(self.register(owner, password="owner password 1").status_code, 201)
        self.assertEqual(self.client.get("/verify-email").status_code, 302)        # first session ended
        bad = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "squatter password"})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.register(self.app.test_client()).status_code, 409)   # verified now: taken

    def test_login_before_verifying(self):
        self.register(verify=False)
        self.client.post("/api/auth/logout", json={})
        r = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(r.json["redirect"], "/verify-email")
        # An unverified account can still delete itself.
        self.assertEqual(self.client.delete("/api/account", json={"password": "correct horse battery"}).status_code, 200)

    # ------------------------------------------------------------- reset

    def test_forgot_and_reset_password(self):
        self.register()
        other = self.app.test_client()
        other.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        before = len(self.outbox)
        self.assertEqual(self.client.post("/api/auth/forgot", json={"email": "nobody@example.com"}).json, {"ok": True})
        self.assertEqual(len(self.outbox), before)                     # unknown email: same answer, no email
        self.assertEqual(self.client.post("/api/auth/forgot", json={"email": "ADA@example.com"}).json, {"ok": True})
        msg = self.last_email("ada@example.com", "password_reset")
        self.assertIsNotNone(msg)
        token = self.link_token("ada@example.com")

        page = self.client.get("/reset-password?token=" + token)
        self.assertIn("Choose a new password", page.get_data(as_text=True))
        self.assertEqual(page.headers["Referrer-Policy"], "no-referrer")
        self.assertIn("This link has expired", self.client.get("/reset-password?token=x" * 3).get_data(as_text=True))

        anon = self.app.test_client()
        r = anon.post("/api/auth/reset", json={"token": token, "password": "brand new password"})
        self.assertEqual(r.json["redirect"], "/dashboard")
        self.assertEqual(anon.get("/dashboard").status_code, 200)        # logged in
        self.assertEqual(other.get("/dashboard").status_code, 302)       # other sessions ended
        self.assertIsNotNone(self.last_email("ada@example.com", "password_changed"))
        again = anon.post("/api/auth/reset", json={"token": token, "password": "another password"})
        self.assertEqual(again.status_code, 400)                          # single use
        old = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(old.status_code, 401)

    def test_reset_link_cooldown(self):
        self.register()
        self.client.post("/api/auth/forgot", json={"email": "ada@example.com"})
        count = len(self.outbox)
        self.client.post("/api/auth/forgot", json={"email": "ada@example.com"})
        self.assertEqual(len(self.outbox), count)                        # at most one link a minute

    def test_change_password_sends_notice(self):
        self.register()
        r = self.client.post("/api/account/password", json={"current_password": "correct horse battery",
                                                            "new_password": "an even better one"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("was changed", self.last_email("ada@example.com", "password_changed")
                      .get_body(("plain",)).get_content())

    # ------------------------------------------------ change the email address

    PASSWORD = "correct horse battery"

    def ask_change(self, email="new@example.com", client=None, password=PASSWORD):
        return (client or self.client).post("/api/account/email", json={"email": email, "password": password})

    def confirm_change(self, email="new@example.com", client=None):
        code = re.match(r"(\d{6}) is your", self.last_email(email, "email_change")["Subject"]).group(1)
        return (client or self.client).post("/api/account/email/confirm", json={"code": code})

    def undo_token(self, email="ada@example.com"):
        body = self.last_email(email, "email_changed").get_body(("plain",)).get_content()
        return re.search(r"https://softcard\.online/restore-email\?token=([A-Za-z0-9_%-]+)", body).group(1)

    def sign_in(self, email, password=PASSWORD):
        client = self.app.test_client()
        return client, client.post("/api/auth/login", json={"email": email, "password": password}).status_code

    def test_change_email(self):
        self.register()
        other, _ = self.sign_in("ada@example.com")
        self.client.post("/api/auth/forgot", json={"email": "ada@example.com"})
        reset = self.link_token("ada@example.com")
        self.assertEqual(self.ask_change(" NEW@Example.com ").json, {"ok": True, "email": "new@example.com"})
        self.assertIn("new@example.com", self.client.get("/account").get_data(as_text=True))      # can be continued
        self.assertEqual(self.user()["email"], "ada@example.com")                                 # nothing changed yet
        self.assertEqual(self.confirm_change().json, {"ok": True, "email": "new@example.com", "receipts": True})
        self.assertEqual(self.client.get("/dashboard").status_code, 200)                          # this device stays logged in
        self.assertEqual(other.get("/dashboard").status_code, 302)
        self.assertEqual([self.sign_in(e)[1] for e in ("new@example.com", "ada@example.com")], [200, 401])
        self.assertIn("This link has expired", self.client.get("/reset-password?token=" + reset).get_data(as_text=True))
        self.assertEqual(self.confirm_change().status_code, 400)                                  # the code works once
        self.assertIn("new@example.com", self.last_email("ada@example.com", "email_changed").get_body(("plain",)).get_content())
        # The old address is free again.
        self.assertEqual(self.register(self.app.test_client()).status_code, 201)

    def test_change_email_refused(self):
        from softcard import repo
        self.register()
        self.register(self.app.test_client(), "bob@example.com")
        repo.block_email(self.db(), "bad@example.com", "spam", None)
        for email, password, status, field in (
                ("new@example.com", "wrong password", 400, "email_password"), ("new@example.com", None, 400, "email_password"),
                ("nonsense", self.PASSWORD, 400, "new_email"), ("ADA@example.com", self.PASSWORD, 400, "new_email"),
                ("bob@example.com", self.PASSWORD, 409, "new_email"), ("bad@example.com", self.PASSWORD, 409, "new_email")):
            r = self.ask_change(email, password=password)
            self.assertEqual((r.status_code, r.json["field"]), (status, field), email)
        self.assertIsNone(self.last_email("new@example.com"))
        anon = self.app.test_client()
        self.assertEqual((self.ask_change(client=anon).status_code, self.ask_change(client=anon).status_code), (401, 401))
        # One code a minute, five guesses, and a code is only good for its own address.
        self.ask_change("first@example.com")
        self.assertEqual(self.ask_change().status_code, 429)
        self.age_tokens()
        self.ask_change()
        code = re.match(r"(\d{6})", self.last_email("new@example.com")["Subject"]).group(1)
        wrong = "%06d" % ((int(code) + 1) % 1000000)
        for left in ("4 attempts", "3 attempts", "2 attempts", "1 attempt", "new code"):
            r = self.client.post("/api/account/email/confirm", json={"code": wrong})
            self.assertEqual(r.json["field"], "email_code")
            self.assertIn(left, r.json["error"])
        self.assertEqual(self.confirm_change().status_code, 400)
        # Somebody else confirms the address first.
        self.age_tokens()
        self.ask_change()
        self.register(self.app.test_client(), "new@example.com")
        self.assertEqual(self.confirm_change().status_code, 409)
        self.assertEqual(self.user()["email"], "ada@example.com")

    def test_change_email_replaces_an_unconfirmed_account(self):
        self.register()
        self.register(self.app.test_client(), "new@example.com", verify=False)
        self.ask_change()
        self.assertEqual(self.confirm_change().status_code, 200)
        self.assertEqual(self.db().one("SELECT count(*) AS n FROM users")["n"], 1)

    def test_undo_change_of_email(self):
        """Somebody who knows the password takes the account, and changes the address twice."""
        self.register()
        thief, _ = self.sign_in("ada@example.com")
        self.ask_change("thief@example.com", thief)
        self.confirm_change("thief@example.com", thief)
        token = self.undo_token()
        self.ask_change("thief2@example.com", thief)
        self.confirm_change("thief2@example.com", thief)
        # Resetting the password doesn't remove the owner's link.
        thief.post("/api/auth/forgot", json={"email": "thief2@example.com"})
        thief.post("/api/auth/reset", json={"token": self.link_token("thief2@example.com"), "password": "thief password"})
        page = self.client.get("/restore-email?token=" + token)
        self.assertIn("Bring back my old address", page.get_data(as_text=True))
        self.assertEqual((page.headers["Referrer-Policy"], page.headers["Cache-Control"]), ("no-referrer", "private, no-store"))
        self.assertIsNone(self.user())                                          # opening the link changes nothing
        owner = self.app.test_client()
        r = owner.post("/api/auth/restore-email", json={"token": token})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(thief.get("/dashboard").status_code, 302)
        self.assertEqual(self.sign_in("ada@example.com", "thief password")[1], 400)
        self.assertIn("Choose a new password", owner.get(r.json["redirect"]).get_data(as_text=True))
        self.assertNotIn("Google", owner.get(r.json["redirect"]).get_data(as_text=True).split("auth-card")[1])
        new = {"token": r.json["redirect"].split("token=")[1], "password": "the owner's new one"}
        self.assertEqual(owner.post("/api/auth/reset", json=new).status_code, 200)
        self.assertEqual(owner.get("/dashboard").status_code, 200)
        # Every link is used up, the thief's too.
        for old in (token, self.undo_token("thief@example.com")):
            self.assertEqual(owner.post("/api/auth/restore-email", json={"token": old}).status_code, 400)
            self.assertIn("This link has expired", owner.get("/restore-email?token=" + old).get_data(as_text=True))
        for bad in (None, 5, "", "x"):
            self.assertEqual(owner.post("/api/auth/restore-email", json={"token": bad}).status_code, 400)

    def test_undo_limits(self):
        self.register()
        self.ask_change()
        self.confirm_change()
        token = self.undo_token()
        self.register(self.app.test_client())                                   # the old address has a new account
        self.assertEqual(self.client.post("/api/auth/restore-email", json={"token": token}).status_code, 409)
        self.db().run("UPDATE email_tokens SET expires_at = now() - interval '2 days'")
        self.assertEqual(self.client.post("/api/auth/restore-email", json={"token": token}).status_code, 400)
        self.age_tokens()
        self.ask_change("third@example.com")
        self.assertEqual(self.db().one("SELECT count(*) AS n FROM email_tokens WHERE purpose = 'email_undo'")["n"], 0)

    def test_change_email_and_google(self):
        self.google_login()
        self.client.post("/api/auth/google/finish", json={"accept_terms": True})
        self.assertIn("Set a password first", self.client.get("/account").get_data(as_text=True))
        self.assertEqual(self.ask_change().status_code, 400)
        self.client.post("/api/account/password-link", json={})
        self.client.post("/api/auth/reset", json={"token": self.link_token("ada@example.com"), "password": self.PASSWORD})
        self.ask_change()
        self.assertEqual(self.confirm_change().status_code, 200)
        uid = self.user("new@example.com")["id"]
        self.assertIsNone(self.user("new@example.com")["google_sub"])
        # The old Google account no longer opens this account; the one of the new address does.
        r = self.google_login(self.app.test_client())
        self.assertEqual(r.headers["Location"], "/auth/google/finish")
        r = self.google_login(self.app.test_client(), sub="g-new", email="new@example.com")
        self.assertEqual(r.headers["Location"], "/dashboard")
        self.assertEqual(self.user("new@example.com")["id"], uid)

    # ------------------------------------------------------------ Google

    def test_google_sign_up(self):
        r = self.google_login()
        self.assertEqual(r.headers["Location"], "/auth/google/finish")
        self.assertIn("ada@example.com", self.client.get("/auth/google/finish").get_data(as_text=True))
        r = self.client.post("/api/auth/google/finish", json={})
        self.assertEqual((r.status_code, r.json["field"]), (400, "accept_terms"))
        r = self.client.post("/api/auth/google/finish", json={"accept_terms": True})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        user = self.user()
        self.assertEqual(user["google_sub"], "g-123")
        self.assertIsNone(user["password_hash"])
        self.assertIsNotNone(user["email_verified_at"])

        # Next time Google logs straight in.
        self.client.post("/api/auth/logout", json={})
        self.assertEqual(self.google_login().headers["Location"], "/dashboard")

        # Password login on a Google-only account points to Google.
        r = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "whatever123"})
        self.assertIn("Google", r.json["error"])

        # Forgot password: a link to set a first password.
        self.client.post("/api/auth/forgot", json={"email": "ada@example.com"})
        msg = self.last_email("ada@example.com", "password_set")
        self.assertIn("Continue with Google", msg.get_body(("plain",)).get_content())
        token = self.link_token("ada@example.com")
        self.assertIn("Set a password", self.client.get("/reset-password?token=" + token).get_data(as_text=True))
        self.client.post("/api/auth/reset", json={"token": token, "password": "now with a password"})
        self.assertIsNotNone(self.user()["password_hash"])
        self.assertEqual(self.user()["google_sub"], "g-123")
        self.assertIn("was set", self.last_email("ada@example.com", "password_changed")
                      .get_body(("plain",)).get_content())

    def test_google_links_verified_password_account(self):
        self.register()
        self.client.post("/api/auth/logout", json={})
        anon = self.app.test_client()
        self.assertEqual(self.google_login(anon).headers["Location"], "/dashboard")
        user = self.user()
        self.assertEqual(user["google_sub"], "g-123")
        self.assertIsNotNone(user["password_hash"])                      # password kept
        msg = self.last_email("ada@example.com", "google_linked")
        self.assertIn("Your password still works", msg.get_body(("plain",)).get_content())

    def test_google_takes_over_unverified_account(self):
        self.register(verify=False, password="squatter password")
        owner = self.app.test_client()
        self.assertEqual(self.google_login(owner).headers["Location"], "/dashboard")
        self.assertIsNone(self.user()["password_hash"])                  # the unproven password is gone
        self.assertEqual(self.client.get("/verify-email").status_code, 302)   # and its session
        msg = self.last_email("ada@example.com", "google_linked")
        self.assertIn("we removed the password", msg.get_body(("plain",)).get_content())

    def test_google_failures(self):
        self.assertIn("error=google", self.google_login(follow_state=False).headers["Location"])
        self.assertIn("error=google_unverified", self.google_login(verified=False).headers["Location"])
        from softcard import repo
        repo.block_email(self.db(), "bad@example.com", "", None)
        self.assertIn("error=blocked", self.google_login(email="bad@example.com", sub="g-9").headers["Location"])
        page = self.client.get("/login?error=blocked").get_data(as_text=True)
        self.assertIn("can&#39;t be used", page)
        self.register(email="other@example.com")
        self.client.post("/api/auth/logout", json={})
        self.db().run("UPDATE users SET google_sub = 'g-other'")
        self.assertIn("error=google_other", self.google_login(email="other@example.com", sub="g-new")
                      .headers["Location"])
        self.assertEqual(self.client.get("/auth/google/callback?error=access_denied").headers["Location"], "/login")

    def test_google_disabled(self):
        app = self.make_app(GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="")
        client = app.test_client()
        self.assertEqual(client.get("/auth/google").status_code, 404)
        self.assertNotIn("Continue with Google", client.get("/login").get_data(as_text=True))
        self.assertIn("Continue with Google", self.client.get("/login").get_data(as_text=True))

    def test_google_only_account_settings(self):
        self.google_login()
        self.client.post("/api/auth/google/finish", json={"accept_terms": True})
        page = self.client.get("/account").get_data(as_text=True)
        self.assertIn("Email me a link to set a password", page)
        self.assertNotIn('id="password-form"', page)
        self.assertEqual(self.client.post("/api/account/password-link", json={}).status_code, 200)
        self.assertIsNotNone(self.last_email("ada@example.com", "password_set"))
        self.assertEqual(self.client.post("/api/account/password-link", json={}).status_code, 429)
        r = self.client.delete("/api/account", json={"confirm_email": "wrong@example.com"})
        self.assertEqual(r.json["field"], "confirm_email")
        self.assertEqual(self.client.delete("/api/account", json={"confirm_email": "ADA@example.com"}).status_code, 200)

    def test_every_email_type_renders(self):
        from softcard.mailer import EMAILS
        mailer = self.app.extensions["softcard.mailer"]
        values = dict(code="123456", minutes=15, url="https://softcard.online/reset-password?token=t", when="now",
                      has_google=True, was_set=False, password_removed=False, base_url="https://softcard.online",
                      name="Sara Khan", profile="Ada Lovelace", support_email="support@softcard.online",
                      subject="News", html="<p>Text</p>", text="Text", unsubscribe_url="https://softcard.online/unsubscribe?token=t",
                      title="Product launch", people=2, total=3, place="Dhaka", online_url="", host="Ada & Co",
                      event_url="https://softcard.online/e/abcd1234", calendar_url="https://softcard.online/e/abcd1234/event.ics",
                      cancel_url="https://softcard.online/e/cancel?t=t", pass_url="https://softcard.online/e/pass?t=t", page_url="https://softcard.online/dashboard/events/abcd1234",
                      coming=True)
        with self.app.test_request_context():
            for kind in EMAILS:
                msg = mailer.build("ada@example.com", kind, values)
                self.assertTrue(msg["Subject"], kind)
                self.assertIn("Softcard", msg.get_body(("html",)).get_content(), kind)
                self.assertIn("support@softcard.online", msg.get_body(("plain",)).get_content(), kind)


class TotpCodes(unittest.TestCase):
    def test_rfc6238_vector_and_window(self):
        from softcard import twofactor as tf
        secret = base64.b32encode(b"12345678901234567890").decode()
        self.assertEqual(tf.code_at(secret, 59 // 30), "287082")          # RFC 6238, SHA1, T = 59
        self.assertEqual(tf.code_at(secret, 1111111109 // 30), "081804")
        now = 1111111109
        step = now // 30
        self.assertEqual(tf.matching_step(secret, "081804", 0, now), step)
        self.assertEqual(tf.matching_step(secret, tf.code_at(secret, step - 1), 0, now), step - 1)   # a slow clock
        self.assertIsNone(tf.matching_step(secret, tf.code_at(secret, step - 2), 0, now))
        self.assertIsNone(tf.matching_step(secret, "081804", step, now))          # already used
        self.assertIsNone(tf.matching_step(secret, "08180", 0, now))
        uri = tf.otpauth_uri(secret, "ada@example.com", "Softcard")
        self.assertTrue(uri.startswith("otpauth://totp/Softcard:ada%40example.com?secret=" + secret))

    def test_recovery_codes(self):
        from softcard import twofactor as tf
        codes = tf.new_recovery_codes()
        self.assertEqual(len(set(codes)), 10)
        self.assertTrue(all(re.fullmatch(r"[a-z2-9]{4}-[a-z2-9]{4}", c) for c in codes))
        h = tf.recovery_hash("k", codes[0])
        self.assertEqual(tf.recovery_hash("k", codes[0].upper().replace("-", " ")), h)
        self.assertNotEqual(tf.recovery_hash("other", codes[0]), h)
        state = {"totp_secret": tf.new_secret(), "totp_last_step": 0, "totp_recovery": [h]}
        self.assertEqual(tf.check(state, tf.clean_code(" " + codes[0].upper() + " "), "k"), ("recovery", h))
        self.assertEqual(tf.check(state, codes[1], "k"), ("", None))


class TwoFactorTests(HttpTestCase):
    google_login = EmailAuthTests.google_login

    def db(self):
        return self.app.extensions["softcard.db"]

    def code(self, secret, ahead=0):
        import time
        from softcard import twofactor as tf
        return tf.code_at(secret, int(time.time() // 30) + ahead)

    def switch_on(self, client=None, password="correct horse battery"):
        client = client or self.client
        r = client.post("/api/account/two-factor/start", json={"password": password})
        self.assertEqual(r.status_code, 200, r.json)
        secret = r.json["secret"].replace(" ", "")
        self.assertIn("secret=" + secret, r.json["uri"])
        r = client.post("/api/account/two-factor/enable", json={"code": self.code(secret, -1)})
        self.assertEqual(r.status_code, 200, r.json)
        return secret, r.json["codes"]

    def test_switch_on_sign_in_and_off(self):
        self.register()
        other = self.app.test_client()
        self.assertEqual(other.post("/api/auth/login", json={"email": "ada@example.com",
                                                             "password": "correct horse battery"}).status_code, 200)
        r = self.client.post("/api/account/two-factor/start", json={"password": "wrong password"})
        self.assertEqual((r.status_code, r.json["field"]), (400, "password"))
        r = self.client.post("/api/account/two-factor/start", json={"password": "correct horse battery"})
        r = self.client.post("/api/account/two-factor/enable", json={"code": "000000"})
        self.assertEqual((r.status_code, r.json["field"]), (400, "code"))
        secret, codes = self.switch_on()
        self.assertEqual(len(codes), 10)
        self.assertIn("switched on", self.last_email("ada@example.com", "two_factor").get_body(("plain",)).get_content())
        self.assertEqual(self.client.get("/dashboard").status_code, 200)          # this device stays in
        self.assertEqual(other.get("/dashboard").status_code, 302)                # the other one is out
        page = self.client.get("/account").get_data(as_text=True)
        self.assertIn("10 recovery codes left", page)
        row = self.db().one("SELECT totp_recovery::text AS r FROM users")
        self.assertNotIn(codes[0], row["r"])                                       # only hashes are kept

        # The password alone is no longer enough.
        anon = self.app.test_client()
        r = anon.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery",
                                               "next": "/profiles/new"})
        self.assertEqual(r.json["redirect"], "/login/two-factor")
        self.assertEqual(anon.get("/dashboard").status_code, 302)
        self.assertIn("Enter your code", anon.get("/login/two-factor").get_data(as_text=True))
        r = anon.post("/api/auth/two-factor", json={"code": "123456"})
        self.assertEqual((r.status_code, r.json["field"]), (400, "code"))
        r = anon.post("/api/auth/two-factor", json={"code": self.code(secret)})
        self.assertEqual((r.status_code, r.json["redirect"]), (200, "/profiles/new"))
        self.assertEqual(anon.get("/dashboard").status_code, 200)

        # The same code doesn't work twice.
        again = self.app.test_client()
        again.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(again.post("/api/auth/two-factor", json={"code": self.code(secret)}).status_code, 400)

        # A recovery code works once, and the user is told.
        r = again.post("/api/auth/two-factor", json={"code": codes[0].upper()})
        self.assertEqual(r.status_code, 200)
        body = self.last_email("ada@example.com", "two_factor").get_body(("plain",)).get_content()
        self.assertIn("A recovery code was used", body)
        self.assertIn("9 recovery codes left", body)
        third = self.app.test_client()
        third.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(third.post("/api/auth/two-factor", json={"code": codes[0]}).status_code, 400)

        # New recovery codes replace the old ones.
        r = self.client.post("/api/account/two-factor/codes", json={"password": "correct horse battery",
                                                                    "code": codes[1]})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(third.post("/api/auth/two-factor", json={"code": codes[2]}).status_code, 400)
        self.assertEqual(third.post("/api/auth/two-factor", json={"code": r.json["codes"][0]}).status_code, 200)

        # Switching off needs the password and a code.
        r = self.client.post("/api/account/two-factor/disable", json={"password": "correct horse battery",
                                                                      "code": "111111"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/account/two-factor/disable", json={"password": "correct horse battery",
                                                                      "code": self.code(secret, 1)})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertIn("switched off", self.last_email("ada@example.com", "two_factor").get_body(("plain",)).get_content())
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(third.get("/dashboard").status_code, 302)
        r = self.app.test_client().post("/api/auth/login", json={"email": "ada@example.com",
                                                                 "password": "correct horse battery"})
        self.assertEqual(r.json["redirect"], "/dashboard")

    def test_pending_sign_in_expires_and_is_limited(self):
        self.register()
        secret, _ = self.switch_on()
        anon = self.app.test_client()
        self.assertEqual(anon.post("/api/auth/two-factor", json={"code": "123456"}).status_code, 400)   # no password yet
        self.assertEqual(anon.get("/login/two-factor").headers["Location"], "/login?error=two_factor")
        anon.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        with anon.session_transaction() as s:
            s["mfa"] = dict(s["mfa"], at=s["mfa"]["at"] - 11 * 60)
        r = anon.post("/api/auth/two-factor", json={"code": self.code(secret)})
        self.assertEqual((r.status_code, r.json["redirect"]), (400, "/login?error=two_factor"))

        anon.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        for _ in range(10):
            anon.post("/api/auth/two-factor", json={"code": "000000"})
        r = anon.post("/api/auth/two-factor", json={"code": self.code(secret)})
        self.assertEqual(r.status_code, 429)                 # 10 wrong codes per account in 15 minutes

    def test_google_and_password_reset_also_ask_for_the_code(self):
        self.register()
        secret, _ = self.switch_on()
        self.db().run("UPDATE users SET google_sub = 'g-123'")
        anon = self.app.test_client()
        r = self.google_login(anon)
        self.assertEqual(r.headers["Location"], "/login/two-factor")
        self.assertEqual(anon.get("/dashboard").status_code, 302)
        self.assertEqual(anon.post("/api/auth/two-factor", json={"code": self.code(secret)}).status_code, 200)

        anon = self.app.test_client()
        anon.post("/api/auth/forgot", json={"email": "ada@example.com"})
        r = anon.post("/api/auth/reset", json={"token": self.link_token("ada@example.com"),
                                               "password": "another good password"})
        self.assertEqual(r.json["redirect"], "/login/two-factor")
        self.assertEqual(anon.get("/dashboard").status_code, 302)

    def test_google_only_account(self):
        r = self.google_login(email="grace@example.com", sub="g-9")
        self.client.post("/api/auth/google/finish", json={"accept_terms": True})
        r = self.client.post("/api/account/two-factor/start", json={})
        self.assertEqual(r.status_code, 200, r.json)
        secret = r.json["secret"].replace(" ", "")
        self.assertEqual(self.client.post("/api/account/two-factor/enable",
                                          json={"code": self.code(secret)}).status_code, 200)
        anon = self.app.test_client()
        self.assertEqual(self.google_login(anon, email="grace@example.com", sub="g-9").headers["Location"],
                         "/login/two-factor")
        r = self.client.post("/api/account/two-factor/disable", json={"code": self.code(secret, 1)})
        self.assertEqual(r.status_code, 200, r.json)

    def test_admins_switch_off_a_users_two_factor(self):
        from werkzeug.security import generate_password_hash
        from softcard import repo
        self.register()
        self.switch_on()
        repo.create_admin(self.db(), "boss@example.com", generate_password_hash("first admin password"), "editor")
        admin = self.app.test_client()
        A = AdminTests.ADMIN
        page = admin.get(A + "/login").get_data(as_text=True)
        csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        admin.post(A + "/login", data={"email": "boss@example.com", "password": "first admin password", "csrf": csrf})
        uid = self.db().one("SELECT id FROM users")["id"]
        page = admin.get(A + "/users/%d" % uid).get_data(as_text=True)
        self.assertIn("Switch off two-step sign-in", page)
        csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        r = admin.post(A + "/users/%d/two-factor" % uid, data={"csrf": csrf})
        self.assertEqual(r.status_code, 302)
        self.assertIn("by Softcard support", self.last_email("ada@example.com", "two_factor")
                      .get_body(("plain",)).get_content())
        r = self.app.test_client().post("/api/auth/login", json={"email": "ada@example.com",
                                                                 "password": "correct horse battery"})
        self.assertEqual(r.json["redirect"], "/dashboard")


class GoogleTokenTests(unittest.TestCase):
    def test_claims_checked(self):
        from softcard import google
        good = {"iss": "accounts.google.com", "aud": "cid", "exp": 9999999999, "sub": "1", "email": "A@x.com",
                "email_verified": True, "nonce": "n"}
        self.assertEqual(google.verify_claims(good, "cid", "n").email, "a@x.com")
        for change in ({"aud": "other"}, {"iss": "evil"}, {"exp": 1}, {"nonce": "x"}, {"email": None}):
            with self.assertRaises(google.GoogleError, msg=change):
                google.verify_claims(dict(good, **change), "cid", "n")
        with self.assertRaises(google.UnverifiedEmail):
            google.verify_claims(dict(good, email_verified=False), "cid", "n")


def png_data_url(size=(600, 300), fmt="PNG"):
    import base64
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGBA" if fmt == "PNG" else "RGB", size, (20, 120, 200, 255)).save(out, fmt)
    mime = {"PNG": "png", "JPEG": "jpeg"}[fmt]
    return "data:image/%s;base64,%s" % (mime, base64.b64encode(out.getvalue()).decode())


class QrDesignValidation(unittest.TestCase):
    def test_defaults_are_dropped_and_values_checked(self):
        from softcard.qr_design import validate_design
        self.assertEqual(validate_design({}), {})
        self.assertEqual(validate_design({"fg": "#000000", "body": "square", "logo_size": "m"}), {})
        d = validate_design({"fg": "#1E40AF", "eye": "#be123c", "bg": "#fffbeb", "body": "dots", "frame": "leaf",
                             "ball": "circle", "logo_size": "l", "extra": "ignored"})
        self.assertEqual(d, {"fg": "#1e40af", "eye": "#be123c", "bg": "#fffbeb", "body": "dots", "frame": "leaf",
                             "ball": "circle", "logo_size": "l"})
        for bad in ({"fg": "red"}, {"bg": "#fff"}, {"body": "star"}, {"frame": "<svg>"}, {"logo_size": "xl"},
                    {"logo": "data:image/svg+xml;base64,PHN2Zz4="}, {"logo": "data:image/png;base64,bm90IGFuIGltYWdl"},
                    {"logo": 5}, []):
            with self.assertRaises(ValidationError, msg=repr(bad)):
                validate_design(bad)

    def test_logo_is_reencoded_as_small_png(self):
        import base64
        import io
        from PIL import Image
        from softcard.qr_design import validate_design
        for fmt in ("PNG", "JPEG"):
            logo = validate_design({"logo": png_data_url(fmt=fmt)})["logo"]
            self.assertTrue(logo.startswith("data:image/png;base64,"))
            with Image.open(io.BytesIO(base64.b64decode(logo.split(",", 1)[1]))) as img:
                self.assertEqual((img.format, img.size), ("PNG", (256, 128)))


class ProfileTests(HttpTestCase):
    def setUp(self):
        super().setUp()
        self.register()

    def test_save_contact(self):
        slug = self.create_profile(name='Ada "A" Lovelace', org="Engines; Ltd, \\ Co", bio="One\nTwo").json["slug"]
        anon = self.app.test_client()
        r = anon.get("/p/%s/contact.vcf" % slug)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["Content-Type"], "text/vcard; charset=utf-8")
        self.assertEqual(r.headers["Content-Disposition"], 'inline; filename="%s.vcf"' % slug)
        text = r.data.decode()
        self.assertTrue(text.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\n"))
        self.assertNotIn("\n", text.replace("\r\n", ""))
        self.assertIn("ORG:Engines\\; Ltd\\, \\\\ Co", text)
        self.assertIn("NOTE:One\\nTwo", text)
        self.assertIn("PHOTO;ENCODING=b;TYPE=JPEG:", text)

        html = anon.get("/p/" + slug).data.decode()
        buttons = re.findall(r"<a [^>]*data-save[^>]*>", html)
        self.assertEqual(len(buttons), 2)                   # the main button and the docked one
        for a in buttons:
            self.assertIn('href="/p/%s/contact.vcf"' % slug, a)
            self.assertNotIn("download", a)
        sheet = html.split('id="save-sheet"')[1]            # Android: two options
        self.assertIn('id="sheet-get" href="/p/%s.vcf?download=1"' % slug, sheet)
        self.assertIn('id="sheet-tel" href="tel:', sheet)
        self.assertNotIn("intent:", html)

        slug = self.create_profile(phone="").json["slug"]
        self.assertNotIn('id="sheet-tel"', anon.get("/p/" + slug).data.decode())

    def test_create_and_view_basic_profile(self):
        r = self.create_profile()
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        self.assertEqual(r.json["url"], "https://softcard.online/p/" + slug)
        self.assertTrue(r.json["has_photo"])

        anon = self.app.test_client()
        page = anon.get("/p/" + slug)
        self.assertEqual(page.status_code, 200)
        html = page.data.decode()
        self.assertIn("Ada Lovelace", html)
        self.assertIn('href="/p/%s/contact.vcf"' % slug, html)
        self.assertNotIn("Analyst", html)                  # premium content hidden on Basic
        self.assertNotIn("she/her", html)
        self.assertNotIn("site-header", html)              # nothing but the profile
        self.assertIn("connect-src 'none'", page.headers["Content-Security-Policy"])
        self.assertIn('name="robots" content="noindex', html)

        vcf = anon.get("/p/%s.vcf?download=1" % slug)
        self.assertEqual(vcf.headers["Content-Type"], "text/x-vcard; charset=utf-8")
        self.assertIn('attachment; filename="Ada-Lovelace.vcf"', vcf.headers["Content-Disposition"])
        text = vcf.data.decode()
        self.assertIn("PHOTO;ENCODING=b;TYPE=JPEG:", text)
        self.assertNotIn("/p/" + slug, text)
        self.assertNotIn("github", text)

        photo = anon.get(r.json["photo"])
        self.assertEqual(photo.mimetype, "image/jpeg")
        self.assertIn("immutable", photo.headers["Cache-Control"])
        self.assertEqual(anon.get(r.json["photo"], headers={"If-None-Match": photo.headers["ETag"]}).status_code, 304)

        dash = self.client.get("/dashboard/profiles").data.decode()
        self.assertIn("1 view", dash)                       # the owner's own visits are not counted
        self.client.get("/p/" + slug)
        self.assertIn("1 view", self.client.get("/dashboard/profiles").data.decode())

    def test_qr_design(self):
        slug = self.create_profile().json["slug"]
        design = {"fg": "#1e40af", "eye": "#be123c", "body": "dots", "frame": "rounded", "ball": "circle",
                  "logo": png_data_url()}
        url = "/api/profiles/%s/qr-design" % slug
        # Basic: the page shows the locked designer, and saving is refused.
        page = self.client.get("/dashboard/p/%s/share" % slug)
        self.assertEqual(page.status_code, 200)
        self.assertIn("qrd-locked", page.data.decode())
        self.assertEqual(self.client.put(url, json=design).status_code, 403)
        # Premium: saved, and used on the dashboard, editor and visiting card.
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.put(url, json={"body": "stars"}).json["field"], "body")
        r = self.client.put(url, json=design)
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["design"]["body"], "dots")
        self.assertTrue(r.json["design"]["logo"].startswith("data:image/png;base64,"))
        self.assertNotIn("qrd-locked", self.client.get("/dashboard/p/%s/share" % slug).data.decode())
        for path in ("/dashboard/profiles", "/dashboard/p/" + slug, "/dashboard/p/%s/share" % slug):
            self.assertIn("#1e40af", self.client.get(path).data.decode(), path)
        # Other users can't change it; unknown profiles are 404.
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.set_plan("bob@example.com", "premium")
        self.assertEqual(other.put(url, json=design).status_code, 404)
        self.assertEqual(other.get("/dashboard/p/%s/share" % slug).status_code, 404)
        # Back to Basic: the plain code is shown; the design is kept for later.
        self.set_plan("ada@example.com", "free")
        self.assertNotIn("#1e40af", self.client.get("/dashboard/profiles").data.decode())
        self.assertIn("Your saved design is kept", self.client.get("/dashboard/p/%s/share" % slug).data.decode())
        self.set_plan("ada@example.com", "premium")
        self.assertIn("#1e40af", self.client.get("/dashboard/profiles").data.decode())
        # Resetting to the default stores an empty design.
        self.assertEqual(self.client.put(url, json={}).json["design"], {})

    def test_premium_profile(self):
        self.set_plan("ada@example.com", "premium")
        slug = self.create_profile().json["slug"]
        html = self.app.test_client().get("/p/" + slug).data.decode()
        for snippet in ("she/her", "Analyst", "Mar 2019 – Present", "Algorithms", "accent-indigo", "Para two.", "Portfolio"):
            self.assertIn(snippet, html, snippet)
        # Back to Basic: premium content is hidden, and kept when a Basic owner saves the profile.
        self.set_plan("ada@example.com", "free")
        self.assertNotIn("Analyst", self.app.test_client().get("/p/" + slug).data.decode())
        self.assertIn('"premium": false', self.client.get("/dashboard/p/" + slug).data.decode())
        r = self.client.put("/api/profiles/" + slug, json={"label": "", "data": dict(PROFILE, pronouns="they/them",
                                                                                     title="CTO", experience=[])})
        self.assertEqual(r.status_code, 200, r.json)
        html = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertIn("CTO", html)
        self.assertNotIn("they/them", html)
        # Premium again: everything comes back, including on profiles created on Basic.
        new_slug = self.create_profile().json["slug"]
        self.set_plan("ada@example.com", "premium")
        html = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertIn("Analyst", html)
        self.assertIn("she/her", html)
        self.assertIn('"premium": true', self.client.get("/dashboard/p/" + new_slug).data.decode())

    def test_update_photo_and_delete(self):
        slug = self.create_profile().json["slug"]
        r = self.client.put("/api/profiles/" + slug, json={"label": "Main", "data": dict(PROFILE, title="CTO")})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertTrue(r.json["has_photo"])                                  # photo kept
        self.assertIn("CTO", self.client.get("/p/" + slug).data.decode())
        r = self.client.put("/api/profiles/" + slug, json={"label": "Main", "data": PROFILE, "remove_photo": True})
        self.assertFalse(r.json["has_photo"])
        self.assertEqual(self.client.get("/p/%s/photo.jpg" % slug).status_code, 404)
        self.assertEqual(self.client.delete("/api/profiles/" + slug, json={}).status_code, 200)
        self.assertEqual(self.client.get("/p/" + slug).status_code, 404)

    def test_blood_group_on_profile(self):
        slug = self.create_profile(blood_group="O+").json["slug"]
        html = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertIn("Blood group O+", html)
        r = self.client.put("/api/profiles/" + slug, json={"label": "", "data": dict(PROFILE, blood_group="X")})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json["field"], "blood_group")

    def test_company_registration_number(self):
        """Free for everyone: small print on the profile and on the back of the visiting card."""
        slug = self.create_profile(org_reg="  C-123456 ").json["slug"]
        html = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertIn('title="Company registration number">', html)
        self.assertIn("Reg. No. C-123456</span>", html)
        share = self.client.get("/dashboard/p/%s/share" % slug).data.decode()
        self.assertEqual(json.loads(re.search(r'id="card-data">(.*?)</script>', share).group(1))["org_reg"], "C-123456")
        self.assertIn('data-field="org_reg"', self.client.get("/dashboard/p/" + slug).data.decode())
        r = self.client.put("/api/profiles/" + slug, json={"label": "", "data": dict(PROFILE, org_reg="9" * 51)})
        self.assertEqual((r.status_code, r.json["field"]), (400, "org_reg"))
        self.client.put("/api/profiles/" + slug, json={"label": "", "data": PROFILE})
        self.assertNotIn("Reg. No.", self.app.test_client().get("/p/" + slug).data.decode())

    def test_two_months_free(self):
        """$2.80 a month and $28 a year: the yearly saving is shown as months."""
        self.app = self.make_app(PREMIUM_PRICE_MONTHLY="$2.80", PREMIUM_PRICE_YEARLY="$28", PADDLE_CLIENT_TOKEN="test_token",
                                 PADDLE_PRICE_MONTHLY="pri_month", PADDLE_PRICE_YEARLY="pri_year", PADDLE_API_KEY="k")
        client = self.app.test_client()
        self.assertIn("$28/year (2 months free)", client.get("/").data.decode())
        self.register(client, email="yearly@example.com")
        self.assertIn('<span class="price-flag">2 months free</span>', client.get("/account").data.decode())
        self.assertIn("<small>2 months free compared with monthly</small>", client.get("/checkout?plan=year").data.decode())
        self.assertNotIn("months free", client.get("/checkout?plan=month").data.decode())

    def test_share_page(self):
        slug = self.create_profile().json["slug"]
        old = self.client.get("/dashboard/p/%s/card" % slug)
        self.assertEqual(old.status_code, 302)
        self.assertTrue(old.headers["Location"].endswith("/dashboard/p/%s/share#card" % slug))
        self.assertTrue(self.client.get("/dashboard/p/%s/qr" % slug).headers["Location"].endswith("/share#qr"))
        r = self.client.get("/dashboard/p/%s/share" % slug)
        self.assertEqual(r.status_code, 200)
        self.assertIn("style-src 'self' 'unsafe-inline'", r.headers["Content-Security-Policy"])
        self.assertNotIn("unsafe-inline", r.headers["Content-Security-Policy"].split("script-src")[1].split(";")[0])
        html = r.data.decode()
        for tab in ("panel-qr", "panel-card", "panel-signature", 'id="sig-data"', 'id="qd-data"'):
            self.assertIn(tab, html)
        self.assertIn('"photo": "https://softcard.online/p/%s/photo.jpg' % slug, html)   # absolute, for email
        self.assertIn('name="sig-layout" value="modern" disabled', html)                 # Premium layouts
        self.assertIn('id="card-data"', html)
        self.assertIn('"url": "https://softcard.online/p/%s"' % slug, html)
        self.assertIn('"file": "Ada-Lovelace"', html)
        self.assertNotIn("Analyst", html)                   # only what the public profile shows
        # NFC card: the permanent link, written by js/nfc.js, which never locks the card
        self.assertIn('id="panel-nfc"', html)
        self.assertIn('data-url="https://softcard.online/p/%s"' % slug, html)
        self.assertIn("/assets/js/nfc.js?v=", html)
        nfc = (Path(__file__).parents[1] / "softcard/web/assets/js/nfc.js").read_text(encoding="utf-8")
        self.assertIn("recordType: 'url'", nfc)
        self.assertNotIn("makeReadOnly(", nfc)
        self.assertIn("/dashboard/p/%s/share" % slug, self.client.get("/dashboard/profiles").data.decode())
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(mallory.get("/dashboard/p/%s/share" % slug).status_code, 404)
        self.assertEqual(self.app.test_client().get("/dashboard/p/%s/share" % slug).status_code, 302)
        self.set_plan("ada@example.com", "premium")
        self.assertIn('name="sig-layout" value="modern">', self.client.get("/dashboard/p/%s/share" % slug).data.decode())

    def test_company_logo(self):
        r = self.create_profile_with_logo()
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        self.assertTrue(r.json["has_logo"])
        anon = self.app.test_client()
        logo = anon.get(r.json["logo"])
        self.assertEqual(logo.mimetype, "image/png")
        with Image.open(io.BytesIO(logo.data)) as img:
            self.assertEqual(img.format, "PNG")
            self.assertLessEqual(max(img.size), 400)
            self.assertEqual(img.size, (400, 100))            # transparent margins trimmed, then scaled
        self.assertIn('class="p-logo"', anon.get("/p/" + slug).data.decode())
        self.assertIn('"logo": "/p/%s/logo.png' % slug, self.client.get("/dashboard/p/%s/share" % slug).data.decode())
        # Kept when not sent, replaced with a new one, removed on request.
        body = {"label": "", "data": PROFILE}
        self.assertTrue(self.client.put("/api/profiles/" + slug, json=body).json["has_logo"])
        bad = self.client.put("/api/profiles/" + slug, json=dict(body, logo="data:image/gif;base64,R0lGOD"))
        self.assertEqual((bad.status_code, bad.json["field"]), (400, "logo"))
        self.assertFalse(self.client.put("/api/profiles/" + slug, json=dict(body, remove_logo=True)).json["has_logo"])
        self.assertEqual(anon.get("/p/%s/logo.png" % slug).status_code, 404)
        self.assertNotIn('class="p-logo"', anon.get("/p/" + slug).data.decode())

    def create_profile_with_logo(self):
        out = io.BytesIO()
        img = Image.new("RGBA", (1000, 400), (0, 0, 0, 0))
        img.paste((15, 118, 110, 255), (100, 100, 900, 300))         # 800 x 200 visible, transparent margin
        img.save(out, "PNG")
        body = {"label": "Work", "data": PROFILE, "photo": jpeg_b64(),
                "logo": "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()}
        return self.client.post("/api/profiles", json=body)

    def test_owner_isolation(self):
        slug = self.create_profile().json["slug"]
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(mallory.put("/api/profiles/" + slug, json={"data": PROFILE}).status_code, 404)
        self.assertEqual(mallory.delete("/api/profiles/" + slug, json={}).status_code, 404)
        self.assertEqual(mallory.get("/dashboard/p/" + slug).status_code, 404)
        self.assertEqual(self.client.get("/p/" + slug).status_code, 200)

    def test_plan_limit(self):
        from softcard import repo, usage
        db = self.app.extensions["softcard.db"]
        limits = dict(usage.DEFAULTS["limits"], free_profiles=2)
        self.assertTrue(repo.save_usage_settings(db, {"free_credits": 3, "emails": {}, "limits": limits}, None, 0))
        codes = [self.create_profile().status_code for _ in range(3)]
        self.assertEqual(codes, [201, 201, 403])
        self.assertIn("2 of 2", self.client.get("/dashboard/profiles").data.decode())
        last = repo.usage_settings(db)["id"]
        self.assertTrue(repo.save_usage_settings(db, {"free_credits": 3, "emails": {}, "limits": dict(limits, free_profiles=3)}, None, last))
        self.assertEqual(self.client.get("/dashboard/new").status_code, 200)   # the limit is 3 again

    def test_validation_errors_and_escaping(self):
        r = self.create_profile(name="")
        self.assertEqual((r.status_code, r.json["field"]), (400, "name"))
        r = self.client.post("/api/profiles", json={"data": PROFILE, "photo": "!!!"})
        self.assertEqual((r.status_code, r.json["field"]), (400, "photo"))
        slug = self.create_profile(name="<script>alert(1)</script>", bio='"><img src=x>').json["slug"]
        html = self.client.get("/p/" + slug).data.decode()
        self.assertNotIn("<script>alert", html)
        self.assertNotIn('"><img src=x>', html)

    def test_body_size_limit(self):
        r = self.client.post("/api/profiles", data="x" * (1100 * 1024), content_type="application/json")
        self.assertEqual(r.status_code, 413)


class SearchTests(HttpTestCase):
    """What search engines are told: robots.txt, sitemap.xml and the switch for each profile."""

    def setUp(self):
        super().setUp()
        self.register()
        self.slug = self.create_profile().json["slug"]
        self.anon = self.app.test_client()

    def listed(self, value, client=None):
        return (client or self.client).put("/api/profiles/%s/listed" % self.slug, json={"listed": value})

    def sitemap(self):
        import xml.etree.ElementTree as ET
        r = self.anon.get("/sitemap.xml")
        self.assertEqual((r.status_code, r.mimetype), (200, "application/xml"))
        return [e.text for e in ET.fromstring(r.data).iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]

    def test_robots_and_sitemap(self):
        robots = self.anon.get("/robots.txt").get_data(as_text=True)
        self.assertIn("Sitemap: https://softcard.online/sitemap.xml", robots)
        self.assertIn("Disallow: /dashboard\n", robots)
        self.assertNotIn("Disallow: /p", robots)                  # otherwise nobody could read the "noindex"
        for url in self.sitemap():
            path = url[len("https://softcard.online"):]
            self.assertEqual(self.anon.get(path).status_code, 200, url)
            self.assertNotIn("noindex", self.anon.get(path).get_data(as_text=True), url)
            for private in re.findall(r"Disallow: (.*)", robots):
                self.assertFalse(path.startswith(private), url)

    def test_profiles_are_not_listed_at_first(self):
        html = self.anon.get("/p/" + self.slug).get_data(as_text=True)
        self.assertIn('content="noindex, nofollow"', html)
        self.assertNotIn("ld+json", html)
        self.assertEqual([u for u in self.sitemap() if "/p/" in u], [])
        for path in ("photo.jpg", "contact.vcf"):
            self.assertEqual(self.anon.get("/p/%s/%s" % (self.slug, path)).headers["X-Robots-Tag"], "noindex")

    def test_switch(self):
        self.assertEqual(self.listed(True).json, {"listed": True})
        r = self.anon.get("/p/" + self.slug)
        html = r.get_data(as_text=True)
        self.assertIn('content="index, follow"', html)
        self.assertIn('<link rel="canonical" href="https://softcard.online/p/%s">' % self.slug, html)
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1))
        self.assertEqual((data["@type"], data["mainEntity"]["name"]), ("ProfilePage", "Ada Lovelace"))
        self.assertNotIn("tel", json.dumps(data).lower())
        self.assertIn("https://softcard.online/p/" + self.slug, self.sitemap())
        self.assertNotIn("X-Robots-Tag", self.anon.get("/p/%s/photo.jpg" % self.slug).headers)
        self.assertEqual(self.anon.get("/p/%s.vcf" % self.slug).headers["X-Robots-Tag"], "noindex")
        self.assertIn('id="listed" aria-describedby="listed-help" checked', self.client.get("/dashboard/p/%s/share" % self.slug).get_data(as_text=True))
        self.assertIn("noindex", self.client.get("/dashboard/p/%s/preview?design=basic" % self.slug).get_data(as_text=True))
        # Saving the profile doesn't change it.
        self.client.put("/api/profiles/" + self.slug, json={"label": "", "data": PROFILE})
        self.assertIn('content="index, follow"', self.anon.get("/p/" + self.slug).get_data(as_text=True))
        self.assertEqual(self.listed(False).json, {"listed": False})
        self.assertIn("noindex, nofollow", self.anon.get("/p/" + self.slug).get_data(as_text=True))
        self.assertEqual([u for u in self.sitemap() if "/p/" in u], [])

    def test_only_one_address_is_listed(self):
        self.listed(True)
        self.set_plan("ada@example.com", "premium")
        self.client.put("/api/profiles/%s/address" % self.slug, json={"address": "ada-l"})
        link = "https://softcard.online/p/ada-l"
        self.assertEqual([u for u in self.sitemap() if "/p/" in u], [link])
        self.assertIn('<link rel="canonical" href="%s">' % link, self.anon.get("/p/" + self.slug).get_data(as_text=True))
        self.set_plan("ada@example.com", "free")
        self.assertEqual([u for u in self.sitemap() if "/p/" in u], ["https://softcard.online/p/" + self.slug])

    def test_suspended_profiles_leave_the_sitemap(self):
        self.listed(True)
        self.app.extensions["softcard.db"].run("UPDATE users SET disabled_at = now()")
        self.assertEqual([u for u in self.sitemap() if "/p/" in u], [])

    def test_only_the_owner_can_switch(self):
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(self.listed(True, mallory).status_code, 404)
        self.assertEqual(self.listed(True, self.anon).status_code, 401)
        for bad in (None, 1, "true"):
            self.assertEqual(self.listed(bad).status_code, 400)

    def test_description_for_search_engines_is_safe(self):
        self.client.put("/api/profiles/" + self.slug, json={"label": "", "data": dict(PROFILE, bio="</script><script>alert(1)</script>")})
        self.listed(True)
        self.assertNotIn("<script>alert", self.anon.get("/p/" + self.slug).get_data(as_text=True))


class AddressTests(HttpTestCase):
    """Custom profile addresses: /p/jane-doe."""

    def setUp(self):
        super().setUp()
        self.register()
        self.set_plan("ada@example.com", "premium")
        self.slug = self.create_profile().json["slug"]
        self.anon = self.app.test_client()
        self.db = self.app.extensions["softcard.db"]

    def put(self, address, slug=None, client=None):
        return (client or self.client).put("/api/profiles/%s/address" % (slug or self.slug), json={"address": address})

    def other(self, email="bob@example.com"):
        client = self.app.test_client()
        self.register(client, email=email)
        self.set_plan(email, "premium")
        return client, self.create_profile(client).json["slug"]

    def test_rules(self):
        from softcard.addresses import validate_address
        from softcard.validation import ValidationError
        for typed, address in (("jane-doe", "jane-doe"), (" Jane Doe ", "jane-doe"), ("jane_doe", "jane-doe"), ("JANE", "jane"),
                               ("margaret", "margaret"), ("007", "007"), ("jane2026x", "jane2026x"), ("a" * 30, "a" * 30)):
            self.assertEqual(validate_address(typed), address)
        for bad in (None, 5, "", "  ", "ab", "a" * 31, "-jane", "jane-", "jane--doe", "jané", "jane.doe", "jane/doe", "джейн",
                    "admin", "Support", "softcard", "soft-card", "softcard-help", "abcd2345", "demo2026", "jane\n/x"):
            with self.assertRaises(ValidationError, msg=repr(bad)):
                validate_address(bad)

    def test_slugs_never_look_like_addresses(self):
        from softcard import addresses, repo
        self.assertTrue(all(addresses.looks_like_slug(repo.new_slug()) for _ in range(300)))

    def test_address_opens_the_profile(self):
        r = self.put("Ada Lovelace")
        self.assertEqual((r.status_code, r.json), (200, {"address": "ada-lovelace",
                                                         "link": "https://softcard.online/p/ada-lovelace"}))
        page = self.anon.get("/p/ada-lovelace")
        self.assertEqual(page.status_code, 200)
        self.assertIn('property="og:url" content="https://softcard.online/p/ada-lovelace"', page.data.decode())
        self.assertEqual(self.anon.get("/p/ada-lovelace/contact.vcf").data, self.anon.get("/p/%s/contact.vcf" % self.slug).data)
        self.assertEqual(self.anon.get("/p/Ada-Lovelace").headers["Location"], "/p/ada-lovelace")
        self.assertEqual(self.anon.get("/p/" + self.slug).status_code, 200)            # printed codes keep working
        self.assertEqual(self.db.one("SELECT view_count FROM profiles")["view_count"], 2)
        # Links to copy use the address; QR codes keep the permanent link.
        dashboard = self.client.get("/dashboard/profiles").data.decode()
        self.assertIn('data-link="https://softcard.online/p/ada-lovelace"', dashboard)
        self.assertIn('data-qr="https://softcard.online/p/%s"' % self.slug, dashboard)
        share = self.client.get("/dashboard/p/%s/share" % self.slug).data.decode()
        for name, url in (("qd", self.slug), ("card", self.slug), ("sig", "ada-lovelace")):
            data = json.loads(re.search(r'id="%s-data">(.*?)</script>' % name, share).group(1))
            self.assertEqual(data["url"], "https://softcard.online/p/" + url, name)
        # Editing the profile keeps it.
        self.client.put("/api/profiles/" + self.slug, json={"label": "", "data": PROFILE})
        self.assertEqual(self.anon.get("/p/ada-lovelace").status_code, 200)

    def test_addresses_are_unique(self):
        bob, bob_slug = self.other()
        self.assertEqual(self.put("jane-doe").status_code, 200)
        for same in ("jane-doe", "JANE-DOE", " jane doe "):
            r = self.put(same, bob_slug, bob)
            self.assertEqual((r.status_code, r.json["field"]), (409, "address"), same)
            self.assertIn("already taken", r.json["error"])
        second = self.create_profile().json["slug"]
        r = self.put("jane-doe", second)
        self.assertEqual(r.status_code, 409)
        self.assertIn("Another profile of yours", r.json["error"])
        self.assertEqual(self.put("jane-doe").status_code, 200)                         # saving it again is fine
        # A permanent address from before slugs always had a digit.
        self.db.run("UPDATE profiles SET slug = 'margaret' WHERE slug = %s", (second,))
        self.assertEqual(self.put("margaret", bob_slug, bob).status_code, 409)
        # Nobody can change somebody else's profile.
        self.assertEqual(self.put("bob", self.slug, bob).status_code, 404)
        self.assertEqual(bob.delete("/api/profiles/%s/address" % self.slug, json={}).status_code, 404)
        self.assertEqual(self.put("x-y-z", client=self.anon).status_code, 401)

    def test_two_people_at_the_same_moment(self):
        import threading
        from softcard import repo
        people = [(1, self.slug)]
        for i in range(2, 7):
            people.append((i, self.other("user%d@example.com" % i)[1]))
        for n in range(5):
            barrier, results = threading.Barrier(len(people)), []

            def claim(user_id, slug):
                barrier.wait()
                results.append(repo.set_address(self.db, user_id, slug, "same-name-%d" % n))
            threads = [threading.Thread(target=claim, args=p) for p in people]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(sorted(results), ["ok"] + ["taken"] * 5)
            self.assertEqual(self.db.one("SELECT count(*) AS n FROM profiles WHERE address = %s", ("same-name-%d" % n,))["n"], 1)

    def test_changing_and_removing(self):
        bob, bob_slug = self.other()
        for address in ("first", "second", "third", "fourth"):
            self.assertEqual(self.put(address).status_code, 200)
        for old in ("first", "second", "third"):
            r = self.anon.get("/p/" + old)
            self.assertEqual((r.status_code, r.headers["Location"]), (302, "/p/fourth"))
        self.assertEqual(self.put("first", bob_slug, bob).status_code, 409)             # still reserved
        self.put("fifth")                                                               # only the last three are kept
        self.assertEqual(self.anon.get("/p/first").status_code, 404)
        self.assertEqual(self.put("first", bob_slug, bob).status_code, 200)
        self.assertEqual(self.put("second").status_code, 200)                           # back to an earlier one
        self.assertEqual(self.anon.get("/p/fifth").headers["Location"], "/p/second")
        self.assertEqual(self.client.delete("/api/profiles/%s/address" % self.slug, json={}).status_code, 200)
        for address in ("second", "fifth"):
            self.assertEqual(self.anon.get("/p/" + address).status_code, 404)
        self.assertEqual(self.anon.get("/p/" + self.slug).status_code, 200)
        self.assertEqual(self.put("fifth", bob_slug, bob).status_code, 200)             # free again
        bob.delete("/api/profiles/" + bob_slug, json={})
        self.assertEqual(self.put("fifth").status_code, 200)                            # a deleted profile frees it too

    def test_premium_only(self):
        self.put("jane-doe")
        bob, bob_slug = self.other()
        self.put("jane-d")
        self.put("jane-doe")
        self.set_plan("ada@example.com", "free")

        def ended(days):
            self.db.run("UPDATE profiles SET premium_ended_at = now() - make_interval(days => %s) WHERE slug = %s", (days, self.slug))
        # It works for 30 more days, with what Basic shows, but isn't offered for sharing any more.
        page = self.anon.get("/p/jane-doe")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn("Analyst", page.data.decode())
        self.assertIn("still opens your profile until", self.client.get("/dashboard/p/%s/share" % self.slug).data.decode())
        ended(29)
        self.set_plan("ada@example.com", "free")                                        # doesn't start the 30 days again
        self.assertEqual(self.anon.get("/p/jane-d").headers["Location"], "/p/jane-doe")
        ended(31)
        self.assertEqual(self.anon.get("/p/jane-doe").status_code, 404)
        self.assertEqual(self.anon.get("/p/jane-d").status_code, 404)
        self.assertEqual(self.anon.get("/p/" + self.slug).status_code, 200)
        self.assertEqual(self.put("ada").status_code, 403)
        self.assertIn('data-link="https://softcard.online/p/%s"' % self.slug, self.client.get("/dashboard/profiles").data.decode())
        share = self.client.get("/dashboard/p/%s/share" % self.slug).data.decode()
        self.assertIn("is reserved for you", share)
        self.assertNotIn('id="address-form"', share)
        self.assertEqual(self.put("jane-doe", bob_slug, bob).status_code, 409)          # kept for its owner
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.anon.get("/p/jane-doe").status_code, 200)
        self.assertIsNone(self.db.one("SELECT premium_ended_at FROM profiles WHERE slug = %s", (self.slug,))["premium_ended_at"])
        self.set_plan("ada@example.com", "free")
        self.assertEqual(self.client.delete("/api/profiles/%s/address" % self.slug, json={}).status_code, 200)
        self.assertIn("Available with Premium", self.client.get("/dashboard/p/%s/share" % self.slug).data.decode())

    def test_suspended_owner_and_rate_limit(self):
        self.put("jane-doe")
        self.db.run("UPDATE users SET disabled_at = now()")
        self.assertEqual(self.anon.get("/p/jane-doe").status_code, 404)
        self.db.run("UPDATE users SET disabled_at = NULL")
        self.assertEqual([self.put("jane-doe").status_code for _ in range(30)][-1], 429)


class StatisticsTests(HttpTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.slug = self.create_profile().json["slug"]
        self.db = self.app.extensions["softcard.db"]
        self.page = "/dashboard/p/%s/stats" % self.slug

    def counts(self):
        p = self.db.one("SELECT view_count AS v, save_count AS s FROM profiles WHERE slug = %s", (self.slug,))
        d = self.db.one("SELECT coalesce(sum(views), 0) AS v, coalesce(sum(saves), 0) AS s FROM profile_daily")
        self.assertEqual((p["v"], p["s"]), (d["v"], d["s"]))                            # the totals and the days agree
        return p["v"], p["s"]

    def visit(self, path="", ip="10.0.0.1", agent="Mozilla/5.0 (iPhone)", client=None, method="GET", **headers):
        r = (client or self.app.test_client()).open("/p/" + self.slug + path, method=method, environ_base={"REMOTE_ADDR": ip},
                                                    headers=dict({"User-Agent": agent}, **headers))
        self.assertEqual(r.status_code, 200)

    def test_what_is_counted(self):
        self.visit()
        self.visit()
        self.assertEqual(self.counts(), (2, 0))
        self.visit("/contact.vcf")
        self.visit("/contact.vcf")                           # the phone asks twice
        self.assertEqual(self.counts(), (2, 1))
        self.visit(".vcf?download=1", ip="10.0.0.2")         # somebody else, on Android
        self.assertEqual(self.counts(), (2, 2))
        self.visit("/photo.jpg")
        for path in ("", "/contact.vcf"):
            self.visit(path, client=self.client, ip="10.0.0.3")                         # the owner
            self.visit(path, method="HEAD", ip="10.0.0.3")
            self.visit(path, ip="10.0.0.3", **{"Sec-Purpose": "prefetch;prerender"})
            for agent in ("WhatsApp/2.23.20.0 A", "TelegramBot (like TwitterBot)", "facebookexternalhit/1.1", "curl/8.5",
                          "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
                          "Mozilla/5.0 (Windows NT 6.1) SkypeUriPreview Preview/0.5"):
                self.visit(path, agent=agent, ip="10.0.0.3")
        self.assertEqual(self.counts(), (2, 2))
        for agent in ("Mozilla/5.0 (Linux; Android 10; CUBOT X30) Chrome/120", "Mozilla/5.0 [FBAN/FBIOS;FBAV/440]", ""):
            self.visit(agent=agent)                          # phones and the browsers inside apps are people
        self.assertEqual(self.counts()[0], 5)

    def test_totals_for_everyone_and_days_for_premium(self):
        self.visit()
        self.visit("/contact.vcf")
        dashboard = self.client.get("/dashboard/profiles").data.decode()
        self.assertIn("1 view<", dashboard)
        self.assertIn("1 contact save<", dashboard)
        self.assertIn(self.page, dashboard)
        html = self.client.get(self.page).data.decode()
        self.assertEqual(html.count("<strong>1</strong>"), 2)
        self.assertIn("See what happens day by day", html)
        self.assertNotIn("stats-data", html)                                            # the numbers aren't sent either
        self.assertNotIn("data-chart", html)

        self.set_plan("ada@example.com", "premium")
        self.db.run("UPDATE schema_migrations SET applied_at = now() - interval '10 days' WHERE version = 15")
        self.addCleanup(self.db.run, "UPDATE schema_migrations SET applied_at = now() WHERE version = 15")
        self.db.run("INSERT INTO profile_daily (profile_id, day, views) VALUES (1, (now() AT TIME ZONE 'UTC')::date - 5, 1234), "
                    "(1, (now() AT TIME ZONE 'UTC')::date - 40, 7)")
        html = self.client.get(self.page).data.decode()
        days = json.loads(re.search(r'id="stats-data">(.*?)</script>', html).group(1))
        self.assertEqual(len(days), 30)
        self.assertEqual([days[-1]["views"], days[-1]["saves"], days[-6]["views"], days[-2]["views"]], [1, 1, 1234, 0])
        self.assertEqual([d["views"] for d in days[:19]], [None] * 19)                  # before counting began
        self.assertEqual(days[19]["views"], 0)
        self.assertIn("Last 30 days: <strong>1,235</strong>", html)                     # not the one 40 days ago
        self.assertNotIn("Earlier views are only in the total", html)                   # the profile is newer
        self.db.run("UPDATE profiles SET created_at = now() - interval '1 year'")
        self.assertIn("Earlier views are only in the total", self.client.get(self.page).data.decode())

    def test_private(self):
        self.assertEqual(self.app.test_client().get(self.page).status_code, 302)
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(mallory.get(self.page).status_code, 404)
        self.visit()
        self.client.delete("/api/profiles/" + self.slug, json={})
        self.assertEqual(self.client.get(self.page).status_code, 404)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM profile_daily")["n"], 0)


class GoogleWalletTests(HttpTestCase):
    """The Google Wallet card. Google's API is replaced by self.google; the key is made for the test."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public = private.public_key()
        pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()).decode()
        key = {"type": "service_account", "client_email": "wallet@softcard-test.iam.gserviceaccount.com",
               "private_key": pem, "private_key_id": "k1"}
        cls.WALLET = {"GOOGLE_WALLET_ISSUER_ID": "3388000000012345678",
                      "GOOGLE_WALLET_KEY": base64.b64encode(json.dumps(key).encode()).decode()}

    def setUp(self):
        super().setUp()
        from softcard import google_wallet as gw
        self.gw = gw
        self.app = self.make_app(**self.WALLET)
        self.client = self.app.test_client()
        self.register()
        self.calls, self.objects, self.google_down = [], {}, None

        def request(method, path, body=None):
            self.calls.append((method, path))
            if self.google_down:
                raise gw.WalletError("Google is down", self.google_down)
            kind, _, oid = path.strip("/").partition("/")
            if kind == "genericClass":
                if method == "GET" and not self.objects.get("class"):
                    raise gw.WalletError("not found", 404)
                self.objects["class"] = True
                return {}
            if method == "POST":
                if body["id"] in self.objects:
                    raise gw.WalletError("exists", 409)
                self.objects[body["id"]] = body
            elif method == "PUT":
                self.objects[oid] = body
            elif method == "PATCH":
                if oid not in self.objects:
                    raise gw.WalletError("not found", 404)
                self.objects[oid] = dict(self.objects[oid], **body)
            return {}
        patcher = mock.patch.object(gw, "_request", request)
        patcher.start()
        self.addCleanup(patcher.stop)

    def verify(self, token):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        pad = lambda s: s + "=" * (-len(s) % 4)  # noqa: E731
        head, body, sig = token.split(".")
        self.public.verify(base64.urlsafe_b64decode(pad(sig)), (head + "." + body).encode(), padding.PKCS1v15(), hashes.SHA256())
        self.assertEqual(json.loads(base64.urlsafe_b64decode(pad(head))), {"alg": "RS256", "typ": "JWT", "kid": "k1"})
        return json.loads(base64.urlsafe_b64decode(pad(body)))

    def sync(self):
        with self.app.test_request_context():
            return self.gw.sync()

    def test_off_without_settings(self):
        self.app = self.make_app()
        client = self.app.test_client()
        self.register(client, email="other@example.com")
        slug = self.create_profile(client).json["slug"]
        self.assertNotIn("tab-wallet", client.get("/dashboard/p/%s/share" % slug).data.decode())
        self.assertEqual(client.get("/dashboard/p/%s/google-wallet" % slug).status_code, 404)

    def test_add_basic_card(self):
        slug = self.create_profile().json["slug"]
        page = self.client.get("/dashboard/p/%s/share" % slug).data.decode()
        self.assertIn('id="tab-wallet"', page)
        self.assertIn('alt="Add to Google Wallet"', page)
        self.assertIn("under the Softcard name and logo", page)

        r = self.client.get("/dashboard/p/%s/google-wallet" % slug)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.location.startswith("https://pay.google.com/gp/v/save/"))
        claims = self.verify(r.location.rsplit("/", 1)[1])
        oid = "3388000000012345678.p_" + slug
        self.assertEqual((claims["iss"], claims["aud"], claims["typ"], claims["origins"]),
                         ("wallet@softcard-test.iam.gserviceaccount.com", "google", "savetowallet", ["https://softcard.online"]))
        self.assertEqual(claims["payload"], {"genericObjects": [{"id": oid, "classId": "3388000000012345678.softcard_profile"}]})
        self.assertEqual(self.calls[:3], [("GET", "/genericClass/3388000000012345678.softcard_profile"),
                                          ("POST", "/genericClass"), ("POST", "/genericObject")])
        card = self.objects[oid]
        self.assertEqual(card["cardTitle"]["defaultValue"]["value"], "Softcard")
        self.assertEqual(card["header"]["defaultValue"]["value"], "Ada Lovelace")
        self.assertEqual(card["subheader"]["defaultValue"]["value"], "Engineer")
        self.assertEqual(card["logo"]["sourceUri"]["uri"], "https://softcard.online/assets/images/icon-512.png")
        self.assertEqual(card["barcode"], {"type": "QR_CODE", "value": "https://softcard.online/p/" + slug,
                                           "alternateText": "softcard.online/p/" + slug})
        self.assertEqual(card["hexBackgroundColor"], ps.THEMES["teal"]["main"])
        self.assertEqual([m["id"] for m in card["textModulesData"]], ["company", "phone", "email", "website"])
        self.assertNotIn("Ada@", json.dumps(card))

        # Adding it again replaces the card, and the class isn't asked for again.
        self.calls.clear()
        self.client.get("/dashboard/p/%s/google-wallet" % slug)
        self.assertEqual(self.calls, [("POST", "/genericObject"), ("PUT", "/genericObject/" + oid)])

    def test_premium_card_has_no_softcard(self):
        self.set_plan("ada@example.com", "premium")
        made = self.create_profile(accent="burgundy").json
        self.client.get("/dashboard/p/%s/google-wallet" % made["slug"])
        card = self.objects["3388000000012345678.p_" + made["slug"]]
        self.assertEqual(card["cardTitle"]["defaultValue"]["value"], "Analytical Engines")
        self.assertEqual(card["logo"]["sourceUri"]["uri"], "https://softcard.online" + made["photo"])
        self.assertEqual(card["hexBackgroundColor"], ps.THEMES["burgundy"]["main"])
        shown = {k: v for k, v in card.items() if k not in ("id", "classId")}     # the ids are never shown
        self.assertNotIn("softcard", json.dumps(shown).lower().replace("softcard.online", ""))
        self.assertNotIn("Softcard name", self.client.get("/dashboard/p/%s/share" % made["slug"]).data.decode())

    def test_cards_follow_the_profile(self):
        slug = self.create_profile().json["slug"]
        oid = "3388000000012345678.p_" + slug
        self.client.get("/dashboard/p/%s/google-wallet" % slug)
        self.calls.clear()
        self.assertEqual(self.sync(), {"updated": 0, "retired": 0, "failed": 0})
        self.assertEqual(self.calls, [])                                   # nothing changed: Google isn't asked

        self.client.put("/api/profiles/" + slug, json={"label": "", "data": dict(PROFILE, title="Mathematician")})
        self.assertEqual(self.sync()["updated"], 1)
        self.assertEqual(self.objects[oid]["subheader"]["defaultValue"]["value"], "Mathematician")

        self.set_plan("ada@example.com", "premium")                       # the plan changes the card too
        self.assertEqual(self.sync()["updated"], 1)
        self.assertEqual(self.objects[oid]["cardTitle"]["defaultValue"]["value"], "Analytical Engines")

        self.google_down = 503                                                    # Google down: tried again later
        self.client.put("/api/profiles/" + slug, json={"label": "", "data": dict(PROFILE, title="Countess")})
        self.assertEqual(self.sync()["failed"], 1)
        self.google_down = None
        self.assertEqual(self.sync()["updated"], 1)

        self.assertEqual(self.client.delete("/api/profiles/" + slug, json={}).status_code, 200)   # deleted: the card is retired
        self.assertEqual(self.sync()["retired"], 1)
        self.assertEqual(self.objects[oid]["state"], "EXPIRED")
        self.assertIsNone(self.app.extensions["softcard.db"].one("SELECT 1 AS x FROM wallet_passes"))

    def test_only_testers_while_google_checks(self):
        self.app = self.make_app(GOOGLE_WALLET_ONLY="Boss@Example.com, ", **self.WALLET)
        client = self.app.test_client()
        self.register(client, email="someone@example.com")
        slug = self.create_profile(client).json["slug"]
        self.assertNotIn("tab-wallet", client.get("/dashboard/p/%s/share" % slug).data.decode())
        self.assertEqual(client.get("/dashboard/p/%s/google-wallet" % slug).status_code, 404)
        boss = self.app.test_client()
        self.register(boss, email="boss@example.com")
        slug = self.create_profile(boss).json["slug"]
        self.assertIn("tab-wallet", boss.get("/dashboard/p/%s/share" % slug).data.decode())

    def test_google_down_and_other_profiles(self):
        slug = self.create_profile().json["slug"]
        self.google_down = 500
        r = self.client.get("/dashboard/p/%s/google-wallet" % slug)
        self.assertEqual(r.location, "/dashboard/p/%s/share?wallet=error#wallet" % slug)
        self.assertIn("Google Wallet didn't answer", self.client.get(r.location).data.decode())
        self.assertIsNone(self.app.extensions["softcard.db"].one("SELECT 1 AS x FROM wallet_passes"))
        other = self.app.test_client()
        self.register(other, email="other@example.com")
        self.assertEqual(other.get("/dashboard/p/%s/google-wallet" % slug).status_code, 404)

    def test_token_for_the_api(self):
        from softcard import google_wallet as gw
        sent = []

        def token(data):
            sent.append(dict(urllib.parse.parse_qsl(data.decode())))
            return {"access_token": "ya29.test", "expires_in": 3600}
        with self.app.app_context(), mock.patch.object(gw, "_request_token", token):
            s = gw.settings()
            self.assertEqual(gw._token(s), "ya29.test")
            self.assertEqual(gw._token(s), "ya29.test")                    # kept until it expires
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["grant_type"], "urn:ietf:params:oauth:grant-type:jwt-bearer")
        claims = self.verify(sent[0]["assertion"])
        self.assertEqual((claims["aud"], claims["scope"]),
                         ("https://oauth2.googleapis.com/token", "https://www.googleapis.com/auth/wallet_object.issuer"))
        self.assertEqual(claims["exp"] - claims["iat"], 3600)

    def test_bad_key_switches_it_off(self):
        app = self.make_app(GOOGLE_WALLET_ISSUER_ID="1", GOOGLE_WALLET_KEY="not a key")
        with app.app_context():
            self.assertIsNone(self.gw.settings())


class SharedDetailsTests(HttpTestCase):
    """Visitors share their details with the owner of a profile."""
    SARA = {"name": "Sara Khan", "phone": "+880 1812-345678", "email": "sara@example.com", "note": "Need 20 chairs.\nCall me Sunday"}

    def setUp(self):
        super().setUp()
        self.register()
        self.slug = self.create_profile().json["slug"]
        self.db = self.app.extensions["softcard.db"]
        patch = mock.patch("softcard.contacts.FORM_MIN_SECONDS", -5)
        patch.start()
        self.addCleanup(patch.stop)

    def switch(self, on=True, slug=None, client=None):
        return (client or self.client).put("/api/profiles/%s/share-back" % (slug or self.slug), json={"on": on})

    def token(self, slug=None):
        page = self.app.test_client().get("/p/" + (slug or self.slug)).data.decode()
        found = re.search(r'data-token="([^"]+)"', page)
        return found and found.group(1)

    def send(self, slug=None, ip="10.0.0.1", **data):
        body = dict(self.SARA, token=self.token(slug), **{})
        body.update(data)
        return self.app.test_client().post("/api/share-back/" + (slug or self.slug), json=body, environ_base={"REMOTE_ADDR": ip})

    def stored(self):
        return self.db.all("SELECT * FROM received_contacts ORDER BY id")

    def test_off_until_the_owner_switches_it_on(self):
        r = self.app.test_client().get("/p/" + self.slug)
        self.assertNotIn(b"back-btn", r.data)
        self.assertNotIn(b"share-back.js", r.data)
        self.assertIn("connect-src 'none'", r.headers["Content-Security-Policy"])
        self.assertEqual(self.send(token="x").status_code, 404)
        self.assertEqual(self.switch().json, {"on": True})
        r = self.app.test_client().get("/p/" + self.slug)
        self.assertIn(b"back-btn", r.data)
        self.assertIn("connect-src 'self'", r.headers["Content-Security-Policy"])
        token = self.token()
        self.switch(False)
        self.assertEqual(self.send(token=token).status_code, 404)
        self.assertEqual(self.stored(), [])
        # Only the owner can switch it, and only with true or false.
        other = self.app.test_client()
        self.assertEqual(self.switch(client=other).status_code, 401)
        self.register(other, "bob@example.com")
        self.assertEqual(self.switch(client=other).status_code, 404)
        self.assertEqual(self.client.put("/api/profiles/%s/share-back" % self.slug, json={"on": "yes"}).status_code, 400)

    def test_the_owner_receives_them(self):
        self.switch()
        self.assertEqual(self.send().json, {"sent": True})
        msg = self.outbox[-1]
        self.assertEqual((msg["To"], msg["Subject"]), ("ada@example.com", "Sara Khan shared their details with you on Softcard"))
        for part in ("plain", "html"):
            text = msg.get_body((part,)).get_content()
            self.assertIn("https://softcard.online/dashboard/contacts", text)
            self.assertNotIn("chairs", text)
            self.assertNotIn("1812", text)
        self.assertIn('class="nav-count"', self.client.get("/dashboard").data.decode())
        page = self.client.get("/dashboard/contacts").data.decode()
        for text in ("Sara Khan", "tel:+8801812345678", "mailto:sara@example.com", "Call me Sunday", ">New<"):
            self.assertIn(text, page)
        self.assertNotIn('class="nav-count"', page)
        self.assertNotIn(">New<", self.client.get("/dashboard/contacts").data.decode())
        r = self.client.get("/dashboard/contacts/%d.vcf" % self.stored()[0]["id"])
        self.assertIn("text/vcard", r.headers["Content-Type"])
        for line in ("FN:Sara Khan", "1812-345678", "sara@example.com", "NOTE:Need 20 chairs.\\nCall me Sunday"):
            self.assertIn(line, r.data.decode())
        # Sent twice by mistake: kept once. Markup is only text.
        self.send()
        self.assertEqual(len(self.stored()), 1)
        self.send(name="<b>Eve</b>", note="<script>alert(1)</script>")
        self.assertNotIn("<script>alert", self.client.get("/dashboard/contacts").data.decode())

    def test_what_is_refused(self):
        self.switch()
        for field, data in (("name", {"name": " "}), ("name", {"name": "x" * 81}), ("phone", {"phone": "", "email": ""}),
                            ("phone", {"phone": "call me"}), ("email", {"email": "sara@"}), ("note", {"note": "x" * 501}),
                            ("note", {"note": "see https://evil.example"}), ("note", {"note": "go to www.evil.example"}),
                            ("note", {"note": "win at evil.com now"}), ("note", {"note": "evil.zz/login"}), ("name", {"name": "Evil.com"})):
            r = self.send(**data)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), data)
        for note in ("My other mail is me@company.com", "20 chairs.call me", "Size 3.5 x 2.5, price 10.000"):
            self.assertEqual(self.send(note=note).status_code, 200, note)
        self.assertEqual(self.send(phone="", note="").status_code, 200)
        self.assertEqual(self.send(email="", note="").status_code, 200)
        self.assertEqual(len(self.stored()), 5)
        for body in ([], "x"):
            self.assertEqual(self.client.post("/api/share-back/" + self.slug, json=body).status_code, 400)
        self.assertEqual(self.send(name=5).status_code, 400)
        self.assertEqual(self.client.post("/api/share-back/" + self.slug, data=self.SARA).status_code, 415)

    def test_programs_are_stopped(self):
        self.switch()
        other = self.create_profile().json["slug"]
        self.switch(slug=other)
        for token in (None, 5, "", "made.up.token", self.token(other)):
            self.assertEqual(self.send(token=token).status_code, 400)
        self.assertEqual(self.send(company_site="https://spam.example").json, {"sent": True})     # it isn't told
        with mock.patch("softcard.contacts.FORM_MIN_SECONDS", 60):
            self.assertEqual(self.send().status_code, 429)
        with mock.patch("softcard.contacts.FORM_MAX_SECONDS", -5):
            self.assertIn("Reload", self.send().json["error"])
        self.assertEqual(self.stored(), [])
        codes = [self.send(note="n%d" % i).status_code for i in range(31)]
        self.assertEqual((codes.count(200), codes[-1]), (30, 429))
        self.assertEqual(self.send(ip="10.0.0.2").status_code, 200)
        mails = [m for m in self.outbox if "shared their details" in m["Subject"]]
        self.assertEqual(len(mails), 10)                                                           # not one for each
        with mock.patch("softcard.contacts.KEPT_MAX", 31):
            self.assertEqual(self.send(ip="10.0.0.3", note="one more").status_code, 409)

    def test_basic_shows_the_newest_ten(self):
        self.switch()
        for i in range(12):
            self.assertEqual(self.send(name="Visitor %02d" % i).status_code, 200)
        first, last = self.stored()[0]["id"], self.stored()[-1]["id"]
        page = self.client.get("/dashboard/contacts").data.decode()
        self.assertEqual(page.count('class="contact"'), 10)
        self.assertIn("2 older contacts", page)
        self.assertNotIn("Visitor 01", page)
        self.assertNotIn('class="nav-count"', page)                                                # the hidden ones don't count as new
        self.assertEqual(self.client.get("/dashboard/contacts/%d.vcf" % first).status_code, 404)
        self.assertEqual(self.client.get("/dashboard/contacts/%d.vcf" % last).status_code, 200)
        self.assertEqual(self.client.get("/dashboard/contacts.xlsx").status_code, 302)
        self.set_plan("ada@example.com", "premium")
        page = self.client.get("/dashboard/contacts").data.decode()
        self.assertEqual(page.count('class="contact"'), 12)
        with mock.patch("softcard.contacts.PER_PAGE", 5):
            page = self.client.get("/dashboard/contacts?page=3").data.decode()
            self.assertIn("Page 3 of 3", page)
            self.assertIn("Visitor 00", page)
            for bad in ("0", "4", "-1", "x"):
                self.assertIn(self.client.get("/dashboard/contacts?page=" + bad).status_code, (200, 302))

    def test_spreadsheet(self):
        import xml.etree.ElementTree as ET
        import zipfile
        self.switch()
        self.set_plan("ada@example.com", "premium")
        self.send(name="=1+1", note="Müller & <Söhne>\n\"ok\" বাংলা")
        r = self.client.get("/dashboard/contacts.xlsx")
        self.assertIn("softcard-contacts.xlsx", r.headers["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(r.data)) as z:
            self.assertIsNone(z.testzip())
            parts = {n: ET.fromstring(z.read(n)) for n in z.namelist()}                            # all of it is valid XML
        sheet = parts["xl/worksheets/sheet1.xml"]
        ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        rows = [["".join(t.itertext()) for t in row.iter(ns + "is")] for row in sheet.iter(ns + "row")]
        self.assertEqual(rows[0], ["Name", "Phone", "Email", "Message", "Profile", "Received (UTC)"])
        self.assertEqual(rows[1][:4], ["=1+1", "+880 1812-345678", "sara@example.com", 'Müller & <Söhne>\n"ok" বাংলা'])
        self.assertEqual({c.get("t") for c in sheet.iter(ns + "c")}, {"inlineStr"})                # text, never a formula

    def test_deleting(self):
        self.switch()
        for i in range(3):
            self.send(name="Visitor %d" % i)
        ids = [c["id"] for c in self.stored()]
        other = self.app.test_client()
        self.assertEqual(other.get("/dashboard/contacts").status_code, 302)
        self.assertEqual(other.delete("/api/received/%d" % ids[0], json={}).status_code, 401)
        self.register(other, "bob@example.com")
        self.assertEqual(other.delete("/api/received/%d" % ids[0], json={}).status_code, 404)
        self.assertEqual(other.get("/dashboard/contacts/%d.vcf" % ids[0]).status_code, 404)
        self.assertEqual(other.delete("/api/received", json={}).json, {"deleted": 0})
        self.assertNotIn("Visitor 1", other.get("/dashboard/contacts").data.decode())
        self.assertEqual(self.client.delete("/api/received/%d" % ids[0], json={}).json, {"deleted": 1})
        self.assertEqual(self.client.delete("/api/received/%d" % ids[0], json={}).status_code, 404)
        self.client.delete("/api/profiles/" + self.slug, json={})                                   # they stay without the profile
        self.assertIn("deleted profile", self.client.get("/dashboard/contacts").data.decode())
        self.assertEqual(self.client.delete("/api/received", json={}).json, {"deleted": 2})
        # A visitor asks for it, by email address or phone number; and the account is closed.
        from softcard import repo
        self.slug = self.create_profile().json["slug"]
        self.switch()
        self.send()
        self.send(name="Other", email="other@example.com", phone="+880 1999 999999")
        self.assertEqual([repo.forget_visitor(self.db, x) for x in ("", "12", "nobody@example.com", "SARA@example.com")], [0, 0, 0, 1])
        self.assertEqual(repo.forget_visitor(self.db, "8801999999999"), 1)
        self.send(name="Last")
        self.client.delete("/api/account", json={"password": "correct horse battery"})
        self.assertEqual(self.stored(), [])

    def test_suspended_owner(self):
        self.switch()
        token = self.token()
        self.db.run("UPDATE users SET disabled_at = now()")
        self.assertEqual(self.send(token=token).status_code, 404)


class EventTests(HttpTestCase):
    """Events: quota, changes, the private page, joining, "Can't come" and old guests."""

    def setUp(self):
        super().setUp()
        self.register()
        self.db = self.app.extensions["softcard.db"]
        patch = mock.patch("softcard.events.FORM_MIN_SECONDS", -5)
        patch.start()
        self.addCleanup(patch.stop)

    @staticmethod
    def later(days=10, hour=18):
        from datetime import datetime, timedelta
        return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=30).strftime("%Y-%m-%dT%H:%M")

    def event_body(self, **extra):
        body = {"title": "Product launch", "host": "Ada & Co", "starts": self.later(), "ends": self.later(hour=21),
                "utc_offset": 360, "place": "Gulshan 2, Dhaka", "online_url": "", "description": "Snacks.\nBring a friend.",
                "max_people": None, "closes": ""}
        body.update(extra)
        return body

    def create(self, client=None, **extra):
        return (client or self.client).post("/api/events", json=self.event_body(**extra))

    def token(self, slug):
        page = self.app.test_client().get("/e/" + slug).data.decode()
        found = re.search(r'data-token="([^"]+)"', page)
        return found and found.group(1)

    def join(self, slug, ip="10.0.0.1", **data):
        body = {"name": "Sara Khan", "email": "sara@example.com", "phone": "+880 1812-345678", "people": 2, "note": "",
                "token": self.token(slug)}
        body.update(data)
        return self.app.test_client().post("/api/e/%s/join" % slug, json=body, environ_base={"REMOTE_ADDR": ip})

    def test_basic_events_use_credits(self):
        self.assertIn("3 of 3", self.client.get("/dashboard/events").data.decode())     # credits left
        for n in range(3):
            r = self.create(title="Event %d" % n)
            self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        self.assertEqual(self.create().status_code, 403)
        self.assertEqual(self.client.get("/dashboard/events/new").headers["Location"], "/dashboard/events?quota=1")
        page = self.client.get("/dashboard/events").data.decode()
        self.assertIn("0 of 3", page)
        self.assertIn("no credits left", page)
        # Deleting doesn't give one back.
        self.assertEqual(self.client.delete("/api/events/" + slug, json={}).status_code, 200)
        self.assertEqual(self.create().status_code, 403)
        # Premium: no limit.
        self.set_plan("ada@example.com", "premium")
        for n in range(3):
            self.assertEqual(self.create().status_code, 201)
        self.assertIn("No limit", self.client.get("/dashboard/events").data.decode())

    def test_credits_are_shared_and_follow_the_settings(self):
        from softcard import repo
        uid = self.db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]
        invitation = InvitationTests.body(InvitationTests)
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.client.post("/api/invitations", json=invitation).status_code, 201)
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.client.post("/api/invitations", json=invitation).status_code, 403)   # 3 credits for both
        self.assertIn("0 of 3", self.client.get("/dashboard/invitations").data.decode())
        self.assertIn("Credits left", self.client.get("/dashboard").data.decode())
        # The admin raises the free credits: every Basic account has more at once.
        self.assertTrue(repo.save_usage_settings(self.db, {"free_credits": 4, "emails": {}}, None, 0))
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 403)
        # A gift from an admin.
        repo.add_credits(self.db, uid, 1, "grant", "Sorry")
        self.assertIn("1 of 5", self.client.get("/dashboard/events").data.decode())
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 403)
        # A purchase counts once, however often it is reported.
        self.assertTrue(repo.add_credits(self.db, uid, 5, "purchase", "txn_1"))
        self.assertFalse(repo.add_credits(self.db, uid, 5, "purchase", "txn_1"))
        self.assertEqual(repo.credit_totals(self.db, uid), {"added": 6, "used": 5})

    def test_basic_events_stay_live_for_the_set_days(self):
        from datetime import datetime, timedelta, timezone
        from softcard import repo, usage
        limits = dict(usage.DEFAULTS["limits"], event_days=20, event_edits=2)
        self.assertTrue(repo.save_usage_settings(self.db, {"free_credits": 3, "emails": {}, "limits": limits}, None, 0))
        r = self.create(starts=self.later(days=25), ends="")
        self.assertEqual((r.status_code, r.json["field"]), (400, "starts"))
        self.assertIn("20 days", r.json["error"])
        r = self.create(starts=self.later(days=10), ends=self.later(days=30))       # the end counts too
        self.assertEqual((r.status_code, r.json["field"]), (400, "ends"))
        slug = self.create().json["slug"]
        e = repo.get_own_event(self.db, self.uid(), slug)
        self.assertAlmostEqual((e["live_until"] - datetime.now(timezone.utc)).total_seconds(), 20 * 86400, delta=120)
        self.assertIn("Live until", self.client.get("/dashboard/events").data.decode())
        self.assertIn("2 more times", self.client.get("/dashboard/events/%s/edit" % slug).data.decode())
        # It can't be moved past the days, however it is changed.
        r = self.client.put("/api/events/" + slug, json=self.event_body(starts=self.later(days=40), ends=""))
        self.assertEqual(r.status_code, 400)
        # After the days, guests see that it has ended.
        self.db.run("UPDATE events SET live_until = now() - interval '1 minute' WHERE slug = %s", (slug,))
        self.assertNotEqual(self.join(slug, ip="10.0.0.9").status_code, 200)
        self.assertIn("ended", self.app.test_client().get("/e/" + slug).data.decode().lower())
        # Premium: no end, also for what was made on Basic.
        self.set_plan("ada@example.com", "premium")
        self.assertIsNone(repo.get_own_event(self.db, self.uid(), slug)["live_until"])
        r = self.create(starts=self.later(days=200), ends="")
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(repo.get_own_event(self.db, self.uid(), r.json["slug"])["live_until"])

    def uid(self):
        return self.db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]

    def test_optional_emails_can_be_switched_off(self):
        from softcard import repo
        slug = self.create().json["slug"]
        before = len(self.outbox)
        self.assertEqual(self.join(slug).status_code, 200)
        self.assertEqual(len(self.outbox), before + 2)                              # the guest and the host
        self.assertTrue(repo.save_usage_settings(self.db, {"free_credits": 3, "emails": {
            "contact_received": True, "event_guest": False, "event_joined": False, "invitation_reply": True}}, None, 0))
        page = self.app.test_client().get("/e/" + slug).data.decode()
        self.assertIn("keep your event card", page)
        self.assertNotIn("We email you the details", page)
        r = self.join(slug, ip="10.0.0.2", email="omar@example.com", name="Omar")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json["emailed"])
        self.assertTrue(r.json["pass_url"])                                          # the card is still there
        self.assertEqual(len(self.outbox), before + 2)                              # no new email
        self.assertIn('hidden><input type="checkbox" id="notify"', self.client.get("/dashboard/events/" + slug).data.decode())

    def test_details_can_be_changed_five_times(self):
        slug = self.create().json["slug"]
        for n in range(5):
            r = self.client.put("/api/events/" + slug, json=self.event_body(title="Launch %d" % n))
            self.assertEqual(r.status_code, 200, r.json)
            self.assertEqual(r.json["edits_left"], 4 - n)
        r = self.client.put("/api/events/" + slug, json=self.event_body(title="Once more"))
        self.assertEqual(r.status_code, 403)
        self.assertIn("can't be changed again", r.json["error"])
        self.assertIn(b"Launch 4", self.app.test_client().get("/e/" + slug).data)
        # Premium has the same limit; switching emails off isn't a change.
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.put("/api/events/" + slug, json=self.event_body()).status_code, 403)
        self.assertEqual(self.client.put("/api/events/%s/notify" % slug, json={"on": False}).json, {"on": False})
        self.assertNotIn(b'href="/dashboard/events/%s/edit"' % slug.encode(), self.client.get("/dashboard/events").data)

    def test_validation(self):
        bad = [{"title": ""}, {"starts": ""}, {"starts": "2026-13-40T10:00"}, {"utc_offset": "360"}, {"utc_offset": 2000},
               {"ends": self.later(days=5)}, {"closes": self.later(days=20)}, {"max_people": 0}, {"max_people": "ten"},
               {"online_url": "not a link at all"}, {"starts": self.later(days=-1)}, {"title": "x" * 121}]
        for change in bad:
            r = self.create(**change)
            self.assertEqual(r.status_code, 400, change)
        self.assertEqual(self.db.all("SELECT * FROM events"), [])
        self.assertEqual(self.client.post("/api/events", json=[]).status_code, 400)

    def test_times_are_kept_in_the_owners_time_zone(self):
        from datetime import timezone
        self.set_plan("ada@example.com", "premium")                       # far ahead: no end on Premium
        slug = self.create(starts="2030-01-15T18:30", ends="2030-01-15T21:00").json["slug"]
        row = self.db.one("SELECT starts_at, ends_at FROM events WHERE slug = %s", (slug,))
        self.assertEqual(row["starts_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M"), "2030-01-15 12:30")
        page = self.app.test_client().get("/e/" + slug).data.decode()
        self.assertIn("Tue 15 Jan 2030, 18:30 - 21:00 (GMT+6)", page)
        form = self.client.get("/dashboard/events/%s/edit" % slug).data.decode()
        self.assertIn('value="2030-01-15T18:30"', form)
        ics = self.app.test_client().get("/e/%s/event.ics" % slug)
        self.assertEqual(ics.mimetype, "text/calendar")
        self.assertIn(b"DTSTART:20300115T123000Z", ics.data)
        self.assertIn(b"SUMMARY:Product launch", ics.data)

    def test_the_page_is_private(self):
        slug = self.create().json["slug"]
        r = self.app.test_client().get("/e/" + slug)
        self.assertEqual(r.status_code, 200)
        self.assertIn("noindex", r.headers["X-Robots-Tag"])
        self.assertIn(b'content="noindex, nofollow"', r.data)
        self.assertEqual(r.headers["Referrer-Policy"], "no-referrer")
        self.assertNotIn("public", r.headers["Cache-Control"])
        self.assertNotIn(b"Made with", r.data)                                       # no branding on any plan
        self.assertNotIn(b"/e/" + slug.encode(), self.app.test_client().get("/sitemap.xml").data)
        self.assertEqual(self.app.test_client().get("/e/abcdefg1").status_code, 404)
        self.assertEqual(self.app.test_client().get("/e/../x").status_code, 404)
        self.set_plan("ada@example.com", "premium")
        # Only the owner sees the guests.
        other = self.app.test_client()
        self.register(other, "bob@example.com")
        self.assertEqual(other.get("/dashboard/events/" + slug).status_code, 404)
        self.assertEqual(other.put("/api/events/" + slug, json=self.event_body()).status_code, 404)
        self.assertEqual(other.delete("/api/events/" + slug, json={}).status_code, 404)

    def test_join_emails_and_the_owner_sees_the_guest(self):
        slug = self.create().json["slug"]
        r = self.join(slug, note="See you there")
        self.assertEqual(r.status_code, 200, r.json)
        guest = self.db.one("SELECT * FROM event_guests")
        self.assertEqual((guest["name"], guest["people"], guest["note"]), ("Sara Khan", 2, "See you there"))
        self.assertEqual(len(guest["cancel_hash"]), 64)
        mail = self.last_email("sara@example.com").get_body(("plain",)).get_content()
        self.assertIn("Product launch", mail)
        self.assertIn("with 2 people", mail)
        self.assertIn("/e/%s/event.ics" % slug, mail)
        self.assertIn("/e/cancel?t=", mail)
        owner = self.last_email("ada@example.com")
        self.assertEqual(owner["Subject"], "Sara Khan is coming to Product launch")
        page = self.client.get("/dashboard/events/" + slug).data.decode()
        self.assertIn("sara@example.com", page)
        self.assertIn("See you there", page)
        # The same email can't join twice; programs that fill the hidden field get no place.
        self.assertEqual(self.join(slug).status_code, 409)
        self.assertEqual(self.join(slug, email="bot@example.com", company_site="x").status_code, 200)
        # Bad input and links.
        for change in ({"email": ""}, {"name": ""}, {"people": 11}, {"people": 0}, {"people": "2"}, {"note": "www.spam.example"},
                       {"token": "forged"}):
            self.assertEqual(self.join(slug, **dict({"email": "new@example.com"}, **change)).status_code, 400, change)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM event_guests")["n"], 1)
        # Emails to the owner can be switched off.
        self.client.put("/api/events/%s/notify" % slug, json={"on": False})
        before = len(self.outbox)
        self.assertEqual(self.join(slug, email="tom@example.com", name="Tom").status_code, 200)
        self.assertEqual([m["To"] for m in self.outbox[before:]], ["tom@example.com"])
        # Premium owners can download the list.
        self.assertEqual(self.client.get("/dashboard/events/%s/guests.xlsx" % slug).headers["Location"], "/account#plan")
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.get("/dashboard/events/%s/guests.xlsx" % slug).mimetype,
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    def test_places_and_closing(self):
        slug = self.create(max_people=3).json["slug"]
        self.assertEqual(self.join(slug, people=2).status_code, 200)
        r = self.join(slug, email="tom@example.com", people=2)
        self.assertEqual(r.status_code, 409)
        self.assertIn("Only 1 place left", r.json["error"])
        self.assertEqual(self.join(slug, email="tom@example.com", people=1).status_code, 200)
        page = self.app.test_client().get("/e/" + slug).data
        self.assertIn(b"This event is full", page)
        self.assertNotIn(b"join-form", page)
        self.assertEqual(self.join(slug, email="kim@example.com", people=1, token="x").status_code, 409)
        # Joining closes at the closing time, or when the event starts.
        other = self.create(closes=self.later(days=1)).json["slug"]
        self.db.run("UPDATE events SET closes_at = now() - interval '1 minute' WHERE slug = %s", (other,))
        self.assertEqual(self.join(other, token="x").status_code, 409)
        self.assertIn(b"Joining has closed", self.app.test_client().get("/e/" + other).data)
        self.db.run("UPDATE events SET closes_at = NULL, starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour' "
                    "WHERE slug = %s", (other,))
        self.assertIn(b"This event has ended", self.app.test_client().get("/e/" + other).data)

    def test_cant_come_link(self):
        slug = self.create().json["slug"]
        self.join(slug)
        mail = self.last_email("sara@example.com").get_body(("plain",)).get_content()
        token = re.search(r"/e/cancel\?t=([A-Za-z0-9_%-]+)", mail).group(1)
        from urllib.parse import unquote
        token = unquote(token)
        page = self.app.test_client().get("/e/cancel?t=" + token)
        self.assertIn(b"Can't come to Product launch?", page.data)
        self.assertIn("noindex", page.headers["X-Robots-Tag"])
        self.assertEqual(self.app.test_client().post("/api/e/cancel", json={"token": token}).status_code, 200)
        self.assertEqual(self.db.all("SELECT * FROM event_guests"), [])
        self.assertEqual(self.app.test_client().post("/api/e/cancel", json={"token": token}).status_code, 404)
        self.assertIn(b"doesn't work any more", self.app.test_client().get("/e/cancel?t=" + token).data)
        # Joining again works.
        self.assertEqual(self.join(slug).status_code, 200)

    def test_owner_removes_a_guest_and_deleting_the_event_removes_all(self):
        slug = self.create().json["slug"]
        self.join(slug)
        gid = self.db.one("SELECT id FROM event_guests")["id"]
        other = self.app.test_client()
        self.register(other, "bob@example.com")
        self.assertEqual(other.delete("/api/events/%s/guests/%d" % (slug, gid), json={}).status_code, 404)
        self.assertEqual(self.client.delete("/api/events/%s/guests/%d" % (slug, gid), json={}).status_code, 200)
        self.join(slug, email="tom@example.com")
        self.assertEqual(self.client.delete("/api/events/" + slug, json={}).status_code, 200)
        self.assertEqual(self.db.all("SELECT * FROM event_guests"), [])
        self.assertEqual(self.app.test_client().get("/e/" + slug).status_code, 404)

    def test_old_guests_are_deleted_after_90_days(self):
        from softcard import events
        old, recent = self.create().json["slug"], self.create(title="Next").json["slug"]
        self.join(old)
        self.join(old, email="tom@example.com", people=1)
        self.join(recent)
        self.db.run("UPDATE events SET starts_at = now() - interval '91 days', ends_at = now() - interval '91 days' WHERE slug = %s", (old,))
        with self.app.app_context():
            self.assertEqual(events.forget_old_guests(), 2)
            self.assertEqual(events.forget_old_guests(), 0)
        self.assertEqual(self.db.one("SELECT past_people FROM events WHERE slug = %s", (old,))["past_people"], 3)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM event_guests")["n"], 1)
        self.assertIn("deleted 90 days after the event", self.client.get("/dashboard/events/" + old).data.decode())

    def test_cover_picture(self):
        import base64, io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (2000, 1000), (20, 120, 110)).save(buf, "PNG")
        cover = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        slug = self.create(cover=cover).json["slug"]
        page = self.app.test_client().get("/e/" + slug).data.decode()
        src = re.search(r'class="event-cover" src="([^"]+)"', page).group(1)
        r = self.app.test_client().get(src)
        self.assertEqual(r.mimetype, "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(r.data)).size, (1600, 800))
        self.assertEqual(self.create(cover="data:image/png;base64,AAAA").status_code, 400)
        self.assertEqual(self.client.put("/api/events/" + slug, json=self.event_body(remove_cover=True)).status_code, 200)
        self.assertEqual(self.app.test_client().get("/e/%s/cover.jpg" % slug).status_code, 404)

    def full_details(self, **extra):
        profile = self.client.post("/api/profiles", json={"label": "Work", "data": dict(PROFILE)}).json["slug"]
        return self.event_body(**dict({
            "kind": "both", "venue": "Hotel Lakeview, Hall B", "place": "Gulshan 2, Dhaka", "online_url": "https://meet.example.com/abc",
            "price": "Free entry", "agenda": [{"time": "18:30", "title": "Doors open"}, {"time": "", "title": ""},
                                              {"time": "19:00", "title": "Keynote"}],
            "info": {"dress_code": "Smart casual", "bring": "", "parking": "Free in the basement"},
            "questions": [{"text": "Food allergies?", "required": True}, {"text": "Company name", "required": False}],
            "phone_required": True, "profile": profile,
            "contact": {"name": "Rafi", "email": "rafi@example.com", "phone": "+880 1711-000000", "whatsapp": "+880 1711-222333"}},
            **extra))

    def test_more_details_on_the_page(self):
        r = self.create(**self.full_details())
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        page = self.app.test_client().get("/e/" + slug).data.decode()
        for text in ("Hotel Lakeview, Hall B", "Gulshan 2, Dhaka", "Free entry", "Doors open", "Keynote", "Smart casual",
                     "Free in the basement", "Contact Rafi", 'href="mailto:rafi@example.com"', 'href="tel:+8801711000000"',
                     'href="https://wa.me/8801711222333"', "Food allergies?", "Company name",
                     "the link is sent to guests when they join", "maps/search"):
            self.assertIn(text, page)
        self.assertNotIn("What to bring", page)                     # empty lines aren't shown
        self.assertNotIn("meet.example.com", page)                  # the online link is only for guests
        self.assertRegex(page, r'class="event-softcard" href="[^"]+/p/[a-z0-9]{8}"[^>]*>.*@[a-z0-9]{8}')
        self.assertNotIn("meet.example.com", self.app.test_client().get("/e/%s/event.ics" % slug).data.decode())
        # The form shows what was saved.
        form = self.client.get("/dashboard/events/%s/edit" % slug).data.decode()
        for text in ('value="Doors open"', 'value="Food allergies?"', 'value="+880 1711-222333"', 'value="both" checked'):
            self.assertIn(text, form)
        # Online only: no venue, address or map; in person only: no online link kept.
        self.client.put("/api/events/" + slug, json=self.full_details(kind="online"))
        page = self.app.test_client().get("/e/" + slug).data.decode()
        self.assertNotIn("Hotel Lakeview", page)
        self.assertNotIn("maps/search", page)
        self.client.put("/api/events/" + slug, json=self.full_details(kind="in_person"))
        row = self.db.one("SELECT online_url, venue FROM events WHERE slug = %s", (slug,))
        self.assertEqual((row["online_url"], row["venue"]), ("", "Hotel Lakeview, Hall B"))

    def test_questions_phone_required_and_online_link_after_joining(self):
        slug = self.create(**self.full_details()).json["slug"]
        r = self.join(slug, phone="")
        self.assertEqual((r.status_code, r.json["field"]), (400, "phone"))
        r = self.join(slug, answers=["", "Acme"])
        self.assertEqual((r.status_code, r.json["field"]), (400, "answer_0"))
        r = self.join(slug, answers=["None"])
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["online_url"], "https://meet.example.com/abc")
        self.assertIn("meet.example.com/abc", self.last_email("sara@example.com").get_body(("plain",)).get_content())
        page = self.client.get("/dashboard/events/" + slug).data.decode()
        self.assertIn("<dt>Food allergies?</dt><dd>None</dd>", page)
        self.assertIn("<dt>Company name</dt><dd>—</dd>", page)
        self.assertIn("meet.example.com/abc", page)
        # The spreadsheet has a column for each question (Premium).
        import zipfile
        self.set_plan("ada@example.com", "premium")
        x = self.client.get("/dashboard/events/%s/guests.xlsx" % slug)
        with zipfile.ZipFile(io.BytesIO(x.data)) as z:
            sheet = " ".join(z.read(n).decode() for n in z.namelist() if n.endswith(".xml"))
        for text in ("Food allergies?", "Company name", "None"):
            self.assertIn(text, sheet)

    def test_guest_card(self):
        import json
        slug = self.create(**self.full_details()).json["slug"]
        r = self.join(slug, answers=["None"])
        url = r.json["pass_url"]
        self.assertRegex(url, r"/e/pass\?t=[\w-]{20,}$")
        self.assertIn(url, self.last_email("sara@example.com").get_body(("plain",)).get_content())
        path = url[url.index("/e/pass"):]
        page = self.app.test_client().get(path)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers["X-Robots-Tag"], "noindex, nofollow")
        html = page.data.decode()
        card = json.loads(re.search(r'id="card-data">(.*?)</script>', html, re.S).group(1))
        self.assertEqual((card["title"], card["guest"]["name"], card["guest"]["people"], card["qr"]),
                         ("Product launch", "Sara Khan", 2, url))
        self.assertEqual((card["layout"], card["accent"]), ("banner", "teal"))                         # Basic: the standard card
        self.assertNotIn("brand", card)                                                                  # no branding on any plan
        self.assertNotIn("meet.example.com", json.dumps(card))       # the card never has the online link
        self.assertIn("meet.example.com/abc", html)                  # but the guest sees it on the page
        self.assertEqual(self.app.test_client().get("/e/pass?t=wrongwrongwrongwrong").status_code, 404)
        # Leaving the list ends the card.
        cancel = re.search(r"/e/cancel\?t=([\w%-]+)", self.last_email("sara@example.com").get_body(("plain",)).get_content()).group(1)
        from urllib.parse import unquote
        self.app.test_client().post("/api/e/cancel", json={"token": unquote(cancel)})
        self.assertEqual(self.app.test_client().get(path).status_code, 404)

    def test_premium_design_and_logo(self):
        import base64, json
        from PIL import Image
        slug = self.create().json["slug"]
        body = {"accent": "rose", "layout": "split"}
        r = self.client.put("/api/events/%s/design" % slug, json=body)
        self.assertEqual(r.status_code, 403)                          # Basic: the standard design
        owner = self.client.get("/dashboard/events/" + slug).data.decode()
        self.assertIn("Upgrade to Premium", owner)
        self.assertIn('"layout": "banner"', owner)
        self.set_plan("ada@example.com", "premium")
        for bad, field in (({"accent": "neon"}, "accent"), ({"layout": "poster"}, "layout"),
                           ({"logo": "data:image/png;base64,AAAA"}, "logo")):
            r = self.client.put("/api/events/%s/design" % slug, json=dict(body, **bad))
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), bad)
        buf = io.BytesIO()
        Image.new("RGBA", (900, 300), (190, 18, 60, 255)).save(buf, "PNG")
        r = self.client.put("/api/events/%s/design" % slug,
                            json=dict(body, logo="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()))
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["design"], body)
        self.assertEqual(self.db.one("SELECT edits FROM events WHERE slug = %s", (slug,))["edits"], 0)   # not a change
        page = self.app.test_client().get("/e/" + slug).data.decode()
        self.assertIn("ev-accent-rose ev-layout-split", page)
        self.assertNotIn("Made with <strong>Softcard</strong>", page)
        logo = re.search(r'class="event-logo" src="([^"]+)"', page).group(1)
        self.assertEqual(self.app.test_client().get(logo).mimetype, "image/png")
        card = json.loads(re.search(r'id="card-data">(.*?)</script>', self.client.get("/dashboard/events/" + slug).data.decode(), re.S).group(1))
        self.assertEqual((card["accent"], card["layout"], card["logo"]), ("rose", "split", logo))
        # When Premium ends, the standard design is back (the choice is kept for later).
        self.set_plan("ada@example.com", "free")
        page = self.app.test_client().get("/e/" + slug).data.decode()
        self.assertIn("ev-accent-teal ev-layout-banner", page)
        self.assertNotIn("event-logo", page)
        self.assertEqual(self.client.put("/api/events/%s/design" % slug, json={"accent": "teal", "layout": "banner", "remove_logo": True}).status_code, 403)

    def test_validation_of_the_new_details(self):
        other = self.app.test_client()
        self.register(other, email="grace@example.com")
        theirs = other.post("/api/profiles", json={"label": "Work", "data": dict(PROFILE)}).json["slug"]
        cases = (({"kind": "party"}, "kind"), ({"profile": theirs}, "profile"),
                 ({"questions": [{"text": "Q%d" % n} for n in range(4)]}, "questions"),
                 ({"questions": [{"text": "Same"}, {"text": "same"}]}, "questions"),
                 ({"agenda": [{"time": "", "title": ""}, {"time": "19:00", "title": ""}]}, "agenda_1_title"),
                 ({"contact": {"email": "not an email"}}, "contact_email"),
                 ({"contact": {"whatsapp": "12"}}, "contact_whatsapp"),
                 ({"info": {"parking": "x" * 201}}, "info_parking"), ({"price": "x" * 81}, "price"))
        for extra, field in cases:
            r = self.create(**extra)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), extra)

    def test_forget_visitor_also_deletes_guests(self):
        from softcard import repo
        slug = self.create().json["slug"]
        self.join(slug)
        self.assertEqual(repo.forget_visitor(self.db, "SARA@example.com"), 1)
        self.assertEqual(self.db.all("SELECT * FROM event_guests"), [])

    def test_sidebar_on_the_signed_in_pages(self):
        self.create()
        for path in ("/dashboard", "/dashboard/events", "/dashboard/contacts", "/account"):
            page = self.client.get(path).data.decode()
            self.assertIn('class="app-side"', page, path)
            self.assertIn('href="/dashboard/events"', page)
            self.assertIn("Credits left", page)
            self.assertIn("2 of 3", page)
        self.assertIn('href="/dashboard/events" class="active"', self.client.get("/dashboard/events").data.decode())
        # Not on public pages, and not before the email is confirmed.
        self.assertNotIn('class="app-side"', self.client.get("/").data.decode())
        self.assertNotIn('class="app-side"', self.client.get("/qr").data.decode())
        fresh = self.app.test_client()
        self.register(fresh, "new@example.com", verify=False)
        self.assertNotIn('class="app-side"', fresh.get("/verify-email").data.decode())
        self.set_plan("ada@example.com", "premium")
        self.assertIn("No limit", self.client.get("/dashboard").data.decode())


class InvitationTests(HttpTestCase):
    """Invitations: quota, changes, photos, the private page, replies, the design and the end."""

    def setUp(self):
        super().setUp()
        self.register()
        self.db = self.app.extensions["softcard.db"]
        patch = mock.patch("softcard.invitations.FORM_MIN_SECONDS", -5)
        patch.start()
        self.addCleanup(patch.stop)

    @staticmethod
    def later(days=30, hour=16):
        from datetime import datetime, timedelta
        return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=0).strftime("%Y-%m-%dT%H:%M")

    def body(self, **extra):
        body = {"kind": "wedding", "names": ["Ayesha", "Rahim"], "intro": "Together with their families",
                "message": "Please come.\nWe would love to see you.", "photo": "", "starts": self.later(), "ends": "", "closes": "",
                "utc_offset": 360, "venue": "Garden Pavilion", "address": "Gulshan 2, Dhaka", "closing": "Thank you.",
                "story": [{"date": "2019", "text": "We met at university", "photo": ""}],
                "programme": [{"time": "16:00", "title": "Ceremony"}, {"time": "18:00", "title": "Dinner"}], "palette": "sage"}
        body.update(extra)
        return body

    def create(self, client=None, **extra):
        return (client or self.client).post("/api/invitations", json=self.body(**extra))

    def upload(self, client=None):
        r = (client or self.client).post("/api/invitations/photos", json={"photo": png_data_url((900, 1200))})
        self.assertEqual(r.status_code, 201, r.json)
        return r.json["key"]

    def token(self, slug):
        page = self.app.test_client().get("/i/" + slug).data.decode()
        found = re.search(r'data-token="([^"]+)"', page)
        return found and found.group(1)

    def reply(self, slug, ip="10.0.0.1", **data):
        body = {"name": "Sara Khan", "coming": True, "people": 2, "message": "", "token": self.token(slug)}
        body.update(data)
        return self.app.test_client().post("/api/i/%s/reply" % slug, json=body, environ_base={"REMOTE_ADDR": ip})

    def reply_email(self):
        return next((m for m in reversed(self.outbox) if m["To"] == "ada@example.com"
                     and m["Subject"].endswith("replied to your invitation")), None)

    def test_basic_invitations_use_credits_premium_no_limit(self):
        self.assertIn("3 of 3", self.client.get("/dashboard/invitations").data.decode())     # credits left
        for _ in range(3):
            r = self.create()
            self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        self.assertEqual(self.create().status_code, 403)
        self.assertEqual(self.client.get("/dashboard/invitations/new").headers["Location"], "/dashboard/invitations?quota=1")
        # Deleting doesn't give it back.
        self.assertEqual(self.client.delete("/api/invitations/" + slug, json={}).status_code, 200)
        self.assertEqual(self.create().status_code, 403)
        self.set_plan("ada@example.com", "premium")
        for _ in range(2):
            self.assertEqual(self.create().status_code, 201)
        page = self.client.get("/dashboard/invitations").data.decode()
        self.assertIn("No limit", page)
        self.assertIn("Ayesha &amp; Rahim", page)

    def test_choose_type_and_form(self):
        page = self.client.get("/dashboard/invitations/new").data.decode()
        self.assertIn('href="/dashboard/invitations/new/wedding"', page)
        self.assertEqual(self.client.get("/dashboard/invitations/new/wedding").status_code, 200)
        self.assertEqual(self.client.get("/dashboard/invitations/new/party").status_code, 404)
        self.assertEqual(self.client.post("/api/invitations", json=self.body(kind="party")).json["field"], "kind")

    def test_details_can_be_changed_five_times_design_doesnt_count(self):
        slug = self.create().json["slug"]
        for n in range(5):
            r = self.client.put("/api/invitations/" + slug, json=self.body(names=["Ayesha", "Rahim %d" % n]))
            self.assertEqual(r.status_code, 200, r.json)
            self.assertEqual(r.json["edits_left"], 4 - n)
        self.assertEqual(self.client.put("/api/invitations/" + slug, json=self.body()).status_code, 403)
        r = self.client.put("/api/invitations/%s/design" % slug, json={"palette": "midnight", "scenes": ["date", "place"]})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["scenes"], ["date", "place"])
        self.assertIn("Rahim 4", self.client.get("/dashboard/invitations/" + slug).data.decode())

    def test_validation(self):
        for change, field in (({"names": ["Ayesha", ""]}, "name_1"), ({"starts": ""}, "starts"),
                              ({"starts": "2001-01-01T10:00"}, "starts"), ({"utc_offset": None}, "starts"),
                              ({"ends": self.later(days=10)}, "ends"), ({"closes": self.later(days=40)}, "closes"),
                              ({"story": [{"date": "", "text": "", "photo": "0123456789abcdef"}]}, "story_0_text"),
                              ({"story": [{"date": "x", "text": "y", "photo": ""}] * 7}, "story"),
                              ({"programme": [{"time": "16:00", "title": ""}]}, "programme_0_title"),
                              ({"photo": "0123456789abcdef"}, "photo"), ({"photo": "../etc"}, "photo"),
                              ({"message": "x" * 501}, "message")):
            r = self.create(**change)
            self.assertEqual(r.status_code, 400, change)
            self.assertEqual(r.json["field"], field, change)

    def test_photos_are_attached_kept_and_removed(self):
        couple, story = self.upload(), self.upload()
        slug = self.create(photo=couple, story=[{"date": "2019", "text": "Met", "photo": story}]).json["slug"]
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertIn("/i/%s/p/%s.jpg" % (slug, couple), page)
        r = self.app.test_client().get("/i/%s/p/%s.jpg" % (slug, story))
        self.assertEqual((r.status_code, r.mimetype), (200, "image/jpeg"))
        self.assertEqual(r.headers["X-Robots-Tag"], "noindex, nofollow")
        # Only the owner sees photos through the dashboard address.
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.assertEqual(other.get("/dashboard/invitations/photos/%s.jpg" % couple).status_code, 404)
        self.assertEqual(self.client.get("/dashboard/invitations/photos/%s.jpg" % couple).status_code, 200)
        # Somebody else can't use the photo in their own invitation.
        self.assertEqual(self.create(client=other, photo=couple).json["field"], "photo")
        # Removing the story photo on save deletes it.
        self.assertEqual(self.client.put("/api/invitations/" + slug, json=self.body(photo=couple)).status_code, 200)
        self.assertEqual(self.app.test_client().get("/i/%s/p/%s.jpg" % (slug, story)).status_code, 404)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_photos")["n"], 1)
        # Bad uploads.
        self.assertEqual(self.client.post("/api/invitations/photos", json={"photo": "data:image/png;base64,AAAA"}).status_code, 400)
        self.assertEqual(self.client.post("/api/invitations/photos", json={"photo": png_data_url((20, 20))}).status_code, 400)

    def test_public_page_is_private_and_shows_the_scenes(self):
        slug = self.create().json["slug"]
        r = self.app.test_client().get("/i/" + slug)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("frame-ancestors 'self'", r.headers["Content-Security-Policy"])
        page = r.data.decode()
        for text in ("Ayesha", "Rahim", "Garden Pavilion", "We met at university", "Ceremony", "iv-palette-sage",
                     'data-scene="story"', 'data-scene="programme"', 'id="join-button"'):
            self.assertIn(text, page)
        self.assertNotIn("Made with Softcard", page)                                 # no branding on any plan
        self.assertNotIn("/sitemap", page)
        self.assertNotIn("/i/" + slug, self.app.test_client().get("/sitemap.xml").data.decode())
        # Scenes without content are skipped; hidden scenes aren't shown.
        self.client.put("/api/invitations/" + slug, json=self.body(story=[], programme=[]))
        self.client.put("/api/invitations/%s/design" % slug, json={"palette": "blush", "scenes": ["photo", "date"]})
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertNotIn('data-scene="story"', page)
        self.assertNotIn('data-scene="place"', page)
        self.assertIn('data-scene="date"', page)
        self.assertIn("iv-palette-blush", page)
        self.assertEqual(self.app.test_client().get("/i/zzzzzzz1").status_code, 404)

    def test_design_and_no_branding(self):
        slug = self.create().json["slug"]
        design = {"palette": "sage", "scenes": ["photo", "story", "date", "programme", "place"]}
        for bad in ({"palette": "pink"}, {"palette": "confetti"}, {"scenes": ["cover"]}, {"scenes": ["date", "date"]}):
            self.assertEqual(self.client.put("/api/invitations/%s/design" % slug, json=dict(design, **bad)).status_code, 400, bad)
        self.assertEqual(self.client.put("/api/invitations/%s/design" % slug, json=design).status_code, 200)
        for plan in ("free", "premium"):                                             # never "Made with Softcard"
            self.set_plan("ada@example.com", plan)
            self.assertNotIn("Made with Softcard", self.app.test_client().get("/i/" + slug).data.decode())
            self.assertNotIn("Premium invitations don", self.client.get("/dashboard/invitations/" + slug).data.decode())

    def test_engagement(self):
        self.set_plan("ada@example.com", "premium")
        photo = self.upload()
        body = {k: v for k, v in self.body(kind="engagement", palette="emerald", photo=photo).items() if k not in ("story", "programme")}
        r = self.client.post("/api/invitations", json=dict(body, story=[{"date": "x", "text": "y", "photo": ""}]))
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        inv = self.db.one("SELECT kind, title, content, palette FROM invitations WHERE slug = %s", (slug,))
        self.assertEqual((inv["kind"], inv["title"], inv["palette"]), ("engagement", "Ayesha & Rahim", "emerald"))
        self.assertNotIn("story", inv["content"])                   # an engagement has no story or programme
        page = self.app.test_client().get("/i/" + slug).data.decode()
        for scene in ("cover", "names", "photo", "date", "place", "closing"):
            self.assertIn('data-scene="%s"' % scene, page)
        for scene in ("story", "programme", "reply"):
            self.assertNotIn('data-scene="%s"' % scene, page)
        self.assertIn("The engagement of", page)
        self.assertIn("are engaged", page)
        self.assertIn("iv-palette-emerald", page)
        self.assertIn('class="cv-rings"', page)
        self.assertIn("/i/%s/p/%s.jpg" % (slug, photo), page)
        self.assertIn("A message for Ayesha &amp; Rahim", page)
        # Its own palettes and scenes.
        r = self.client.put("/api/invitations/%s/design" % slug, json={"palette": "blush", "scenes": ["date"]})
        self.assertEqual(r.status_code, 400)
        r = self.client.put("/api/invitations/%s/design" % slug, json={"palette": "rosegold", "scenes": ["date", "photo"]})
        self.assertEqual(r.json["scenes"], ["date", "photo"])
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertNotIn('data-scene="place"', page)
        self.assertLess(page.index('data-scene="date"'), page.index('data-scene="photo"'))
        # The form shows only what an engagement has.
        form = self.client.get("/dashboard/invitations/%s/edit" % slug).data.decode()
        self.assertIn('id="f-name_1"', form)
        self.assertNotIn('id="story"', form)
        self.assertNotIn('id="programme"', form)
        self.assertEqual(self.reply(slug).status_code, 200)

    def test_birthday(self):
        self.set_plan("ada@example.com", "premium")
        keys = [self.upload() for _ in range(3)]
        body = {"kind": "birthday", "name": "Ayesha", "age": 30, "intro": "", "message": "", "starts": self.later(), "ends": "",
                "closes": "", "utc_offset": 360, "venue": "Our home", "address": "Gulshan 2, Dhaka", "closing": "",
                "photos": [{"photo": keys[0], "text": "Age 5"}, {"photo": keys[1], "text": ""}, {"photo": "", "text": "no photo"},
                           {"photo": keys[2], "text": "Last summer"}], "palette": "party"}
        r = self.client.post("/api/invitations", json=body)
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        inv = self.db.one("SELECT id, title, content FROM invitations WHERE slug = %s", (slug,))
        self.assertEqual(inv["title"], "Ayesha's birthday")
        self.assertEqual(inv["content"]["age"], 30)
        self.assertEqual([p["photo"] for p in inv["content"]["photos"]], [keys[0], keys[1], keys[2]])   # a caption alone is dropped
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_photos WHERE invitation_id = %s", (inv["id"],))["n"], 3)
        page = self.app.test_client().get("/i/" + slug).data.decode()
        for scene in ("cover", "age", "photos", "date", "place", "closing"):
            self.assertIn('data-scene="%s"' % scene, page)
        self.assertIn("Ayesha's</span> Birthday", page)
        self.assertIn("Ayesha is turning 30", page)
        self.assertIn("You&#39;re invited to", page)                 # the default first line
        self.assertIn("Age 5", page)
        self.assertIn("iv-palette-party", page)
        self.assertIn('class="ck-candle c-4"', page)
        self.assertEqual(page.count("/i/%s/p/%s.jpg" % (slug, keys[0])), 3)   # link preview, big number, print
        self.assertIn("A message for Ayesha <span>", page)
        # Without age and photos: the first letter, and no photo scene.
        r = self.client.put("/api/invitations/" + slug, json=dict(body, age=None, photos=[], name="Bilal"))
        self.assertEqual(r.status_code, 200, r.json)
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertIn(">B</text>", page)
        self.assertNotIn('data-scene="photos"', page)
        self.assertNotIn("is turning", page)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_photos WHERE invitation_id = %s", (inv["id"],))["n"], 0)
        # Checks.
        for bad, field in ((dict(body, name=""), "name"), (dict(body, age=0), "age"), (dict(body, age=131), "age"),
                           (dict(body, age="ten"), "age"), (dict(body, photos=[{"photo": "0123456789abcdef", "text": ""}]), "photos_0_text"),
                           (dict(body, photos=[{"photo": keys[0]}] * 7), "photos")):
            r = self.client.post("/api/invitations", json=bad)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), bad)
        form = self.client.get("/dashboard/invitations/%s/edit" % slug).data.decode()
        self.assertIn('id="f-age"', form)
        self.assertIn('id="photos"', form)
        self.assertNotIn('id="f-name_1"', form)
        self.assertEqual(self.reply(slug).status_code, 200)
        self.assertIn("Bilal&#39;s birthday", self.client.get("/dashboard/invitations").data.decode())

    def party_body(self, **extra):
        body = {"kind": "house_party", "host": "Sara & Imran", "wording": "home", "title": "", "intro": "", "message": "",
                "starts": self.later(hour=19), "ends": "", "closes": "", "utc_offset": 360, "venue": "Our flat, Banani",
                "address": "House 12, Road 5, Banani, Dhaka", "closing": "", "hide_address": True, "kids": True, "pets": False,
                "bring": "Something to drink", "dress": "", "parking": "",
                "whatson": [{"icon": "food", "text": "Biryani"}, {"icon": "bogus", "text": "Board games"}, {"icon": "music", "text": ""}],
                "palette": "cosy"}
        body.update(extra)
        return body

    def test_basic_invitations_stay_live_for_the_set_days(self):
        from datetime import datetime, timedelta, timezone
        from softcard import repo, usage
        db = self.app.extensions["softcard.db"]
        self.assertTrue(repo.save_usage_settings(db, {"free_credits": 3, "emails": {},
                                                      "limits": dict(usage.DEFAULTS["limits"], invitation_days=40)}, None, 0))
        r = self.create(starts=self.later(days=45))
        self.assertEqual((r.status_code, r.json["field"]), (400, "starts"))
        self.assertIn("40 days", r.json["error"])
        slug = self.create().json["slug"]                                 # 30 days ahead
        self.assertIn("Live until", self.client.get("/dashboard/invitations/" + slug).data.decode())
        self.assertEqual(self.client.put("/api/invitations/" + slug, json=self.body(starts=self.later(days=60))).status_code, 400)
        # On the last day, the end of the day is cut to the time it stops being live.
        until = db.one("SELECT live_until FROM invitations WHERE slug = %s", (slug,))["live_until"]
        last = (until + timedelta(hours=6) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")   # an hour before, in UTC+6
        self.assertEqual(self.client.put("/api/invitations/" + slug, json=self.body(starts=last)).status_code, 200)
        self.assertEqual(db.one("SELECT ends_at FROM invitations WHERE slug = %s", (slug,))["ends_at"], until)
        db.run("UPDATE invitations SET live_until = now() - interval '1 minute' WHERE slug = %s", (slug,))
        self.assertIn("ended", self.app.test_client().get("/i/" + slug).data.decode().lower())

    def test_house_party(self):
        r = self.client.post("/api/invitations", json=self.party_body())
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        inv = self.db.one("SELECT title, content FROM invitations WHERE slug = %s", (slug,))
        self.assertEqual(inv["title"], "Our new home \u00b7 Sara & Imran")
        self.assertEqual([w["icon"] for w in inv["content"]["whatson"]], ["food", "other"])     # unknown picture -> other; empty line dropped
        page = self.app.test_client().get("/i/" + slug).data.decode()
        for scene in ("cover", "door", "room", "whatson", "when", "reply"):
            self.assertIn('data-scene="%s"' % scene, page)
        self.assertIn("Our new home", page)
        self.assertIn("Our flat, Banani", page)
        self.assertNotIn("Road 5", page)                                   # the address is only for guests who come
        self.assertNotIn("google.com/maps", page)
        self.assertIn("shown here after you reply", page)
        self.assertIn("Kids welcome", page)
        self.assertNotIn("Pets welcome", page)
        self.assertIn('data-vars="{&#34;--ha&#34;: &#34;', page)
        r = self.reply(slug, coming=False, people=0)
        self.assertNotIn("address", r.json)
        r = self.reply(slug, ip="10.0.0.2")
        self.assertEqual(r.json["address"], "Our flat, Banani, House 12, Road 5, Banani, Dhaka")
        self.assertTrue(r.json["map_url"].startswith("https://www.google.com/maps/"))
        # Without hiding, the address is on the page.
        self.client.put("/api/invitations/" + slug, json=self.party_body(hide_address=False, wording="party"))
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertIn("Road 5", page)
        self.assertIn("A house party", page)
        self.set_plan("ada@example.com", "premium")
        r = self.client.post("/api/invitations", json=self.party_body(host=""))
        self.assertEqual((r.status_code, r.json["field"]), (400, "host"))

    def business_body(self, **extra):
        body = {"kind": "business", "occasion": "opening", "wording": "formal", "company": "Nova Coffee", "title": "Opening of our new shop",
                "logo": "", "host": "Rahim Chowdhury", "host_title": "Managing Director", "intro": "", "message": "Please join us.",
                "starts": self.later(hour=10), "ends": "", "closes": "", "utc_offset": 360, "venue": "Nova Coffee Gulshan",
                "address": "Road 11, Gulshan 2, Dhaka", "closing": "", "photos": [], "parking": "Behind the building", "entrance": "",
                "bring": "", "contact_name": "Nadia", "contact_phone": "+880 1700 000000", "ask_diet": True, "ask_vehicle": False,
                "facts": [{"value": "1,250", "suffix": "+", "label": "cups a day"}, {"value": "", "suffix": "", "label": ""}],
                "programme": [{"time": "10:00", "title": "Ribbon cutting", "who": "Rahim Chowdhury"}], "whatson": [],
                "palette": "#0E7C66"}
        body.update(extra)
        return body

    def test_business_opening(self):
        self.set_plan("ada@example.com", "premium")
        r = self.client.post("/api/invitations/photos", json={"photo": png_data_url((300, 300)), "kind": "logo"})
        self.assertEqual(r.status_code, 201, r.json)
        logo = r.json["key"]
        self.assertEqual(self.client.get(r.json["url"]).mimetype, "image/png")
        photo = self.upload()
        r = self.client.post("/api/invitations", json=self.business_body(logo=logo, photos=[{"photo": photo, "text": "Our roastery"}]))
        self.assertEqual(r.status_code, 201, r.json)
        slug = r.json["slug"]
        inv = self.db.one("SELECT title, palette, content FROM invitations WHERE slug = %s", (slug,))
        self.assertEqual((inv["title"], inv["palette"]), ("Opening of our new shop \u00b7 Nova Coffee", "#0e7c66"))
        self.assertEqual(inv["content"]["facts"], [{"value": 1250, "suffix": "+", "label": "cups a day"}])
        page = self.app.test_client().get("/i/" + slug).data.decode()
        for scene in ("logo", "invite", "building", "about", "programme", "when", "reply"):
            self.assertIn('data-scene="%s"' % scene, page)
        for scene in ("tour", "whatson"):
            self.assertNotIn('data-scene="%s"' % scene, page)
        self.assertIn("You are cordially invited", page)
        self.assertIn('href="/i/%s/theme.css?c=0e7c66"' % slug, page)
        self.assertIn("iv-palette-brand", page)
        self.assertIn('data-count="1250"', page)
        self.assertIn("Managing Director", page)
        self.assertIn('class="pg-who">Rahim Chowdhury', page)
        self.assertIn('href="tel:+8801700000000"', page)
        self.assertIn('id="r-diet"', page)
        self.assertNotIn('id="r-vehicle"', page)
        self.assertIn("rb-scissors", page)
        logo_url = "/i/%s/p/%s.jpg" % (slug, logo)
        self.assertIn(logo_url, page)
        self.assertEqual(self.app.test_client().get(logo_url).mimetype, "image/png")
        css = self.app.test_client().get("/i/%s/theme.css" % slug)
        self.assertEqual(css.mimetype, "text/css")
        self.assertIn("--btn: #0e7c66;", css.data.decode())
        # Replies carry the company and job title.
        r = self.reply(slug, company="Acme Ltd", job_title="Buyer", diet="Vegetarian", vehicle="DHA-1234")
        self.assertEqual(r.status_code, 200, r.json)
        row = self.db.one("SELECT company, job_title, diet, vehicle FROM invitation_replies")
        self.assertEqual(tuple(row.values()), ("Acme Ltd", "Buyer", "Vegetarian", ""))      # no vehicle asked
        owner = self.client.get("/dashboard/invitations/" + slug).data.decode()
        self.assertIn("Buyer \u00b7 Acme Ltd", owner)
        self.assertIn('type="color"', owner)
        sheet = self.client.get("/dashboard/invitations/%s/replies.xlsx" % slug)
        self.assertEqual(sheet.status_code, 200)
        # The company colour, and the occasion stays.
        r = self.client.put("/api/invitations/%s/design" % slug, json={"palette": "blush", "scenes": ["invite"]})
        self.assertEqual(r.status_code, 400)
        r = self.client.put("/api/invitations/%s/design" % slug, json={"palette": "#FFD400", "scenes": ["invite", "when"]})
        self.assertEqual(r.json["palette"], "#ffd400")
        r = self.client.put("/api/invitations/" + slug, json=self.business_body(occasion="visit", logo=logo))
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(self.db.one("SELECT content FROM invitations WHERE slug = %s", (slug,))["content"]["occasion"], "opening")
        for bad, field in ((self.business_body(company=""), "company"), (self.business_body(title=""), "title"),
                           (self.business_body(occasion="party"), "occasion"),
                           (self.business_body(facts=[{"value": "lots", "suffix": "", "label": "x"}]), "facts_0_value"),
                           (self.business_body(facts=[{"value": "5", "suffix": "", "label": ""}]), "facts_0_label"),
                           (self.business_body(programme=[{"time": "10:00", "title": "", "who": ""}]), "programme_0_title")):
            r = self.client.post("/api/invitations", json=bad)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), bad)

    def test_business_visit_and_get_together(self):
        self.set_plan("ada@example.com", "premium")
        keys = [self.upload(), self.upload()]
        r = self.client.post("/api/invitations", json=self.business_body(
            occasion="visit", wording="friendly", facts=[], photos=[{"photo": k, "text": "Step %d" % i} for i, k in enumerate(keys)]))
        self.assertEqual(r.status_code, 201, r.json)
        page = self.app.test_client().get("/i/" + r.json["slug"]).data.decode()
        for scene in ("logo", "invite", "tour", "programme", "when", "reply"):
            self.assertIn('data-scene="%s"' % scene, page)
        self.assertNotIn('data-scene="building"', page)
        self.assertIn('class="gd gd-l"', page)
        self.assertIn("Can you make it?", page)
        self.assertIn("Getting there", page)
        self.assertIn("Step 1", page)
        r = self.client.post("/api/invitations", json=self.business_body(
            occasion="together", facts=[], programme=[], whatson=[{"icon": "food", "text": "Dinner"}, {"icon": "talk", "text": "A short talk"}]))
        page = self.app.test_client().get("/i/" + r.json["slug"]).data.decode()
        for scene in ("logo", "invite", "whatson", "when", "reply"):
            self.assertIn('data-scene="%s"' % scene, page)
        self.assertNotIn('data-scene="programme"', page)                  # empty: skipped
        self.assertIn("#ic-talk", page)
        form = self.client.get("/dashboard/invitations/new/business?occasion=visit").data.decode()
        self.assertIn('value="visit" checked', form)

    def test_company_colours_stay_readable(self):
        from softcard.invitations import brand_colours, contrast, _rgb
        for brand in ("#ffd400", "#ffffff", "#000000", "#0e7c66", "#e11d48", "#7dd3fc", "#808080"):
            c = brand_colours(brand)
            self.assertGreaterEqual(contrast(_rgb(c["--accent"]), _rgb(c["--bg"])), 4.5, brand)
            self.assertGreaterEqual(contrast(_rgb(c["--btn-ink"]), _rgb(c["--btn"])), 4.5, brand)
            self.assertGreaterEqual(contrast(_rgb(c["--ink"]), _rgb(c["--bg"])), 7, brand)

    def test_choosing_the_type(self):
        page = self.client.get("/dashboard/invitations/new").data.decode()
        for kind in ("wedding", "engagement", "birthday", "house_party", "business"):
            self.assertIn('href="/dashboard/invitations/new/%s"' % kind, page)
            self.assertEqual(self.client.get("/dashboard/invitations/new/" + kind).status_code, 200)
        self.assertIn('href="/dashboard/invitations/new/business"', page)
        self.assertNotIn("Coming soon", page)
        self.assertIn("Confetti", self.client.get("/dashboard/invitations/new/birthday").data.decode())

    def test_replies_counts_email_and_spreadsheet(self):
        slug = self.create().json["slug"]
        r = self.reply(slug)
        self.assertEqual(r.status_code, 200, r.json)
        email = self.reply_email()
        self.assertIsNotNone(email)
        self.assertIn("Sara Khan is coming", email.get_body(("plain",)).get_content())
        self.assertEqual(self.reply(slug, name="Bob", coming=False, people=5).status_code, 200)
        inv = self.db.one("SELECT (SELECT coalesce(sum(people), 0) FROM invitation_replies WHERE coming) AS coming, "
                          "(SELECT people FROM invitation_replies WHERE name = 'Bob') AS bob")
        self.assertEqual((inv["coming"], inv["bob"]), (2, 0))
        page = self.client.get("/dashboard/invitations/" + slug).data.decode()
        self.assertIn("Sara Khan", page)
        self.assertIn("1 can't come", page)
        # Bad replies.
        for change, field in (({"name": ""}, "name"), ({"coming": "yes"}, "coming"), ({"people": 11}, "people"),
                              ({"message": "see https://spam.example"}, "message")):
            self.assertEqual(self.reply(slug, **change).json.get("field"), field, change)
        self.assertEqual(self.reply(slug, token="bad").status_code, 400)
        self.assertEqual(self.reply(slug, company_site="x").status_code, 200)        # a program filled the hidden field
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_replies")["n"], 2)
        # Emails off.
        self.client.put("/api/invitations/%s/notify" % slug, json={"on": False})
        self.outbox.clear()
        self.reply(slug, name="Cara")
        self.assertIsNone(self.reply_email())
        # The spreadsheet is Premium; removing a reply.
        self.assertEqual(self.client.get("/dashboard/invitations/%s/replies.xlsx" % slug).headers["Location"], "/account#plan")
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.get("/dashboard/invitations/%s/replies.xlsx" % slug).status_code, 200)
        reply_id = self.db.one("SELECT id FROM invitation_replies WHERE name = 'Cara'")["id"]
        self.assertEqual(self.client.delete("/api/invitations/%s/replies/%d" % (slug, reply_id), json={}).status_code, 200)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_replies")["n"], 2)

    def test_replies_close_and_the_invitation_ends(self):
        slug = self.create().json["slug"]
        self.client.put("/api/invitations/%s/replies" % slug, json={"on": False})
        self.assertEqual(self.reply(slug).status_code, 409)
        page = self.app.test_client().get("/i/" + slug).data.decode()
        self.assertIn("Replies closed", page)
        self.assertNotIn('id="reply-form"', page)
        self.client.put("/api/invitations/%s/replies" % slug, json={"on": True})
        token = self.token(slug)
        self.db.run("UPDATE invitations SET closes_at = now() - interval '1 minute'")
        self.assertEqual(self.reply(slug, token=token).status_code, 409)
        # After the end, the page shows nothing of the invitation, and its photos are gone.
        self.db.run("UPDATE invitations SET starts_at = now() - interval '2 days', ends_at = now() - interval '1 day', closes_at = NULL")
        r = self.app.test_client().get("/i/" + slug)
        page = r.data.decode()
        self.assertEqual(r.status_code, 200)
        self.assertIn("This invitation has ended", page)
        for text in ("Ayesha", "Rahim", "Garden Pavilion", "Ceremony"):
            self.assertNotIn(text, page)

    def test_old_replies_and_photos_are_deleted(self):
        from softcard import invitations
        couple = self.upload()
        slug = self.create(photo=couple).json["slug"]
        self.reply(slug)
        self.reply(slug, name="Bob", coming=False)
        self.upload()                                                   # never saved with an invitation
        self.db.run("UPDATE invitation_photos SET created_at = now() - interval '2 days' WHERE invitation_id IS NULL")
        self.db.run("UPDATE invitations SET starts_at = now() - interval '92 days', ends_at = now() - interval '91 days'")
        with self.app.app_context():
            self.assertEqual(invitations.forget_old(), 2)
            self.assertEqual(invitations.forget_old(), 0)
        self.assertEqual(self.db.one("SELECT past_coming FROM invitations")["past_coming"], 2)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM invitation_photos")["n"], 0)
        self.assertIn("deleted 90 days after the invitation ended", self.client.get("/dashboard/invitations/" + slug).data.decode())

    def test_other_accounts_cant_touch_it(self):
        slug = self.create().json["slug"]
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.assertEqual(other.get("/dashboard/invitations/" + slug).status_code, 404)
        self.assertEqual(other.put("/api/invitations/" + slug, json=self.body()).status_code, 404)
        self.assertEqual(other.delete("/api/invitations/" + slug, json={}).status_code, 404)
        self.assertEqual(other.put("/api/invitations/%s/design" % slug, json={"palette": "sage", "scenes": []}).status_code, 404)

    def test_sidebar_shows_invitations(self):
        page = self.client.get("/dashboard/invitations").data.decode()
        self.assertIn('href="/dashboard/invitations" class="active"', page)
        self.assertIn("Credits left", page)


class OverviewTests(HttpTestCase):
    """The dashboard's first page, the account menu in the header and the sidebar."""

    def setUp(self):
        super().setUp()
        self.register(email="ada.lovelace@example.com")
        self.db = self.app.extensions["softcard.db"]

    def test_overview_totals_and_lists(self):
        page = self.client.get("/dashboard").data.decode()
        self.assertIn("Welcome back, ada.lovelace", page)
        self.assertIn("Create your first profile", page)
        slug = self.create_profile().json["slug"]
        self.app.test_client().get("/p/" + slug, headers={"User-Agent": "Mozilla/5.0"})
        self.db.run("UPDATE received_contacts SET seen = true")
        page = self.client.get("/dashboard").data.decode()
        self.assertRegex(page, r"Profile views</span>\s*<strong>1</strong>")
        self.assertIn("/dashboard/p/%s/stats" % slug, page)
        self.assertIn("Upgrade to Premium", page)               # per day is Premium
        self.assertNotIn('data-chart="views"', page)
        self.set_plan("ada.lovelace@example.com", "premium")
        page = self.client.get("/dashboard").data.decode()
        self.assertIn('data-chart="views"', page)
        self.assertIn('id="stats-data"', page)
        # The profile list moved to /dashboard/profiles.
        self.assertIn('data-slug="%s"' % slug, self.client.get("/dashboard/profiles").data.decode())
        self.assertEqual(self.client.get("/dashboard/new").status_code, 200)

    def test_account_menu_and_header(self):
        page = self.client.get("/").data.decode()
        self.assertIn("data-user-menu", page)
        self.assertIn(">AL<", page)                              # initials from the email
        self.assertIn("<strong>ada.lovelace</strong>", page)
        self.assertIn("ada.lovelace@example.com", page)
        self.assertIn('<a href="/dashboard">', page)
        self.assertIn("data-logout", page)
        self.assertIn('href="/qr"', page)
        self.assertNotIn('href="/articles"', page)              # no published article yet
        # A profile photo is never used: a profile can be for someone else.
        slug = self.create_profile().json["slug"]
        self.assertNotIn('/p/%s/photo.jpg' % slug, self.client.get("/").data.decode())
        # Logged out: no menu, the usual links.
        anon = self.app.test_client().get("/").data.decode()
        self.assertNotIn("data-user-menu", anon)
        self.assertIn('href="/login"', anon)

    def test_account_picture(self):
        out = io.BytesIO()
        Image.new("RGBA", (600, 300), (15, 118, 110, 255)).save(out, "PNG")
        png = "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
        self.assertIn("Upload a picture", self.client.get("/account").data.decode())
        self.assertEqual(self.client.get("/account/picture.jpg").status_code, 404)
        for bad in ("", "data:image/svg+xml;base64,PHN2Zz4=", "data:image/png;base64,bm90IGFuIGltYWdl", 5):
            r = self.client.put("/api/account/picture", json={"picture": bad})
            self.assertEqual((r.status_code, r.json["field"]), (400, "picture"), bad)
        self.assertEqual(self.client.put("/api/account/picture", json={"picture": png}).status_code, 200)
        page = self.client.get("/").data.decode()
        self.assertIn('src="/account/picture.jpg?v=', page)
        self.assertNotIn(">AL<", page)
        pic = self.client.get("/account/picture.jpg")
        self.assertEqual((pic.status_code, pic.mimetype), (200, "image/jpeg"))
        self.assertTrue(pic.headers["Cache-Control"].startswith("private"))
        with Image.open(io.BytesIO(pic.data)) as img:
            self.assertEqual((img.format, img.size), ("JPEG", (256, 256)))       # the middle square, made small
        self.assertIn("Change picture", self.client.get("/account").data.decode())
        # Only the account itself can see it.
        self.assertEqual(self.app.test_client().get("/account/picture.jpg").status_code, 302)
        other = self.app.test_client()
        self.register(other, email="grace@example.com")
        self.assertEqual(other.get("/account/picture.jpg").status_code, 404)
        self.assertEqual(self.app.test_client().put("/api/account/picture", json={"picture": png}).status_code, 401)
        # Removing it brings the initials back.
        self.assertEqual(self.client.delete("/api/account/picture", json={}).status_code, 200)
        self.assertIn(">AL<", self.client.get("/").data.decode())
        self.assertEqual(self.client.get("/account/picture.jpg").status_code, 404)

    def test_sidebar_items(self):
        page = self.client.get("/dashboard").data.decode()
        side = page[page.index('class="app-side"'):page.index("</aside>")]
        for href in ("/dashboard", "/dashboard/profiles", "/dashboard/events", "/dashboard/contacts", "/account"):
            self.assertIn('href="%s"' % href, side)
        self.assertIn('href="/dashboard" class="active"', side)
        self.assertIn("Basic · Free", side)
        self.assertIn("Your limits", side)
        self.assertIn('href="/dashboard/profiles" class="active"', self.client.get("/dashboard/profiles").data.decode())
        self.assertIn('href="/dashboard/profiles" class="active"', self.client.get("/dashboard/new").data.decode())


class LegacyCardTests(HttpTestCase):
    """Cards from QR Contact 1.x keep working at /c/<id>."""

    def setUp(self):
        super().setUp()
        store = Storage(self.tmp)
        vcf = vc.build_vcard(validate_contact(contact(name="Zoë Ångström")), "u", jpeg_b64())
        self.cid, self.token = store.create(vcf)

    def test_serve_per_platform(self):
        ios = self.client.get("/c/" + self.cid, headers={"User-Agent": IPHONE_UA})
        self.assertEqual(ios.headers["Content-Type"], "text/x-vcard; charset=utf-8")
        self.assertIn("FN:Zoë Ångström", ios.data.decode())
        for ua in (ANDROID_UA, IPHONE_CHROME_UA, ""):
            page = self.client.get("/c/" + self.cid, headers={"User-Agent": ua})
            self.assertEqual(page.mimetype, "text/html")
            self.assertIn("Zoë Ångström", page.data.decode())
            self.assertIn('href="/c/%s.vcf"' % self.cid, page.data.decode())
        dl = self.client.get("/c/%s.vcf?download=1" % self.cid)
        self.assertIn('attachment; filename="Zoe-Angstrom.vcf"', dl.headers["Content-Disposition"])

    def test_delete_and_creation_removed(self):
        self.assertEqual(self.client.post("/api/contacts", json=contact()).status_code, 404)   # creation removed
        self.assertEqual(self.client.delete("/api/contacts/" + self.cid, json={"token": "x"}).status_code, 404)
        self.assertEqual(self.client.delete("/api/contacts/" + self.cid, json={"token": self.token}).status_code, 200)
        self.assertEqual(self.client.get("/c/" + self.cid).status_code, 404)

    def test_bad_ids(self):
        for path in ("/c/abcdefgh", "/c/..%2F..%2Fetc%2Fpasswd", "/c/ABC", "/c/abcdefgh.vcf"):
            self.assertEqual(self.client.get(path).status_code, 404, path)


class ManageTests(HttpTestCase):
    def run_manage(self, *args, inputs=()):
        from unittest import mock
        from softcard import manage
        answers = iter(inputs)
        with mock.patch.dict(os.environ, {"DATABASE_URL": TEST_DB}),                 mock.patch("builtins.input", lambda prompt="": next(answers)),                 mock.patch("getpass.getpass", lambda prompt="": next(answers)):
            return manage.main(list(args))

    def test_first_admin_from_prompt(self):
        self.assertEqual(self.run_manage("has-admin"), 1)
        # Too short three times: nothing is created.
        self.assertEqual(self.run_manage("create-admin", inputs=["Boss@Example.com"] + ["short"] * 3), 1)
        self.assertEqual(self.run_manage("has-admin"), 1)
        self.assertEqual(self.run_manage("create-admin", inputs=[
            "Boss@Example.com", "long enough password", "different password",   # mismatch, retried
            "long enough password", "long enough password"]), 0)
        self.assertEqual(self.run_manage("has-admin"), 0)
        self.assertEqual(self.run_manage("create-admin", "boss@example.com"), 1)  # already exists
        self.assertEqual(self.run_manage("admin-password", "boss@example.com",
                                         inputs=["another long password", "another long password"]), 0)


class AdminTests(HttpTestCase):
    ADMIN = "https://admin.softcard.online"

    def setUp(self):
        super().setUp()
        from werkzeug.security import generate_password_hash
        from softcard import repo
        repo.create_admin(self.app.extensions["softcard.db"], "boss@example.com",
                          generate_password_hash("first admin password"), "manager")
        self.admin = self.app.test_client()

    def get(self, path, client=None):
        return (client or self.admin).get(self.ADMIN + path)

    def post(self, path, data=None, client=None, csrf=True, csrf_from=None):
        client = client or self.admin
        data = dict(data or {})
        if csrf:
            page = client.get(self.ADMIN + (csrf_from or ("/login" if path == "/login" else "/account"))).data.decode()
            data["csrf"] = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        return client.post(self.ADMIN + path, data=data)

    def login(self, client=None, email="boss@example.com", password="first admin password"):
        return self.post("/login", {"email": email, "password": password, "next": "/"}, client)

    def test_usage_settings_and_credit_gifts(self):
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        self.login()
        page = self.get("/usage").data.decode()
        self.assertIn("Free credits for every Basic account", page)
        self.assertIn("Nothing saved yet: 3 free credits", page)
        self.assertIn("Days a Basic event stays live", page)
        base = re.search(r'name="base" value="(\d+)"', page).group(1)
        limits = {"free_profiles": "2", "premium_profiles": "30", "event_edits": "4", "invitation_edits": "5",
                  "event_days": "60", "invitation_days": "120", "job_edits": "3", "job_days": "30",
                  "premium_alive": "2"}
        self.assertEqual(self.post("/usage", dict(limits, base=base, free_credits="many")).status_code, 400)
        self.assertEqual(self.post("/usage", dict(limits, base=base, free_credits="7", event_days="0")).status_code, 400)
        self.assertEqual(self.post("/usage", dict(limits, base=base, free_credits="7", premium_profiles="1")).status_code, 400)
        r = self.post("/usage", dict(limits, base=base, free_credits="7", email_contact_received="1", email_event_joined="1"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(repo.usage_settings(db)["data"], {"free_credits": 7, "emails": {
            "contact_received": True, "event_guest": False, "event_joined": True, "invitation_reply": False,
            "job_application": False},
            "limits": {"free_profiles": 2, "premium_profiles": 30, "event_edits": 4, "invitation_edits": 5,
                       "event_days": 60, "invitation_days": 120, "job_edits": 3, "job_days": 30,
                       "premium_alive": 2}})
        self.assertIn("Live 60 / 120 / 30 days<br>Animated Profiles 2", self.get("/usage").data.decode())
        self.assertIn("boss@example.com", self.get("/usage").data.decode())          # the history
        self.assertEqual(self.post("/usage", dict(limits, base=base, free_credits="8")).status_code, 302)   # stale form
        self.assertEqual(repo.usage_settings(db)["data"]["free_credits"], 7)
        # A user's page: credits, and a gift.
        self.register()
        uid = db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]
        self.assertIn("7 left of 7", self.get("/users/%d" % uid).data.decode())
        self.assertEqual(self.post("/users/%d/credits" % uid, {"credits": "0"}).status_code, 302)
        self.assertEqual(repo.credit_totals(db, uid)["added"], 0)
        self.post("/users/%d/credits" % uid, {"credits": "2", "note": "Sorry for the trouble"})
        page = self.get("/users/%d" % uid).data.decode()
        self.assertIn("9 left of 9", page)
        self.assertIn("Added by boss@example.com", page)
        self.assertIn("Sorry for the trouble", page)
        self.assertIn("9 of 9", self.client.get("/dashboard/events").data.decode())
        # The user's own Account page: balance and history, without the admin's note or email.
        repo.add_credits(db, uid, -1, "event", "gone-event")              # an event deleted since
        page = self.client.get("/account").data.decode()
        self.assertIn('id="credits"', page)
        self.assertIn("8 of 9", page)
        self.assertIn("Gift from Softcard", page)
        self.assertIn("Event: deleted", page)
        self.assertNotIn("Free credits on Basic", page)                # only on the Transactions page
        self.assertIn('href="/account/credits"', page)
        self.assertNotIn("Sorry for the trouble", page)
        self.assertNotIn("boss@example.com", page)
        for i in range(3):
            repo.add_credits(db, uid, 1, "grant", "note %d" % i)
        page = self.client.get("/account").data.decode()
        self.assertEqual(page.count("Gift from Softcard"), 3)            # the newest 3
        self.assertNotIn("Event: deleted", page)
        page = self.client.get("/account/credits").data.decode()
        self.assertEqual(page.count("Gift from Softcard"), 4)            # all of them
        self.assertIn("Event: deleted", page)
        self.assertIn("Free credits on Basic", page)
        self.assertIn("11 of 12", page)
        self.assertNotIn("note 1", page)
        self.assertIn('aria-current="page"', page)                       # the sidebar, on Account

    def test_forgot_and_reset_admin_password(self):
        self.login()                                                   # a session that must end
        anon = self.app.test_client()
        before = len(self.outbox)
        r = self.post("/forgot-password", {"email": "nobody@example.com"}, anon, csrf_from="/forgot-password")
        self.assertIn("Check your email", r.data.decode())
        self.assertEqual(len(self.outbox), before)                     # unknown: same page, no email
        self.post("/forgot-password", {"email": "BOSS@example.com"}, anon, csrf_from="/forgot-password")
        body = self.last_email("boss@example.com", "admin_password_reset").get_body(("plain",)).get_content()
        token = re.search(r"https://admin\.softcard\.online/reset-password\?token=([A-Za-z0-9_%-]+)", body).group(1)
        count = len(self.outbox)
        self.post("/forgot-password", {"email": "boss@example.com"}, anon, csrf_from="/forgot-password")
        self.assertEqual(len(self.outbox), count)                      # one link a minute

        page = self.get("/reset-password?token=" + token, anon).data.decode()
        self.assertIn("Choose a new password", page)
        form = {"token": token, "new_password": "ninechars", "repeat_password": "ninechars"}
        self.assertIn("at least 10", self.post("/reset-password", form, anon, csrf_from="/forgot-password")
                      .data.decode())
        form.update(new_password="a brand new admin pw", repeat_password="a brand new admin pw")
        r = self.post("/reset-password", form, anon, csrf_from="/forgot-password")
        self.assertTrue(r.headers["Location"].endswith("/login"))
        self.assertIn("reset with an emailed link", self.last_email("boss@example.com", "admin_password_changed")
                      .get_body(("plain",)).get_content())
        self.assertEqual(self.get("/").status_code, 302)              # the old session is over
        self.assertEqual(self.login(self.app.test_client()).status_code, 401)   # old password
        self.assertEqual(self.login(self.app.test_client(), password="a brand new admin pw").status_code, 302)
        self.assertEqual(self.post("/reset-password", form, anon, csrf_from="/forgot-password").status_code, 400)
        self.assertIn("This link has expired", self.get("/reset-password?token=nope" * 3, anon).data.decode())

    def test_change_admin_email(self):
        self.login()
        self.add_admin("taken@example.com", "viewer")
        r = self.post("/account/email", {"new_email": "new@example.com", "current_password": "wrong"})
        self.assertIn("incorrect", self.get("/account").data.decode())
        self.assertIsNone(self.last_email("new@example.com"))
        self.post("/account/email", {"new_email": "taken@example.com", "current_password": "first admin password"})
        self.assertIn("Another admin already uses", self.get("/account").data.decode())
        self.post("/account/email", {"new_email": "New@Example.com", "current_password": "first admin password"})
        self.assertIn("Waiting for confirmation", self.get("/account").data.decode())
        body = self.last_email("new@example.com", "admin_email_confirm").get_body(("plain",)).get_content()
        self.assertIn("boss@example.com", body)
        token = re.search(r"/confirm-email\?token=([A-Za-z0-9_%-]+)", body).group(1)

        anon = self.app.test_client()
        self.assertIn("Confirm your new email", self.get("/confirm-email?token=" + token, anon).data.decode())
        from softcard import repo
        self.assertTrue(repo.get_admin_by_email(self.app.extensions["softcard.db"], "boss@example.com"))  # GET changes nothing
        r = self.post("/confirm-email", {"token": token}, anon, csrf_from="/confirm-email?token=" + token)
        self.assertTrue(r.headers["Location"].endswith("/login"))
        self.assertIn("new@example.com", self.last_email("boss@example.com", "admin_email_changed")
                      .get_body(("plain",)).get_content())
        self.assertEqual(self.get("/").status_code, 302)              # logged out everywhere
        self.assertEqual(self.login(self.app.test_client()).status_code, 401)
        self.assertEqual(self.login(self.app.test_client(), email="new@example.com").status_code, 302)
        self.assertEqual(self.post("/confirm-email", {"token": token}, anon,
                                   csrf_from="/forgot-password").status_code, 400)

    def test_cancel_admin_email_change(self):
        self.login()
        self.post("/account/email", {"new_email": "new@example.com", "current_password": "first admin password"})
        self.post("/account/email/cancel")
        self.assertNotIn("Waiting for confirmation", self.get("/account").data.decode())
        body = self.last_email("new@example.com", "admin_email_confirm").get_body(("plain",)).get_content()
        token = re.search(r"/confirm-email\?token=([A-Za-z0-9_%-]+)", body).group(1)
        self.assertIn("This link has expired", self.get("/confirm-email?token=" + token).data.decode())

    def test_admin_password_change_notice(self):
        self.login()
        self.post("/account", {"current_password": "first admin password", "new_password": "another long password",
                               "repeat_password": "another long password"})
        self.assertIsNotNone(self.last_email("boss@example.com", "admin_password_changed"))

    def test_admin_host_only(self):
        r = self.get("/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/login?next=/"))
        self.assertIn("noindex", r.headers["X-Robots-Tag"])
        login = self.get("/login")
        self.assertEqual(login.status_code, 200)
        self.assertIn("form-action 'self'", login.headers["Content-Security-Policy"])
        # The main site has no admin pages and no link to the panel.
        for path in ("/users", "/admins", "/logout"):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        self.assertNotIn("admin", self.client.get("/").data.decode().lower())
        # The site's own pages are not served on the admin host.
        self.assertEqual(self.get("/dashboard").status_code, 404)
        self.assertEqual(self.get("/qr").status_code, 404)

    def test_sponsors_page(self):
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        repo.create_sponsor(db, "Acme Ltd", "https://acme.example", "", b"PNG-fake")
        self.login()
        html = self.get("/sponsors").data.decode()
        self.assertIn("Acme Ltd", html)
        self.assertIn("Unpaid", html)
        self.assertEqual(self.get("/sponsors/1/logo.png").status_code, 200)

    def test_login_and_logout(self):
        self.assertEqual(self.login(password="wrong password").status_code, 401)
        r = self.login()
        self.assertEqual(r.status_code, 302)
        self.assertIn("qrc_admin=", r.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", r.headers["Set-Cookie"])
        self.assertIn("Overview", self.get("/").data.decode())
        self.post("/logout")
        self.assertEqual(self.get("/").status_code, 302)

    def test_csrf_and_site_session_rejected(self):
        self.login()
        self.assertEqual(self.post("/admins", {"email": "x@example.com", "password": "long enough pw"},
                                   csrf=False).status_code, 403)
        # A site session is no admin session.
        self.register()
        cookie = self.client.get_cookie("qrc_session")
        intruder = self.app.test_client()
        intruder.set_cookie("qrc_admin", cookie.value, domain="admin.softcard.online")
        self.assertEqual(self.get("/", intruder).status_code, 302)

    def test_manage_users(self):
        self.register()
        r = self.create_profile()
        slug = r.json["slug"]
        self.login()
        users = self.get("/users").data.decode()
        self.assertIn("ada@example.com", users)
        self.assertIn("ada@example.com", self.get("/users?q=ADA&plan=free&status=active").data.decode())
        self.assertNotIn("ada@example.com", self.get("/users?plan=premium").data.decode())
        self.assertNotIn("ada@example.com", self.get("/users?q=%25_x").data.decode())
        detail = self.get("/users/1").data.decode()
        self.assertIn("/p/" + slug, detail)
        self.assertEqual(self.get("/users/999").status_code, 404)

        # Complimentary Premium, then removed: the premium content is hidden again (but kept).
        self.post("/users/1/plan", {"plan": "premium"})
        self.client.put("/api/profiles/" + slug, json={"label": "", "data": PROFILE})
        self.assertIn("Analyst", self.app.test_client().get("/p/" + slug).data.decode())
        self.assertIn("ada@example.com", self.get("/users?plan=premium").data.decode())
        self.post("/users/1/plan", {"plan": "free"})
        self.assertNotIn("Analyst", self.app.test_client().get("/p/" + slug).data.decode())
        self.assertIn("ada@example.com", self.get("/users?plan=free").data.decode())

        # Suspend: logged out, cannot log in, profile offline. Reactivate restores it.
        self.post("/users/1/status", {"action": "suspend"})
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        r = self.client.post("/api/auth/login", json={"email": "ada@example.com", "password": "correct horse battery"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.app.test_client().get("/p/" + slug).status_code, 404)
        self.assertIn("ada@example.com", self.get("/users?status=suspended").data.decode())
        self.post("/users/1/status", {"action": "activate"})
        self.assertEqual(self.app.test_client().get("/p/" + slug).status_code, 200)

        # Delete needs the email typed in.
        self.post("/users/1/delete", {"confirm_email": "nope"})
        self.assertEqual(self.get("/users/1").status_code, 200)
        self.post("/users/1/delete", {"confirm_email": "ada@example.com"})
        self.assertEqual(self.get("/users/1").status_code, 404)
        self.assertEqual(self.app.test_client().get("/p/" + slug).status_code, 404)
        # Deleted without "block": the email may register again.
        self.assertEqual(self.register(self.app.test_client()).status_code, 201)

    def test_delete_and_block(self):
        self.register()
        self.login()
        self.assertIn('name="block" value="1" checked', self.get("/users/1").data.decode())
        self.post("/users/1/delete", {"confirm_email": "ada@example.com", "block": "1", "reason": "Vulgar photo"})
        self.assertEqual(self.get("/users/1").status_code, 404)
        page = self.get("/blocked").data.decode()
        self.assertIn("ada@example.com", page)
        self.assertIn("Vulgar photo", page)
        r = self.register(self.app.test_client(), email="ADA@example.com")
        self.assertEqual((r.status_code, r.json["field"]), (403, "email"))
        self.assertIn("support@softcard.online", r.json["error"])
        # Unblocked: can register again.
        self.post("/blocked/remove", {"email": "ada@example.com"})
        self.assertIn("No email is blocked.", self.get("/blocked").data.decode())
        self.assertEqual(self.register(self.app.test_client()).status_code, 201)

    def test_block_list_page(self):
        self.login()
        self.assertEqual(self.post("/blocked", {"email": "spam@example.com", "reason": "Spam"}).status_code, 302)
        self.assertIn("spam@example.com", self.get("/blocked?q=SPAM").data.decode())
        self.assertNotIn("spam@example.com", self.get("/blocked?q=other").data.decode())
        self.assertEqual(self.register(email="spam@example.com").status_code, 403)
        # An address with an account must be deleted from the user page instead.
        self.register(self.app.test_client(), email="real@example.com")
        self.assertEqual(self.post("/blocked", {"email": "real@example.com"}).status_code, 400)
        self.assertEqual(self.post("/blocked", {"email": "not an email"}).status_code, 400)

    def test_admins_and_password(self):
        self.login()
        r = self.post("/admins", {"email": "new@example.com", "password": "short pw", "role": "viewer"})
        self.assertIn("at least 10 characters", r.data.decode())
        r = self.post("/admins", {"email": "New@Example.com", "password": "second admin password", "role": "manager"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("new@example.com", self.get("/admins").data.decode())
        second = self.app.test_client()
        self.assertEqual(self.login(second, "new@example.com", "second admin password").status_code, 302)

        self.post("/admins/1/delete")                       # cannot remove yourself
        self.assertIn("boss@example.com", self.get("/admins").data.decode())

        # Changing the password logs out the admin's other sessions.
        other = self.app.test_client()
        self.login(other)
        r = self.post("/account", {"current_password": "first admin password",
                                   "new_password": "a brand new password", "repeat_password": "a brand new password"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.get("/", other).status_code, 302)
        self.assertEqual(self.get("/").status_code, 200)
        self.assertEqual(self.login(self.app.test_client()).status_code, 401)
        self.assertEqual(self.login(self.app.test_client(), password="a brand new password").status_code, 302)

        self.post("/admins/1/delete", client=second)          # the second manager removes the first
        self.assertEqual(self.get("/").status_code, 302)
        from softcard import repo
        self.assertEqual(repo.delete_admin(self.app.extensions["softcard.db"], 2), "last_manager")
        self.assertIn("new@example.com", self.get("/admins", second).data.decode())

    def add_admin(self, email, role):
        r = self.post("/admins", {"email": email, "password": "long enough password", "role": role})
        self.assertEqual(r.status_code, 302, r.data)
        client = self.app.test_client()
        self.assertEqual(self.login(client, email, "long enough password").status_code, 302)
        return client

    def test_menu_groups(self):
        """People, Content and Settings: grouped, the current one marked, and only what the role may open."""
        self.login()
        viewer = self.add_admin("viewer@example.com", "viewer")

        def menu(page):
            nav = re.search(r'<nav class="nav" id="admin-nav".*?</nav>', page, re.S).group(0)
            groups = re.findall(r'<summary class="nav-link( active)?">.*?</svg> (\w+)', nav)
            return [g for _, g in groups], [g for active, g in groups if active], re.findall(r'href="(/[a-z]*)"', nav)

        groups, current, links = menu(self.get("/prices").data.decode())
        self.assertEqual(groups, ["People", "Content", "Settings"])
        self.assertEqual(current, ["Settings"])
        self.assertEqual(links, ["/", "/analytics", "/users", "/sponsors", "/blocked", "/jobs", "/articles", "/emails", "/prices", "/ads",
                                 "/usage", "/admins", "/account"])
        self.assertIn('href="/prices" class="active" aria-current="page"', self.get("/prices").data.decode())
        self.assertEqual(menu(self.get("/").data.decode())[1], [])

        groups, current, links = menu(self.get("/articles", viewer).data.decode())
        self.assertEqual(groups, ["People", "Content"])
        self.assertEqual(links, ["/", "/users", "/sponsors", "/blocked", "/jobs", "/articles", "/account"])
        self.assertIn('href="/articles" class="active" aria-current="page"', self.get("/articles", viewer).data.decode())

    def test_add_sponsor(self):
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        self.login()
        viewer = self.add_admin("viewer@example.com", "viewer")
        editor = self.add_admin("editor@example.com", "editor")

        def png(size=(300, 100)):
            out = io.BytesIO()
            Image.new("RGBA", size, (29, 78, 216, 255)).save(out, "PNG")
            return io.BytesIO(out.getvalue())

        def form(**extra):
            data = {"name": "Acme Ltd", "website": "acme.example", "email": "hi@acme.example",
                    "duration_n": "3", "duration_unit": "month", "logo": (png(), "acme.png")}
            data.update(extra)
            return data

        page = self.get("/sponsors").data.decode()
        self.assertIn("0 of 12 spots in use", page)
        self.assertIn('name="duration_n"', page)
        self.assertNotIn('name="duration_n"', self.get("/sponsors", viewer).data.decode())     # viewers only look
        self.assertEqual(self.post("/sponsors", form(), viewer, csrf_from="/sponsors").status_code, 403)

        for bad, text in (({"name": ""}, "Company or name"), ({"duration_n": "0"}, "how long"),
                          ({"duration_unit": "decade"}, "how long"), ({"logo": (io.BytesIO(b""), "")}, "Choose the"),
                          ({"logo": (io.BytesIO(b"not an image"), "x.png")}, "logo"),
                          ({"email": "nope"}, "Email")):
            r = self.post("/sponsors", form(**bad), editor, csrf_from="/sponsors")
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn(text, r.data.decode(), bad)

        # A big logo file (over the panel's usual 64 KB requests) is shrunk; one over 5 MB is refused politely.
        big = io.BytesIO()
        Image.frombytes("RGB", (800, 800), os.urandom(800 * 800 * 3)).save(big, "PNG")
        self.assertGreater(len(big.getvalue()), 1_000_000)
        r = self.post("/sponsors", form(name="Big Co", logo=(io.BytesIO(big.getvalue()), "big.png")), editor, csrf_from="/sponsors")
        self.assertEqual(r.status_code, 400)                    # read and processed (pure noise is too detailed)
        self.assertIn("too detailed", r.data.decode())
        r = self.post("/sponsors", form(logo=(io.BytesIO(b"x" * (6 * 1024 * 1024)), "huge.png")), editor, csrf_from="/sponsors")
        self.assertEqual(r.status_code, 413)
        self.assertIn("larger than 5 MB", r.data.decode())

        r = self.post("/sponsors", form(), editor, csrf_from="/sponsors")
        self.assertEqual(r.status_code, 302, r.data.decode()[:300])
        row = db.one("SELECT status, manual, ends_at - starts_at AS d, website FROM sponsors")
        self.assertEqual((row["status"], row["manual"], row["website"]), ("active", True, "https://acme.example"))
        self.assertTrue(89 <= row["d"].days <= 92)
        self.assertIn("Added by editor@example.com", self.get("/sponsors").data.decode())
        self.assertIn('alt="Acme Ltd"', self.client.get("/").get_data(as_text=True))

        # Every spot in use: no form, and the server refuses.
        for i in range(11):
            repo.add_sponsor(db, "Filler %d" % i, "", "", b"png", "1 month", 1, 12)
        page = self.get("/sponsors").data.decode()
        self.assertIn("12 of 12 spots in use", page)
        self.assertNotIn('name="duration_n"', page)
        self.assertEqual(self.post("/sponsors", form(name="Late Co"), editor, csrf_from="/sponsors").status_code, 409)
        self.assertIsNone(repo.add_sponsor(db, "Late Co", "", "", b"png", "1 month", 1, 12))

    def test_roles(self):
        self.register()
        self.login()
        viewer = self.add_admin("viewer@example.com", "viewer")
        editor = self.add_admin("editor@example.com", "editor")

        # Viewer: reads everything about users, changes nothing, no admin pages.
        self.assertIn("ada@example.com", self.get("/users", viewer).data.decode())
        page = self.get("/users/1", viewer).data.decode()
        self.assertIn("view-only access", page)
        self.assertNotIn('action="/users/1/plan"', page)
        self.assertNotIn('href="/admins"', page)
        for path, data in (("/users/1/plan", {"plan": "premium"}), ("/users/1/status", {"action": "suspend"}),
                           ("/users/1/delete", {"confirm_email": "ada@example.com"}),
                           ("/admins", {"email": "x@example.com", "password": "long enough password", "role": "manager"}),
                           ("/admins/3/role", {"role": "manager"}), ("/admins/1/delete", {}),
                           ("/blocked", {"email": "x@example.com"}), ("/blocked/remove", {"email": "x@example.com"})):
            self.assertEqual(self.post(path, data, viewer).status_code, 403, path)
        self.assertEqual(self.get("/admins", viewer).status_code, 403)
        self.assertEqual(self.get("/blocked", viewer).status_code, 200)
        self.assertIn('class="plan-opt', self.get("/users/1").data.decode())       # but the manager sees controls

        # Editor: manages users, not admins.
        self.assertEqual(self.post("/users/1/plan", {"plan": "premium"}, editor).status_code, 302)
        self.assertIn("ada@example.com", self.get("/users?plan=premium").data.decode())
        self.assertEqual(self.get("/admins", editor).status_code, 403)
        self.assertEqual(self.post("/admins/2/role", {"role": "manager"}, editor).status_code, 403)

        # Manager: changes roles; effective on the next request, no new login needed.
        self.post("/admins/2/role", {"role": "editor"})
        self.assertEqual(self.post("/users/1/status", {"action": "suspend"}, viewer).status_code, 302)
        self.post("/admins/3/role", {"role": "viewer"})
        self.assertEqual(self.post("/users/1/status", {"action": "activate"}, editor).status_code, 403)
        self.assertEqual(self.post("/admins/1/role", {"role": "viewer"}).status_code, 302)   # not your own role
        self.assertIn("cannot change your own role", self.get("/admins").data.decode())
        self.assertEqual(self.post("/admins/2/role", {"role": "boss"}).status_code, 400)

        # Never zero managers, even through the database functions.
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        self.assertEqual(repo.set_admin_role(db, 1, "editor"), "last_manager")
        self.post("/admins/2/role", {"role": "manager"})
        self.assertEqual(repo.set_admin_role(db, 1, "editor"), "ok")
        self.assertEqual(self.get("/admins").status_code, 403)                     # boss is an editor now


    # ------------------------------------------------------ two-step sign-in

    def tf_code(self, secret, ahead=0):
        return TwoFactorTests.code(self, secret, ahead)

    def tf_switch_on(self):
        r = self.post("/account/two-factor/start", {"current_password": "first admin password"})
        self.assertTrue(r.headers["Location"].endswith("/account/two-factor"))
        page = self.get("/account/two-factor").get_data(as_text=True)
        secret = re.search(r"<code>([A-Z2-7 ]+)</code>", page).group(1).replace(" ", "")
        self.assertIn('data-otpauth="otpauth://totp/Softcard%20Admin:boss%40example.com?secret=' + secret, page)
        r = self.post("/account/two-factor", {"code": "000000"}, csrf_from="/account/two-factor")
        self.assertIn("That code isn", r.get_data(as_text=True))
        r = self.post("/account/two-factor", {"code": self.tf_code(secret, -1)}, csrf_from="/account/two-factor")
        codes = re.findall(r"<li>([a-z2-9]{4}-[a-z2-9]{4})</li>", r.get_data(as_text=True))
        self.assertEqual(len(codes), 10)
        return secret, codes

    def test_tf_admin_switch_on_login_and_reset(self):
        self.login()
        other = self.app.test_client()
        self.login(other)
        secret, codes = self.tf_switch_on()
        self.assertIn("switched on", self.last_email("boss@example.com", "admin_two_factor")
                      .get_body(("plain",)).get_content())
        self.assertEqual(self.get("/").status_code, 200)
        self.assertEqual(self.get("/", other).status_code, 302)          # other sessions are logged out
        self.assertIn("10 recovery codes left", self.get("/account").get_data(as_text=True))

        anon = self.app.test_client()
        r = self.login(anon)
        self.assertTrue(r.headers["Location"].endswith("/login/two-factor"))
        self.assertEqual(self.get("/", anon).status_code, 302)
        r = self.post("/login/two-factor", {"code": "000000"}, anon, csrf_from="/login/two-factor")
        self.assertEqual(r.status_code, 401)
        r = self.post("/login/two-factor", {"code": codes[0]}, anon, csrf_from="/login/two-factor")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.get("/", anon).status_code, 200)
        self.assertIn("9 recovery codes left", self.last_email("boss@example.com", "admin_two_factor")
                      .get_body(("plain",)).get_content())

        # A second manager can reset it; nobody can reset their own here.
        from werkzeug.security import generate_password_hash
        from softcard import repo
        repo.create_admin(self.app.extensions["softcard.db"], "second@example.com",
                          generate_password_hash("second admin password"), "manager")
        second = self.app.test_client()
        self.login(second, "second@example.com", "second admin password")
        boss_id = repo.get_admin_by_email(self.app.extensions["softcard.db"], "boss@example.com")["id"]
        self.assertIn("Reset 2-step", self.get("/admins", second).get_data(as_text=True))
        r = self.post("/admins/%d/two-factor" % boss_id, {}, second)
        self.assertEqual(r.status_code, 302)
        self.assertIn("by a manager", self.last_email("boss@example.com", "admin_two_factor")
                      .get_body(("plain",)).get_content())
        self.assertEqual(self.login(self.app.test_client()).headers["Location"], "/")

    def test_tf_admin_switch_off_needs_password_and_code(self):
        self.login()
        secret, _ = self.tf_switch_on()
        self.post("/account/two-factor/disable", {"current_password": "first admin password", "code": "000000"})
        self.assertIn("Two-step sign-in</h2><span class=\"badge badge-ok\"", self.get("/account").get_data(as_text=True))
        r = self.post("/account/two-factor/disable", {"current_password": "first admin password",
                                                      "code": self.tf_code(secret, 1)})
        self.assertEqual(r.status_code, 302)
        self.assertIn("Off. Switch it on", self.get("/account").get_data(as_text=True))
        self.assertEqual(self.login(self.app.test_client()).headers["Location"], "/")


WEBHOOK_SECRET = "pdl_ntfset_test_secret"


class ArticleTests(HttpTestCase):
    """Written in the admin panel, read at /articles."""
    ADMIN = AdminTests.ADMIN
    get, post, login, add_admin = AdminTests.get, AdminTests.post, AdminTests.login, AdminTests.add_admin

    def setUp(self):
        HttpTestCase.setUp(self)
        from werkzeug.security import generate_password_hash
        from softcard import repo
        self.db = self.app.extensions["softcard.db"]
        repo.create_admin(self.db, "boss@example.com", generate_password_hash("first admin password"), "manager")
        self.admin, self.anon = self.app.test_client(), self.app.test_client()
        self.login()

    def page(self, aid, client=None):
        return self.get("/articles/%d" % aid, client).get_data(as_text=True)

    def seen(self, aid):
        return re.search(r'name="seen" value="([^"]+)"', self.page(aid)).group(1).replace("&#43;", "+")

    def new(self, title="How to scan a code"):
        r = self.post("/articles", {"title": title})
        self.assertEqual(r.status_code, 302)
        return int(r.headers["Location"].rsplit("/", 1)[1])

    def save(self, aid, action="save", **fields):
        data = {"title": "How to scan a code", "slug": "scan", "description": "", "body": "", "cover": "", "action": action,
                "seen": self.seen(aid)}
        return self.post("/articles/%d" % aid, dict(data, **fields))

    def publish(self, aid, **fields):
        return self.save(aid, "publish", **dict({"description": "Short", "body": "Some text."}, **fields))

    def read(self, path, status=200):
        r = self.anon.get(path)
        self.assertEqual(r.status_code, status, path)
        return r.get_data(as_text=True)

    def test_draft_publish_change_unpublish(self):
        aid = self.new("It's big: how big?")
        self.assertIn('value="its-big-how-big"', self.page(aid))
        self.assertEqual(self.save(aid, body="First words").status_code, 302)
        self.read("/articles/scan", 404)
        self.assertNotIn("/articles", self.read("/sitemap.xml"))
        self.assertNotIn('href="/articles"', self.read("/"))
        r = self.save(aid, "publish", body="First words")
        self.assertEqual(r.status_code, 400)                                  # no description yet
        self.assertIn("First words</textarea>", r.get_data(as_text=True))     # nothing typed is lost
        self.assertEqual(self.publish(aid, body="First words").status_code, 302)
        html = self.read("/articles/scan")
        self.assertIn("<p>First words</p>", html)
        self.assertIn('<link rel="canonical" href="https://softcard.online/articles/scan">', html)
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
        self.assertEqual((data["@type"], data["headline"]), ("Article", "How to scan a code"))
        self.assertIn("https://softcard.online/articles/scan<", self.read("/sitemap.xml"))
        for path in ("/articles", "/qr/wifi"):
            self.assertIn('href="/articles/scan"', self.read(path))
        self.assertIn('href="/articles"', self.read("/"))
        # The draft of the next version isn't shown.
        self.save(aid, body="Second words", description="Short")
        self.assertIn("First words", self.read("/articles/scan"))
        self.assertIn("Unpublished changes", self.get("/articles").get_data(as_text=True))
        self.post("/articles/%d/state" % aid, {"action": "discard"})
        self.assertNotIn("Second words", self.page(aid))
        self.post("/articles/%d/state" % aid, {"action": "unpublish"})
        self.read("/articles/scan", 404)
        self.assertIn("noindex", self.read("/articles"))
        self.post("/articles/%d/state" % aid, {"action": "delete"})
        self.assertEqual(self.get("/articles/%d" % aid).status_code, 404)

    def test_addresses(self):
        a, b = self.new(), self.new()
        self.assertIn('value="how-to-scan-a-code-2"', self.page(b))
        self.publish(a, slug="one")
        self.publish(a, slug="two")
        r = self.anon.get("/articles/one")
        self.assertEqual((r.status_code, r.headers["Location"]), (301, "/articles/two"))
        for slug in ("one", "two"):
            self.assertEqual(self.publish(b, slug=slug).status_code, 409)
        for bad in ("", "media", "a b", "-a", "a--b", "x" * 81, "ক"):
            self.assertEqual(self.save(b, slug=bad).status_code, 400, bad)
        self.publish(a, slug="one")                                           # back again
        self.read("/articles/one")
        self.assertEqual(self.anon.get("/articles/two").headers["Location"], "/articles/one")
        self.assertIn('value="article"', self.page(self.new("স্ক্যান")))
        # A link to an article that isn't published is pointed out.
        self.publish(a, slug="one", body="[b](/articles/not-there) and [a](/articles/one)")
        self.assertIn("published: not-there.", self.page(a))

    def test_text_is_safe(self):
        from softcard.articles import render_body
        html = render_body('# Big\n\n<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n[x](javascript:alert(1)) '
                           '[y](data:text/html,x) [z](https://example.com)\n\n'
                           '![a"b](/articles/media/abcdefghijkl-800x600.webp "Say \\"hi\\" <b>")\n\n'
                           '![no](https://evil.example/x.png) ![no](//evil.example/x.png)\n\n| a | b |\n|---|--:|\n| 1 | 2 |')
        for bad in ("<script", "<img src=x", 'href="javascript', 'href="data:', "evil.example", "style=", "<b>", "<h1"):
            self.assertNotIn(bad, html)
        self.assertIn("<h2>Big</h2>", html)
        self.assertIn('<a href="https://example.com" target="_blank" rel="noopener">z</a>', html)
        self.assertIn('<figure><img src="/articles/media/abcdefghijkl-800x600.webp" alt="a&#34;b" width="800" height="600" loading="lazy">'
                      "<figcaption>Say &#34;hi&#34; &lt;b&gt;</figcaption></figure>", html)
        self.assertIn('<td class="al-right">2</td>', html)
        r = self.save(self.new(), body="![x](https://evil.example/x.png)")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Upload the picture", r.get_data(as_text=True))
        html = self.post("/articles/preview", {"title": "<script>1</script>", "body": "<script>2</script>**b**"}).get_data(as_text=True)
        self.assertNotIn("<script", html)
        self.assertIn("<strong>b</strong>", html)

    def upload(self, aid, raw):
        return self.post("/articles/%d/pictures" % aid, {"picture": (io.BytesIO(raw), "a.jpg")})

    def test_pictures(self):
        aid = self.new()
        buf, exif = io.BytesIO(), Image.Exif()
        exif[0x0112] = 6                                                      # taken with the phone turned
        Image.effect_noise((2000, 1000), 60).convert("RGB").save(buf, "JPEG", quality=90, exif=exif)
        self.assertGreater(len(buf.getvalue()), 64 * 1024)
        r = self.upload(aid, buf.getvalue())
        self.assertEqual(r.status_code, 201)
        name = r.json["name"]
        self.assertRegex(name, r"^[a-z0-9]{12}-1000x2000$")
        for kind, size in (("webp", (1000, 2000)), ("jpg", (1200, 630))):
            with Image.open(io.BytesIO(self.anon.get("/articles/media/%s.%s" % (name, kind)).data)) as img:
                self.assertEqual((img.size, dict(img.getexif())), (size, {}))
        self.assertEqual(self.get("/articles/media/%s.jpg" % name).status_code, 200)
        self.publish(aid, cover=name, body="![x](/articles/media/%s.webp)" % name)
        self.assertIn('content="https://softcard.online/articles/media/%s.jpg"' % name, self.read("/articles/scan"))
        self.assertIn("/articles/media/%s.jpg" % name, self.read("/articles"))
        self.assertEqual(self.post("/articles/%d/pictures/%s/delete" % (aid, name)).status_code, 409)
        self.publish(aid)
        self.assertEqual(self.post("/articles/%d/pictures/%s/delete" % (aid, name)).status_code, 200)
        self.assertEqual(self.anon.get("/articles/media/%s.webp" % name).status_code, 404)
        self.assertEqual(self.upload(aid, b"<svg xmlns='http://www.w3.org/2000/svg'/>").status_code, 400)
        self.assertEqual(self.upload(aid, b"x" * (13 * 1024 * 1024)).status_code, 413)

    def test_two_editors(self):
        aid = self.new()
        old = self.seen(aid)
        self.save(aid, body="Theirs")
        r = self.save(aid, body="Mine", seen=old)
        self.assertEqual(r.status_code, 409)
        self.assertIn("Mine</textarea>", r.get_data(as_text=True))
        self.assertIn("Theirs</textarea>", self.page(aid))

    def test_dates(self):
        aid = self.new()
        self.publish(aid)
        self.db.run("UPDATE articles SET published_at = '2026-01-02', updated_at = '2026-01-03 12:00'")
        self.publish(aid, small="1", body="Typo fixed")
        self.assertIn("3 Jan 2026", self.read("/articles/scan"))
        self.publish(aid, body="New part")
        self.assertNotIn("3 Jan 2026", self.read("/articles/scan"))
        self.assertIn('"datePublished": "2026-01-02', self.read("/articles/scan"))

    def test_roles(self):
        aid = self.new()
        self.save(aid, body="Only to look at")
        eve = self.add_admin("eve@example.com", "viewer")
        self.assertIn("Only to look at", self.page(aid, eve))
        self.assertNotIn("<textarea", self.page(aid, eve))
        for path in ("/articles", "/articles/%d" % aid, "/articles/%d/state" % aid, "/articles/preview", "/articles/%d/pictures" % aid):
            self.assertEqual(self.post(path, {"title": "x", "action": "delete"}, eve).status_code, 403, path)
        self.assertEqual(self.post("/articles/%d/state" % aid, {"action": "delete"}, csrf=False).status_code, 403)
        self.assertEqual(self.get("/articles", self.app.test_client()).status_code, 302)

    def test_long_text_in_another_script(self):
        aid, text = self.new(), "ক" * 39_000
        self.assertEqual(self.publish(aid, body=text).status_code, 302)
        self.assertIn(text, self.read("/articles/scan"))
        self.assertEqual(self.save(aid, body="a" * 40_001).status_code, 400)

    def test_first_articles(self):
        """Migration 018: three drafts, ready to publish."""
        from softcard.articles import render_body, validate_article
        self.db.run("DELETE FROM articles", None)            # they are there already in a new database
        self.db.run((Path(__file__).parents[1] / "softcard/migrations/018_first_articles.sql").read_text(encoding="utf-8"), None)
        rows = self.db.all("SELECT id, draft FROM articles")
        self.assertEqual(len(rows), 3)
        for r in rows:
            self.assertEqual(validate_article(r["draft"], True), r["draft"])
            self.assertEqual(self.save(r["id"], "publish", **r["draft"]).status_code, 302)
        for r in rows:
            html = self.read("/articles/" + r["draft"]["slug"])
            self.assertIn(str(render_body(r["draft"]["body"])), html)
            for link in set(re.findall(r'(?:href|src)="(/[^"#]*)', html)):
                with self.anon.get(link) as r:
                    self.assertEqual(r.status_code, 200, link)

    def test_nfc_article(self):
        """Migration 039: the NFC card help article, as a draft, ready to publish."""
        from softcard.articles import render_body, validate_article
        self.db.run("DELETE FROM articles", None)
        self.db.run((Path(__file__).parents[1] / "softcard/migrations/039_nfc_article.sql").read_text(encoding="utf-8"), None)
        r = self.db.one("SELECT id, draft, live FROM articles")
        self.assertIsNone(r["live"])
        self.assertEqual(r["draft"]["slug"], "nfc-business-card")
        self.assertEqual(validate_article(r["draft"], True), r["draft"])
        self.assertEqual(self.save(r["id"], "publish", **r["draft"]).status_code, 302)
        self.assertIn(str(render_body(r["draft"]["body"])), self.read("/articles/nfc-business-card"))


class MailingTests(HttpTestCase):
    """Emails to all users: written in the admin panel, sent in the background."""
    ADMIN = AdminTests.ADMIN
    get, post, login, add_admin = AdminTests.get, AdminTests.post, AdminTests.login, AdminTests.add_admin

    def setUp(self):
        HttpTestCase.setUp(self)
        from werkzeug.security import generate_password_hash
        from softcard import repo
        self.db = self.app.extensions["softcard.db"]
        self.db.run("UPDATE mailing_settings SET per_day = 80")
        repo.create_admin(self.db, "boss@example.com", generate_password_hash("first admin password"), "manager")
        self.admin = self.app.test_client()
        self.login()

    def users(self, *names, news=()):
        """Accounts without a password, which is quicker."""
        for n in names:
            self.db.run("INSERT INTO users (email, email_verified_at, news_at) VALUES (%s, now(), CASE WHEN %s THEN now() END)",
                        (n + "@example.com", n in news))

    def page(self, mid, path=""):
        return self.get("/emails/%d%s" % (mid, path)).get_data(as_text=True)

    def new(self, kind="notice", subject="Our refund policy is changing", body="Hello,\n\nsee [the policy](/refunds)."):
        r = self.post("/emails", {"kind": kind, "subject": subject})
        mid = int(r.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(self.save(mid, subject=subject, body=body).status_code, 302)
        return mid

    def seen(self, mid, path=""):
        return re.search(r'name="seen" value="([^"]+)"', self.page(mid, path)).group(1).replace("&#43;", "+")

    def save(self, mid, action="save", subject="Our refund policy is changing", body="Hello", seen=None):
        return self.post("/emails/%d" % mid, {"action": action, "subject": subject, "body": body, "seen": seen or self.seen(mid)})

    def start(self, mid):
        return self.post("/emails/%d/send" % mid, {"seen": self.seen(mid, "/send")})

    def state(self, mid, action):
        return self.post("/emails/%d/state" % mid, {"action": action})

    def send(self, times=1):
        from softcard import mailings
        with self.app.app_context():
            return [mailings.send_next() for _ in range(times)]

    def sent_to(self):
        return [m["To"].split("@")[0] for m in self.outbox if not m["Subject"].startswith(("[Test]",)) and "code" not in m["Subject"]]

    def status(self, mid):
        return self.db.one("SELECT status, problem FROM mailings WHERE id = %s", (mid,))

    def test_notice_goes_to_everybody_once(self):
        self.users("ada", "bob", "eve")
        self.db.run("INSERT INTO users (email) VALUES ('new@example.com')")                 # address not confirmed
        self.db.run("UPDATE users SET disabled_at = now() WHERE email = 'eve@example.com'")  # suspended: the terms matter to them too
        mid = self.new()
        self.assertEqual(self.send(), ["nothing"])                                           # a draft is never sent
        self.assertIn("Send to 3 people", self.page(mid, "/send"))
        self.assertEqual(self.start(mid).status_code, 302)
        self.users("late")                                                                   # registered after the start
        self.assertEqual(self.send(5), ["sent"] * 3 + ["nothing"] * 2)
        self.assertEqual(self.sent_to(), ["ada", "bob", "eve"])
        self.assertEqual(self.status(mid)["status"], "done")
        self.assertIn("<strong>3</strong> of 3 sent", self.page(mid))
        msg = self.outbox[-1]
        self.assertEqual(msg["Subject"], "Our refund policy is changing")
        self.assertIsNone(msg["List-Unsubscribe"])
        html, text = (msg.get_body((k,)).get_content() for k in ("html", "plain"))
        self.assertIn('href="https://softcard.online/refunds"', html)
        self.assertIn("the policy (https://softcard.online/refunds)", text)
        self.assertIn("every user gets it", text)
        # Started once, and not again.
        self.assertEqual(self.post("/emails/%d/send" % mid, {"seen": "x"}).status_code, 302)
        self.assertEqual(self.send(2), ["nothing"] * 2)
        self.assertEqual(self.state(mid, "delete").status_code, 302)
        self.assertIsNotNone(self.status(mid))                                               # only drafts can be deleted

    def test_news_only_if_switched_on(self):
        self.register()
        html = self.client.get("/account").get_data(as_text=True)
        self.assertIn('id="news"><span>', html)                                              # off at first
        mid = self.new("news", "New: wallet cards")
        self.assertIn("Nobody would get this email yet", self.page(mid, "/send"))
        self.assertEqual(self.client.put("/api/account/news", json={"on": "yes"}).status_code, 400)
        self.assertEqual(self.app.test_client().put("/api/account/news", json={"on": True}).status_code, 401)
        self.assertEqual(self.client.put("/api/account/news", json={"on": True}).json, {"on": True})
        self.assertIn('id="news" checked', self.client.get("/account").get_data(as_text=True))
        self.users("bob", "eve", "tom", news=("eve", "tom"))
        self.assertIn("Send to 3 people", self.page(mid, "/send"))
        self.start(mid)
        self.assertEqual(self.send(), ["sent"])
        msg = self.outbox[-1]
        self.assertEqual(msg["To"], "ada@example.com")
        url = msg["List-Unsubscribe"].strip("<>")
        self.assertEqual(msg["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertIn(url, msg.get_body(("plain",)).get_content())

        anon = self.app.test_client()
        path = url.replace("https://softcard.online", "")
        self.assertIn("Stop these emails", anon.get(path).get_data(as_text=True))            # looking changes nothing
        self.assertIn('id="news" checked', self.client.get("/account").get_data(as_text=True))
        r = anon.post(path, data={"List-Unsubscribe": "One-Click"})                          # as a mail app does it
        self.assertEqual(r.status_code, 200)
        self.assertIn('id="news"><span>', self.client.get("/account").get_data(as_text=True))
        self.assertIn("You're unsubscribed", anon.get(r.json["redirect"]).get_data(as_text=True).replace("&#39;", "'"))
        for bad in ("", "1", "1.", "2." + path.rsplit(".", 1)[1], "x.y", "1.\u0661"):
            self.assertEqual(anon.post("/unsubscribe", query_string={"token": bad}).status_code, 400, bad)
            self.assertIn("This link doesn", anon.get("/unsubscribe", query_string={"token": bad}).get_data(as_text=True))

        self.db.run("UPDATE users SET news_at = NULL WHERE email = 'eve@example.com'")       # between the start and her turn
        self.db.run("DELETE FROM users WHERE email = 'tom@example.com'")
        self.assertEqual(self.send(3), ["skipped", "skipped", "nothing"])
        self.assertEqual(self.sent_to(), ["ada"])

    def test_limit_per_day_and_order(self):
        self.users("ada", "bob", "eve", news=("ada", "bob", "eve"))
        news, notice = self.new("news", "News"), self.new(subject="Terms")
        self.start(news)
        self.start(notice)
        self.assertIn("at most 4", self.post("/emails/limit", {"per_day": "4"}) and self.get("/emails").get_data(as_text=True))
        for bad in ("0", "-3", "x", "", "9999999999"):
            self.post("/emails/limit", {"per_day": bad})
        self.assertEqual(self.db.one("SELECT per_day FROM mailing_settings")["per_day"], 4)
        self.assertEqual(self.send(5), ["sent"] * 4 + ["nothing"])
        self.assertEqual([m["Subject"] for m in self.outbox[-4:]], ["Terms"] * 3 + ["News"])   # important ones first
        self.assertIn("limit of 4 emails is reached", self.page(news))
        self.db.run("UPDATE mailing_recipients SET at = at - interval '25 hours'")
        self.assertEqual(self.send(3), ["sent", "sent", "nothing"])

    def test_problems_with_the_mail_server(self):
        from unittest import mock
        from softcard.mailer import Mailer
        self.users("ada", "bob", "eve", "tom", "una", "zoe")
        mid = self.new()
        self.start(mid)

        def answer(*results):
            return mock.patch.object(Mailer, "try_send", side_effect=list(results))
        with answer(("later", "421 busy")):
            self.assertEqual(self.send(2), ["later", "nothing"])                             # waits a while
        self.assertIn("421 busy", self.page(mid))
        self.db.run("UPDATE mailings SET retry_at = now()")
        with answer(("refused", "550 daily limit"), ("sent", "")):
            self.assertEqual(self.send(2), ["refused", "nothing"])
            self.assertEqual(self.status(mid), {"status": "paused", "problem": "The mail server refused the email: 550 daily limit"})
            self.assertEqual(self.sent_to(), [])
            self.state(mid, "continue")
            self.assertEqual(self.send(), ["sent"])                                          # the same person, not left out
        with answer(("unsure", "timed out"), *[("failed", "550 no such user")] * 4):
            self.assertEqual(self.send(6), ["unsure"] + ["failed"] * 4 + ["nothing"])
        self.assertEqual(self.status(mid)["status"], "done")
        self.state(mid, "retry")
        self.assertEqual(self.send(5), ["sent"] * 4 + ["nothing"])                           # not the unsure one: never twice
        html = self.page(mid)
        self.assertIn("<strong>5</strong> of 6 sent", html)
        self.assertIn("Not sure", html)

    def test_pauses_after_many_refused_addresses(self):
        from unittest import mock
        from softcard.mailer import Mailer
        self.users(*"abcdefg")
        mid = self.new()
        self.start(mid)
        with mock.patch.object(Mailer, "try_send", return_value=("failed", "550 blocked")):
            self.assertEqual(self.send(6), ["failed"] * 5 + ["nothing"])
        self.assertEqual(self.status(mid)["status"], "paused")
        self.state(mid, "continue")
        with mock.patch.object(Mailer, "try_send", return_value=("failed", "550 blocked")):
            self.assertEqual(self.send(), ["failed"])
        self.assertEqual(self.status(mid)["status"], "sending")                              # counts from the new start

    def test_stop_continue_cancel_and_crash(self):
        self.users("ada", "bob", "eve")
        mid = self.new()
        self.start(mid)
        self.assertEqual(self.send(), ["sent"])
        self.state(mid, "pause")
        self.assertEqual(self.send(), ["nothing"])
        self.state(mid, "continue")
        # The server stops between the mark and the mail server's answer: never written to twice.
        from softcard import repo
        self.assertEqual(repo.claim_mailing_recipient(self.db)["email"], "bob@example.com")
        self.db.run("UPDATE mailing_recipients SET at = now() - interval '11 minutes' WHERE status = 'sending'")
        self.state(mid, "pause")
        self.state(mid, "cancel")
        self.assertEqual(self.send(), ["nothing"])
        self.assertEqual(self.sent_to(), ["ada"])
        self.assertEqual(repo.mailing_counts(self.db, mid),
                         {"waiting": 0, "sending": 0, "sent": 1, "failed": 0, "unsure": 1, "skipped": 1})

    def test_writing(self):
        self.users("ada")
        mid = self.new(body="# Hi\n\n<script>alert(1)</script> **bold** and [bad](javascript:alert(1))\n\n- one\n- two\n\n1. first\n2. second")
        r = self.get("/emails/%d/view" % mid)
        html = r.get_data(as_text=True)
        self.assertNotIn("<script", html)
        self.assertNotIn('href="javascript', html)
        for part in ("&lt;script&gt;", "<strong>bold</strong>", '<h2 style="', '<ul style="', '<li style="'):
            self.assertIn(part, html)
        self.assertIn("sandbox allow-same-origin", r.headers["Content-Security-Policy"])
        self.assertIn("default-src 'none'", r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn("connect-src 'self'", self.get("/emails/%d" % mid).headers["Content-Security-Policy"])

        before = len(self.outbox)
        self.save(mid, "test", subject="Terms {code} 100%", body="- one\n- two\n\n1. first\n2. second\n\nbye")
        self.assertEqual((len(self.outbox), self.outbox[-1]["To"], self.outbox[-1]["Subject"]),
                         (before + 1, "boss@example.com", "[Test] Terms {code} 100%"))
        text = self.outbox[-1].get_body(("plain",)).get_content()
        self.assertIn("- one\n- two\n\n1. first\n2. second\n\nbye", text.replace("\r\n", "\n"))
        self.assertNotIn("a test of this text yet", self.page(mid, "/send"))
        old = self.seen(mid)
        self.save(mid, body="Other text")
        self.assertIn("a test of this text yet", self.page(mid, "/send"))                   # changed since the test
        self.assertEqual(self.save(mid, body="Late", seen=old).status_code, 409)
        self.post("/emails/%d/send" % mid, {"seen": old})                                    # not the text that was checked
        self.assertEqual(self.status(mid)["status"], "draft")
        for body, action in (("a" * 10_001, "save"), ("", "check"), ("", "test")):
            self.assertEqual(self.save(mid, action, body=body).status_code, 400)
        self.assertEqual(self.save(mid, body="\u0995" * 10_000).status_code, 302)
        self.assertEqual(self.save(mid, "check", subject="").status_code, 400)
        self.state(mid, "delete")
        self.assertEqual(self.get("/emails/%d" % mid).status_code, 404)

    def test_managers_only(self):
        mid = self.new()
        ed = self.add_admin("ed@example.com", "editor")
        self.assertNotIn('href="/emails"', self.get("/", ed).get_data(as_text=True))
        for path in ("/emails", "/emails/%d" % mid, "/emails/%d/send" % mid, "/emails/%d/view" % mid):
            self.assertEqual(self.get(path, ed).status_code, 403, path)
        for path in ("/emails", "/emails/limit", "/emails/preview", "/emails/%d" % mid, "/emails/%d/send" % mid, "/emails/%d/state" % mid):
            self.assertEqual(self.post(path, {"action": "delete"}, ed).status_code, 403, path)
        self.assertEqual(self.post("/emails/%d/send" % mid, {}, csrf=False).status_code, 403)


class MailServerTests(unittest.TestCase):
    """What Mailer.try_send makes of the answers of a mail server."""

    def answer(self, **behaviour):
        import smtplib
        from email.message import EmailMessage
        from unittest import mock
        from softcard.mailer import Mailer
        msg = EmailMessage()
        msg["From"], msg["To"] = "a@example.com", "b@example.com"
        msg.set_content("x")
        with mock.patch.object(smtplib, "SMTP") as smtp:
            server = smtp.return_value
            server.__enter__.return_value = server
            server.__exit__.side_effect = behaviour.pop("goodbye", None)
            server.__exit__.return_value = False
            for name, error in behaviour.items():
                (smtp if name == "connect" else getattr(server, name)).side_effect = error
            return Mailer({"SMTP_HOST": "smtp.example.com", "SMTP_USER": "a", "SMTP_PASS": "b"}).try_send(msg)

    def test_answers(self):
        import smtplib
        refused = smtplib.SMTPRecipientsRefused
        for want, behaviour in (
                (("sent", ""), {}),
                (("sent", ""), {"goodbye": smtplib.SMTPServerDisconnected("gone")}),
                (("later", "no route"), {"connect": OSError("no route")}),
                (("later", "(535, b'bad password')"), {"login": smtplib.SMTPAuthenticationError(535, b"bad password")}),
                (("failed", "550 No such user"), {"send_message": refused({"b@example.com": (550, b"No such\r\n user")})}),
                (("later", "451 slow down"), {"send_message": refused({"b@example.com": (451, b"slow down")})}),
                (("refused", "554 spam"), {"send_message": smtplib.SMTPDataError(554, b"spam")}),
                (("later", "452 full"), {"send_message": smtplib.SMTPDataError(452, b"full")}),
                (("unsure", "timed out"), {"send_message": TimeoutError("timed out")}),
                (("unsure", "gone"), {"send_message": smtplib.SMTPServerDisconnected("gone")})):
            self.assertEqual(self.answer(**behaviour), want, behaviour)


class AdTests(HttpTestCase):
    """Google AdSense, set up in the admin panel under Ads."""
    ADMIN = AdminTests.ADMIN
    get, post, login, add_admin = AdminTests.get, AdminTests.post, AdminTests.login, AdminTests.add_admin
    setUp, read = ArticleTests.setUp, ArticleTests.read
    PUB = "pub-1234567890123456"
    UNITS = {"article_top": "1111111111", "article_middle": "2222222222", "article_end": "3333333333", "index": "4444444444",
             "home": "5555555555", "qr": "6666666666"}
    LONG = "\n\n".join(["word " * 120] + ["## Part %d\n\n%s" % (i, "word " * 130) for i in range(1, 7)])

    def write(self, slug, body):
        from softcard import repo
        aid = repo.create_article(self.db, slug, slug, 1)["id"]
        content = {"title": slug, "slug": slug, "description": "d", "body": body, "cover": ""}
        self.assertEqual(repo.save_article(self.db, aid, content, 1, repo.get_article(self.db, aid)["saved_at"].isoformat(), True, False), "ok")

    def base(self):
        return re.search(r'name="base" value="(\d+)"', self.get("/ads").get_data(as_text=True)).group(1)

    def save(self, **fields):
        return self.post("/ads", dict({"base": self.base(), "publisher": self.PUB}, **fields))

    def slots(self, path, client=None):
        html = (client or self.anon).get(path).get_data(as_text=True)
        return re.findall(r'data-ad-slot="(\d+)"', html)

    def test_off_review_on(self):
        for slug in ("long", "two", "three"):
            self.write(slug, self.LONG)
        self.write("short", "word " * 60)
        strict = self.anon.get("/").headers["Content-Security-Policy"]
        pages = ("/", "/articles", "/articles/long", "/qr/wifi", "/privacy", "/login")

        def no_google(page):
            html = self.read(page)
            self.assertNotIn("googlesyndication", html, page)
            self.assertNotIn("adsbygoogle", html, page)
            self.assertNotIn("places.js", html, page)
            self.assertEqual(self.anon.get(page).headers["Content-Security-Policy"], strict, page)
            return html
        self.read("/ads.txt", 404)
        for page in pages:
            self.assertNotIn("google-adsense", no_google(page))
        # The publisher ID alone is for Google's review: nothing is loaded.
        self.assertEqual(self.save(**self.UNITS).status_code, 302)
        self.assertEqual(self.read("/ads.txt"), "google.com, %s, DIRECT, f08c47fec0942fa0\n" % self.PUB)
        for page in pages:
            self.assertIn('<meta name="google-adsense-account" content="ca-%s">' % self.PUB, no_google(page))
        self.assertNotIn("No ads on Softcard", self.read("/"))
        # On: only on the articles and their list.
        self.save(on="1", **self.UNITS)
        self.assertEqual(self.slots("/articles/long"), ["1111111111", "2222222222", "3333333333"])
        self.assertEqual(self.slots("/articles"), ["4444444444"])
        self.assertEqual((self.slots("/"), self.slots("/qr"), self.slots("/qr/url")), (["5555555555"], ["6666666666"], ["6666666666"]))
        for page in ("/qr/wifi", "/qr/vcard", "/qr/mecard", "/privacy", "/terms", "/login", "/register", "/sponsor", "/articles/short"):
            no_google(page)
        self.assertNotIn("adsbygoogle", self.read("/articles/nothing", 404))
        self.assertIn("No ads on Softcard", self.read("/"))
        nonces = set()
        for page in ("/", "/qr/url", "/articles", "/articles/long"):
            r = self.anon.get(page)
            csp, html = r.headers["Content-Security-Policy"], r.get_data(as_text=True)
            nonce = re.search(r"'nonce-([\w-]+)'", csp).group(1)
            nonces.add(nonce)
            for tag in re.findall(r"<script[^>]*>", html):
                self.assertTrue('nonce="%s"' % nonce in tag or "json\"" in tag, tag)
            self.assertIn("adsbygoogle.js?client=ca-" + self.PUB, html)
            self.assertIn("frame-ancestors 'none'", csp)
            self.assertEqual(r.headers["Cache-Control"], "private, no-cache")
        self.assertEqual(len(nonces), 4)
        self.assertNotIn("data-banner", re.search(r'<a[^>]*data-type="wifi"[^>]*>', self.read("/qr/wifi")).group())
        self.assertIn("data-banner", re.search(r'<a[^>]*data-type="url"[^>]*>', self.read("/qr/wifi")).group())
        # An ad never cuts the text, which stays complete and in order.
        from softcard.articles import render_body
        plain = re.sub(r'<aside class="ad".*?</aside>\n', "", html, flags=re.S)
        self.assertIn(str(render_body(self.LONG)), plain)
        self.save(**self.UNITS)
        no_google("/articles/long")

    def test_premium_sees_none(self):
        self.write("long", self.LONG)
        self.save(on="1", **self.UNITS)
        user = self.client
        self.register(user)
        self.assertEqual(self.slots("/articles/long", user), ["1111111111", "2222222222", "3333333333"])
        self.db.run("UPDATE users SET plan = 'premium'")
        self.assertEqual(self.slots("/articles/long", user), [])
        for page in ("/", "/qr", "/articles/long"):
            self.assertEqual(self.slots(page, user), [])
            self.assertNotIn("data-banner", user.get(page).get_data(as_text=True))
            self.assertIn("script-src 'self'", user.get(page).headers["Content-Security-Policy"])

    def test_places_follow_the_length(self):
        from softcard.articles import body_with_ads
        units = {p: "<%s>" % p for p in self.UNITS}

        def places(body):
            return re.findall(r"<(article_\w+)>", body_with_ads(body, units))
        self.assertEqual(places("word " * 199), [])
        self.assertEqual(places("word " * 900), ["article_end"])
        self.assertEqual(places("word " * 110 + "\n\n## A\n\n" + "word " * 250), ["article_top", "article_end"])
        self.assertEqual(places(self.LONG), ["article_top", "article_middle", "article_end"])
        # Not between two headings, and not inside a quote or a list.
        html = str(body_with_ads("word " * 110 + "\n\n## A\n\n### B\n\n" + "word " * 250, units))
        self.assertIn("<article_top><h2>A</h2>\n<h3>B</h3>", html)
        self.assertEqual(places("word " * 110 + "\n\n> ## A\n\n" + "word " * 250), ["article_end"])

    def test_form(self):
        code = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1234567890123456"></script>'
                '<ins class="adsbygoogle" data-ad-client="ca-pub-1234567890123456" data-ad-slot="1111111111"></ins>')
        self.save(publisher=code, article_top=code)
        html = self.get("/ads").get_data(as_text=True)
        self.assertIn('value="%s"' % self.PUB, html)
        self.assertIn('value="1111111111"', html)
        for bad in ({"publisher": "pub-123"}, {"publisher": self.PUB + "7"}, {"publisher": "<script>"}, {"publisher": "", "index": "4444444444"},
                    {"on": "1"}, {"publisher": "", "on": "1"}, {"article_top": "12"}, {"article_top": '1111111111"><script>'},
                    {"article_top": "١١١١١١١١١١"}):
            r = self.save(**bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertNotIn("<script>", r.get_data(as_text=True))
        # Two managers at once.
        old = self.base()
        self.save(on="1", article_top="1111111111")
        self.post("/ads", {"base": old, "publisher": ""})
        self.read("/ads.txt")
        self.assertIn("Another admin changed", self.get("/ads").get_data(as_text=True))
        html = self.get("/ads").get_data(as_text=True)
        self.assertIn("By boss@example.com", html)
        # Everything can be removed again.
        self.save(publisher="")
        self.read("/ads.txt", 404)

    def test_managers_only(self):
        editor = self.add_admin("ed@example.com", "editor")
        self.assertEqual(self.get("/ads", editor).status_code, 403)
        self.assertEqual(self.post("/ads", {"base": "0", "publisher": self.PUB}, editor).status_code, 403)
        self.assertNotIn('href="/ads"', self.get("/", editor).get_data(as_text=True))
        self.assertEqual(self.anon.get(self.ADMIN + "/ads").status_code, 302)
        self.read("/ads.txt", 404)


class PaddleSignatureTests(unittest.TestCase):
    def test_verify_signature(self):
        from softcard import paddle
        import hashlib
        import hmac
        body, ts = b'{"a":1}', 1700000000
        h = hmac.new(b"sec", b"%d:" % ts + body, hashlib.sha256).hexdigest()
        self.assertTrue(paddle.verify_signature("ts=%d;h1=%s" % (ts, h), body, "sec", now=ts + 10))
        self.assertTrue(paddle.verify_signature("ts=%d;h1=00;h1=%s" % (ts, h), body, "sec", now=ts))  # rotation
        self.assertFalse(paddle.verify_signature("ts=%d;h1=%s" % (ts, h), body + b" ", "sec", now=ts))
        self.assertFalse(paddle.verify_signature("ts=%d;h1=%s" % (ts, h), body, "other", now=ts))
        self.assertFalse(paddle.verify_signature("ts=%d;h1=%s" % (ts, h), body, "sec", now=ts + 301))  # replay
        self.assertFalse(paddle.verify_signature(None, body, "sec"))
        self.assertFalse(paddle.verify_signature("garbage", body, "sec"))


class YearlySaving(unittest.TestCase):
    def test_free_months_only_when_whole(self):
        from softcard.pricing import _saving
        cents = lambda m, y: _saving({"amount": m, "label": ""}, {"amount": y, "label": ""})   # noqa: E731
        labels = lambda m, y: _saving({"amount": None, "label": m}, {"amount": None, "label": y})   # noqa: E731
        self.assertEqual(cents(280, 2800), (17, 2))                 # $2.80 a month, $28 a year
        self.assertEqual(labels("$2.80", "$28"), (17, 2))
        self.assertEqual(cents(500, 5000), (17, 2))
        self.assertEqual(cents(300, 3300), (8, 1))
        self.assertEqual(cents(300, 2450), (32, 0))                 # not whole months: the percent
        self.assertEqual(cents(280, 3360), (0, 0))                  # no saving
        self.assertEqual(cents(280, 4000), (0, 0))                  # dearer
        self.assertEqual(cents(0, 2800), (0, 0))
        self.assertEqual(labels("", "$28"), (0, 0))


class BillingTests(HttpTestCase):
    PADDLE = {"PADDLE_CLIENT_TOKEN": "test_token", "PADDLE_PRICE_MONTHLY": "pri_month", "PADDLE_PRICE_YEARLY": "pri_year",
              "PADDLE_WEBHOOK_SECRET": WEBHOOK_SECRET, "PADDLE_API_KEY": "pdl_sdbx_key", "PADDLE_ENV": "sandbox"}

    def setUp(self):
        super().setUp()
        self.app = self.make_app(**self.PADDLE)
        self.client = self.app.test_client()
        self.register()
        self.seq = 0

    def event(self, status="active", event_type=None, sub_id="sub_01", user_id="1", occurred="2026-12-06T10:00:00Z",
              interval="month", cancel_at=None, event_id=None):
        import hashlib
        import hmac
        import time
        self.seq += 1
        data = {"id": sub_id, "status": status, "customer_id": "ctm_01",
                "items": [{"price": {"id": "pri_" + interval, "billing_cycle": {"interval": interval, "frequency": 1}}}],
                "current_billing_period": {"starts_at": "2026-12-06T10:00:00Z", "ends_at": "2027-01-06T10:00:00Z"},
                "scheduled_change": {"action": "cancel", "effective_at": cancel_at} if cancel_at else None,
                "custom_data": {"user_id": user_id} if user_id else None}
        body = json.dumps({"event_id": event_id or "evt_%d" % self.seq,
                           "event_type": event_type or "subscription.updated",
                           "occurred_at": occurred, "data": data}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
        return self.app.test_client().post("/api/paddle/webhook", data=body, content_type="application/json",
                                           headers={"Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})

    def test_trial_uses_credits_until_the_first_payment(self):
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        uid = db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]

        def create(**extra):
            return self.client.post("/api/events", json=EventTests.event_body(EventTests, **extra))

        basic = create(title="Made on Basic").json["slug"]
        self.event("trialing", "subscription.created")
        self.assertTrue(self.client.get("/api/account/plan").json["premium"])        # every Premium feature
        page = self.client.get("/dashboard/events").data.decode()
        self.assertIn("Premium trial", page)
        self.assertIn("2 of 3", page)                                                  # but credits, as on Basic
        self.assertIn("No limit after your first payment", page)
        self.assertIn("Until then, events, invitations and jobs use credits", self.client.get("/account").data.decode())
        self.assertIsNotNone(repo.get_own_event(db, uid, basic)["live_until"])         # a trial doesn't remove the end
        r = create(starts=EventTests.later(days=120), ends="")
        self.assertEqual(r.status_code, 400)
        self.assertIn("during the free trial", r.json["error"])
        slugs = [create(title="Trial %d" % n).json["slug"] for n in range(2)]
        self.assertTrue(all(repo.get_own_event(db, uid, s)["live_until"] for s in slugs))
        r = create()
        self.assertEqual(r.status_code, 403)
        self.assertIn("after your first payment", r.json["error"])
        # The first payment: no limit, and what was made before has no end any more.
        self.event("active", occurred="2026-12-13T10:00:00Z")
        self.assertTrue(all(repo.get_own_event(db, uid, s)["live_until"] is None for s in slugs + [basic]))
        self.assertEqual(create().status_code, 201)
        page = self.client.get("/dashboard/events").data.decode()
        self.assertIn("No limit", page)
        self.assertNotIn("Premium trial", page)

    def test_cancelled_trial_keeps_the_basic_end(self):
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        uid = db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]
        self.event("trialing", "subscription.created")
        slug = self.client.post("/api/events", json=EventTests.event_body(EventTests)).json["slug"]
        self.event("canceled", occurred="2026-12-12T10:00:00Z")
        self.assertFalse(self.client.get("/api/account/plan").json["premium"])
        self.assertIsNotNone(repo.get_own_event(db, uid, slug)["live_until"])
        r = self.client.put("/api/events/" + slug, json=EventTests.event_body(EventTests, starts=EventTests.later(days=120), ends=""))
        self.assertEqual(r.status_code, 400)                                           # can't be moved to be used again

    def test_receipts_follow_a_new_email(self):
        from unittest import mock
        from softcard import paddle
        self.event()
        ask, confirm = EmailAuthTests.ask_change, EmailAuthTests.confirm_change
        with mock.patch.object(paddle, "_request", return_value={}) as sent:
            ask(self)
            self.assertTrue(confirm(self).json["receipts"])
        sent.assert_called_once_with("sandbox", "pdl_sdbx_key", "PATCH", "/customers/ctm_01", {"email": "new@example.com"})
        with mock.patch.object(paddle, "_request", side_effect=paddle.PaddleError("no permission", 403)):
            ask(self, "third@example.com")
            self.assertEqual(confirm(self, "third@example.com").json, {"ok": True, "email": "third@example.com", "receipts": False})
        self.assertIn("receipts still go", self.client.get("/account?email=receipts").get_data(as_text=True))

    def premium_visible(self, slug):
        return "Analyst" in self.app.test_client().get("/p/" + slug).data.decode()

    def test_account_page_offers_checkout(self):
        r = self.client.get("/account")
        html = r.data.decode()
        self.assertIn('href="/checkout?plan=month"', html)
        self.assertIn('href="/checkout?plan=year"', html)
        self.assertIn("Start 7-day free trial", html)
        # Paddle is loaded on the checkout page only.
        self.assertNotIn("cdn.paddle.com", html)
        self.assertNotIn("paddle.com", r.headers["Content-Security-Policy"])
        # Not configured: no checkout, no Paddle script.
        self.app = self.make_app()
        plain = self.app.test_client()
        self.register(plain, email="bob@example.com")
        html = plain.get("/account").data.decode()
        self.assertNotIn("/checkout", html)
        self.assertIn("Online payment isn't available yet", html)
        self.assertNotIn("Start free trial", plain.get("/").data.decode())

    def checkout(self, query, client=None):
        """GET /checkout?<query>: (html, the config for checkout.js or None). Paddle is loaded exactly when there is one."""
        r = (client or self.client).get("/checkout" + query)
        self.assertEqual(r.status_code, 200, query)
        self.assertEqual(r.headers["Cache-Control"], "private, no-store")
        html = r.data.decode()
        match = re.search(r'id="checkout-data">(.*?)</script>', html)
        self.assertEqual("https://cdn.paddle.com/paddle/v2/paddle.js" in html, bool(match), query)
        self.assertEqual("https://cdn.paddle.com" in r.headers["Content-Security-Policy"], bool(match), query)
        return html, json.loads(match.group(1)) if match else None

    def test_checkout_premium(self):
        for plan, amount, other in (("month", "$2", "year"), ("year", "$10", "month")):
            html, config = self.checkout("?plan=" + plan)
            self.assertEqual(config["open"]["items"], [{"priceId": "pri_" + plan, "quantity": 1}])
            self.assertEqual(config["open"]["customData"], {"user_id": "1"})
            self.assertEqual(config["open"]["customer"]["email"], "ada@example.com")
            self.assertEqual((config["environment"], config["token"]), ("sandbox", "test_token"))
            self.assertEqual(config["poll"], {"url": "/api/account/plan", "key": "premium"})
            self.assertNotIn(WEBHOOK_SECRET, html)
            self.assertNotIn("pdl_sdbx_key", html)
            self.assertIn("%s per %s" % (amount, plan), html)
            self.assertIn("Start 7-day free trial", html)
            self.assertIn('href="/checkout?plan=%s"' % other, html)
            self.assertIn('data-step="pay">', html)
        # Paid, but the webhook isn't here yet: a reload never shows the pay step.
        html, config = self.checkout("?plan=year&paid=1")
        self.assertIn('data-step="pay" hidden>', html)
        self.assertIn('data-step="wait">', html)
        self.assertTrue(config["poll"])
        # Premium: nothing to pay, so no second subscription.
        self.event("trialing")
        html, config = self.checkout("?plan=year")
        self.assertIn("You already have Premium", html)
        self.assertIsNone(config)
        self.assertIn("Premium is active", self.checkout("?plan=year&paid=1")[0])

    def test_checkout_login_and_other_addresses(self):
        visitor = self.app.test_client()
        r = visitor.get("/checkout?plan=year")          # the right account must be upgraded
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/login?next=/checkout%3Fplan%3Dyear"))
        self.register(visitor, email="new@example.com", verify=False)
        self.assertEqual(visitor.get("/checkout?plan=year").headers["Location"], "/verify-email")
        for query in ("", "?plan=weekly", "?plan="):
            html, config = self.checkout(query)
            self.assertIn("There is nothing to pay yet", html)
            self.assertIsNone(config)
        self.assertIn("Disallow: /checkout", visitor.get("/robots.txt").data.decode())
        # Payments switched off.
        self.app = self.make_app()
        client = self.app.test_client()
        self.register(client, email="off@example.com")
        for query in ("?plan=year", "?sponsor=" + "x" * 32, "?_ptxn=txn_01h0j589qt1nee24210teqtz57"):
            html, config = self.checkout(query, client)
            self.assertIn("Online payment isn&#39;t available right now", html)
            self.assertIsNone(config)

    def test_checkout_paddle_links(self):
        """Links made by Paddle work without a login, and for accounts that already have Premium."""
        self.event("active")
        link = "?_ptxn=txn_01h0j589qt1nee24210teqtz57"
        for client in (self.client, self.app.test_client()):
            for query in (link, link + "&plan=year"):
                html, config = self.checkout(query, client)
                self.assertIn("Complete your payment", html)
                self.assertEqual(config["open"], {"transactionId": "txn_01h0j589qt1nee24210teqtz57"})
                self.assertIsNone(config["poll"])
        html, config = self.checkout("?_ptxn=%3Cscript%3Ealert(1)%3C/script%3E")
        self.assertIn("This payment link isn&#39;t valid", html)
        self.assertNotIn("alert(1)", html)
        self.assertIsNone(config)

    def test_first_charge(self):
        from datetime import date
        from softcard.billing import first_charge
        for plan, today, trial, expected in (
                ("year", date(2026, 12, 28), 7, date(2027, 1, 4)), ("month", date(2026, 12, 19), 0, date(2027, 1, 19)),
                ("month", date(2027, 1, 31), 0, date(2027, 2, 28)), ("month", date(2026, 11, 30), 0, date(2026, 12, 30)),
                ("year", date(2026, 12, 31), 0, date(2027, 12, 31)), ("year", date(2028, 2, 29), 0, date(2029, 2, 28))):
            self.assertEqual(first_charge(plan, today, trial), expected, (plan, today, trial))

    def test_webhook_rejects_bad_signatures(self):
        body = json.dumps({"event_id": "evt_x", "event_type": "subscription.created", "occurred_at": "x", "data": {}})
        r = self.client.post("/api/paddle/webhook", data=body, content_type="application/json",
                             headers={"Paddle-Signature": "ts=1;h1=abc"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.make_app(PADDLE_WEBHOOK_SECRET="").test_client().post(
            "/api/paddle/webhook", data=body, content_type="application/json").status_code, 503)

    def test_save_contact_hides_premium_details(self):
        self.event("active", "subscription.created")
        data = dict(PROFILE, phone="", phone_work="+44 20 7946 0001")
        slug = self.client.post("/api/profiles", json={"label": "", "data": data}).json["slug"]
        anon = self.app.test_client()
        self.assertIn("+44 20 7946 0001", anon.get("/p/%s/contact.vcf" % slug).data.decode())
        self.event("canceled", "subscription.canceled", occurred="2027-01-06T10:00:01Z")
        for path in ("/p/" + slug, "/p/%s/contact.vcf" % slug):
            self.assertNotIn("7946 0001", anon.get(path).data.decode())

    def test_card_designs_follow_the_plan(self):
        from softcard.profiles import CARD_DESIGNS
        self.assertEqual([d[0] for d in CARD_DESIGNS if not d[2]], ["simple"])
        self.assertEqual(sum(1 for d in CARD_DESIGNS if d[2]), 10)
        js = (Path(__file__).parent.parent / "softcard/web/assets/js/card-designs.js").read_text(encoding="utf-8")
        drawn = re.findall(r"^    (\w+): \{ front:", js, re.M)
        self.assertEqual(drawn, [d[0] for d in CARD_DESIGNS])       # the page and the script list the same designs

        slug = self.client.post("/api/profiles", json={"label": "", "data": PROFILE}).json["slug"]

        def radios():
            html = self.client.get("/dashboard/p/%s/share" % slug).data.decode()
            self.assertIn("BEGIN:VCARD", json.loads(re.search(r'id="card-data">(.*?)</script>', html).group(1))["contact"])
            self.assertIn('data-card-download="print"', html)          # the print shop's PDF is on both plans
            self.assertLess(html.index("js/card-print.js"), html.index("js/card.js"))
            return re.findall(r'name="card-style" value="(\w+)"( disabled)?', html)
        self.assertEqual([k for k, locked in radios() if not locked], ["simple"])
        self.event("active", "subscription.created")
        self.assertEqual([k for k, locked in radios() if not locked], drawn)

    def test_profile_designs_follow_the_plan(self):
        from softcard.profile_schema import DESIGNS
        assets = Path(__file__).parent.parent / "softcard/web/assets"
        css = (assets / "css/profile-designs.css").read_text(encoding="utf-8")
        self.assertEqual(len(DESIGNS), 11)
        for key in DESIGNS:
            self.assertTrue((assets / "images/designs" / (key + ".webp")).exists(), key)
            self.assertEqual("design-" + key in css, key != "basic", key)

        data = dict(PROFILE, design="pop")
        slug = self.client.post("/api/profiles", json={"label": "", "data": data}).json["slug"]
        edit, public = "/dashboard/p/" + slug, "/p/" + slug

        def page(client, path):
            return client.get(path).data.decode()

        def choices():
            return re.findall(r'name="design" value="(\w+)" data-design( disabled)?', page(self.client, edit))
        visitor = self.app.test_client()
        # Basic: only the basic design, whatever the browser sends; the others can be previewed.
        self.assertEqual([k for k, locked in choices() if not locked], ["basic"])
        self.assertIn("design-basic", page(visitor, public))
        self.assertNotIn("profile-designs.css", page(visitor, public))
        preview = page(self.client, edit + "/preview?design=glass&accent=rose")
        self.assertIn("accent-teal design-glass", preview)           # colours are Premium too
        self.assertIn("Preview of the", preview)
        # Premium: every design.
        self.event("active", "subscription.created")
        self.assertEqual([k for k, locked in choices() if not locked], list(DESIGNS))
        self.assertEqual(self.client.put("/api/profiles/" + slug, json={"label": "", "data": data}).status_code, 200)
        self.assertIn("accent-indigo design-pop", page(visitor, public))
        self.assertNotIn("Preview of the", page(visitor, public))
        self.assertIn("accent-rose design-glass", page(self.client, edit + "/preview?design=glass&accent=rose"))
        self.assertIn("accent-indigo design-pop", page(visitor, public))     # a preview changes nothing
        # Previews are the owner's only, and only of designs that exist.
        self.assertEqual(self.client.get(edit + "/preview?design=neon").status_code, 404)
        self.assertEqual(self.client.get(edit + "/preview").status_code, 404)
        self.assertEqual(visitor.get(edit + "/preview?design=pop").status_code, 302)
        # Back to Basic: the choice is kept for later.
        self.event("canceled", "subscription.canceled", occurred="2027-01-06T10:00:01Z")
        self.assertIn("design-basic", page(visitor, public))

    def test_profession_drawing(self):
        from softcard.professions import PROFESSIONS
        self.assertEqual(len(PROFESSIONS), 16)
        for key, p in PROFESSIONS.items():
            self.assertEqual(len(p["themes"]), 3, key)
            self.assertTrue(set(p["themes"]) <= set(ps.THEMES), key)      # suggested themes exist
            self.assertNotIn("fill=", p["art"].replace('fill="none"', ""), key)   # line drawings only
        slug = self.client.post("/api/profiles", json={"label": "", "data": dict(PROFILE, profession="legal")}).json["slug"]
        edit, public, visitor = "/dashboard/p/" + slug, "/p/" + slug, self.app.test_client()
        self.assertNotIn("p-art", visitor.get(public).data.decode())       # Premium only
        self.assertNotIn('name="profession"', self.client.get(edit).data.decode())
        self.event("active", "subscription.created")
        editor = self.client.get(edit).data.decode()
        self.assertIn('value="legal" data-profession data-themes="burgundy navy slate"', editor)
        self.assertEqual(editor.count('name="profession"'), 17)            # and "None"
        for design, place in (("basic", "p-cover"), ("pop", "p-cover"), ("glass", "p-id"), ("portrait", "p-id")):
            data = dict(PROFILE, profession="legal", design=design)
            self.assertEqual(self.client.put("/api/profiles/" + slug, json={"label": "", "data": data}).status_code, 200)
            html = visitor.get(public).data.decode()
            self.assertEqual(html.count('class="p-art"'), 1, design)
            self.assertRegex(html, r'class="%s"[^>]*>(<span class="p-cover-glow"></span>|\s*)<span class="p-art"' % place)
        self.assertIn('"profession": "legal"', self.client.get(edit).data.decode())    # the editor gets it back
        api_profile = "/api/profiles/" + slug
        self.assertIn('class="p-art"', self.client.get(edit + "/preview?design=pop&profession=legal").data.decode())
        self.assertNotIn('class="p-art"', self.client.get(edit + "/preview?design=pop&profession=").data.decode())
        self.assertIn('class="p-art"', self.client.get(edit + "/preview?design=pop&profession=nope").data.decode())  # ignored
        data = dict(PROFILE, profession="")
        self.assertEqual(self.client.put(api_profile, json={"label": "", "data": data}).status_code, 200)
        self.assertNotIn("p-art", visitor.get(public).data.decode())

    def test_company_logo_never_on_the_photo(self):
        self.event("active", "subscription.created")
        slug = self.client.post("/api/profiles", json={"label": "", "data": dict(PROFILE, design="portrait"), "logo": png_data_url()}).json["slug"]
        html = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertNotIn('class="p-logo"', html)
        self.assertRegex(html, r'<span class="p-pill p-pill-org"><img class="p-org-logo" src="/p/%s/logo.png\?v=\d+" alt="" height="22"> ' % slug)

    def test_card_address_and_blood_group(self):
        def card(**fields):
            data = dict(PROFILE, city="", country="")
            data.update(fields)
            slug = self.client.post("/api/profiles", json={"label": "", "data": data}).json["slug"]
            html = self.client.get("/dashboard/p/%s/share" % slug).data.decode()
            self.client.delete("/api/profiles/" + slug)
            return json.loads(re.search(r'id="card-data">(.*?)</script>', html).group(1))
        self.event("active", "subscription.created")
        full = card(street="12 Road 3", city="Noakhali", region="Chattogram", postal_code="3800", country="Bangladesh", blood_group="B+")
        self.assertEqual(full["address"], "12 Road 3, Noakhali, Chattogram, 3800, Bangladesh")
        self.assertEqual(full["blood_group"], "B+")
        self.assertEqual(card(city="Noakhali", postal_code="3800", country="Bangladesh")["address"], "Noakhali, 3800, Bangladesh")
        self.assertEqual(card(city="Noakhali", country="Bangladesh")["address"], "Noakhali, Bangladesh")
        self.assertEqual(card(country="Bangladesh")["address"], "Bangladesh")
        empty = card()
        self.assertEqual((empty["address"], empty["blood_group"]), ("", ""))

    def test_contact_qr_follows_the_plan(self):
        self.event("active", "subscription.created")
        data = dict(PROFILE, phone_work="+44 20 7946 0001")
        self.client.post("/api/profiles", json={"label": "", "data": data})
        slug = self.client.get("/dashboard/profiles").data.decode().split('data-slug="')[1][:8]

        def contact_text():
            html = self.client.get("/dashboard/p/%s/share" % slug).data.decode()
            self.assertIn('name="qr-kind" value="contact"', html)
            return json.loads(re.search(r'id="qd-data">(.*?)</script>', html).group(1))["contact"]
        self.assertNotIn("/p/" + slug, contact_text())
        self.assertIn("+44 20 7946 0001", contact_text())
        self.event("canceled", "subscription.canceled", occurred="2027-01-06T10:00:01Z")
        self.assertNotIn("+44 20 7946 0001", contact_text())         # work phone is Premium
        page = self.app.test_client().get("/p/" + slug).data.decode()
        self.assertNotIn("+44 20 7946 0001", page)

    def test_no_branding_on_any_profile(self):
        self.client.post("/api/profiles", json={"label": "", "data": PROFILE})
        slug = self.client.get("/dashboard/profiles").data.decode().split('data-slug="')[1][:8]

        def page():
            return self.app.test_client().get("/p/" + slug).data.decode()
        for text in ("Made with", 'href="/register"', "Create your own digital card"):
            self.assertNotIn(text, page())
        self.event("active", "subscription.created")
        self.assertNotIn("Made with", page())
        self.assertIn("Save contact", page())

    def test_subscription_lifecycle(self):
        self.client.post("/api/profiles", json={"label": "", "data": PROFILE, "photo": jpeg_b64()})
        slug = self.client.get("/dashboard/profiles").data.decode().split('data-slug="')[1][:8]
        self.assertFalse(self.premium_visible(slug))

        r = self.event("trialing", "subscription.created")
        self.assertEqual(r.json["result"], "ok")
        self.assertTrue(self.client.get("/api/account/plan").json["premium"])
        r = self.client.put("/api/profiles/" + slug, json={"label": "", "data": PROFILE})   # premium content saved
        self.assertTrue(self.premium_visible(slug))
        html = self.client.get("/account").data.decode()
        self.assertIn("Free trial until", html)
        self.assertIn("Manage subscription", html)
        self.assertNotIn("paddle.js", html)

        self.assertEqual(self.event("active", occurred="2026-12-13T10:00:00Z").json["result"], "ok")
        self.assertIn("Renews", self.client.get("/account").data.decode())
        # Out of order: an older event does not undo a newer one.
        self.assertEqual(self.event("past_due", occurred="2026-12-07T10:00:00Z").json["result"], "stale")
        # Cancelled at period end: still Premium until then.
        self.event("active", occurred="2026-12-20T10:00:00Z", cancel_at="2027-01-06T10:00:00Z")
        self.assertIn("Cancelled. Premium until", self.client.get("/account").data.decode())
        self.assertTrue(self.premium_visible(slug))
        # The period ends: Basic again, premium content hidden but kept.
        self.event("canceled", "subscription.canceled", occurred="2027-01-06T10:00:01Z")
        self.assertFalse(self.client.get("/api/account/plan").json["premium"])
        self.assertFalse(self.premium_visible(slug))
        self.assertIn('href="/checkout?plan=year"', self.client.get("/account").data.decode())
        # A new subscription brings it back.
        self.event("active", "subscription.created", sub_id="sub_02", occurred="2027-02-01T10:00:00Z")
        self.assertTrue(self.premium_visible(slug))

    def test_duplicate_unknown_and_ignored_events(self):
        self.assertEqual(self.event(event_id="evt_same").json["result"], "ok")
        self.assertEqual(self.event(event_id="evt_same").json["result"], "duplicate")
        r = self.event(sub_id="sub_x", user_id="999")
        self.assertEqual((r.status_code, r.json["result"]), (200, "ok"))   # same Paddle customer as sub_01: matched
        r = self.event(sub_id="sub_y", user_id=None)
        self.assertEqual(r.json["result"], "ok")
        from softcard import repo
        db = self.app.extensions["softcard.db"]
        self.assertEqual(db.one("SELECT user_id FROM subscriptions WHERE paddle_subscription_id = 'sub_y'")["user_id"], 1)
        db.run("DELETE FROM subscriptions")
        self.assertEqual(self.event(sub_id="sub_z", user_id=None).json["result"], "unknown-user")
        r = self.event(event_type="transaction.completed")
        self.assertEqual(r.json["result"], "ignored")
        self.assertIsNone(repo.current_subscription(db, 1))

    def test_complimentary_and_subscription(self):
        self.set_plan("ada@example.com", "premium")
        self.assertIn("complimentary Premium", self.client.get("/account").data.decode())
        self.event("active")
        self.set_plan("ada@example.com", "free")              # removing the grant keeps the paid Premium
        self.assertTrue(self.client.get("/api/account/plan").json["premium"])

    def test_billing_portal(self):
        from unittest import mock
        from softcard import paddle
        self.assertEqual(self.client.post("/api/account/billing-portal", json={}).status_code, 404)
        self.event("active")
        with mock.patch.object(paddle, "_request", return_value={
                "data": {"urls": {"general": {"overview": "https://sandbox-customer-portal.paddle.com/x"}}}}) as req:
            r = self.client.post("/api/account/billing-portal", json={})
        self.assertEqual(r.json["url"], "https://sandbox-customer-portal.paddle.com/x")
        self.assertEqual(req.call_args.args[3], "/customers/ctm_01/portal-sessions")
        with mock.patch.object(paddle, "_request", side_effect=paddle.PaddleError("down")):
            self.assertEqual(self.client.post("/api/account/billing-portal", json={}).status_code, 503)

    def test_deleting_account_cancels_subscription(self):
        from unittest import mock
        from softcard import paddle
        self.event("active")
        with mock.patch.object(paddle, "_request", side_effect=paddle.PaddleError("down")):
            r = self.client.delete("/api/account", json={"password": "correct horse battery"})
        self.assertEqual(r.status_code, 409)
        with mock.patch.object(paddle, "_request", return_value={}) as req:
            r = self.client.delete("/api/account", json={"password": "correct horse battery"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(req.call_args.args[2:], ("POST", "/subscriptions/sub_01/cancel", {"effective_from": "immediately"}))
        db = self.app.extensions["softcard.db"]
        self.assertIsNone(db.one("SELECT user_id FROM subscriptions")["user_id"])   # billing record kept

    def test_legal_pages(self):
        refunds = self.client.get("/refunds").data.decode()
        terms = self.client.get("/terms").data.decode()
        self.assertIn("free trial of 7 days", refunds)
        self.assertIn("it is not refundable", refunds)
        for page in (refunds, terms, self.client.get("/sponsor").data.decode()):
            self.assertNotIn("14 days", page)
            self.assertNotIn("in full", page)
        self.assertIn("Merchant of Record", terms)
        self.assertIn("$2", self.client.get("/").data.decode())


class SponsorTests(HttpTestCase):
    PADDLE = {"PADDLE_CLIENT_TOKEN": "test_token", "PADDLE_SPONSOR": "pri_sponsor", "SPONSOR_PRICE": "$10",
              "SPONSOR_DURATION": "5 Months", "PADDLE_WEBHOOK_SECRET": WEBHOOK_SECRET, "PADDLE_ENV": "sandbox"}

    def setUp(self):
        super().setUp()
        self.app = self.make_app(**self.PADDLE)
        self.client = self.app.test_client()

    def logo(self):
        out = io.BytesIO()
        Image.new("RGBA", (300, 100), (190, 18, 60, 255)).save(out, "PNG")
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()

    def webhook(self, token, price="pri_sponsor", event_id="evt_s1", txn="txn_01"):
        import hashlib
        import hmac
        import time
        body = json.dumps({"event_id": event_id, "event_type": "transaction.completed", "occurred_at": "2026-12-06T10:00:00Z",
                           "data": {"id": txn, "status": "completed", "items": [{"price": {"id": price}, "quantity": 1}],
                                    "custom_data": {"sponsor_token": token}}}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
        return self.app.test_client().post("/api/paddle/webhook", data=body, content_type="application/json",
                                           headers={"Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})

    def test_not_configured(self):
        app = self.make_app()
        html = app.test_client().get("/sponsor").get_data(as_text=True)
        self.assertIn("isn't available yet", html)
        self.assertNotIn("cdn.paddle.com", html)
        self.assertEqual(app.test_client().post("/api/sponsors", json={}).status_code, 503)

    def test_sponsor_flow(self):
        page = self.client.get("/sponsor")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn("$10", html)
        self.assertIn("5 months", html)
        self.assertNotIn("cdn.paddle.com", html)                                           # paid on /checkout
        self.assertNotIn("paddle.com", page.headers["Content-Security-Policy"])
        self.assertIn('href="/sponsor"', self.client.get("/").get_data(as_text=True))      # footer link
        self.assertNotIn('id="sponsors"', self.client.get("/").get_data(as_text=True))     # none yet

        for body, field in (({"website": "x.com", "logo": self.logo(), "accept": True}, "name"),
                            ({"name": "Acme", "accept": True}, "logo"),
                            ({"name": "Acme", "logo": self.logo()}, "accept"),
                            ({"name": "Acme", "logo": self.logo(), "accept": True, "email": "nope"}, "email")):
            r = self.client.post("/api/sponsors", json=body)
            self.assertEqual((r.status_code, r.json["field"]), (400, field), body)
        r = self.client.post("/api/sponsors", json={"name": "Acme Ltd", "website": "acme.example", "logo": self.logo(),
                                                    "accept": True})
        self.assertEqual(r.status_code, 201, r.json)
        token = r.json["token"]
        self.assertFalse(self.client.get("/api/sponsors/" + token).json["active"])
        self.assertEqual(self.client.get("/sponsors/1/logo.png").status_code, 404)        # not paid yet

        # The checkout page, without a login.
        pay = self.client.get("/checkout?sponsor=" + token)
        self.assertIn("https://cdn.paddle.com", pay.headers["Content-Security-Policy"])
        html = pay.get_data(as_text=True)
        for text in ("Acme Ltd", "https://acme.example", "5 months", "Pay $10", 'src="data:image/png;base64,', 'data-step="pay">'):
            self.assertIn(text, html)
        config = json.loads(re.search(r'id="checkout-data">(.*?)</script>', html).group(1))
        self.assertEqual(config["open"], {"items": [{"priceId": "pri_sponsor", "quantity": 1}],
                                          "customData": {"sponsor_token": token}})        # no email was given
        self.assertEqual(config["poll"], {"url": "/api/sponsors/" + token, "key": "active"})
        self.assertIn('data-step="pay" hidden>', self.client.get("/checkout?sponsor=%s&paid=1" % token).get_data(as_text=True))

        self.assertEqual(self.webhook(token, price="pri_other").json["result"], "wrong-price")
        self.assertEqual(self.webhook(token).json["result"], "ok")
        self.assertEqual(self.webhook(token).json["result"], "duplicate")
        self.assertEqual(self.webhook(token, event_id="evt_s2").json["result"], "already-active")
        self.assertTrue(self.client.get("/api/sponsors/" + token).json["active"])
        paid = self.client.get("/checkout?sponsor=" + token).get_data(as_text=True)
        self.assertIn("This sponsorship is paid", paid)                                    # can't be paid twice
        self.assertNotIn("cdn.paddle.com", paid)
        row = self.app.extensions["softcard.db"].one("SELECT ends_at - starts_at AS d, paddle_transaction_id FROM sponsors")
        self.assertEqual((row["d"].days >= 150, row["paddle_transaction_id"]), (True, "txn_01"))

        home = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="sponsors"', home)
        self.assertIn('alt="Acme Ltd"', home)
        self.assertIn('href="https://acme.example" target="_blank" rel="sponsored noopener"', home)
        self.assertEqual(self.client.get("/sponsors/1/logo.png").mimetype, "image/png")

        # Hidden by an admin: gone from the home page.
        from softcard import repo
        repo.set_sponsor_hidden(self.app.extensions["softcard.db"], 1, True)
        self.assertNotIn('id="sponsors"', self.client.get("/").get_data(as_text=True))
        self.assertEqual(self.client.get("/sponsors/1/logo.png").status_code, 404)

    def test_expired_and_unknown(self):
        self.assertEqual(self.webhook("x" * 32).json["result"], "unknown-sponsor")
        self.assertEqual(self.webhook("bad token").json["result"], "ignored")
        token = self.client.post("/api/sponsors", json={"name": "Old Co", "logo": self.logo(), "accept": True}).json["token"]
        self.assertEqual(self.webhook(token, event_id="evt_old").json["result"], "ok")
        self.app.extensions["softcard.db"].run("UPDATE sponsors SET ends_at = now() - interval '1 minute'")
        self.assertNotIn('id="sponsors"', self.client.get("/").get_data(as_text=True))
        for value in (token, "x" * 32, "bad token", "%00"):
            page = self.client.get("/checkout?sponsor=" + value)
            self.assertEqual(page.status_code, 200)
            self.assertIn("This payment link isn&#39;t valid", page.get_data(as_text=True))
            self.assertNotIn("cdn.paddle.com", page.get_data(as_text=True))

    def test_limit(self):
        app = self.make_app(SPONSOR_MAX="2", **self.PADDLE)
        client = app.test_client()
        tokens = []
        for name in ("One Co", "Two Co", "Late Co"):
            r = client.post("/api/sponsors", json={"name": name, "logo": self.logo(), "accept": True})
            self.assertEqual(r.status_code, 201)
            tokens.append(r.json["token"])
        self.app = app
        self.assertEqual(self.webhook(tokens[0], event_id="evt_l1", txn="txn_l1").json["result"], "ok")
        self.assertIn("Support us: be a sponsor", client.get("/").get_data(as_text=True))
        self.assertEqual(self.webhook(tokens[1], event_id="evt_l2", txn="txn_l2").json["result"], "ok")

        # Every spot is in use: no form, no checkout, no new sponsors.
        home = client.get("/").get_data(as_text=True)
        self.assertIn("Meet our sponsors", home)
        self.assertNotIn("Support us: be a sponsor", home)
        page = client.get("/sponsor")
        html = page.get_data(as_text=True)
        self.assertIn("no sponsor spots left", html)
        self.assertIn('alt="Two Co"', html)
        self.assertNotIn('id="sp-form"', html)
        self.assertNotIn("cdn.paddle.com", html)
        self.assertNotIn("cdn.paddle.com", page.headers.get("Content-Security-Policy", ""))
        self.assertEqual(client.post("/api/sponsors", json={"name": "New Co", "logo": self.logo(), "accept": True}).status_code, 409)
        # Nobody can start to pay for a spot that is gone; after paying, the page keeps waiting.
        late = client.get("/checkout?sponsor=" + tokens[2]).get_data(as_text=True)
        self.assertIn("The last sponsor spot was just taken", late)
        self.assertNotIn("cdn.paddle.com", late)
        self.assertIn('data-step="wait">', client.get("/checkout?sponsor=%s&paid=1" % tokens[2]).get_data(as_text=True))
        # A Paddle window opened before the last spot went is still honoured.
        self.assertEqual(self.webhook(tokens[2], event_id="evt_l3", txn="txn_l3").json["result"], "ok")

        # A spot frees up when a sponsorship ends.
        app.extensions["softcard.db"].run("UPDATE sponsors SET ends_at = now() - interval '1 minute' WHERE name <> 'Late Co'")
        self.assertIn("Support us: be a sponsor", client.get("/").get_data(as_text=True))
        self.assertIn('id="sp-form"', client.get("/sponsor").get_data(as_text=True))

    def test_duration_parsing(self):
        from softcard import sponsors
        for value, expected in (("5 Months", "5 months"), ("1 year", "1 year"), ("30 days", "30 days"),
                                ("2 weeks", "2 weeks"), ("forever", None), ("0 months", None), ("", None)):
            with self.make_app(SPONSOR_DURATION=value).test_request_context():
                d = sponsors.duration()
                self.assertEqual(d["interval"] if d else None, expected, value)


class ReconcileTests(HttpTestCase):
    """Webhooks that never arrive. Paddle's API is replaced by self.paddle: {path: entity or HTTP status}."""
    PADDLE = dict(SponsorTests.PADDLE, **BillingTests.PADDLE)
    event, logo, webhook = BillingTests.event, SponsorTests.logo, SponsorTests.webhook
    post, get, login, add_admin, ADMIN = (AdminTests.post, AdminTests.get, AdminTests.login, AdminTests.add_admin,
                                          AdminTests.ADMIN)
    TXN, SUB = "txn_01h0j589qt1nee24210teqtz57", "sub_01h0j589qt1nee24210teqtz57"

    def setUp(self):
        super().setUp()
        from unittest import mock
        from urllib.parse import parse_qs, urlsplit
        from softcard import paddle
        self.app = self.make_app(**self.PADDLE)
        self.client, self.admin = self.app.test_client(), self.app.test_client()
        self.db = self.app.extensions["softcard.db"]
        self.seq, self.paddle, self.requests = 0, {}, []

        def request(env, key, method, path, body=None):
            self.assertEqual((env, key, method), ("sandbox", "pdl_sdbx_key", "GET"))
            self.requests.append(path)
            url = urlsplit(path)
            if url.query:                                    # a list, two per page
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                answer = self.paddle.get(url.path, [])
                if isinstance(answer, int):
                    raise paddle.PaddleError("answered %d" % answer, answer)
                rows = [r for r in answer if ("id" not in query or r["id"] in query["id"].split(","))
                        and ("status" not in query or r["status"] in query["status"].split(","))]
                at = int(query.get("after", 0))
                return {"data": rows[at:at + 2], "meta": {"pagination": {
                    "has_more": at + 2 < len(rows), "next": "https://sandbox-api.paddle.com%s?after=%d" % (url.path, at + 2)}}}
            answer = self.paddle.get(path, 404)
            if isinstance(answer, int):
                raise paddle.PaddleError("answered %d" % answer, answer)
            return {"data": answer}

        patch = mock.patch.object(paddle, "_request", side_effect=request)
        patch.start()
        self.addCleanup(patch.stop)

    @staticmethod
    def time(days=0):
        from datetime import datetime, timedelta, timezone
        return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def subscription(self, sub_id=None, status="trialing", user_id="1", created=None, updated=None):
        sub = {"id": sub_id or self.SUB, "status": status, "customer_id": "ctm_01", "custom_data": {"user_id": user_id},
               "items": [{"price": {"id": "pri_month", "billing_cycle": {"interval": "month", "frequency": 1},
                                    "unit_price": {"amount": "200", "currency_code": "USD"}}}],
               "current_billing_period": {"ends_at": self.time(7)}, "scheduled_change": None,
               "created_at": created or self.time(), "updated_at": updated or self.time()}
        self.paddle["/subscriptions/" + sub["id"]] = sub
        return sub

    def payment(self, txn=None, custom=None, sub_id=None, price="pri_month", status="completed"):
        data = {"id": txn or self.TXN, "status": status, "subscription_id": sub_id, "custom_data": custom,
                "items": [{"price": {"id": price}, "quantity": 1}]}
        self.paddle["/transactions/" + data["id"]] = data
        return data

    def confirm(self, txn=None):
        return self.app.test_client().post("/api/checkout/confirm", json={"transaction": txn or self.TXN})

    def premium(self):
        return self.client.get("/api/account/plan").json["premium"]

    def check(self):
        from softcard import reconcile
        with self.app.app_context():
            return reconcile.check_all()

    def test_confirm_premium(self):
        self.register()
        self.subscription()
        self.payment(custom={"user_id": "1"}, sub_id=self.SUB, status="ready")
        self.assertEqual(self.confirm().json, {"ok": True})
        self.assertFalse(self.premium())                     # opened, not paid
        self.payment(custom={"user_id": "1"}, sub_id=self.SUB)
        self.assertEqual(self.confirm().json, {"ok": True})
        self.assertTrue(self.premium())
        self.assertIn("$2 per month (monthly)", self.client.get("/account").data.decode())
        self.confirm()                                       # again: nothing changes
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM subscriptions")["n"], 1)
        # The webhooks arrive after all, the first one older than what Paddle answered.
        self.assertEqual(self.event("trialing", "subscription.created", sub_id=self.SUB).json["result"], "stale")
        self.assertTrue(self.premium())
        self.assertEqual(self.event("canceled", sub_id=self.SUB, occurred=self.time(1)).json["result"], "ok")
        self.assertFalse(self.premium())

    def test_confirm_sponsor(self):
        token = self.client.post("/api/sponsors", json={"name": "Acme", "logo": self.logo(), "accept": True}).json["token"]
        self.payment(custom={"sponsor_token": token}, price="pri_other")
        self.confirm()
        self.assertFalse(self.client.get("/api/sponsors/" + token).json["active"])
        self.payment(custom={"sponsor_token": token}, price="pri_sponsor")
        self.confirm()
        self.assertTrue(self.client.get("/api/sponsors/" + token).json["active"])
        ends = self.db.one("SELECT ends_at FROM sponsors")["ends_at"]
        self.assertEqual(self.webhook(token, txn=self.TXN).json["result"], "already-active")
        self.confirm()
        self.assertEqual(self.db.one("SELECT ends_at FROM sponsors")["ends_at"], ends)      # it starts once

    def test_confirm_is_safe(self):
        self.register()
        for body in ({}, {"transaction": "txn_x/../../customers"}, {"transaction": 5}, []):
            self.assertEqual(self.client.post("/api/checkout/confirm", json=body).status_code, 400, body)
        self.assertEqual(self.requests, [])
        self.assertEqual(self.confirm().json, {"ok": False})                                # Paddle doesn't know it
        self.paddle["/transactions/" + self.TXN] = 403
        self.assertEqual(self.confirm().json, {"ok": False})                                # no permission: webhooks only
        # A subscription from before the account existed (a new database): not this person's.
        self.subscription(created=self.time(-2))
        self.payment(custom={"user_id": "1"}, sub_id=self.SUB)
        self.confirm()
        self.assertFalse(self.premium())
        for _ in range(40):
            last = self.confirm()
        self.assertEqual(last.status_code, 429)
        self.app = self.make_app(**dict(self.PADDLE, PADDLE_API_KEY=""))
        self.assertEqual(self.confirm().json, {"ok": False})

    def test_daily_check(self):
        self.register()
        users = [self.app.test_client() for _ in range(3)]
        for i, client in enumerate(users):
            self.register(client, email="user%d@example.com" % i)
        # 1: cancelled at Paddle. 2: unchanged. 3: paid and unknown here. 4: never paid.
        old = "2026-12-06T10:00:00Z"
        self.event("active", sub_id="sub_1", user_id="1", occurred=old)
        self.event("active", sub_id="sub_2", user_id="2", occurred=old)
        self.event("active", sub_id="sub_gone", user_id="2", occurred=old)                  # e.g. of the other account
        token = self.client.post("/api/sponsors", json={"name": "Acme", "logo": self.logo(), "accept": True}).json["token"]
        self.db.run("UPDATE sponsors SET created_at = now() - interval '5 days'")
        self.client.post("/api/sponsors", json={"name": "Never paid", "logo": self.logo(), "accept": True})
        self.paddle["/subscriptions"] = [self.subscription("sub_1", "canceled", "1"),
                                         self.subscription("sub_2", "active", "2", updated="2026-12-06T09:59:59Z")]
        self.subscription("sub_3", "active", "3")
        self.paddle["/transactions"] = [
            self.payment("txn_1", {"user_id": "1"}, "sub_1"), self.payment("txn_2", {"user_id": "2"}, "sub_2"),
            self.payment("txn_3", {"user_id": "3"}, "sub_3"), self.payment("txn_4", {"sponsor_token": token}, price="pri_sponsor"),
            self.payment("txn_5", None), self.payment("txn_6", {"user_id": "4"}, None, status="ready")]
        self.assertEqual(self.check(), {"subscriptions": 2, "payments": 5, "corrected": 3, "errors": []})
        plans = [c.get("/api/account/plan").json["premium"] for c in [self.client] + users]
        self.assertEqual(plans, [False, True, True, False])
        self.assertTrue(self.client.get("/api/sponsors/" + token).json["active"])
        self.assertEqual(self.check()["corrected"], 0)                                      # nothing left to do
        self.assertTrue(any("created_at%5BGTE%5D=" in r for r in self.requests))

    def test_daily_check_problems(self):
        self.register()
        self.event("active", sub_id="sub_1")
        self.paddle["/subscriptions"] = [self.subscription("sub_1", "canceled")]
        self.paddle["/transactions"] = 403
        result = self.check()
        self.assertEqual((result["corrected"], len(result["errors"])), (1, 1))              # the rest still works
        self.assertIn("Transactions: Read", result["errors"][0])
        self.paddle["/subscriptions"] = 500
        self.event("active", sub_id="sub_2", occurred=self.time(1))
        self.assertEqual(len(self.check()["errors"]), 2)
        self.assertTrue(self.premium())                                                     # no answer: nothing is taken away

    def test_when_the_daily_check_runs(self):
        from softcard import reconcile

        def due():
            with self.app.app_context():
                return reconcile.run_if_due()
        self.assertTrue(due())
        self.assertFalse(due())
        self.db.run("UPDATE jobs SET started_at = now() - interval '2 hours'")
        self.assertFalse(due())
        self.db.run("UPDATE jobs SET started_at = now() - interval '24 hours'")
        self.paddle["/transactions"] = 500
        self.assertTrue(due())
        self.assertFalse(due())
        self.db.run("UPDATE jobs SET started_at = now() - interval '1 hour'")               # it failed: again after an hour
        self.assertTrue(due())
        self.db.run("UPDATE jobs SET started_at = now() - interval '1 hour', finished_at = NULL")   # the server stopped
        self.assertTrue(due())
        self.app = self.make_app(**dict(self.PADDLE, PADDLE_API_KEY=""))
        self.db.run("DELETE FROM jobs")
        self.assertFalse(due())

    def test_check_payments_in_the_admin_panel(self):
        from werkzeug.security import generate_password_hash
        from softcard import repo
        repo.create_admin(self.db, "boss@example.com", generate_password_hash("first admin password"), "manager")
        self.login()
        editor = self.add_admin("editor@example.com", "editor")
        self.assertEqual(self.post("/prices/check-payments", {}, editor).status_code, 403)
        self.assertIn("Not checked yet", self.get("/prices").data.decode())
        self.register()
        self.event("active", sub_id="sub_1")
        self.paddle["/subscriptions"] = [self.subscription("sub_1", "canceled")]
        self.assertEqual(self.post("/prices/check-payments").status_code, 302)
        html = self.get("/prices").data.decode()
        self.assertIn("Compared with Paddle: 1 corrected.", html)
        self.assertIn("1 subscription and 0 payments compared, 1 corrected.", html)
        self.assertFalse(self.premium())
        self.paddle["/transactions"] = 403
        self.post("/prices/check-payments")
        self.assertIn("Transactions: Read", self.get("/prices").data.decode())


def price_key(name):
    """A price ID as Paddle makes them, for tests: price_key("month2")."""
    return "pri_" + (name + "0" * 26)[:26]


class PricesTests(HttpTestCase):
    """The Prices page of the admin panel. Paddle's API is replaced by self.paddle: {price ID: price}."""
    PADDLE = {"PADDLE_CLIENT_TOKEN": "test_token", "PADDLE_PRICE_MONTHLY": "pri_month", "PADDLE_PRICE_YEARLY": "pri_year",
              "PADDLE_SPONSOR": "pri_sponsor", "SPONSOR_PRICE": "$10", "SPONSOR_DURATION": "5 Months", "SPONSOR_MAX": "12",
              "PADDLE_WEBHOOK_SECRET": WEBHOOK_SECRET, "PADDLE_API_KEY": "pdl_sdbx_key", "PADDLE_ENV": "sandbox"}
    post, get, login, add_admin, ADMIN = (AdminTests.post, AdminTests.get, AdminTests.login, AdminTests.add_admin,
                                          AdminTests.ADMIN)
    event = BillingTests.event
    logo, webhook = SponsorTests.logo, SponsorTests.webhook

    def setUp(self):
        super().setUp()
        from unittest import mock
        from werkzeug.security import generate_password_hash
        from softcard import paddle, repo
        self.app = self.make_app(**self.PADDLE)
        self.client, self.admin = self.app.test_client(), self.app.test_client()
        self.seq = 0
        self.db = self.app.extensions["softcard.db"]
        repo.create_admin(self.db, "boss@example.com", generate_password_hash("first admin password"), "manager")
        self.paddle, self.requests = {}, []

        def request(env, key, method, path, body=None):
            self.requests.append((env, key, method, path))
            price = self.paddle.get(path.rsplit("/", 1)[1])
            if isinstance(price, int):
                raise paddle.PaddleError("answered %d" % price, price)
            if price is None:
                raise paddle.PaddleError("not found", 404)
            return {"data": price}

        patch = mock.patch.object(paddle, "_request", side_effect=request)
        patch.start()
        self.addCleanup(patch.stop)
        self.add("month2", "300", "month")
        self.add("year2", "2450", "year")
        self.add("sponsor2", "2000", None, trial=None)
        self.add("monthnt", "300", "month", trial=None)
        self.add("yearnt", "2450", "year", trial=None)
        self.no_trial = {"month_no_trial": price_key("monthnt"), "year_no_trial": price_key("yearnt")}
        self.form = {"month": price_key("month2"), "year": price_key("year2"), "sponsor": price_key("sponsor2"),
                     "duration_n": "3", "duration_unit": "month", "sponsor_max": "4"}

    def add(self, name, amount, interval, trial=14, currency="USD", **extra):
        self.paddle[price_key(name)] = dict({
            "id": price_key(name), "status": "active", "type": "standard",
            "billing_cycle": {"interval": interval, "frequency": 1} if interval else None,
            "trial_period": {"interval": "day", "frequency": trial, "requires_payment_method": True, "unit_price": None} if trial else None,
            "unit_price": {"amount": amount, "currency_code": currency}, "unit_price_overrides": [],
            "quantity": {"minimum": 1, "maximum": 1}}, **extra)

    def check(self, client=None, **changes):
        return self.post("/prices", dict(self.form, step="check", **changes), client, csrf_from="/prices")

    def confirm(self, page, client=None):
        """Press "Save" on the page that shows the new prices."""
        html = page.data.decode()
        self.assertEqual(page.status_code, 200)
        self.assertIn("Check before you save", html)
        import html as h
        form = html[html.index('name="step" value="save"') - 200:]
        data = {k: h.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form)}
        return (client or self.admin).post(self.ADMIN + "/prices", data=data)

    def save(self, **changes):
        self.assertEqual(self.confirm(self.check(**changes)).status_code, 302)

    def site(self, path="/"):
        return self.app.test_client().get(path).data.decode()

    def test_change_prices(self):
        self.login()
        self.register()
        html = self.get("/prices").data.decode()
        self.assertIn("These prices come from the .env file", html)
        self.assertIn("Sandbox Paddle account", html)
        self.assertIn("$2 per month, 7-day free trial", html)
        self.assertNotIn("pdl_sdbx_key", html)

        page = self.check()
        html = page.data.decode()
        self.assertIn("$3 per month, 14-day free trial", html)
        self.assertIn("$24.50 per year, 14-day free trial", html)
        self.assertIn("$20, one time", html)
        self.assertIn("3 months, up to 4 at once", html)
        self.assertEqual(self.requests[0], ("sandbox", "pdl_sdbx_key", "GET", "/prices/" + price_key("month2")))
        self.assertIn("$2<", self.site())                        # nothing has changed yet
        self.assertIsNone(self.db.one("SELECT id FROM billing_settings"))

        self.assertEqual(self.confirm(page).status_code, 302)
        home = self.site()
        self.assertIn("$3<", home)
        self.assertIn("$24.50/year (save 32%)", home)
        self.assertIn("14-day free trial", home)
        self.assertIn("$20", self.site("/sponsor"))
        self.assertIn("3 months", self.site("/sponsor"))
        html = self.client.get("/checkout?plan=year").data.decode()
        self.assertIn(price_key("year2"), html)
        self.assertIn("Start 14-day free trial", html)
        self.assertIn("$24.50 per year", html)
        self.assertIn('of 4 spots', self.get("/sponsors").data.decode())

        # The record: the values of .env first, then this save.
        rows = self.db.all("SELECT from_env, admin_id, environment, data FROM billing_settings ORDER BY id")
        self.assertEqual([(r["from_env"], r["admin_id"], r["environment"]) for r in rows],
                         [(True, None, "sandbox"), (False, 1, "sandbox")])
        self.assertEqual(rows[0]["data"]["month"]["id"], "pri_month")
        html = self.get("/prices").data.decode()
        self.assertIn("Copied from .env", html)
        self.assertIn("By boss@example.com", html)
        self.assertIn("These prices were saved in this panel", html)

        # The same again: nothing to save. Changed in Paddle: shown and saved.
        self.assertEqual(self.check().status_code, 302)
        self.assertIn("Nothing was changed", self.get("/prices").data.decode())
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM billing_settings")["n"], 2)
        self.add("month2", "400", "month")
        self.save()
        self.assertIn("$4<", self.site())

        # .env is not used any more, and the live account has its own prices.
        again = self.make_app(**dict(self.PADDLE, PREMIUM_PRICE_MONTHLY="$9"))
        self.assertIn("$4<", again.test_client().get("/").data.decode())
        live = self.make_app(**dict(self.PADDLE, PADDLE_ENV="production", PREMIUM_PRICE_MONTHLY="$9"))
        self.assertIn("$9<", live.test_client().get("/").data.decode())

    def credit_webhook(self, user_id, price, txn, quantity=1, event_id=None):
        import hashlib
        import hmac
        import time
        body = json.dumps({"event_id": event_id or "evt_" + txn, "event_type": "transaction.completed",
                           "occurred_at": "2030-01-01T10:00:00Z",
                           "data": {"id": txn, "status": "completed", "created_at": "2030-01-01T10:00:00Z",
                                    "items": [{"price": {"id": price}, "quantity": quantity}],
                                    "custom_data": {"user_id": str(user_id), "purpose": "credits"}}}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
        return self.app.test_client().post("/api/paddle/webhook", data=body, content_type="application/json",
                                           headers={"Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})

    def test_credit_packs(self):
        self.login()
        self.register()
        uid = self.db.one("SELECT id FROM users WHERE email = 'ada@example.com'")["id"]
        self.assertIn("Credit packs are coming soon", self.client.get("/account").data.decode())
        self.assertIn("Online payment isn&#39;t available", self.client.get("/checkout?credits=pack1").data.decode())
        self.add("pack5", "300", None, trial=None)
        self.add("pack10", "500", None, trial=None, quantity={"minimum": 1, "maximum": 5})
        self.add("packeur", "500", None, trial=None, currency="EUR")
        # Refused: a subscription price, no credits, the same price twice, two currencies.
        self.add("packmonth", "300", "month", trial=None)
        r = self.check(pack1=price_key("packmonth"), pack1_credits="5")
        self.assertEqual(r.status_code, 400)
        self.assertIn("A credit pack needs a one-time price", r.data.decode())
        self.assertIn("enter how many credits it gives", self.check(pack1=price_key("pack5")).data.decode())
        self.assertIn("used twice", self.check(pack1=price_key("pack5"), pack1_credits="5", pack2=price_key("pack5"),
                                               pack2_credits="6").data.decode())
        self.assertIn("same currency", self.check(pack1=price_key("pack5"), pack1_credits="5", pack2=price_key("packeur"),
                                                  pack2_credits="10").data.decode())
        # Saved: shown smallest first; a quantity above 1 is fine for packs.
        page = self.check(pack1=price_key("pack10"), pack1_credits="10", pack2=price_key("pack5"), pack2_credits="5")
        html = page.data.decode()
        self.assertIn("10 credits for $5, one time", html)
        self.assertNotIn("change the quantity", html)
        self.assertEqual(self.confirm(page).status_code, 302)
        self.assertIn("5 credits for $3, one time", self.get("/prices").data.decode())
        account = self.client.get("/account").data.decode()
        self.assertNotIn("Credit packs are coming soon", account)
        self.assertLess(account.index('href="/checkout?credits=pack2"'), account.index('href="/checkout?credits=pack1"'))
        html = self.client.get("/checkout?credits=pack2").data.decode()
        self.assertIn(price_key("pack5"), html)
        self.assertIn('"purpose": "credits"', html)
        self.assertIn("Pay $3", html)
        self.assertIn("8 after this payment", html)
        self.assertIn("10 credits for $5", html)                        # the other pack
        self.assertEqual(self.app.test_client().get("/checkout?credits=pack2").status_code, 302)   # needs a login

        # Paid: the credits come from our prices, once per transaction, times the quantity.
        self.assertFalse(self.client.get("/api/account/credits?txn=txn_c1abcdefghij").json["added"])
        self.assertEqual(self.credit_webhook(uid, price_key("pack5"), "txn_c1abcdefghij").json["result"], "ok")
        self.assertEqual(self.credit_webhook(uid, price_key("pack5"), "txn_c1abcdefghij", event_id="evt_again").json["result"], "duplicate")
        self.assertTrue(self.client.get("/api/account/credits?txn=txn_c1abcdefghij").json["added"])
        self.assertEqual(self.credit_webhook(uid, price_key("pack10"), "txn_c2abcdefghij", quantity=2).json["result"], "ok")
        self.assertEqual(self.credit_webhook(uid, price_key("month2"), "txn_c3abcdefghij").json["result"], "wrong-price")
        self.assertEqual(self.credit_webhook(999, price_key("pack5"), "txn_c4abcdefghij").json["result"], "unknown-user")
        account = self.client.get("/account").data.decode()
        self.assertIn("28 of 28", account)                              # 3 free + 5 + 2 x 10
        self.assertEqual(account.count("Bought credits"), 2)
        # A pack that was replaced still counts: somebody may have been paying it.
        self.add("pack6", "350", None, trial=None)
        self.save(pack1=price_key("pack10"), pack1_credits="10", pack2=price_key("pack6"), pack2_credits="6")
        self.assertEqual(self.credit_webhook(uid, price_key("pack5"), "txn_c5abcdefghij").json["result"], "ok")
        self.assertIn("33 of 33", self.client.get("/account").data.decode())
        # Premium needs no credits.
        self.db.run("UPDATE users SET plan = 'premium' WHERE id = %s", (uid,))
        self.assertIn("need credits</h2>", self.client.get("/checkout?credits=pack2").data.decode())

    def test_wrong_prices_are_refused(self):
        self.login()
        weekly = {"trial_period": {"interval": "week", "frequency": 2, "requires_payment_method": True}}
        self.add("week", "300", "month", **weekly)               # 2 weeks = the 14 days of the yearly price
        self.assertIn("$3 per month, 14-day free trial", self.check(month=price_key("week")).data.decode())
        self.add("archived", "300", "month", status="archived")
        self.add("quarter", "300", "month", billing_cycle={"interval": "month", "frequency": 3})
        self.add("notrial", "300", "month", trial=None)
        self.add("euro", "300", "month", currency="EUR")
        self.add("cardless", "300", "month", trial_period={"interval": "day", "frequency": 14, "requires_payment_method": False})
        self.add("monthtrial", "300", "month", trial_period={"interval": "month", "frequency": 1})
        self.add("paidtrial", "300", "month", trial_period={"interval": "day", "frequency": 14, "unit_price": {"amount": "100"}})
        self.add("free", "0", "month")
        self.add("ten", "300", "month", quantity={"minimum": 10, "maximum": 20})
        self.paddle[price_key("nokey")] = 403
        self.paddle[price_key("down")] = 500
        for changes, message in (
                ({"month": "pro_" + "0" * 26}, "ID of a product"),
                ({"month": "pri_short"}, "followed by 26"),
                ({"month": "pri_" + "0" * 24 + "/.."}, "followed by 26"),
                ({"month": ""}, "enter a price ID too"),
                ({"year": ""}, "enter a price ID too"),
                ({"month": price_key("unknown")}, "your sandbox Paddle account has no price with this ID"),
                ({"month": price_key("nokey")}, "Prices: Read"),
                ({"month": price_key("down")}, "try again in a few minutes"),
                ({"month": price_key("archived")}, "archived"),
                ({"month": price_key("year2")}, "billed every year. It must be billed every month"),
                ({"year": price_key("month2")}, "billed every month. It must be billed every year"),
                ({"month": price_key("quarter")}, "billed every 3 months"),
                ({"month": price_key("sponsor2")}, "a one-time price. It must be"),
                ({"sponsor": price_key("month2")}, "needs a one-time price"),
                ({"month": price_key("notrial")}, "none for monthly and 14 days for yearly"),
                ({"month": price_key("euro")}, "the same currency"),
                ({"month": price_key("cardless")}, "ask for a card"),
                ({"month": price_key("paidtrial")}, "ask for a card"),
                ({"month": price_key("monthtrial")}, "days or weeks"),
                ({"month": price_key("free")}, "zero"),
                ({"month": price_key("ten")}, "minimum quantity"),
                ({"duration_n": "0"}, "for example 5 months"),
                ({"duration_unit": "century"}, "for example 5 months"),
                ({"sponsor_max": "-1"}, "from 0 (no limit)"),
                ({"sponsor_max": ""}, "from 0 (no limit)")):
            r = self.check(**changes)
            self.assertEqual(r.status_code, 400, changes)
            self.assertIn(message, r.data.decode().replace("&#39;", "'"), changes)
        self.assertIsNone(self.db.one("SELECT id FROM billing_settings"))
        # Allowed, with a warning.
        self.add("countries", "300", "month", unit_price_overrides=[{"country_codes": ["IN"]}])
        self.add("dear", "4000", "year", quantity={"minimum": 1, "maximum": 999999})
        html = self.check(month=price_key("countries"), year=price_key("dear")).data.decode()
        self.assertIn("other amounts for some countries", html)
        self.assertIn("as much as twelve months", html)
        self.assertIn("set the maximum quantity to 1: Premium yearly.", html)

    def test_saving_is_safe(self):
        self.login()
        # Only managers.
        editor = self.add_admin("editor@example.com", "editor")
        self.assertEqual(self.get("/prices", editor).status_code, 403)
        self.assertEqual(self.post("/prices", dict(self.form, step="save"), editor).status_code, 403)
        self.assertNotIn('href="/prices"', self.get("/", editor).data.decode())
        self.assertIn('href="/prices"', self.get("/").data.decode())
        self.assertEqual(self.app.test_client().get(self.ADMIN + "/prices").status_code, 302)
        self.assertEqual(self.client.get("/prices").status_code, 404)                    # not on the site
        self.assertEqual(self.admin.post(self.ADMIN + "/prices", data=dict(self.form, step="save")).status_code, 403)   # CSRF
        # Saving without having seen the result, or after it changed in Paddle, shows it first.
        r = self.post("/prices", dict(self.form, step="save"), csrf_from="/prices")
        self.assertEqual(r.status_code, 409)
        page = self.check()
        self.add("month2", "500", "month")
        r = self.confirm(page)
        self.assertEqual(r.status_code, 409)
        self.assertIn("$5 per month", r.data.decode())
        self.assertIsNone(self.db.one("SELECT id FROM billing_settings"))
        # Two managers at the same time: the second one has to look again.
        other = self.add_admin("second@example.com", "manager")
        first, second = self.check(), self.check(other, sponsor_max="9")
        self.assertEqual(self.confirm(first).status_code, 302)
        self.assertEqual(self.confirm(second, other).status_code, 302)
        self.assertIn("Another admin changed the prices", self.get("/prices", other).data.decode())
        self.assertEqual(self.db.one("SELECT data->'sponsor_max' AS n FROM billing_settings ORDER BY id DESC LIMIT 1")["n"], 4)

    def test_people_who_pay_the_old_price(self):
        self.login()
        self.register()
        self.event("active")
        self.assertIn("$2 per month (monthly)", self.client.get("/account").data.decode())
        token = self.client.post("/api/sponsors", json={"name": "Acme", "logo": self.logo(), "accept": True}).json["token"]
        self.save()
        # A subscriber whose price isn't known doesn't see the new one.
        html = self.client.get("/account").data.decode()
        self.assertNotIn("$3", html)
        self.assertIn("<dd>Monthly</dd>", html)
        # Paddle says in every event what the subscriber pays.
        from softcard import paddle
        fields = paddle.subscription_fields({"items": [{"price": {"id": "pri_month", "unit_price": {
            "amount": "150", "currency_code": "USD"}, "billing_cycle": {"interval": "month"}}}]})
        self.assertEqual(fields["price_label"], "$1.50")
        self.db.run("UPDATE subscriptions SET price_label = %s", (fields["price_label"],))
        self.assertIn("$1.50 per month (monthly)", self.client.get("/account").data.decode())
        # A sponsor who was paying the old price while it changed: the logo goes live.
        self.assertEqual(self.webhook(token, price="pri_other").json["result"], "wrong-price")
        self.assertEqual(self.webhook(token, price="pri_sponsor", event_id="evt_s2").json["result"], "ok")
        # Also after a second change, and without .env.
        token = self.client.post("/api/sponsors", json={"name": "Two", "logo": self.logo(), "accept": True}).json["token"]
        self.add("sponsor3", "2500", None, trial=None)
        self.save(sponsor=price_key("sponsor3"))
        self.assertEqual(self.webhook(token, price=price_key("sponsor2"), event_id="evt_s3", txn="txn_2").json["result"], "ok")

    def test_stop_selling(self):
        self.login()
        self.register()
        self.save()
        self.save(month="", year="", sponsor="")
        self.assertIn("$3<", self.site())                                                # the price stays visible
        self.assertNotIn("Start free trial", self.site())
        self.assertIn("Online payment isn't available yet", self.client.get("/account").data.decode())
        self.assertIn("Online payment isn&#39;t available right now", self.client.get("/checkout?plan=year").data.decode())
        self.assertIn("isn't available yet", self.site("/sponsor"))
        self.assertIn("Not for sale", self.get("/prices").data.decode())
        self.save()
        self.assertIn("Start free trial", self.site())

    def test_one_free_trial_per_account(self):
        self.login()
        self.register()
        page = self.check()
        self.assertIn("gets another free trial each time", page.data.decode())
        page = self.check(**self.no_trial)
        self.assertNotIn("gets another free trial each time", page.data.decode())
        self.assertIn("$24.50 per year, no trial", page.data.decode())
        self.confirm(page)

        def sold(client):
            """(account page, checkout page, the price ID the checkout page sells)"""
            html = client.get("/checkout?plan=year").data.decode()
            config = json.loads(re.search(r'id="checkout-data">(.*?)</script>', html).group(1))
            return client.get("/account").data.decode(), html, config["open"]["items"][0]["priceId"]

        account, checkout, price = sold(self.client)                    # never subscribed: the trial
        self.assertIn("Start 14-day free trial", account)
        self.assertIn("Start 14-day free trial", checkout)
        self.assertEqual(price, price_key("year2"))
        self.assertIn("Start free trial", self.client.get("/").data.decode())

        self.event("trialing", "subscription.created")
        self.event("canceled", "subscription.canceled", occurred="2026-12-07T10:00:00Z")
        account, checkout, price = sold(self.client)                    # trial used, then cancelled
        self.assertEqual(price, price_key("yearnt"))
        self.assertNotIn("14-day free trial", account + checkout)
        self.assertIn("Choose yearly", account)
        self.assertIn("You have already had your free trial", account)
        self.assertIn("You have already had your free trial", checkout)
        self.assertIn("Pay $24.50", checkout)
        self.assertIn('<dd class="due">$24.50</dd>', checkout)
        self.assertNotIn("free trial", self.client.get("/").data.decode().lower())
        self.assertIn("free trial", self.site().lower())                # visitors still see it
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.assertEqual(sold(other)[2], price_key("year2"))            # so do other accounts

        # Back on Premium, on the price without a trial: the amount is known.
        self.event("active", "subscription.created", sub_id="sub_02", occurred="2027-02-01T10:00:00Z")
        self.db.run("UPDATE subscriptions SET price_id = %s WHERE paddle_subscription_id = 'sub_02'", (price_key("monthnt"),))
        self.assertIn("$3 per month (monthly)", self.client.get("/account").data.decode())

        # Without these prices, the page offers what Paddle really sells: the trial.
        self.event("canceled", "subscription.canceled", sub_id="sub_02", occurred="2027-02-02T10:00:00Z")
        self.save()
        self.assertEqual(sold(self.client)[2], price_key("year2"))
        self.assertIn("Start 14-day free trial", sold(self.client)[1])

    def test_no_trial_prices_are_checked(self):
        self.login()
        self.add("cheap", "200", "month", trial=None)
        self.add("euront", "300", "month", trial=None, currency="EUR")
        for changes, message in (
                ({"month_no_trial": ""}, "Premium monthly, no trial: enter a price ID too"),
                ({"year_no_trial": ""}, "Returning subscribers need both"),
                ({"month_no_trial": price_key("month2")}, "this price has a free trial"),
                ({"month_no_trial": price_key("yearnt")}, "It must be billed every month"),
                ({"year_no_trial": price_key("sponsor2")}, "It must be billed every year"),
                ({"month_no_trial": price_key("cheap")}, "costs $2, but the price with the trial costs $3"),
                ({"month_no_trial": price_key("euront")}, "They must be the same")):
            r = self.check(**dict(self.no_trial, **changes))
            self.assertEqual(r.status_code, 400, changes)
            self.assertIn(message, r.data.decode().replace("&#39;", "'"), changes)

    def test_save_from_before_the_no_trial_prices(self):
        self.login()
        self.register()
        self.save()
        self.db.run("UPDATE billing_settings SET data = data - 'month_no_trial' - 'year_no_trial'")
        self.assertIn("$3<", self.site())
        self.assertIn("Start 14-day free trial", self.client.get("/checkout?plan=year").data.decode())
        self.assertIn("Not set", self.get("/prices").data.decode())
        self.assertEqual(self.check().status_code, 302)                 # the same prices: nothing to save
        self.save(**self.no_trial)
        self.assertIn(price_key("yearnt"), self.get("/prices").data.decode())

    def test_price_label(self):
        from softcard.paddle import price_label
        for amount, currency, text in ((200, "USD", "$2"), (1050, "USD", "$10.50"), (5, "USD", "$0.05"),
                                       (123456, "EUR", "\u20ac1,234.56"), (1200, "JPY", "JPY 1,200"), (900, "AUD", "AUD 9")):
            self.assertEqual(price_label(amount, currency), text)


class JobTests(HttpTestCase):
    """Jobs: drafts, publishing with credits, changes, status, the public page and reports."""

    def setUp(self):
        super().setUp()
        self.register()
        self.db = self.app.extensions["softcard.db"]

    @staticmethod
    def later(days=20, hour=23):
        from datetime import datetime, timedelta
        return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=45).strftime("%Y-%m-%dT%H:%M")

    def body(self, **extra):
        body = {"title": "Office assistant", "company": "Your Company Name", "job_type": "full_time", "workplace": "on_site",
                "city": "Dhaka", "country": "BD", "vacancies": 2, "salary_kind": "range", "salary_min": 25000,
                "salary_max": 35000, "currency": "BDT", "salary_period": "month", "experience": 1, "education": "bachelor",
                "duties": "Answer calls.\n- Keep files\n- Book meetings", "requirements": "- Good English", "benefits": "",
                "hours": "9:00 to 18:00", "apply_until": self.later(), "utc_offset": 360,
                "contact": {"name": "Your Name", "email": "hr@example.com", "phone": "+880 1711-000000", "whatsapp_same": True,
                            "show": {"name": True, "phone": True}}}
        body.update(extra)
        return body

    def create(self, publish=True, **extra):
        return self.client.post("/api/jobs", json=dict(self.body(**extra), publish=publish))

    def test_draft_publish_and_credits(self):
        r = self.create(publish=False)
        self.assertEqual(r.status_code, 201, r.json)
        n = r.json["number"]
        self.assertFalse(r.json["published"])
        self.assertIn("3 of 3", self.client.get("/dashboard/jobs").data.decode())         # a draft is free
        page = "/jobs/office-assistant-your-company-name-dhaka-%d" % n
        self.assertEqual(self.app.test_client().get(page).status_code, 404)             # drafts are private
        self.assertIn("Preview of your draft", self.client.get(page).data.decode())
        self.assertEqual(self.client.post("/api/jobs/%d/publish" % n, json={}).status_code, 200)
        self.assertIn("2 of 3", self.client.get("/dashboard/jobs").data.decode())
        html = self.app.test_client().get(page).data.decode()
        self.assertIn("Office assistant", html)
        self.assertIn("BDT 25,000 – 35,000 a month", html)
        self.assertIn("Never pay money to apply for a job", html)
        self.assertIn("<li>Keep files</li>", html)
        self.assertIn('tel:+8801711000000', html)            # shown
        self.assertNotIn("hr@example.com", html)              # not chosen for the page
        # Other words in the address redirect to the current one.
        r = self.app.test_client().get("/jobs/old-words-%d" % n)
        self.assertEqual((r.status_code, r.headers["Location"]), (301, page))
        self.assertEqual(self.app.test_client().get(page).headers["X-Robots-Tag"], "noindex, nofollow")
        # Credits: published twice uses one; the credit history names the job.
        self.assertEqual(self.client.put("/api/jobs/%d/status" % n, json={"status": "closed"}).status_code, 200)
        self.assertIn("Applications are closed", self.app.test_client().get(page).data.decode())
        self.assertEqual(self.client.post("/api/jobs/%d/publish" % n, json={}).status_code, 200)
        self.assertIn("2 of 3", self.client.get("/dashboard/jobs").data.decode())
        self.assertIn("Job: Office assistant", self.client.get("/account/credits").data.decode())
        for _ in range(2):
            self.assertTrue(self.create().json["published"])
        r = self.create()
        self.assertEqual(r.status_code, 201)
        self.assertFalse(r.json["published"])                 # saved as a draft, with the reason
        self.assertIn("no credits left", r.json["error"])
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.post("/api/jobs/%d/publish" % r.json["number"], json={}).status_code, 200)

    def test_validation_and_basic_days(self):
        cases = [({"title": ""}, "title"), ({"job_type": "x"}, "job_type"), ({"country": ""}, "country"),
                 ({"country": "ZZ"}, "country"), ({"salary_max": 100}, "salary_max"), ({"currency": "XYZ"}, "currency"),
                 ({"duties": ""}, "duties"), ({"apply_until": "2020-01-01T10:00"}, "apply_until"),
                 ({"contact": {"name": "Your Name"}}, "contact_email"), ({"apply_until": self.later(days=120)}, "apply_until")]
        for extra, field in cases:
            r = self.create(**extra)
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), extra)
        # Remote: no city or country needed; where applicants can be from.
        r = self.create(workplace="remote", city="", country="", remote_from=["IN", "BD", "BD"], salary_kind="negotiable")
        self.assertEqual(r.status_code, 201, r.json)
        html = self.app.test_client().get("/jobs/x-%d" % r.json["number"], follow_redirects=True).data.decode()
        self.assertIn("Remote: from Bangladesh, India", html)
        self.assertIn("Negotiable", html)
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.create(apply_until=self.later(days=120)).status_code, 201)

    def test_changes_status_and_reports(self):
        n = self.create().json["number"]
        for i in range(5):
            r = self.client.put("/api/jobs/%d" % n, json=self.body(title="Assistant %d" % i))
            self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["edits_left"], 0)
        self.assertEqual(self.client.put("/api/jobs/%d" % n, json=self.body()).status_code, 403)
        self.assertEqual(self.client.put("/api/jobs/%d/status" % n, json={"status": "paused"}).status_code, 200)
        page = self.app.test_client().get("/jobs/x-%d" % n, follow_redirects=True).data.decode()
        self.assertIn("Applications are paused", page)
        self.assertNotIn("Made with Softcard", page)                                 # no branding on any plan
        # Reports: one per visitor.
        anon = self.app.test_client()
        self.assertEqual(anon.post("/api/jobs/%d/report" % n, json={"reason": "nope"}).status_code, 400)
        self.assertEqual(anon.post("/api/jobs/%d/report" % n, json={"reason": "money", "details": "Asked for a fee"}).json,
                         {"reported": True})
        self.assertTrue(anon.post("/api/jobs/%d/report" % n, json={"reason": "fake"}).json["again"])
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM job_reports")["n"], 1)
        # Somebody else can't see or change it.
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.assertEqual(other.get("/dashboard/jobs/%d" % n).status_code, 404)
        self.assertEqual(other.delete("/api/jobs/%d" % n, json={}).status_code, 404)
        self.assertEqual(self.client.delete("/api/jobs/%d" % n, json={}).status_code, 200)
        self.assertEqual(anon.get("/jobs/x-%d" % n).status_code, 404)

    def test_pages(self):
        self.assertIn("Post your first job", self.client.get("/dashboard/jobs").data.decode())
        new = self.client.get("/dashboard/jobs/new").data.decode()
        self.assertIn("Save draft", new)
        self.assertIn("Bangladesh", new)
        n = self.create().json["number"]
        page = self.client.get("/dashboard/jobs/%d" % n).data.decode()
        self.assertIn("Open for applications", page)
        self.assertIn("/jobs/office-assistant-your-company-name-dhaka-%d" % n, page)
        self.assertIn('href="/dashboard/jobs"', self.client.get("/dashboard").data.decode())     # the sidebar


class JobApplicationTests(HttpTestCase):
    """Applying for a job: the form settings, the confirm email, the tracking page, withdrawing, clean-up."""

    def setUp(self):
        HttpTestCase.setUp(self)              # also used by JobApplicantTests
        self.register()
        self.db = self.app.extensions["softcard.db"]
        patch = mock.patch("softcard.job_applications.FORM_MIN_SECONDS", -5)
        patch.start()
        self.addCleanup(patch.stop)
        form = {"fields": {"work_history": "optional", "message": "required"},
                "questions": [{"text": "Do you have a driving licence?", "kind": "yesno", "required": True},
                              {"text": "Which shift?", "kind": "choice", "choices": ["Day", "Night", "day"]}]}
        r = self.client.post("/api/jobs", json=dict(JobTests.body(JobTests), form=form, publish=True))
        self.assertTrue(r.json["published"], r.json)
        self.number = r.json["number"]

    def token(self, client=None):
        page = (client or self.app.test_client()).get("/jobs/x-%d" % self.number, follow_redirects=True).data.decode()
        return re.search(r'data-token="([^"]+)"', page).group(1)

    def apply(self, ip="10.0.0.5", **extra):
        body = {"name": "Your Name", "email": "applicant@example.com", "phone": "+880 1812-345678", "city": "Dhaka",
                "experience": "2.5", "education": "bachelor", "message": "I would like this job.",
                "work_history": [{"title": "Clerk", "company": "Your Company Name", "from": "2021-03", "to": ""}],
                "answers": ["Yes", "Night"], "agree": True}
        body.update(extra)
        if "token" not in body:
            body["token"] = self.token()
        return self.app.test_client().post("/api/jobs/%d/apply" % self.number, json=body, environ_base={"REMOTE_ADDR": ip})

    def track_code(self, email="applicant@example.com"):
        body = self.last_email(email).get_body(("plain",)).get_content()
        return re.search(r"/track/([A-Za-z0-9_-]+)", body).group(1)

    def test_form_settings_and_validation(self):
        page = self.app.test_client().get("/jobs/x-%d" % self.number, follow_redirects=True).data.decode()
        self.assertIn("Do you have a driving licence?", page)
        self.assertIn("Work history", page)
        self.assertIn("Skills", page)
        self.assertEqual(self.db.one("SELECT form FROM job_posts")["form"]["questions"][1]["choices"], ["Day", "Night"])
        cases = [({"name": ""}, "name"), ({"phone": "12"}, "phone"), ({"experience": "many"}, "experience"),
                 ({"experience": "70"}, "experience"), ({"message": ""}, "message"), ({"answers": ["", "Day"]}, "answer_0"),
                 ({"answers": ["Yes", "Evening"]}, "answer_1"), ({"agree": False}, "agree"),
                 ({"work_history": [{"title": "Clerk", "company": ""}]}, "work_0_company"),
                 ({"education": "pilot"}, "education"), ({"token": "bad"}, None)]
        for extra, field in cases:
            r = self.apply(**extra)
            self.assertEqual(r.status_code, 400, extra)
            self.assertEqual(r.json.get("field"), field, extra)
        bad = self.client.post("/api/jobs", json=dict(JobTests.body(JobTests), form={"questions": [
            {"text": "Pick", "kind": "choice", "choices": ["Only one"]}]}))
        self.assertEqual((bad.status_code, bad.json["field"]), (400, "question_0"))

    def test_confirm_track_and_withdraw(self):
        r = self.apply()
        self.assertEqual(r.status_code, 200, r.json)
        self.assertTrue(r.json["confirm"])
        mail = self.last_email("applicant@example.com")
        self.assertEqual(mail["Subject"], "Confirm your application: Office assistant")
        code = self.track_code()
        # Not confirmed yet: the owner doesn't see it, and the same email can apply again (it replaces it).
        self.assertIn("0 applicants", self.client.get("/dashboard/jobs/%d" % self.number).data.decode())
        self.assertEqual(self.apply().status_code, 200)
        self.assertEqual(self.app.test_client().get("/track/" + code).status_code, 404)     # replaced
        code = self.track_code()
        anon = self.app.test_client()
        page = anon.get("/track/" + code).data.decode()
        self.assertIn("Confirm my application", page)
        self.assertEqual(anon.post("/api/track/%s/confirm" % code, json={}).status_code, 200)
        page = anon.get("/track/" + code)
        self.assertEqual(page.headers["X-Robots-Tag"], "noindex, nofollow")
        page = page.data.decode()
        self.assertIn("Application received", page)
        self.assertIn("%d-0001" % self.number, page)          # the replaced one never got a number of its own
        self.assertIn("Download application document", page)
        self.assertNotIn("+880 1812-345678", page.split('id="doc-data"')[0])     # contact details only in the document data
        self.assertIn("1 applicant", self.client.get("/dashboard/jobs/%d" % self.number).data.decode())
        # One application per email; another email is fine.
        self.assertEqual(self.apply().status_code, 409)
        self.assertEqual(self.apply(email="second@example.com").status_code, 200)
        # The owner who opens the link is taken to the applicant.
        self.assertEqual(self.client.get("/track/" + code).headers["Location"], "/dashboard/jobs/%d/applicants/1" % self.number)
        # Withdraw.
        self.assertEqual(anon.post("/api/track/%s/withdraw" % code, json={}).status_code, 200)
        self.assertIn("Withdrawn", anon.get("/track/" + code).data.decode())
        self.assertEqual(anon.post("/api/track/%s/withdraw" % code, json={}).status_code, 409)
        self.assertEqual(anon.get("/track/nonsense-code-that-is-long-enough").status_code, 404)

    def test_resend_and_without_emails(self):
        r = self.apply()
        for left in (1, 0):
            again = self.app.test_client().post("/api/jobs/apply/resend", json={"ticket": r.json["ticket"]})
            self.assertEqual(again.json, {"sent": True, "left": left})
        self.assertEqual(self.app.test_client().post("/api/jobs/apply/resend", json={"ticket": r.json["ticket"]}).status_code, 409)
        # Confirmation emails off: no email, straight to the employer, marked as not checked.
        from softcard import repo, usage
        self.assertTrue(repo.save_usage_settings(self.db, {"free_credits": 3, "emails": {"job_application": False}}, None, 0))
        before = len(self.outbox)
        r = self.apply(email="direct@example.com")
        self.assertFalse(r.json["confirm"])
        self.assertIn("/track/", r.json["track_url"])
        self.assertEqual(len(self.outbox), before)
        row = self.db.one("SELECT confirmed_at, email_checked FROM job_applications WHERE email = 'direct@example.com'")
        self.assertIsNotNone(row["confirmed_at"])
        self.assertFalse(row["email_checked"])
        # Near the day's email limit: the same.
        self.assertTrue(repo.save_usage_settings(self.db, {"free_credits": 3, "emails": {}}, None, repo.usage_settings(self.db)["id"]))
        repo.set_mailing_limit(self.db, 3)
        self.assertFalse(self.apply(email="limit@example.com").json["confirm"])

    def test_closed_jobs_and_clean_up(self):
        self.apply()
        self.db.run("UPDATE job_applications SET created_at = now() - interval '49 hours'")
        from softcard import job_applications
        with self.app.app_context():
            job_applications.forget_old()
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM job_applications")["n"], 0)
        token = self.token()
        self.assertEqual(self.client.put("/api/jobs/%d/status" % self.number, json={"status": "paused"}).status_code, 200)
        self.assertEqual(self.apply(token=token).status_code, 409)
        self.assertEqual(self.client.post("/api/jobs/%d/publish" % self.number, json={}).status_code, 200)
        self.assertEqual(self.apply(email="b@example.com").status_code, 200)
        self.app.test_client().post("/api/track/%s/confirm" % self.track_code("b@example.com"), json={})
        self.db.run("UPDATE job_posts SET status = 'closed', closed_at = now() - interval '200 days'")
        with self.app.app_context():
            job_applications.forget_old()
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM job_applications")["n"], 0)


class JobApplicantTests(HttpTestCase):
    """The owner's applicants: the list with filters and sorting, one applicant, bulk changes, delete, the spreadsheet."""

    setUp = JobApplicationTests.setUp
    token = JobApplicationTests.token
    apply = JobApplicationTests.apply
    track_code = JobApplicationTests.track_code

    def add(self, email, **extra):
        self.assertTrue(self.apply(email=email, **extra).json["confirm"])
        r = self.app.test_client().post("/api/track/%s/confirm" % self.track_code(email), json={})
        self.assertEqual(r.status_code, 200, r.data)

    def base(self):
        return "/dashboard/jobs/%d/applicants" % self.number

    def test_list_filters_and_sorting(self):
        self.assertIn("No applicants yet", self.client.get(self.base()).data.decode())
        self.add("a@example.com", name="Applicant Alpha", experience="1", answers=["No", "Day"])
        self.add("b@example.com", name="Applicant Beta", experience="6", education="master")
        self.add("c@example.com", name="Applicant Gamma", experience="3")
        self.assertTrue(self.apply(email="unconfirmed@example.com", name="Not Confirmed").json["confirm"])
        page = self.client.get(self.base()).data.decode()
        self.assertIn("3 applicants", page)
        self.assertNotIn("Not Confirmed", page)
        self.assertEqual(page.count('class="is-unseen"'), 3)
        names = lambda html: re.findall(r'class="applicant-name"[^>]*>([^<]+)<', html)
        self.assertEqual(names(page), ["Applicant Gamma", "Applicant Beta", "Applicant Alpha"])     # newest first
        self.assertEqual(names(self.client.get(self.base() + "?sort=experience&dir=desc").data.decode()),
                         ["Applicant Beta", "Applicant Gamma", "Applicant Alpha"])
        self.assertEqual(names(self.client.get(self.base() + "?sort=name&dir=asc").data.decode()),
                         ["Applicant Alpha", "Applicant Beta", "Applicant Gamma"])
        self.assertEqual(names(self.client.get(self.base() + "?exp=3").data.decode()), ["Applicant Gamma", "Applicant Beta"])
        self.assertEqual(names(self.client.get(self.base() + "?edu=master").data.decode()), ["Applicant Beta"])
        self.assertEqual(names(self.client.get(self.base() + "?qa0=No").data.decode()), ["Applicant Alpha"])
        self.assertEqual(names(self.client.get(self.base() + "?q=b%40example").data.decode()), ["Applicant Beta"])
        self.assertIn("No applicants match", self.client.get(self.base() + "?q=nobody").data.decode())
        # Other people can't see them.
        other = self.app.test_client()
        self.register(other, email="other@example.com")
        self.assertEqual(other.get(self.base()).status_code, 404)
        self.assertEqual(other.get(self.base() + "/1").status_code, 404)
        self.assertEqual(other.put("/api/jobs/%d/applicants/1" % self.number, json={"rating": 3}).status_code, 404)
        self.assertEqual(other.get(self.base() + ".xlsx").status_code, 404)

    def test_one_applicant_and_changes(self):
        self.add("a@example.com", name="Applicant Alpha", experience="1")
        self.add("b@example.com", name="Applicant Beta", experience="6")
        page = self.client.get(self.base() + "/1?sort=name&dir=asc").data.decode()
        self.assertIn("Applicant Alpha", page)
        self.assertIn("/applicants/2?sort=name&amp;dir=asc", page)                  # next keeps the order
        self.assertIn("1 of 2", page)
        self.assertNotIn('class="is-unseen"', self.client.get(self.base() + "?q=alpha").data.decode())  # seen now
        self.assertEqual(self.client.get(self.base() + "/9").status_code, 404)
        api = "/api/jobs/%d/applicants/1" % self.number
        r = self.client.put(api, json={"status": "shortlisted", "rating": 4, "notes": "Good answers.\nCall back."})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.json["status_label"], "Shortlisted")
        for bad in ({"status": "withdrawn"}, {"status": "nope"}, {"rating": 6}, {"rating": True}, {"notes": "x" * 2001}):
            self.assertEqual(self.client.put(api, json=bad).status_code, 400, bad)
        self.assertIsNone(self.client.put(api, json={"rating": None}).json["rating"])
        row = self.db.one("SELECT status, rating, notes FROM job_applications WHERE email = 'a@example.com'")
        self.assertEqual((row["status"], row["rating"], row["notes"]), ("shortlisted", None, "Good answers.\nCall back."))
        page = self.client.get(self.base() + "/1").data.decode()
        self.assertIn("Shortlisted", page)
        self.assertIn("Good answers.", page)
        track = self.app.test_client().get("/track/" + self.track_code("a@example.com")).data.decode()
        self.assertNotIn("Good answers", track)                                    # notes stay private
        self.assertIn("Shortlisted", track)

    def test_bulk_change_delete_and_spreadsheet(self):
        for e in ("a", "b", "c"):
            self.add("%s@example.com" % e, name="Applicant " + e.upper())
        anon = self.app.test_client()
        self.assertEqual(anon.post("/api/track/%s/withdraw" % self.track_code("c@example.com"), json={}).status_code, 200)
        api = "/api/jobs/%d/applicants" % self.number
        self.assertEqual(self.client.put(api, json={"seqs": [], "status": "shortlisted"}).status_code, 400)
        self.assertEqual(self.client.put(api, json={"seqs": [1], "status": "withdrawn"}).status_code, 400)
        r = self.client.put(api, json={"seqs": [1, 2, 3], "status": "not_selected"})
        self.assertEqual(r.json["changed"], 2)                                       # the withdrawn one stays
        self.assertEqual(self.client.put(api + "/3", json={"status": "hired"}).status_code, 200)
        statuses = [r["status"] for r in self.db.all("SELECT status FROM job_applications ORDER BY seq")]
        self.assertEqual(statuses, ["not_selected", "not_selected", "withdrawn"])
        page = self.client.get(self.base() + "?status=not_selected").data.decode()
        self.assertIn("Applicant A", page)
        self.assertNotIn("Applicant C<", page)
        # The spreadsheet.
        r = self.client.get(self.base() + ".xlsx?status=not_selected")
        self.assertEqual(r.status_code, 200)
        self.assertIn("softcard-applicants-%d.xlsx" % self.number, r.headers["Content-Disposition"])
        import io, zipfile
        sheet = zipfile.ZipFile(io.BytesIO(r.data)).read("xl/worksheets/sheet1.xml").decode()
        self.assertIn("Applicant A", sheet)
        self.assertIn("Do you have a driving licence?", sheet)
        self.assertNotIn("Applicant C", sheet)
        # Delete: the email can apply again.
        self.assertEqual(self.client.delete(api + "/1", json={}).status_code, 200)
        self.assertEqual(self.client.delete(api + "/1", json={}).status_code, 404)
        self.add("a@example.com", name="Applicant A again")
        self.assertIn("Applicant A again", self.client.get(self.base()).data.decode())
        # The job page shows the count and the link.
        page = self.client.get("/dashboard/jobs/%d" % self.number).data.decode()
        self.assertIn("3 applicants so far", page)
        self.assertIn("See all applicants", page)


class JobInterviewTests(HttpTestCase):
    """Interviews: invite, clash warning, change, the applicant's answer and calendar file, cancel; "Update applicant"."""

    setUp = JobApplicationTests.setUp
    token = JobApplicationTests.token
    apply = JobApplicationTests.apply
    track_code = JobApplicationTests.track_code
    add = JobApplicantTests.add

    def when(self, days=3, hour=10):
        d = datetime.now(timezone.utc) + timedelta(days=days)
        return "%s-%02d-%02dT%02d:00" % (d.year, d.month, d.day, hour)

    def test_invite_answer_change_cancel(self):
        self.add("a@example.com", name="Applicant Alpha")
        self.add("b@example.com", name="Applicant Beta")
        code = self.track_code("a@example.com")
        api = "/api/jobs/%d/applicants/1/interview" % self.number
        good = {"starts_at": self.when(), "utc_offset": 360, "kind": "in_person", "place": "Your Company Name, 3rd floor",
                "link": "", "note": "Bring your certificates."}
        for bad, field in (({"starts_at": "2020-01-01T10:00"}, "starts_at"), ({"utc_offset": 7}, "utc_offset"),
                           ({"kind": "chat"}, "kind"), ({"place": ""}, "place"), ({"kind": "video", "link": ""}, "link"),
                           ({"kind": "video", "link": "javascript:alert(1)"}, "link")):
            r = self.client.put(api, json=dict(good, **bad))
            self.assertEqual((r.status_code, r.json.get("field")), (400, field), bad)
        r = self.client.put(api, json=good)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.json["message"], "invitation")
        self.assertEqual(self.db.one("SELECT status FROM job_applications WHERE seq = 1")["status"], "invited")
        # The page opens "Update applicant" with the invitation, and remembers the place for the next applicant.
        page = self.client.get("/dashboard/jobs/%d/applicants/1?update=invitation" % self.number).data.decode()
        data = json.loads(re.search(r'id="messages-data">(.*?)</script>', page).group(1))
        self.assertEqual(data["open"], "invitation")
        invite = next(t for t in data["types"] if t["key"] == "invitation")
        self.assertIn("Interview invitation: Office assistant", invite["subject"])
        self.assertIn("Your Company Name, 3rd floor", invite["body"])
        self.assertIn("/track/" + code, invite["body"])                               # the owner can send the link again
        self.assertNotIn("cancelled", [t["key"] for t in data["types"]])
        self.assertIn("Your Company Name, 3rd floor", self.client.get("/dashboard/jobs/%d/applicants/2" % self.number).data.decode())
        # Another applicant at the same time: a warning first, then saved anyway.
        api2 = "/api/jobs/%d/applicants/2/interview" % self.number
        r = self.client.put(api2, json=good)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json["clash"], ["Applicant Alpha"])
        self.assertEqual(self.client.put(api2, json=dict(good, clash_ok=True)).status_code, 200)
        # The applicant sees it, answers, adds it to a calendar.
        anon = self.app.test_client()
        page = anon.get("/track/" + code).data.decode()
        self.assertIn("Your interview", page)
        self.assertIn("Bring your certificates.", page)
        self.assertEqual(anon.post("/api/track/%s/interview" % code, json={"response": "maybe"}).status_code, 400)
        self.assertEqual(anon.post("/api/track/%s/interview" % code, json={"response": "coming"}).status_code, 200)
        self.assertIn("Your answer: <strong>I will come</strong>", anon.get("/track/" + code).data.decode())
        ics = anon.get("/track/%s/interview.ics" % code)
        self.assertEqual(ics.status_code, 200)
        self.assertIn("SUMMARY:Interview: Office assistant\\, Your Company Name", ics.data.decode())
        self.assertIn("Will come", self.client.get("/dashboard/jobs/%d/applicants" % self.number).data.decode())
        # Changing the time clears the answer; the message type is "changed".
        r = self.client.put(api, json=dict(good, starts_at=self.when(4, 15), kind="video", link="https://meet.example.com/abc"))
        self.assertEqual(r.json["message"], "changed")
        iv = self.db.one("SELECT kind, place, response, count(*) OVER () AS n FROM job_interviews i JOIN job_applications a "
                         "ON a.id = i.application_id WHERE a.seq = 1")
        self.assertEqual((iv["kind"], iv["place"], iv["response"], iv["n"]), ("video", "", None, 1))
        # Message log.
        mapi = "/api/jobs/%d/applicants/1/message" % self.number
        self.assertEqual(self.client.post(mapi, json={"type": "changed", "via": "gmail"}).status_code, 200)
        self.assertEqual(self.client.post(mapi, json={"type": "spam", "via": "gmail"}).status_code, 400)
        page = self.client.get("/dashboard/jobs/%d/applicants/1" % self.number).data.decode()
        self.assertIn("Message opened: Interview changed (Gmail)", page)
        self.assertIn("Interview changed:", page)
        # Cancel.
        self.assertEqual(self.client.delete(api, json={}).json["message"], "cancelled")
        self.assertEqual(self.client.delete(api, json={}).status_code, 404)
        self.assertIn("is cancelled", anon.get("/track/" + code).data.decode())
        self.assertEqual(anon.get("/track/%s/interview.ics" % code).status_code, 404)
        self.assertEqual(anon.post("/api/track/%s/interview" % code, json={"response": "coming"}).status_code, 409)
        page = self.client.get("/dashboard/jobs/%d/applicants/1" % self.number).data.decode()
        data = json.loads(re.search(r'id="messages-data">(.*?)</script>', page).group(1))
        self.assertEqual([t["key"] for t in data["types"] if "interview" in t["label"].lower()], ["cancelled"])
        # Others can't.
        other = self.app.test_client()
        self.register(other, email="other@example.com")
        self.assertEqual(other.put(api, json=good).status_code, 404)
        self.assertEqual(other.post(mapi, json={"type": "own", "via": "copy"}).status_code, 404)

    def test_withdrawn_and_tracking_code(self):
        self.add("a@example.com")
        code = self.track_code("a@example.com")
        page = self.client.get("/dashboard/jobs/%d/applicants/1" % self.number).data.decode()
        self.assertIn("/track/" + code, page)                                         # the same code as in the email
        self.app.test_client().post("/api/track/%s/withdraw" % code, json={})
        r = self.client.put("/api/jobs/%d/applicants/1/interview" % self.number,
                            json={"starts_at": self.when(), "utc_offset": 0, "kind": "phone", "place": "", "link": "", "note": ""})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.client.put("/api/jobs/%d/applicants/1" % self.number, json={"status": "hired"}).status_code, 200)
        self.assertEqual(self.db.one("SELECT status FROM job_applications")["status"], "withdrawn")


class JobShareTests(HttpTestCase):
    """Sharing a job: the ready post, the data for the picture and flyer, the short link, the preview tags."""

    def test_share(self):
        self.register()
        r = self.client.post("/api/jobs", json=dict(JobTests.body(JobTests), publish=True))
        n = r.json["number"]
        page = self.client.get("/dashboard/jobs/%d" % n).data.decode()
        data = json.loads(re.search(r'id="share-data">(.*?)</script>', page).group(1))
        self.assertIn("We're hiring: Office assistant", data["post"])
        self.assertIn("Apply here: https://softcard.online/jobs/", data["post"])
        self.assertEqual(data["short_text"], "softcard.online/j/%d" % n)
        self.assertEqual([f[0] for f in data["facts"]], ["Location", "Job type", "Salary"])
        self.assertIn("job-share.js", page)
        anon = self.app.test_client()
        r = anon.get("/j/%d" % n)
        self.assertEqual(r.status_code, 301)
        self.assertIn("-%d" % n, r.headers["Location"])
        self.assertEqual(anon.get("/j/999999").status_code, 404)
        public = anon.get(r.headers["Location"]).data.decode()
        self.assertIn('property="og:title" content="Office assistant at Your Company Name"', public)
        # A draft has no sharing yet and no short link.
        d = self.client.post("/api/jobs", json=dict(JobTests.body(JobTests), publish=False)).json["number"]
        self.assertNotIn("share-data", self.client.get("/dashboard/jobs/%d" % d).data.decode())
        self.assertEqual(anon.get("/j/%d" % d).status_code, 404)


class FindJobsTests(HttpTestCase):
    """Find jobs: only listed, approved, open jobs; search, filters, sorting, pages; fixed pages and indexing."""

    def setUp(self):
        HttpTestCase.setUp(self)
        self.register()
        self.db = self.app.extensions["softcard.db"]
        self.db.run("UPDATE users SET plan = 'premium'")                                 # no credits needed

    def post(self, **extra):
        body = dict(JobTests.body(JobTests), publish=True)
        body.update(extra)
        r = self.client.post("/api/jobs", json=body)
        self.assertTrue(r.json.get("published"), r.json)
        return r.json["number"]

    def names(self, html):
        return re.findall(r'<h3><a href="[^"]+">([^<]+)</a></h3>', html)

    def test_list_filters_and_pages(self):
        a = self.post(title="Sales executive", city="Dhaka", country="BD", salary_kind="range", salary_min=30000, salary_max=50000,
                      currency="BDT", experience=2, requirements="- Driving licence\n- Excel")
        b = self.post(title="Remote designer", workplace="remote", city="", country="", remote_from=["BD", "IN"], job_type="contract",
                      salary_kind="negotiable", salary_min=None, salary_max=None, experience=0, education="")
        c = self.post(title="Nurse", city="Chittagong", country="BD", job_type="part_time", salary_kind="fixed", salary_min=20000,
                      salary_max=None, currency="BDT", experience=5, education="diploma")
        hidden = self.post(title="Hidden job")
        unlisted = self.post(title="Unlisted job", listed=False)
        self.db.run("UPDATE job_posts SET approved_at = now()")
        self.db.run("UPDATE job_posts SET hidden_at = now() WHERE number = %s", (hidden,))
        self.post(title="Not approved yet")                                 # approved by the account's earlier jobs ...
        self.db.run("UPDATE job_posts SET approved_at = NULL WHERE title = 'Not approved yet'")   # ... unless an admin hasn't
        anon = self.app.test_client()
        page = anon.get("/jobs").data.decode()
        self.assertEqual(self.names(page), ["Nurse", "Remote designer", "Sales executive"])
        self.assertIn("3 jobs", page)
        self.assertIn('rel="canonical" href="https://softcard.online/jobs"', page)
        self.assertNotIn('name="robots"', page)
        get = lambda q: self.names(anon.get("/jobs?" + q).data.decode())
        self.assertEqual(get("q=excel"), ["Sales executive"])                      # in the requirements
        self.assertEqual(get("where=dhaka"), ["Sales executive"])
        self.assertEqual(get("where=remote"), ["Remote designer"])
        self.assertEqual(get("type=part_time"), ["Nurse"])
        self.assertEqual(get("workplace=remote"), ["Remote designer"])
        self.assertEqual(get("country=IN"), ["Remote designer"])                   # open to applicants from India
        self.assertEqual(get("exp=2"), ["Remote designer", "Sales executive"])
        self.assertEqual(get("edu=secondary"), ["Remote designer"])
        self.assertEqual(get("edu=master"), ["Nurse", "Remote designer", "Sales executive"])
        self.assertEqual(get("cur=BDT&min=40000"), ["Remote designer", "Sales executive"])
        self.assertEqual(get("cur=BDT&min=40000&neg=0"), ["Sales executive"])
        self.assertEqual(get("min=40000"), ["Nurse", "Remote designer", "Sales executive"])   # no currency: ignored
        self.assertEqual(get("sort=deadline"), ["Nurse", "Remote designer", "Sales executive"])
        filtered = anon.get("/jobs?q=excel").data.decode()
        self.assertIn('name="robots" content="noindex"', filtered)
        self.assertIn("Remove filter: “excel”", filtered)
        self.assertIn("No jobs match", anon.get("/jobs?q=astronaut").data.decode())
        with mock.patch("softcard.find_jobs.PER_PAGE", 2):
            p2 = anon.get("/jobs?page=2").data.decode()
            self.assertEqual(self.names(p2), ["Sales executive"])
            self.assertIn('rel="canonical" href="https://softcard.online/jobs?page=2"', p2)
            self.assertIn('<a href="/jobs">1</a>', p2)

    def test_fixed_pages_and_job_page(self):
        numbers = [self.post(title="Clerk %d" % i, city="Dhaka", country="BD") for i in range(5)]
        other = self.post(title="Teacher", city="Kuala Lumpur", country="MY", job_type="internship")
        self.db.run("UPDATE job_posts SET approved_at = now()")
        anon = self.app.test_client()
        bd = anon.get("/jobs/bangladesh").data.decode()
        self.assertIn("Jobs in Bangladesh", bd)
        self.assertEqual(len(self.names(bd)), 5)
        self.assertNotIn('name="robots"', bd)                                      # 5 jobs: indexable
        my = anon.get("/jobs/malaysia").data.decode()
        self.assertIn('name="robots" content="noindex"', my)                       # fewer than 5
        self.assertEqual(self.names(anon.get("/jobs/malaysia/kuala-lumpur").data.decode()), ["Teacher"])
        self.assertIn("Jobs in Kuala Lumpur", anon.get("/jobs/malaysia/kuala-lumpur").data.decode())
        self.assertEqual(self.names(anon.get("/jobs/internship").data.decode()), ["Teacher"])
        self.assertIn("Remote jobs", anon.get("/jobs/remote").data.decode())
        self.assertEqual(anon.get("/jobs/atlantis").status_code, 404)
        self.assertEqual(anon.get("/jobs/bangladesh/Dhaka").status_code, 404)
        self.assertIn('href="/jobs/bangladesh/dhaka"', anon.get("/jobs").data.decode())
        # The job page links back, shows similar jobs and a Share button.
        page = anon.get("/jobs/x-%d" % numbers[0], follow_redirects=True).data.decode()
        self.assertIn('href="/jobs/bangladesh/dhaka">Jobs in Dhaka</a>', page)
        self.assertIn("Similar jobs", page)
        self.assertIn("Clerk 1", page)
        self.assertNotIn(">Teacher<", page)
        self.assertIn('id="share-job"', page)
        # Switched off: no links to the list, not in it.
        self.assertEqual(self.client.put("/api/jobs/%d/listed" % numbers[0], json={"listed": False}).status_code, 200)
        page = anon.get("/jobs/x-%d" % numbers[0], follow_redirects=True).data.decode()
        self.assertNotIn("Similar jobs", page)
        self.assertNotIn('id="share-job"', page)
        self.assertNotIn("Clerk 0", anon.get("/jobs").data.decode())
        self.assertEqual(self.client.get("/dashboard/jobs/%d" % numbers[0]).status_code, 200)
        self.assertEqual(self.client.put("/api/jobs/%d/listed" % numbers[0], json={"listed": "yes"}).status_code, 400)
        other_user = self.app.test_client()
        self.register(other_user, email="other@example.com")
        self.assertEqual(other_user.put("/api/jobs/%d/listed" % other, json={"listed": False}).status_code, 404)
        # Closed jobs leave the list.
        self.client.put("/api/jobs/%d/status" % other, json={"status": "closed"})
        self.assertNotIn("Teacher", anon.get("/jobs").data.decode())
        self.assertIn("Find jobs", anon.get("/").data.decode())


class JobSeoAndAdminTests(HttpTestCase):
    """Job pages in Find jobs: JobPosting data, indexing, sitemap; the admin check of first jobs and reports."""

    ADMIN = AdminTests.ADMIN
    get, post, login = AdminTests.get, AdminTests.post, AdminTests.login

    def setUp(self):
        HttpTestCase.setUp(self)
        from werkzeug.security import generate_password_hash
        from softcard import repo
        repo.create_admin(self.app.extensions["softcard.db"], "boss@example.com",
                          generate_password_hash("first admin password"), "manager")
        self.admin = self.app.test_client()

    def test_structured_data_sitemap_and_admin(self):
        db = self.app.extensions["softcard.db"]
        self.register()
        db.run("UPDATE users SET plan = 'premium'")
        body = dict(JobTests.body(JobTests), publish=True, company_site="https://example.com")
        n = self.client.post("/api/jobs", json=body).json["number"]
        anon = self.app.test_client()
        page = anon.get("/jobs/x-%d" % n, follow_redirects=True)
        self.assertIn("noindex", page.headers.get("X-Robots-Tag", ""))               # waits for the admin
        self.assertNotIn("application/ld+json", page.data.decode())
        self.assertNotIn("x-%d" % n, anon.get("/sitemap-jobs.xml").data.decode())
        # The admin approves it.
        self.login()
        admin_page = self.get("/jobs").data.decode()
        self.assertIn("Office assistant", admin_page)
        self.assertEqual(self.post("/jobs/%d/approve" % n, csrf_from="/jobs").status_code, 302)
        page = anon.get("/jobs/x-%d" % n, follow_redirects=True)
        html = page.data.decode()
        self.assertNotIn("X-Robots-Tag", page.headers)
        self.assertNotIn('name="robots"', html)
        self.assertIn('<link rel="canonical"', html)
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html)]
        posting = blocks[0]
        self.assertEqual(posting["@type"], "JobPosting")
        self.assertEqual(posting["title"], "Office assistant")
        self.assertEqual(posting["employmentType"], "FULL_TIME")
        self.assertEqual(posting["identifier"]["value"], str(n))
        self.assertEqual(posting["hiringOrganization"]["sameAs"], "https://example.com")
        self.assertEqual(posting["jobLocation"]["address"]["addressCountry"], "BD")
        self.assertEqual(posting["baseSalary"]["currency"], "BDT")
        self.assertTrue(posting["directApply"])
        self.assertEqual(blocks[1]["@type"], "BreadcrumbList")
        sitemap = anon.get("/sitemap-jobs.xml").data.decode()
        self.assertIn("-%d</loc>" % n, sitemap)
        self.assertIn("/jobs</loc>", sitemap)
        self.assertIn("sitemap-jobs.xml", anon.get("/robots.txt").data.decode())
        self.assertIn("Disallow: /track/", anon.get("/robots.txt").data.decode())
        # Negotiable: no salary in the data. Remote: the countries.
        n2 = self.client.post("/api/jobs", json=dict(body, title="Remote writer", workplace="remote", city="", country="",
                                                     remote_from=["BD", "IN"], salary_kind="negotiable", salary_min=None,
                                                     salary_max=None)).json["number"]
        html = anon.get("/jobs/x-%d" % n2, follow_redirects=True).data.decode()           # approved: the account is trusted
        posting = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', html)[0])
        self.assertNotIn("baseSalary", posting)
        self.assertEqual(posting["jobLocationType"], "TELECOMMUTE")
        self.assertEqual([c["name"] for c in posting["applicantLocationRequirements"]], ["Bangladesh", "India"])
        # Closed: no data, noindex, out of the sitemap.
        self.client.put("/api/jobs/%d/status" % n2, json={"status": "closed"})
        page = anon.get("/jobs/x-%d" % n2, follow_redirects=True)
        self.assertIn("noindex", page.headers["X-Robots-Tag"])
        self.assertNotIn("application/ld+json", page.data.decode())
        self.assertNotIn("-%d</loc>" % n2, anon.get("/sitemap-jobs.xml").data.decode())
        # Three reports from different visitors hide it until the admin checks.
        for i in range(3):
            visitor = self.app.test_client()
            r = visitor.post("/api/jobs/%d/report" % n, json={"reason": "money", "details": ""},
                             environ_base={"REMOTE_ADDR": "10.1.0.%d" % (i + 1)})
            self.assertEqual(r.status_code, 200, r.data)
        self.assertIsNotNone(db.one("SELECT hidden_at FROM job_posts WHERE number = %s", (n,))["hidden_at"])
        self.assertNotIn("Office assistant", anon.get("/jobs").data.decode())
        admin_page = self.get("/jobs").data.decode()
        self.assertIn("3 new", admin_page)
        self.assertIn("It asks for money", admin_page)
        self.assertEqual(self.post("/jobs/%d/approve" % n, csrf_from="/jobs").status_code, 302)
        self.assertIn("Office assistant", anon.get("/jobs").data.decode())
        self.assertEqual(self.post("/jobs/%d/hide" % n, csrf_from="/jobs").status_code, 302)
        self.assertNotIn("Office assistant", anon.get("/jobs").data.decode())
        # Block the account.
        self.assertEqual(self.post("/jobs/%d/block" % n, csrf_from="/jobs").status_code, 302)
        self.assertIsNotNone(db.one("SELECT disabled_at FROM users WHERE email = 'ada@example.com'")["disabled_at"])
        self.assertEqual(anon.get("/jobs/x-%d" % n).status_code, 404)
        self.assertEqual(self.post("/jobs/%d/nonsense" % n, csrf_from="/jobs").status_code, 404)


class AnalyticsReferralTests(HttpTestCase):
    """Where sign-ups and income come from (V3), and credits for inviting people (V4)."""
    PADDLE = BillingTests.PADDLE
    event = BillingTests.event
    post, get, login, ADMIN = AdminTests.post, AdminTests.get, AdminTests.login, AdminTests.ADMIN

    def setUp(self):
        super().setUp()
        from werkzeug.security import generate_password_hash
        from softcard import repo
        self.app = self.make_app(**self.PADDLE)
        self.client, self.admin = self.app.test_client(), self.app.test_client()
        self.db = self.app.extensions["softcard.db"]
        self.seq = 0
        repo.create_admin(self.db, "boss@example.com", generate_password_hash("first admin password"), "manager")

    def uid(self, email):
        return self.db.one("SELECT id FROM users WHERE email = %s", (email,))["id"]

    def pay(self, txn, user_id=None, sub_id="sub_01", customer="ctm_01", total="280", earnings="216", purpose=None,
            event_type="transaction.completed", data=None):
        import hashlib
        import hmac
        import time
        self.seq += 1
        payload = data or {"id": txn, "status": "completed", "subscription_id": sub_id, "customer_id": customer,
                           "billed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),   # this month, as the page opens on it
                           "custom_data": dict({"user_id": str(user_id)} if user_id else {}, **({"purpose": purpose} if purpose else {})),
                           "address": {"country_code": "MY"},
                           "items": [{"price": {"id": "pri_month"}, "quantity": 1}],
                           "details": {"totals": {"total": total, "grand_total": total, "tax": "0", "fee": "64",
                                                  "earnings": earnings, "currency_code": "USD"}}}
        body = json.dumps({"event_id": "evt_p%d" % self.seq, "event_type": event_type,
                           "occurred_at": "2026-12-27T10:00:00Z", "data": payload}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
        return self.app.test_client().post("/api/paddle/webhook", data=body, content_type="application/json",
                                           headers={"Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})

    def test_where_sign_ups_come_from(self):
        from softcard import analytics
        own = ("softcard.online",)
        self.assertEqual(analytics.classify({"ref": "event"}, "", own), ("softcard:event", ""))
        self.assertEqual(analytics.classify({"gclid": "x", "utm_campaign": "launch"}, "", own), ("google-ads", "launch"))
        self.assertEqual(analytics.classify({"utm_source": "Newsletter"}, "", own), ("utm:newsletter", ""))
        self.assertEqual(analytics.classify({}, "https://www.google.com.my/", own), ("google", "www.google.com.my"))
        self.assertEqual(analytics.classify({}, "https://l.facebook.com/l.php", own), ("facebook", "l.facebook.com"))
        self.assertEqual(analytics.classify({}, "https://softcard.online/qr", own), ("direct", ""))
        self.assertEqual(analytics.classify({}, "https://blog.example.org/post", own), ("site", "blog.example.org"))
        # The first page sets the cookie once; sign-up copies it onto the account.
        visitor = self.app.test_client()
        r = visitor.get("/jobs?ref=job", headers={"Referer": "https://www.google.com/"})
        self.assertIn(analytics.FROM_COOKIE, r.headers.get("Set-Cookie", ""))
        self.assertIn("no-store", r.headers["Cache-Control"])
        self.assertNotIn(analytics.FROM_COOKIE, visitor.get("/").headers.get("Set-Cookie", ""))      # only the first page
        self.assertNotIn(analytics.FROM_COOKIE, self.app.test_client().get("/api/account/plan").headers.get("Set-Cookie", ""))
        self.register(visitor, email="job@example.com")
        row = self.db.one("SELECT signup_source, signup_page FROM users WHERE email = 'job@example.com'")
        self.assertEqual((row["signup_source"], row["signup_page"]), ("softcard:job", "job"))
        self.register(self.app.test_client(), email="none@example.com")       # no cookie at all
        self.assertEqual(self.db.one("SELECT signup_source FROM users WHERE email = 'none@example.com'")["signup_source"], "direct")

    def test_payments_and_the_analytics_page(self):
        self.register()
        ada = self.uid("ada@example.com")
        self.event("trialing", "subscription.created")
        self.assertEqual(self.pay("txn_trial", ada, total="0").status_code, 200)        # the trial's 0 isn't income
        self.event("active", occurred="2026-12-13T10:00:00Z")
        self.pay("txn_m1", ada)
        self.pay("txn_m1", ada)                                                         # counted once
        self.pay("txn_pack", ada, sub_id=None, purpose="credits", total="499", earnings="424")
        rows = self.db.all("SELECT paddle_transaction_id AS t, kind, total, earnings, country FROM payments ORDER BY id")
        self.assertEqual([(r["t"], r["kind"], r["total"], r["country"]) for r in rows],
                         [("txn_m1", "month", 280, "MY"), ("txn_pack", "credits", 499, "MY")])
        # A refund marks it.
        r = self.pay("", event_type="adjustment.created",
                     data={"id": "adj_1", "action": "refund", "status": "approved", "transaction_id": "txn_m1"})
        self.assertEqual(r.json["result"], "ok")
        self.assertIsNotNone(self.db.one("SELECT refunded_at FROM payments WHERE paddle_transaction_id = 'txn_m1'")["refunded_at"])
        # Managers see it in the admin panel; other roles don't.
        self.login()
        page = self.get("/analytics").data.decode()
        self.assertIn("Month by month", page)
        self.assertIn("Premium monthly", page)
        self.assertIn("$2.80", page)
        self.assertIn("Credit packs", page)
        self.assertIn("MY", page)
        self.assertIn('href="/analytics"', page)
        self.assertIn("Came from", self.get("/users/%d" % ada).data.decode())

    def test_invited_friends_give_credits_while_they_pay(self):
        from softcard import repo
        self.register()
        ada = self.uid("ada@example.com")
        account = self.client.get("/account").data.decode()
        code = re.search(r"/r/([a-z0-9]{8})", account).group(1)
        self.assertIn("Invite friends", account)
        self.assertEqual(code, re.search(r"/r/([a-z0-9]{8})", self.client.get("/account").data.decode()).group(1))   # stays
        friend = self.app.test_client()
        r = friend.get("/r/" + code)
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/"))
        self.assertIn("friend", r.headers.get("Set-Cookie", ""))
        self.assertNotIn("qrc_from", self.app.test_client().get("/r/wrongcode").headers.get("Set-Cookie", ""))
        self.register(friend, email="friend@example.com")
        bob = self.uid("friend@example.com")
        self.assertEqual(repo.referred_by(self.db, bob), ada)
        # The friend's trial gives nothing; each payment does: 1 a month, 12 for a year.
        self.event("trialing", "subscription.created", sub_id="sub_bob", user_id=str(bob))
        self.pay("txn_t", bob, sub_id="sub_bob", customer="ctm_bob", total="0")
        self.assertEqual(repo.credit_balance(self.db, ada), 0)
        self.event("active", sub_id="sub_bob", user_id=str(bob), occurred="2026-12-13T10:00:00Z")
        self.pay("txn_b1", bob, sub_id="sub_bob", customer="ctm_bob")
        self.pay("txn_b1", bob, sub_id="sub_bob", customer="ctm_bob")
        self.assertEqual(repo.credit_balance(self.db, ada), 1)
        self.pay("txn_b2", bob, sub_id="sub_bob", customer="ctm_bob")
        self.assertEqual(repo.credit_balance(self.db, ada), 2)
        self.db.run("UPDATE subscriptions SET billing_interval = 'year' WHERE paddle_subscription_id = 'sub_bob'")
        self.pay("txn_b3", bob, sub_id="sub_bob", customer="ctm_bob", total="2800")
        self.assertEqual(repo.credit_balance(self.db, ada), 14)
        # A credit pack of the friend doesn't count.
        self.pay("txn_b4", bob, sub_id=None, customer="ctm_bob", purpose="credits", total="499")
        self.assertEqual(repo.credit_balance(self.db, ada), 14)
        page = self.client.get("/account").data.decode()
        self.assertIn("A friend you invited paid for Premium", page)
        self.assertRegex(page, r"Credits earned</dt><dd>14<")
        # A refund takes back what isn't used yet: Ada spends all but 2 of her 17 credits (3 free + 14), then 12 are refunded.
        self.db.run("INSERT INTO credit_entries (user_id, delta, reason, ref) VALUES (%s, -15, 'event', 'x')", (ada,))
        self.pay("", event_type="adjustment.updated",
                 data={"id": "adj_2", "action": "refund", "status": "approved", "transaction_id": "txn_b3"})
        self.assertEqual(repo.credit_balance(self.db, ada), -3)                          # 2 taken back, 0 left
        # Paying from the inviter's own Paddle customer gives nothing.
        self.event("active", sub_id="sub_ada", user_id=str(ada), occurred="2026-12-14T10:00:00Z")
        self.pay("txn_b6", bob, sub_id="sub_bob", customer="ctm_01")
        self.assertEqual(repo.credit_balance(self.db, ada), -3)


class AliveProfile(unittest.TestCase):
    """The alive profile (plan W): speech lines, 3D files and the first-visit size."""

    def test_every_moment_has_8_to_10_lines(self):
        from softcard import alive, alive_lines
        for moment, lines in alive_lines.LINES.items():
            self.assertTrue(8 <= len(lines) <= 10, moment)
            self.assertEqual(len(set(lines)), len(lines), moment)
        for s in alive.SECTIONS:
            self.assertIn(s["key"], alive_lines.LINES, s["key"])

    def test_lines_are_filled_and_need_their_details(self):
        from softcard import alive_lines
        out = alive_lines.filled({"name": "Your Name", "title": "", "company": ""})
        self.assertTrue(all("{" not in l.replace("{greet}", "") for ls in out.values() for l in ls))
        self.assertFalse(any("Your Company Name" in l or " at ." in l for l in out["work"]))
        self.assertTrue(out["work"])                             # the lines without a detail are kept
        self.assertTrue(any("{greet}" in l for l in out["greet"]))  # filled in on the page

    def test_models_and_three_parts_exist(self):
        from softcard import alive
        assets = ROOT / "softcard" / "web" / "assets"
        js = (assets / "js" / "alive-3d.js").read_text(encoding="utf-8")
        for model in alive.ALL_MODELS:
            self.assertTrue((assets / "alive" / "chars" / (model + ".glb")).is_file(), model)
        outfits = js[js.index("export var OUTFITS"):js.index("export var POSES")]
        for outfit, models in alive.OUTFIT_MODELS.items():
            block = re.search(r"\n  %s: \{\n    male: \{ model: '(\w+)'.*?\n    female: \{ model: '(\w+)'" % outfit, outfits, re.S)
            self.assertEqual((block.group(1), block.group(2)), (models["male"], models["female"]), outfit)
        three = (assets / "vendor" / "three" / "three-alive.min.js").read_text(encoding="utf-8")
        exported = set(re.findall(r" as (\w+)", three[three.rindex("export{"):]))
        for name in set(re.findall(r"\bT\.([A-Z]\w+)", js)):
            self.assertIn(name, exported, "rebuild three-alive.min.js (see its SOURCE.txt)")
        self.assertTrue((assets / "alive" / "CREDITS.md").is_file())

    def test_themes_and_colours(self):
        from softcard import alive, alive_jobs
        from softcard.profile_schema import THEMES as COLOURS
        assets = ROOT / "softcard" / "web" / "assets"
        js = (assets / "js" / "alive-3d.js").read_text(encoding="utf-8")
        css = (assets / "css" / "alive.css").read_text(encoding="utf-8")
        block = js[js.index("export var THEMES"):js.index("function softDisc")]
        self.assertEqual(set(re.findall(r"\n  (\w+): \{ floor", block)), set(alive.THEMES))
        for theme in alive.THEMES:
            self.assertIn(".theme-%s {" % theme, css)
            self.assertIn(theme, alive.THEME_COLOURS)
            self.assertIn('[data-theme="%s"]' % theme if theme != "simple" else ".ac-theme-pic",
                          (assets / "css" / "alive-creator.css").read_text(encoding="utf-8"))
        self.assertEqual(set(re.findall(r"\n  (\w+): \{[^\n]*dark: true", block)), set(alive.DARK_THEMES))
        for key, colour in COLOURS.items():                       # every profile colour sets the page's accent
            self.assertRegex(css, r"\.accent-%s\s*\{ --accent: %s;" % (key, colour["main"]))
        self.assertEqual(alive.suggested_theme("accountant"), "office")
        self.assertEqual(alive.suggested_theme("footballer"), "stadium")
        self.assertEqual(alive.suggested_theme("developer"), "terminal")
        self.assertEqual(alive.suggested_theme("doctor"), "lab")
        self.assertEqual(alive.suggested_theme("farmer"), "park")
        self.assertEqual(alive.suggested_theme("chef"), "kitchen")
        self.assertEqual(alive.suggested_theme("teacher"), "classroom")
        self.assertEqual(alive.suggested_theme("plumber"), "workshop")
        self.assertEqual(alive.suggested_theme("singer"), "studio")
        self.assertEqual(alive.suggested_theme("tour_guide"), "park")
        self.assertEqual(alive.suggested_theme("hairdresser"), "simple")
        self.assertEqual(len(alive.THEMES), 11)
        groups = [g for gs in alive.GROUP_THEMES.values() for g in gs]
        self.assertEqual(len(groups), len(set(groups)))
        self.assertTrue(set(groups) <= set(alive_jobs.GROUPS))

    def test_built_characters_match_the_3d(self):
        from softcard import alive_jobs
        js = (ROOT / "softcard" / "web" / "assets" / "js" / "alive-3d.js").read_text(encoding="utf-8")
        chars = js[js.index("export var CHARACTERS"):js.index("export function characterOf")]
        made = dict(re.findall(r"\n  (\w+): \{\s*outfit: '(\w+)'", chars))
        self.assertEqual(len(alive_jobs.BUILT), 91)                # all of them since W7
        self.assertEqual(set(made), set(alive_jobs.BUILT))
        for cid, outfit in made.items():
            self.assertEqual(outfit, alive_jobs.CHARACTERS[cid][2], cid)
        for group in alive_jobs.GROUPS:                             # every group's first character is built
            self.assertIn(alive_jobs.default_of(group), alive_jobs.BUILT, group)
        for cid in alive_jobs.CHARACTERS:
            self.assertIn(alive_jobs.resolve(cid), alive_jobs.BUILT)

    def test_first_visit_is_under_1_mb(self):
        import gzip
        from softcard import alive
        assets = ROOT / "softcard" / "web" / "assets"
        files = ["css/alive.css", "js/alive.js", "js/alive-3d.js", "vendor/three/three-alive.min.js",
                 "alive/chars/male_e.glb", "alive/chars/female_f.glb", alive.SAMPLE["still"], "images/icons.svg"]   # a body and another head
        total = sum(len(gzip.compress((assets / f).read_bytes())) for f in files)
        self.assertLess(total + 10_000, 1_000_000)


class AlivePages(HttpTestCase):
    def test_sample_page(self):
        resp = self.client.get("/sample")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("script-src 'self'", resp.headers["Content-Security-Policy"])
        for tag in re.findall(r"<script[^>]*>", html):           # no inline scripts: a file or JSON data only
            self.assertTrue("src=" in tag or 'type="application/json"' in tag, tag)
        for text in ("Your Name", 'href="/sample/contact.vcf"', 'href="/sample?view=plain"', "alive/still/sample.webp",
                     'data-open="contact"', "alive-data"):
            self.assertIn(text, html)
        data = json.loads(re.search(r'id="alive-data">(.*?)</script>', html, re.S).group(1))
        self.assertTrue(data["model"].startswith("/assets/alive/chars/male_d.glb?v="))
        self.assertTrue(data["three"].startswith("/assets/vendor/three/three-alive.min.js?v="))
        for path in (data["model"], data["three"], data["scene"]):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_plain_view_and_contact(self):
        html = self.client.get("/sample?view=plain").get_data(as_text=True)
        self.assertIn("noindex", html)
        self.assertEqual(html.count('class="alive-card"'), 11)
        self.assertIn("you@example.com", html)
        resp = self.client.get("/sample/contact.vcf")
        self.assertEqual(resp.headers["Content-Type"], "text/vcard; charset=utf-8")
        self.assertIn("FN:Your Name", resp.get_data(as_text=True))


class AliveJobs(unittest.TestCase):
    def test_job_list(self):
        from softcard import alive_jobs as aj
        self.assertGreaterEqual(len(aj.JOBS), 200)
        used = {c for _, c, _ in aj.JOBS}
        self.assertEqual(used, set(aj.CHARACTERS))                 # every character has at least one job
        for title, character, _ in aj.JOBS:
            self.assertIn(character, aj.CHARACTERS, title)
        for group in {c[1] for c in aj.CHARACTERS.values()}:
            self.assertIn(aj.default_of(group), aj.CHARACTERS)

    def test_search(self):
        from softcard import alive_jobs as aj
        self.assertEqual(aj.search("cikgu")[0]["character"], aj.search("teacher")[0]["character"])
        self.assertLessEqual(len(aj.search("e")), aj.MAX_RESULTS)
        self.assertEqual(aj.search("zorbonaut"), [])
        self.assertEqual(aj.search(""), [])
        self.assertEqual(aj.find("nope"), "general")
        self.assertEqual(aj.resolve("general"), "general")
        self.assertEqual(aj.resolve("teacher"), "teacher")
        self.assertEqual(aj.resolve("nurse"), "nurse")             # built in W7
        self.assertEqual(aj.resolve("nobody"), "general")

    def test_heads_match_the_3d(self):
        from softcard import alive
        js = open(os.path.join(os.path.dirname(__file__), "..", "softcard", "web", "assets", "js", "alive-3d.js"),
                  encoding="utf-8").read()
        block = re.search(r"export var HEADS = \{(.*?)\};", js, re.S).group(1)
        for gender, heads in alive.HEADS.items():
            self.assertEqual(re.findall(r"'(\w+)'", re.search(gender + r": \[(.*?)\]", block).group(1)), heads)

    def test_count_line(self):
        from softcard.alive_lines import count_line
        self.assertNotIn("1 ", count_line("Thanks to the {count} people who wished me luck!", 1))
        self.assertIn("23", count_line("Thanks to the {count} people who wished me luck!", 23))


class AliveOwner(HttpTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.slug = self.create_profile().json["slug"]

    def db(self):
        return self.app.extensions["softcard.db"]

    def make(self, **body):
        return self.client.post("/api/alive", json=dict({"from": self.slug}, **body))

    def save(self, code, **over):
        body = {"look": {"gender": "female", "head": "female_d", "skin": 3, "hijab": "#e4d6f7", "wheelchair": True},
                "choices": {"job_title": "Teacher", "character": "general", "sections": ["contact", "photo"],
                            "greeting": "Hello there!", "accent": "teal", "listed": False},
                "details": {"name": "Your Name", "title": "Teacher", "org": "Your Company Name", "email": "you@example.com"},
                "job_query": "zorbonaut"}
        body.update(over)
        return self.client.put("/api/alive/" + code, json=body)

    def test_seats_and_extras(self):
        from softcard import alive
        old = alive.clean_look({"gender": "female", "wheelchair": True})          # saved before the seat choice
        self.assertEqual((old["seat"], old["wheelchair"]), ("wheelchair", True))
        look = alive.clean_look({"gender": "female", "seat": "sofa", "wheelchair": True, "glasses": "sunglasses",
                                 "beard": "full", "hearing": True})
        self.assertEqual((look["seat"], look["wheelchair"], look["glasses"], look["beard"], look["hearing"]),
                         ("sofa", False, "sunglasses", "", True))              # no beard on a female character
        look = alive.clean_look({"gender": "male", "seat": "throne", "glasses": "monocle", "beard": "short"})
        self.assertEqual((look["seat"], look["glasses"], look["beard"], look["hearing"]), ("", "", "short", False))
        # faces with the pack's own glasses or beard: looks saved before the choices keep them, new choices win
        self.assertEqual(alive.worn({"gender": "male", "head": "male_a"})["glasses"], "glasses")
        self.assertEqual(alive.worn({"gender": "male", "head": "male_e", "glasses": ""})["glasses"], "")
        self.assertEqual(alive.worn({"gender": "male", "head": "male_b"})["beard"], "full")
        self.assertNotIn("glasses", alive.worn({"gender": "male", "head": "male_d"}))
        js = (ROOT / "softcard" / "web" / "assets" / "js" / "alive-3d.js").read_text(encoding="utf-8")
        for head, own in alive.OWN_EXTRAS.items():                             # the 3D leaves the pack's ones out
            self.assertRegex(js, r"%s: \{[^}]*%s: " % (head, next(iter(own))))
        for name, values in (("SEATS", alive.SEATS), ("GLASSES", alive.GLASSES), ("BEARDS", alive.BEARDS)):
            listed = re.search(r"export var %s = \[([^\]]*)\]" % name, js).group(1)
            self.assertEqual(re.findall(r"'(\w+)'", listed), list(values), name)
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        r = self.save(code, look={"gender": "male", "head": "male_d", "skin": 1, "seat": "office", "glasses": "glasses",
                                  "beard": "short", "hearing": True})
        self.assertEqual(r.status_code, 200, r.json)
        saved = self.db().one("SELECT look FROM alive_profiles WHERE code = %s", (code,))["look"]
        self.assertEqual((saved["seat"], saved["glasses"], saved["beard"], saved["hearing"]), ("office", "glasses", "short", True))

    def test_sections_and_photo_in_the_creator(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        self.db().run("UPDATE alive_profiles SET data = data || %s::jsonb WHERE code = %s",
                      (json.dumps({"about": "Kept when nothing sends it."}), code))
        html = self.client.get("/dashboard/animated-profile/" + code).get_data(as_text=True)
        self.assertIn("js/image.js", html)
        self.assertIn('"lists"', html)
        content = {"experience": [{"title": "Teacher", "company": "Your Company Name", "start": "2020-09", "current": True, "end": "2022"},
                                  {"title": "", "company": ""}],
                   "skills": ["Teaching", "teaching", "Planning"], "languages": [{"name": "English", "level": "Fluent"}]}
        r = self.save(code, content=content, photo=jpeg_b64((300, 300)))
        self.assertEqual(r.status_code, 200, r.json)
        self.assertIn("/photo?v=", r.json["photo"])
        row = self.db().one("SELECT data, photo IS NOT NULL AS has FROM alive_profiles WHERE code = %s", (code,))
        self.assertEqual(len(row["data"]["experience"]), 1)          # the empty one is dropped
        self.assertEqual(row["data"]["experience"][0]["end"], "")    # current position: no end date
        self.assertEqual(row["data"]["skills"], ["Teaching", "Planning"])
        self.assertEqual(row["data"]["about"], "Kept when nothing sends it.")
        self.assertTrue(row["has"])
        self.assertEqual(self.app.test_client().get("/a/%s/photo" % code).headers["Content-Type"], "image/jpeg")
        r = self.save(code, content={"experience": [{"title": "Teacher"}]})
        self.assertEqual((r.status_code, r.json["field"]), (400, "experience.0.company"))
        r = self.save(code, content={"languages": [{"name": "English", "level": "Expert"}]})
        self.assertEqual((r.status_code, r.json["field"]), (400, "languages.0.level"))
        self.assertEqual(self.save(code, photo="not a photo").status_code, 400)
        r = self.save(code, remove_photo=True, details={"name": "Your Name", "about": "Now sent."})
        self.assertEqual((r.status_code, r.json["photo"]), (200, ""))
        row = self.db().one("SELECT data, photo IS NULL AS gone FROM alive_profiles WHERE code = %s", (code,))
        self.assertTrue(row["gone"])
        self.assertEqual(row["data"]["about"], "Now sent.")
        self.assertEqual(row["data"]["skills"], ["Teaching", "Planning"])   # not sent, so kept
        r = self.client.post("/api/alive/%s/copy" % code, json={"from": self.slug})
        self.assertEqual(r.status_code, 200)
        self.assertIn("experience", r.json["content"])

    def test_company_logo(self):
        self.set_plan("ada@example.com", "premium")
        self.assertEqual(self.client.put("/api/profiles/" + self.slug, json={"label": "Work", "data": PROFILE, "logo": png_data_url()}).status_code, 200)
        code = self.make().json["code"]                                  # copied with the profile
        visitor = self.app.test_client()
        self.assertEqual(visitor.get("/a/%s/logo.png" % code).headers["Content-Type"], "image/png")
        self.assertIn("/a/%s/logo.png" % code, visitor.get("/a/" + code).get_data(as_text=True))
        share = self.client.get("/dashboard/animated-profile/%s/share" % code).get_data(as_text=True)
        self.assertIn('"logo": "/a/%s/logo.png"' % code, share)          # on the visiting card
        r = self.save(code, remove_logo=True)
        self.assertEqual((r.status_code, r.json["logo"]), (200, ""))
        self.assertEqual(visitor.get("/a/%s/logo.png" % code).status_code, 404)
        r = self.save(code, logo=png_data_url((300, 120)))
        self.assertEqual(r.status_code, 200, r.json)
        self.assertIn("/logo.png?v=", r.json["logo"])
        self.assertEqual(self.save(code, logo="data:image/svg+xml;base64,PHN2Zz4=").json["field"], "logo")
        self.set_plan("ada@example.com", "free")
        self.assertEqual(visitor.get("/a/%s/logo.png" % code).status_code, 404)    # out of energy: no logo
        self.set_plan("ada@example.com", "premium")
        r = self.client.post("/api/alive/%s/copy" % code, json={"from": self.slug})
        self.assertIn("/logo.png?v=", r.json["logo"])

    def test_basic_sees_premium_page(self):
        html = self.client.get("/dashboard/animated-profile").get_data(as_text=True)
        self.assertIn('href="/sample"', html)
        self.assertEqual(self.make().status_code, 403)

    def test_make_save_tired_wish_thanks_delete(self):
        self.set_plan("ada@example.com", "premium")
        r = self.make()
        self.assertEqual(r.status_code, 200, r.json)
        code = r.json["code"]
        self.assertEqual(self.make().status_code, 409)              # one per account
        self.assertEqual(self.client.get("/dashboard/animated-profile/" + code).status_code, 200)
        r = self.save(code)
        self.assertEqual(r.status_code, 200, r.json)
        row = self.db().one("SELECT look, choices, data FROM alive_profiles WHERE code = %s", (code,))
        self.assertEqual(row["look"]["hijab"], "#e4d6f7")
        self.assertEqual(row["choices"]["sections"], ["contact", "photo"])
        self.assertEqual(row["data"]["name"], "Your Name")
        self.assertEqual(self.db().one("SELECT count FROM alive_job_misses WHERE query = 'zorbonaut'")["count"], 1)
        self.assertEqual(self.save(code, look={"gender": "robot"}).status_code, 400)
        self.assertEqual(self.save(code, choices={"sections": []}).status_code, 400)

        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGBA", (54, 54), (10, 120, 110, 255)).save(buf, "PNG")
        png = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        self.assertEqual(self.client.put("/api/alive/%s/still" % code, json={"png": png}).status_code, 200)
        self.assertEqual(self.client.put("/api/alive/%s/still" % code, json={"png": "data:image/png;base64,AAAA"}).status_code, 400)

        visitor = self.app.test_client()
        html = visitor.get("/a/" + code).get_data(as_text=True)
        self.assertIn("Your Name", html)
        self.assertIn("noindex", html)                              # not listed
        self.assertNotIn("Make your own with Softcard", html)       # no branding on a page that is paid for
        self.assertNotIn("Make your own with Softcard", visitor.get("/a/%s?view=plain" % code).get_data(as_text=True))
        self.assertIn("Make your own with Softcard", visitor.get("/sample").get_data(as_text=True))
        self.assertEqual(visitor.get("/a/%s/still.webp" % code).headers["Content-Type"], "image/webp")
        self.assertEqual(visitor.get("/a/%s/contact.vcf" % code).status_code, 200)
        self.assertEqual(visitor.post("/a/%s/wish" % code).status_code, 404)   # not out of energy

        self.set_plan("ada@example.com", "free")                    # Premium ended: out of energy
        html = visitor.get("/a/" + code).get_data(as_text=True)
        self.assertIn("is-tired", html)
        self.assertIn("Make your own with Softcard", html)          # not paid for: the branding may show
        self.assertIn("alive-wish", html)
        self.assertEqual(visitor.get("/a/%s/contact.vcf" % code).status_code, 404)
        self.assertEqual(visitor.post("/a/%s/wish" % code).status_code, 200)
        self.assertEqual(visitor.post("/a/%s/wish" % code).status_code, 200)
        self.assertEqual(self.db().one("SELECT count(*) AS n FROM alive_wishes")["n"], 1)   # once a day
        self.assertEqual(self.save(code).status_code, 403)
        self.assertIn("Out of energy", self.client.get("/dashboard/animated-profile").get_data(as_text=True))

        self.set_plan("ada@example.com", "premium")                 # back: thanks once, for the pending wishes
        data = json.loads(re.search(r'id="alive-data">(.*?)</script>', visitor.get("/a/" + code).get_data(as_text=True), re.S).group(1))
        self.assertEqual(data["thanks"], 1)
        self.assertEqual(data["mode"], "live")

        self.assertEqual(self.client.delete("/api/alive/" + code, json={}).status_code, 200)
        self.assertEqual(visitor.get("/a/" + code).status_code, 404)
        self.assertEqual(self.client.delete("/api/alive/" + code, json={}).status_code, 404)
        self.assertEqual(self.make().status_code, 200)              # a new one after deleting

    def test_the_page_shows_the_job_character(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        visitor = self.app.test_client()
        for character, gender, shown, model in (("chef", "female", "chef", "female_e"), ("nurse", "male", "nurse", "male_c"),
                                                ("police", "male", "police", "male_c"), ("hacker", "female", "hacker", "female_a")):
            look = {"gender": gender, "head": "female_b" if gender == "female" else "male_d", "skin": 2}
            r = self.save(code, look=look, choices={"job_title": "My job", "character": character, "sections": ["photo"]}, job_query="")
            self.assertEqual(r.status_code, 200, r.json)
            data = json.loads(re.search(r'id="alive-data">(.*?)</script>', visitor.get("/a/" + code).get_data(as_text=True), re.S).group(1))
            self.assertEqual(data["look"]["character"], shown, character)
            self.assertTrue(data["model"].startswith("/assets/alive/chars/%s.glb" % model), data["model"])
        r = self.save(code, choices={"job_title": "My job", "character": "farmer", "sections": ["photo"], "theme": "park", "accent": "rose"})
        self.assertEqual(r.status_code, 200, r.json)
        html = visitor.get("/a/" + code).get_data(as_text=True)
        self.assertIn('class="alive-body theme-park accent-rose is-home"', html)
        self.assertIn('<meta name="theme-color" content="#dcefe6">', html)
        self.assertEqual(json.loads(re.search(r'id="alive-data">(.*?)</script>', html, re.S).group(1))["look"]["theme"], "park")
        self.save(code, choices={"job_title": "My job", "character": "farmer", "sections": ["photo"], "theme": "moon"})
        self.assertIn("theme-simple", visitor.get("/a/" + code).get_data(as_text=True))
        cfg = json.loads(re.search(r'id="ac-config">(.*?)</script>', self.client.get("/dashboard/animated-profile/" + code).get_data(as_text=True), re.S).group(1))
        self.assertEqual(cfg["shown"]["nurse"], "nurse")                # every job has its own character since W7
        self.assertEqual(cfg["theme_for"]["nurse"], "lab")
        from softcard import alive_jobs
        listed = [c for _, ids in cfg["groups"] for c in ids]               # "Browse all jobs": every character once
        self.assertEqual(sorted(listed), sorted(alive_jobs.CHARACTERS))
        self.assertEqual(len(cfg["groups"]), len(alive_jobs.GROUPS))
        self.assertIn("male_c", cfg["models"])
        self.assertEqual(self.db().one("SELECT count(*) AS n FROM alive_job_misses")["n"], 0)

    def test_own_address_and_copy_again(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        self.assertEqual(self.client.put("/api/alive/%s/address" % code, json={"address": code}).status_code, 400)
        r = self.client.put("/api/alive/%s/address" % code, json={"address": "your-name"})
        self.assertEqual(r.status_code, 200, r.json)
        visitor = self.app.test_client()
        r = visitor.get("/a/" + code)
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers["Location"].endswith("/a/your-name"))
        self.assertEqual(visitor.get("/a/your-name").status_code, 200)
        self.assertEqual(self.client.delete("/api/alive/%s/address" % code, json={}).status_code, 200)
        self.assertEqual(visitor.get("/a/your-name").status_code, 404)
        self.save(code, details={"name": "Someone Else"})
        r = self.client.post("/api/alive/%s/copy" % code, json={})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["details"]["name"], PROFILE["name"])

    def test_other_users_and_limit(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.set_plan("bob@example.com", "premium")
        self.assertEqual(other.put("/api/alive/" + code, json={}).status_code, 404)
        self.assertEqual(other.delete("/api/alive/" + code, json={}).status_code, 404)
        self.assertEqual(other.get("/dashboard/animated-profile/" + code).status_code, 404)
        self.assertEqual(other.post("/api/alive", json={"from": self.slug}).status_code, 404)   # not their profile
        self.assertEqual(other.post("/api/alive", json={}).status_code, 200)                    # start empty
        r = self.client.get("/api/alive/jobs?q=cikgu")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["jobs"])

    def test_share_page_qr_design_and_preview(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        self.save(code, choices={"job_title": "Teacher", "character": "teacher", "sections": ["contact"], "accent": "rose",
                                 "theme": "park", "listed": False})
        r = self.client.get("/dashboard/animated-profile/%s/share" % code)
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn('id="as-config"', html)
        self.assertIn("alive-share.js", html)
        self.assertIn("card-print.js", html)
        self.assertIn('"title": "Teacher"', html)
        self.assertIn('"theme": "park"', html)
        self.assertIn("/dashboard/animated-profile/%s/share" % code, self.client.get("/dashboard/animated-profile").get_data(as_text=True))
        for key in ("simple", "classic", "terminal"):                         # the visiting card designs
            self.assertIn('name="card-style" value="%s"' % key, html)
        self.assertIn("card-designs.js", html)
        # the old addresses lead to the new ones
        r = self.client.get("/dashboard/alive/%s/share" % code)
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers["Location"].endswith("/dashboard/animated-profile/%s/share" % code))
        self.assertTrue(self.client.get("/dashboard/alive").headers["Location"].endswith("/dashboard/animated-profile"))
        # the card details: department, address and blood group, from the creator
        r = self.save(code, details={"name": "Your Name", "department": "Sales", "street": "1 Example Street", "city": "Your City",
                                     "country": "Your Country", "blood_group": "o+"})
        self.assertEqual(r.status_code, 200, r.json)
        html = self.client.get("/dashboard/animated-profile/%s/share" % code).get_data(as_text=True)
        self.assertIn('"blood_group": "O+"', html)
        self.assertIn('"address": "1 Example Street, Your City, Your Country"', html)
        self.assertIn('"department": "Sales"', html)
        self.assertEqual(self.save(code, details={"name": "Your Name", "blood_group": "Z"}).status_code, 400)

        # the QR design: checked like a profile's, and kept
        r = self.client.put("/api/alive/%s/qr-design" % code, json={"fg": "#123456", "body": "dots"})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["design"]["fg"], "#123456")
        self.assertEqual(self.client.put("/api/alive/%s/qr-design" % code, json={"fg": "red; x"}).status_code, 400)
        row = self.db().one("SELECT qr_design FROM alive_profiles WHERE code = %s", (code,))
        self.assertEqual(row["qr_design"]["body"], "dots")

        # the link preview picture: exactly 1200 x 630, then served and named in the page
        from PIL import Image
        def jpeg(w, h):
            buf = io.BytesIO()
            Image.new("RGB", (w, h), (200, 230, 220)).save(buf, "JPEG")
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        visitor = self.app.test_client()
        self.assertEqual(visitor.get("/a/%s/preview.jpg" % code).status_code, 404)
        self.assertNotIn("preview.jpg", visitor.get("/a/" + code).get_data(as_text=True))
        self.assertEqual(self.client.put("/api/alive/%s/preview" % code, json={"jpeg": jpeg(600, 315)}).status_code, 400)
        self.assertEqual(self.client.put("/api/alive/%s/preview" % code, json={"jpeg": "data:image/jpeg;base64,AAAA"}).status_code, 400)
        self.assertEqual(self.client.put("/api/alive/%s/preview" % code, json={"jpeg": jpeg(1200, 630)}).status_code, 200)
        r = visitor.get("/a/%s/preview.jpg" % code)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["Content-Type"], "image/jpeg")
        html = visitor.get("/a/" + code).get_data(as_text=True)
        self.assertIn('/a/%s/preview.jpg">' % code, html)
        self.assertIn('og:image:width" content="1200"', html)
        self.assertIn("summary_large_image", html)
        self.assertIn("data-share", html)

        # someone else, and Basic
        other = self.app.test_client()
        self.register(other, email="bob@example.com")
        self.set_plan("bob@example.com", "premium")
        self.assertEqual(other.get("/dashboard/animated-profile/%s/share" % code).status_code, 404)
        self.assertEqual(other.put("/api/alive/%s/qr-design" % code, json={}).status_code, 404)
        self.assertEqual(other.put("/api/alive/%s/preview" % code, json={"jpeg": jpeg(1200, 630)}).status_code, 404)
        self.set_plan("ada@example.com", "free")
        self.assertEqual(self.client.get("/dashboard/animated-profile/%s/share" % code).status_code, 302)
        self.assertEqual(self.client.put("/api/alive/%s/qr-design" % code, json={"fg": "#000000"}).status_code, 403)

    def test_statistics(self):
        self.set_plan("ada@example.com", "premium")
        code = self.make().json["code"]
        self.save(code)
        self.client.get("/a/" + code)                                     # the owner: not counted
        visitor = self.app.test_client()
        visitor.get("/a/" + code)
        visitor.get("/a/" + code, headers={"User-Agent": "WhatsApp/2.23"})   # a link preview: not counted
        visitor.get("/a/%s/contact.vcf" % code)
        visitor.get("/a/%s/contact.vcf" % code)                       # asked twice at once: counted once
        self.assertEqual(visitor.post("/a/%s/open" % code, json={"section": "contact"}).status_code, 200)
        visitor.post("/a/%s/open" % code, json={"section": "contact"})
        visitor.post("/a/%s/open" % code, json={"section": "photo"})
        self.assertEqual(visitor.post("/a/%s/open" % code, json={"section": "nothing"}).status_code, 404)
        self.client.post("/a/%s/open" % code, json={"section": "photo"})           # the owner
        row = self.db().one("SELECT view_count, save_count, opens FROM alive_profiles WHERE code = %s", (code,))
        self.assertEqual((row["view_count"], row["save_count"]), (1, 1))
        self.assertEqual(row["opens"], {"contact": 2, "photo": 1})
        self.assertEqual(self.db().one("SELECT sum(views) AS v FROM alive_daily")["v"], 1)
        html = self.client.get("/dashboard/animated-profile").get_data(as_text=True)
        self.assertIn("Sections visitors open most", html)
        self.assertIn("1 in the last 30 days", html)
        self.assertIn("Contact</span>", html)
        html = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("plus 1 on your Animated Profile", html)
        self.assertIn("Plus 1 on your Animated Profile", html)
        self.set_plan("ada@example.com", "free")                        # out of energy: no sections to open
        self.assertEqual(visitor.post("/a/%s/open" % code, json={"section": "contact"}).status_code, 404)


class AliveAdmin(HttpTestCase):
    ADMIN = AdminTests.ADMIN
    def setUp(self):
        super().setUp()
        from werkzeug.security import generate_password_hash
        from softcard import repo
        repo.create_admin(self.app.extensions["softcard.db"], "boss@example.com",
                          generate_password_hash("first admin password"), "manager")
        self.admin = self.app.test_client()

    get, post, login = AdminTests.get, AdminTests.post, AdminTests.login

    def test_missed_job_searches(self):
        self.app.extensions["softcard.db"].run("INSERT INTO alive_job_misses (query, count) VALUES ('zorbonaut', 4)")
        self.assertNotEqual(self.get("/alive-jobs").status_code, 200)
        self.login()
        html = self.get("/alive-jobs").get_data(as_text=True)
        self.assertIn("zorbonaut", html)
        self.assertIn("/alive-jobs", self.get("/").get_data(as_text=True))


class WishTests(HttpTestCase):
    """Wish cards (plan X): occasions and their motion poster designs, credits, 7 days, the private page, the link
    preview picture, no branding."""

    def setUp(self):
        super().setUp()
        self.register()
        self.db = self.app.extensions["softcard.db"]

    def body(self, **extra):
        body = {"occasion": "birthday", "design": "cake", "theme": 1, "to": "Your Name", "relation": "friend", "greeting": "",
                "number": "30", "message": "Have a lovely day.\nSee you soon!", "sender": "Your Name"}
        body.update(extra)
        return body

    def create(self, client=None, **extra):
        return (client or self.client).post("/api/wishes", json=self.body(**extra))

    def test_occasions_are_complete(self):
        from softcard import wish_designs as wd, wish_occasions as wo
        symbols = (Path(__file__).parents[1] / "softcard/web/assets/js/wish-symbols.js").read_text(encoding="utf-8")
        groups = {g for g, _ in wo.GROUPS}
        for key, o in wo.OCCASIONS.items():
            self.assertIn(o["group"], groups, key)
            self.assertGreaterEqual(len(o["designs"]), 3, key)                 # at least 3 designs for every wish
            self.assertTrue(set(o["designs"]) <= set(wd.DESIGNS), key)
            self.assertEqual(len(set(o["designs"])), len(o["designs"]), key)
            self.assertGreaterEqual(len(o["messages"]["any"]), 3, key)
            self.assertTrue(set(o["messages"]) <= set(wo.RELATIONS) | {"any"}, key)
            self.assertNotIn("{name}", o["greeting"], key)                     # the name is on its own line
            self.assertTrue(o["title"] and o["words"], key)
            if o.get("number"):
                self.assertIn(o["number"], ("age", "years", "year"), key)
            self.assertEqual(o.get("dates", []), sorted(o.get("dates", [])), key)
            self.assertRegex(symbols, r"\n    %s: '" % o["symbol"], key)       # its small picture exists
            if o["group"] == "sympathy" or o.get("serious"):                   # serious wishes: calm designs only
                self.assertTrue(all(wd.DESIGNS[d]["calm"] for d in o["designs"]), key)
        self.assertIn("new_year", wo.OCCASIONS)
        self.assertGreaterEqual(len(wo.OCCASIONS), 80)                          # every occasion in the plan (X.5), and more
        for key in ("get_well", "sorry", "condolences", "hari_raya", "chinese_new_year", "christmas", "pohela_boishakh"):
            self.assertIn(key, wo.OCCASIONS)
        self.assertTrue(wo.OCCASIONS["get_well"]["serious"])
        for d in wd.DESIGNS:                                                     # every design has its link preview fallback
            self.assertTrue((Path(__file__).parents[1] / ("softcard/web/assets/images/wishes/%s.jpg" % d)).exists(), d)
        self.assertEqual(wo.ordinal(1), "1st")
        self.assertEqual(wo.ordinal(12), "12th")
        self.assertEqual(wo.ordinal(23), "23rd")
        from datetime import date
        soon = wo.picker(date(2027, 10, 10))
        self.assertEqual(soon[0]["key"], "soon")
        self.assertIn("deepavali", soon[0]["items"])
        self.assertNotEqual(wo.picker(date(2027, 11, 20))[0]["items"][:1], ["deepavali"])
        self.assertEqual(wo.occasion("renamed-key")["name"], "A wish")

    def test_designs_are_complete(self):
        from PIL import Image
        from softcard import wish_designs as wd, wish_occasions as wo
        root = Path(__file__).parents[1] / "softcard/web/assets"
        js = (root / "js/wish-poster.js").read_text(encoding="utf-8")
        self.assertEqual(wd.problems(), [])
        used = {d for o in wo.OCCASIONS.values() for d in o["designs"]}
        for key, d in wd.DESIGNS.items():
            self.assertGreaterEqual(len(d["themes"]), 4, key)                  # 4 themes for every design
            self.assertIn(key, used, key)
            for n in d["art"]:
                self.assertTrue((root / ("images/wish-art/%s.webp" % n)).is_file(), n)
            for th in d["themes"]:
                for c in [th["deep"], th["glow"], th["title"], th["ink"], th["accent"], th["frame"]] + th["bg"]:
                    self.assertRegex(c, r"^#[0-9a-f]{6}$", (key, th["name"]))
            for layer in d["bg"] + d["fx"]:
                self.assertRegex(js, r"\n    %s: " % layer["t"], (key, layer["t"]))
            fallback = root / ("images/wishes/%s.jpg" % key)
            self.assertLess(fallback.stat().st_size, 300_000)
            self.assertEqual(Image.open(fallback).size, (1200, 630))
        for f in wd.FONTS:
            self.assertRegex(js, r"\n    %s: \[" % f)
        css = (root / "css/wish-fonts.css").read_text(encoding="utf-8")
        for family in ("Great Vibes", "Pacifico", "Marcellus", "Parisienne", "Nunito", "Cormorant Garamond", "Galada", "Noto Serif Bengali"):
            self.assertIn('font-family: "%s"' % family, css)
        for url in re.findall(r"url\(\.\./vendor/([^)]+)\)", css):
            self.assertTrue((root / "vendor" / url).is_file(), url)
        self.assertEqual(wd.art_for("new_year", {"number": "2027"}), ["d0", "d2", "d7"])   # only the digits it shows

    def test_basic_uses_credits_and_premium_doesnt(self):
        from softcard import usage
        page = self.client.get("/dashboard/wishes").data.decode()
        self.assertIn("3 of 3", page)
        codes = []
        for _ in range(3):
            r = self.create()
            self.assertEqual(r.status_code, 201, r.json)
            codes.append(r.json["code"])
        r = self.create()
        self.assertEqual(r.status_code, 403)
        self.assertIn("no credits left for a new wish card", r.json["error"])
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM credit_entries WHERE reason = 'wish'")["n"], 3)
        self.assertIn("Wish card: For Your Name", self.client.get("/account").data.decode())
        # deleting doesn't give the credit back
        self.assertEqual(self.client.delete("/api/wishes/" + codes[0], json={}).status_code, 200)
        self.assertEqual(self.create().status_code, 403)
        self.set_plan("ada@example.com", "premium")
        for _ in range(4):
            self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.db.one("SELECT count(*) AS n FROM credit_entries WHERE reason = 'wish'")["n"], 3)
        self.assertEqual(usage.FIXED_DAYS["wish"], 7)

    def test_details_are_checked(self):
        self.set_plan("ada@example.com", "premium")
        for field, extra in (("message", {"message": ""}), ("sender", {"sender": ""}), ("occasion", {"occasion": "nope"}),
                             ("number", {"number": "200"}), ("number", {"number": "x"}), ("number", {"occasion": "deepavali", "number": "3"}),
                             ("number", {"occasion": "new_year", "number": "1800"}), ("to", {"to": "a" * 61}),
                             ("message", {"message": "a" * 241}), ("greeting", {"greeting": "a" * 61})):
            r = self.create(**extra)
            self.assertEqual(r.status_code, 400, (field, r.json))
            self.assertEqual(r.json["field"], field)
        r = self.create(to="", design="night_sky", theme=9, relation="enemy")
        self.assertEqual(r.status_code, 201, r.json)                            # "To" is optional
        w = self.db.one("SELECT * FROM wishes WHERE code = %s", (r.json["code"],))
        self.assertEqual(w["design"], "cake")                                   # not one of the birthday's: its first
        self.assertEqual(w["theme"], 0)
        self.assertEqual(w["content"]["relation"], "")
        self.assertEqual(w["content"]["to"], "")
        self.assertEqual(w["content"]["greeting"], "Happy 30th Birthday")
        self.assertEqual(w["content"]["number"], 30)
        w = self.db.one("SELECT * FROM wishes WHERE code = %s", (self.create(design="gift", theme=3).json["code"],))
        self.assertEqual((w["design"], w["theme"]), ("gift", 3))
        r = self.create(greeting="Many happy returns!", number="", occasion="relationship_anniversary", design="night_sky")
        self.assertEqual(self.db.one("SELECT content FROM wishes WHERE code = %s", (r.json["code"],))["content"]["greeting"], "Many happy returns!")
        r = self.create(occasion="new_year", design="new_year", number="")
        from softcard.wishes import default_greeting, default_year
        self.assertEqual(self.db.one("SELECT content FROM wishes WHERE code = %s", (r.json["code"],))["content"]["number"], default_year())
        self.assertEqual(default_greeting("relationship_anniversary", 1), "1 Year Together")
        from datetime import datetime
        self.assertEqual(default_year(datetime(2027, 12, 20)), 2028)
        self.assertEqual(default_year(datetime(2027, 1, 1)), 2027)

    def test_the_page_the_link_opens(self):
        code = self.create(sender="Ada Secret").json["code"]
        self.assertRegex(code, r"^[a-z0-9]{12}$")
        anon = self.app.test_client()
        r = anon.get("/w/" + code)
        self.assertEqual(r.status_code, 200)
        html = r.data.decode()
        head = html.split("<body>")[0]
        self.assertEqual(r.headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("script-src 'self';", r.headers["Content-Security-Policy"])
        self.assertIn('<title>Happy 30th Birthday</title>', html)
        self.assertIn('<meta property="og:title" content="Happy 30th Birthday">', html)          # the greeting, and nothing else
        self.assertNotIn("og:description", html)
        self.assertNotIn('name="description"', html)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
        self.assertRegex(head, r'og:image" content="http[^"]+/assets/images/wishes/cake\.jpg')   # no preview picture yet
        self.assertIn('"key": "cake"', html)
        self.assertIn("<p>Have a lovely day.</p>", html)                        # the words as text, for screen readers
        self.assertIn("wt-cake-1", html)
        for brand in ("Made with", "Make your own", "/register", "softcard.online/\""):
            self.assertNotIn(brand, html)                                       # no branding, on any plan
        self.assertNotIn("ada@example.com", html)
        self.assertNotIn("/w/", anon.get("/sitemap.xml").data.decode())
        self.assertNotIn("/w/", anon.get("/robots.txt").data.decode())          # link previews may open it
        # opens: people, not the owner or link previews
        anon.get("/w/" + code, headers={"User-Agent": "WhatsApp/2.23"})
        self.client.get("/w/" + code)
        self.assertEqual(self.db.one("SELECT opens FROM wishes WHERE code = %s", (code,))["opens"], 1)
        self.assertIn("Opened 1 time", self.client.get("/dashboard/wishes").data.decode())
        self.assertEqual(anon.get("/w/abcdefghjkmn").status_code, 404)
        self.assertEqual(anon.get("/w/" + code.upper()).status_code, 404)
        # a New Year card loads only the digits it shows
        self.set_plan("ada@example.com", "premium")
        html = anon.get("/w/" + self.create(occasion="new_year", design="new_year", number="2027").json["code"]).data.decode()
        self.assertIn("wish-art/d7.webp", html)
        self.assertNotIn("wish-art/d5.webp", html)

    def test_cards_made_before_still_open(self):
        code = self.create().json["code"]
        self.db.run("UPDATE wishes SET design = '', theme = 0 WHERE code = %s", (code,))     # as migration 041 left them
        r = self.app.test_client().get("/w/" + code)
        self.assertEqual(r.status_code, 200)
        self.assertIn('"key": "cake"', r.data.decode())
        self.db.run("UPDATE wishes SET design = 'gone', theme = 7 WHERE code = %s", (code,))
        self.assertEqual(self.app.test_client().get("/w/" + code).status_code, 200)
        self.assertEqual(self.client.get("/dashboard/wishes/" + code).status_code, 200)

    def test_seven_days_and_the_end(self):
        code = self.create().json["code"]
        w = self.db.one("SELECT created_at, ends_at FROM wishes WHERE code = %s", (code,))
        self.assertEqual((w["ends_at"] - w["created_at"]).days, 7)
        self.assertEqual(self.client.put("/api/wishes/" + code, json=self.body(message="Changed")).status_code, 200)
        self.assertEqual(self.client.put("/api/wishes/" + code, json=self.body(message="Again")).status_code, 200)   # no limit
        self.assertEqual(self.db.one("SELECT ends_at FROM wishes WHERE code = %s", (code,))["ends_at"], w["ends_at"])
        self.db.run("UPDATE wishes SET ends_at = now() - interval '1 minute' WHERE code = %s", (code,))
        anon = self.app.test_client()
        html = anon.get("/w/" + code).data.decode()
        self.assertIn("This wish has ended", html)
        self.assertNotIn("Your Name", html)
        self.assertNotIn("Again", html)
        self.assertEqual(anon.get("/w/%s/preview.jpg" % code).status_code, 404)
        self.assertEqual(self.client.put("/api/wishes/" + code, json=self.body()).status_code, 403)
        self.assertIn("Ended", self.client.get("/dashboard/wishes").data.decode())
        self.assertIn(".wt-cake-1{", anon.get("/w/themes.css").data.decode())
        from softcard import wishes
        self.db.run("UPDATE wishes SET ends_at = now() - interval '31 days' WHERE code = %s", (code,))
        with self.app.app_context():
            self.assertEqual(wishes.forget_old(), 1)
        self.assertEqual(self.client.get("/dashboard/wishes/" + code).status_code, 404)

    def test_link_preview_picture(self):
        import base64
        import io
        import os
        from PIL import Image
        code = self.create().json["code"]
        anon = self.app.test_client()

        def jpeg(size, noise=False):
            out = io.BytesIO()
            im = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3)) if noise else Image.new("RGB", size, (200, 80, 120))
            im.save(out, "JPEG", quality=100 if noise else 85)
            return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        self.assertEqual(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": jpeg((600, 315))}).status_code, 400)
        self.assertIn(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": jpeg((1200, 630), True)}).status_code, (400, 413))  # over 300 KB
        self.assertEqual(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": png_data_url((1200, 630))}).status_code, 400)
        self.assertEqual(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": "data:image/jpeg;base64,aGk="}).status_code, 400)
        self.assertEqual(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": jpeg((1200, 630))}).status_code, 200)
        html = anon.get("/w/" + code).data.decode()
        first = re.search(r'og:image" content="(http[^"]+/w/%s/preview\.jpg\?v=\d+)"' % code, html).group(1)
        picture = anon.get("/w/%s/preview.jpg" % code)
        self.assertEqual(picture.mimetype, "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(picture.data)).size, (1200, 630))
        # changed: the picture gets a new address, because apps keep the old one
        self.db.run("UPDATE wishes SET updated_at = updated_at - interval '1 minute' WHERE code = %s", (code,))
        self.assertEqual(self.client.put("/api/wishes/%s/preview" % code, json={"jpeg": jpeg((1200, 630))}).status_code, 200)
        self.assertNotIn(first, anon.get("/w/" + code).data.decode())
        # only the owner
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(mallory.put("/api/wishes/%s/preview" % code, json={"jpeg": jpeg((1200, 630))}).status_code, 404)

    def test_only_the_owner(self):
        code = self.create().json["code"]
        mallory = self.app.test_client()
        self.register(mallory, email="mallory@example.com")
        self.assertEqual(mallory.get("/dashboard/wishes/" + code).status_code, 404)
        self.assertEqual(mallory.put("/api/wishes/" + code, json=self.body()).status_code, 404)
        self.assertEqual(mallory.delete("/api/wishes/" + code, json={}).status_code, 404)
        self.assertEqual(self.app.test_client().get("/dashboard/wishes").status_code, 302)
        page = self.client.get("/dashboard/wishes/" + code).data.decode()
        self.assertIn('href="/dashboard/wishes" class="active"', page)
        self.assertIn('id="wc-config"', page)
        self.assertIn("/w/" + code, page)
        self.assertIn("Share as a picture", page)
        new = self.client.get("/dashboard/wishes/new").data.decode()
        self.assertIn('"deepavali"', new)
        self.assertIn('"new_year"', new)
        self.assertIn("Uses 1 credit", new)
        self.assertNotIn("Share as a picture", new)                             # only once it's made (and paid for)


if __name__ == "__main__":
    unittest.main()
