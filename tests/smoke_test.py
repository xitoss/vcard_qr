#!/usr/bin/env python3
"""End-to-end smoke test against a running QR Contact server (standard library only).

Used by CI against the freshly built Docker image, and usable against any
deployment:  python3 tests/smoke_test.py https://qrcontact.top
(It creates one test card and deletes it again.)
"""

import json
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
IPHONE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1")
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")


def call(method, url, body=None, ua="qrcontact-smoke-test"):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "User-Agent": ua, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read()


def check(cond, message):
    print(("  ok    " if cond else "  FAIL  ") + message)
    if not cond:
        sys.exit(1)


def main(base):
    base = base.rstrip("/")
    for _ in range(30):
        try:
            status, _, body = call("GET", base + "/healthz")
            if status == 200:
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        check(False, "server became healthy")
    print("version:", json.loads(body)["version"])

    status, _, body = call("GET", base + "/")
    check(status == 200 and b"QR Contact" in body, "home page")

    status, _, body = call("POST", base + "/api/contacts", {
        "name": "Smoke Test Ångström", "phone": "+60 12 345 6789", "email": "smoke@example.com",
        "org": "QR Contact CI", "title": "Robot", "website": "example.com", "linkedin": "qrcontact",
        "city": "Kuala Lumpur", "birthday": "1990-01-31", "note": "Line one\nLine two",
        "photo": PHOTO, "consent": True})
    check(status == 201, "create contact (HTTP %s %s)" % (status, body[:200]))
    created = json.loads(body)
    cid = created["id"]
    path = "/c/" + cid

    status, headers, body = call("GET", base + path, ua=IPHONE_UA)
    check(status == 200 and headers.get("Content-Type", "").startswith("text/x-vcard"), "iPhone gets the vCard")
    text = body.decode("utf-8")
    check("FN:Smoke Test Ångström" in text and "PHOTO;ENCODING=b;TYPE=JPEG:" in text and "\r\n" in text,
          "vCard has name, photo and CRLF line endings")
    check("URL:https://example.com" in text and "item1.X-ABLabel:LinkedIn" in text and "BDAY:1990-01-31" in text
          and "NOTE:Line one\\nLine two" in text, "vCard has website, social profile, birthday and note")

    status, headers, body = call("GET", base + path, ua=ANDROID_UA)
    check(status == 200 and "text/html" in headers.get("Content-Type", "") and b"data:image/jpeg;base64," in body,
          "Android gets the contact page with photo")

    status, headers, _ = call("GET", base + path + ".vcf?download=1")
    check(status == 200 and headers.get("Content-Disposition", "").startswith("attachment"), "vCard download")

    status, _, _ = call("DELETE", base + "/api/contacts/" + cid, {"token": created["delete_token"]})
    check(status == 200, "delete with token")
    status, _, _ = call("GET", base + path)
    check(status == 404, "deleted card is gone")
    print("smoke test passed")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
