#!/usr/bin/env python3
"""End-to-end smoke test against a running Softcard server (standard library only).

Used by CI against the freshly built Docker image, and usable against any
deployment:  python3 tests/smoke_test.py https://softcard.online
It registers a throw-away account, creates a profile, checks the public page,
vCard and photo, and then deletes the account again.

A new account must confirm its email before it can create profiles. Set
SMOKE_VERIFY_CMD to a shell command that does it ({email} is replaced), e.g.
  SMOKE_VERIFY_CMD="docker exec qr python -m softcard.manage verify-email {email}"
Without it, the profile checks are skipped.
"""

import http.cookiejar
import json
import os
import secrets
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request

# 64x64 red JPEG.
PHOTO = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/"
    "2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCABAAEADASIAAhEBAxEB/8QA"
    "HwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkK"
    "FhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXG"
    "x8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAEC"
    "AxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOE"
    "hYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDlKKKK8g/Z"
    "QooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigD//Z"
)
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")


class Client:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, body=None, ua="softcard-smoke-test"):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "User-Agent": ua, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with self.opener.open(req, timeout=15) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as err:
            return err.code, dict(err.headers), err.read()


def check(condition, message):
    if not condition:
        print("FAIL:", message)
        sys.exit(1)
    print("ok  ", message)


def main(base):
    base = base.rstrip("/")
    c = Client(base)

    for _ in range(30):                     # wait for the container to become ready
        try:
            status, _, body = c.call("GET", "/healthz")
            if status == 200:
                break
        except (urllib.error.URLError, ConnectionError, OSError):
            pass
        time.sleep(1)
    else:
        check(False, "server is healthy")
    health = json.loads(body)
    check(health["database"] is True, "health check reaches PostgreSQL (version %s)" % health["version"])

    for path in ("/", "/qr", "/login", "/register"):
        status, headers, _ = c.call("GET", path)
        check(status == 200 and "Content-Security-Policy" in headers, "page %s" % path)

    email = "smoke-%s@example.com" % secrets.token_hex(6)
    password = secrets.token_urlsafe(16)
    status, _, body = c.call("POST", "/api/auth/register", {"email": email, "password": password, "accept_terms": True})
    check(status == 201 and json.loads(body).get("redirect") == "/verify-email", "register a test account (%s)" % status)
    check(c.call("POST", "/api/profiles", {"label": "x", "data": {"name": "x"}})[0] == 403,
          "unverified account cannot create profiles")
    for path in ("/forgot-password", "/verify-email"):
        check(c.call("GET", path)[0] == 200, "page %s" % path)

    verify_cmd = os.environ.get("SMOKE_VERIFY_CMD")
    if not verify_cmd:
        status, _, _ = c.call("DELETE", "/api/account", {"password": password})
        check(status == 200, "delete the unverified test account")
        print("SMOKE_VERIFY_CMD is not set: skipped the profile checks. Passed against", base)
        return
    subprocess.run(shlex.split(verify_cmd.format(email=email)), check=True, stdout=subprocess.DEVNULL)
    check(c.call("GET", "/dashboard")[0] == 200, "dashboard after verifying the email")

    profile = {"name": "Smoke Test", "title": "QA", "org": "Softcard", "phone": "+60 12 345 6789",
               "email": "smoke@example.com", "linkedin": "smoketest"}
    status, _, body = c.call("POST", "/api/profiles", {"label": "Smoke", "data": profile, "photo": PHOTO})
    check(status == 201, "create a profile (%s %s)" % (status, body[:200]))
    created = json.loads(body)
    slug = created["slug"]

    anon = Client(base)
    status, headers, page = anon.call("GET", "/p/" + slug, ua=ANDROID_UA)
    check(status == 200 and b"Smoke Test" in page and ("/p/%s/contact.vcf" % slug).encode() in page, "public profile page")
    status, headers, vcf = anon.call("GET", "/p/%s.vcf?download=1" % slug)
    check(status == 200 and headers.get("Content-Type", "").startswith("text/x-vcard")
          and b"FN:Smoke Test" in vcf and b"PHOTO;ENCODING=b;TYPE=JPEG:" in vcf, "vCard download with photo")
    status, headers, vcf = anon.call("GET", "/p/%s/contact.vcf" % slug)
    check(status == 200 and headers.get("Content-Type") == "text/vcard; charset=utf-8"
          and headers.get("Content-Disposition") == 'inline; filename="%s.vcf"' % slug
          and b"FN:Smoke Test" in vcf, "Save contact opens the vCard inline")
    status, headers, _ = anon.call("GET", created["photo"])
    check(status == 200 and headers.get("Content-Type") == "image/jpeg", "profile photo")

    status, _, _ = c.call("PUT", "/api/profiles/" + slug, {"label": "Smoke", "data": dict(profile, title="Lead QA")})
    check(status == 200 and b"Lead QA" in anon.call("GET", "/p/" + slug)[2], "edit the profile, same link")

    status, _, _ = c.call("DELETE", "/api/account", {"password": password})
    check(status == 200, "delete the test account")
    check(anon.call("GET", "/p/" + slug)[0] == 404, "profile is gone with the account")
    print("All smoke tests passed against", base)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
