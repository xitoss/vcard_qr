"""The parts of the release check that aren't about Softcard's features: a browser
per person, a look at every page, the test inbox, and the report.

check.py has the flows (what a person does); this file has the tools they use.
"""

import base64
import datetime
import hashlib
import hmac
import html
import json
import os
import re
import struct
import time
import traceback
import urllib.parse
import urllib.request
from pathlib import Path

SITE = os.environ.get("SITE", "http://softcard.test:8000")
ADMIN = os.environ.get("ADMIN", "http://admin.softcard.test:8000")
MAILPIT = os.environ.get("MAILPIT", "http://mail:8025")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")
PASSWORD = "correct horse battery staple"

DESKTOP = {"viewport": {"width": 1280, "height": 800}}
PHONE = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True,
         "user_agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/140.0 Mobile Safari/537.36"}
SLOW_MS = 3000          # a page that takes longer than this gets a warning
PADDLE_JS = """
window.fake = {opened: []};
window.Paddle = {Environment: {set: function () {}}, Initialize: function () {},
  Checkout: {open: function (o) { fake.opened.push(o); }, close: function () {}}};
"""


def slug_of(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "page"


# ------------------------------------------------------------------ the report

class Report:
    def __init__(self, folder: Path):
        self.folder = folder
        self.shots = folder / "shots"
        self.emails = folder / "emails"
        self.shots.mkdir(parents=True, exist_ok=True)
        self.emails.mkdir(parents=True, exist_ok=True)
        self.entries = []
        self.mails = []
        self.section = "Start"
        self.started = time.time()
        self.number = 0

    def next_name(self, name):
        self.number += 1
        return "%03d-%s" % (self.number, slug_of(name))

    def add(self, **entry):
        entry.setdefault("section", self.section)
        entry.setdefault("problems", [])
        entry.setdefault("warnings", [])
        entry.setdefault("shots", [])
        entry["result"] = "fail" if entry["problems"] else "warn" if entry["warnings"] else "pass"
        self.entries.append(entry)
        mark = {"pass": "ok  ", "warn": "WARN", "fail": "FAIL"}[entry["result"]]
        print("%s %s / %s" % (mark, entry["section"], entry["name"]))
        for p in entry["problems"]:
            print("       problem: " + p)
        for w in entry["warnings"]:
            print("       warning: " + w)

    def write(self):
        counts = {k: sum(1 for e in self.entries if e["result"] == k) for k in ("pass", "warn", "fail")}
        took = int(time.time() - self.started)
        sections = []
        for e in self.entries:
            if not sections or sections[-1][0] != e["section"]:
                sections.append((e["section"], []))
            sections[-1][1].append(e)

        def badge(result):
            return '<span class="b b-%s">%s</span>' % (result, {"pass": "Pass", "warn": "Check", "fail": "Fail"}[result])

        def entry_html(i, e):
            notes = "".join('<li class="p">%s</li>' % html.escape(p) for p in e["problems"])
            notes += "".join('<li class="w">%s</li>' % html.escape(w) for w in e["warnings"])
            shots = "".join(
                '<figure><a href="shots/{f}" target="_blank"><img loading="lazy" src="shots/{f}" alt="{l}"></a>'
                '<figcaption>{l}</figcaption></figure>'.format(f=html.escape(s["file"]), l=html.escape(s["label"]))
                for s in e["shots"])
            meta = []
            if e.get("url"):
                meta.append('<code>%s</code>' % html.escape(e["url"]))
            if e.get("status"):
                meta.append("HTTP %s" % html.escape(str(e["status"])))
            if e.get("ms"):
                meta.append("%.1f s" % (e["ms"] / 1000))
            if e.get("note"):
                meta.append(html.escape(e["note"]))
            return ('<article class="e e-{r}" id="e{i}"><header>{b}<h3>{n}</h3><span class="kind">{k}</span></header>'
                    '<p class="meta">{m}</p>{notes}<div class="shots">{s}</div></article>').format(
                r=e["result"], i=i, b=badge(e["result"]), n=html.escape(e["name"]),
                k="Step" if e.get("kind") == "step" else "Page", m=" · ".join(meta),
                notes='<ul class="notes">%s</ul>' % notes if notes else "", s=shots)

        index = {id(e): i for i, e in enumerate(self.entries)}
        toc = "".join('<li><a href="#s{j}">{n}</a> <small>{c}</small></li>'.format(
            j=j, n=html.escape(name), c=" ".join(badge(r) for r in ("fail", "warn") if any(e["result"] == r for e in items)))
            for j, (name, items) in enumerate(sections))
        first = [e for e in self.entries if e["result"] != "pass"]
        attention = "".join('<li>{b} <a href="#e{i}">{s} / {n}</a>: {t}</li>'.format(
            b=badge(e["result"]), i=index[id(e)], s=html.escape(e["section"]), n=html.escape(e["name"]),
            t=html.escape((e["problems"] or e["warnings"])[0])) for e in first)
        body = "".join('<section id="s{j}"><h2>{n}</h2>{items}</section>'.format(
            j=j, n=html.escape(name), items="".join(entry_html(index[id(e)], e) for e in items))
            for j, (name, items) in enumerate(sections))
        mails = "".join('<tr><td>{t}</td><td>{to}</td><td><a href="emails/{f}" target="_blank">{s}</a></td></tr>'.format(
            t=html.escape(m["time"]), to=html.escape(m["to"]), f=html.escape(m["file"]), s=html.escape(m["subject"]))
            for m in self.mails)
        page = TEMPLATE.format(
            when=datetime.datetime.now().strftime("%d %b %Y, %H:%M"), took="%d min %d s" % divmod(took, 60),
            passed=counts["pass"], warned=counts["warn"], failed=counts["fail"], total=len(self.entries),
            attention=('<section class="att"><h2>Needs your attention</h2><ul>%s</ul></section>' % attention) if attention
            else '<section class="att ok"><h2>Everything passed</h2></section>',
            toc=toc, body=body, mails=mails or '<tr><td colspan="3">No emails.</td></tr>', mailcount=len(self.mails))
        (self.folder / "index.html").write_text(page, encoding="utf-8")
        (self.folder / "results.json").write_text(json.dumps(
            [{k: v for k, v in e.items()} for e in self.entries], indent=1, default=str), encoding="utf-8")
        return counts


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release check · Softcard</title>
<style>
:root{{--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--bg:#f8fafc;--card:#fff;--ok:#047857;--okb:#ecfdf5;--warn:#b45309;--warnb:#fffbeb;--fail:#b91c1c;--failb:#fef2f2;--brand:#0f766e}}
*{{box-sizing:border-box}} body{{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
.wrap{{max-width:1200px;margin:0 auto;padding:24px 16px 80px}} h1{{margin:0 0 4px;font-size:28px}} h2{{font-size:20px;margin:32px 0 12px}}
.sub{{color:var(--muted);margin:0 0 20px}} .sum{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 18px;min-width:120px}} .tile b{{display:block;font-size:26px}}
.tile.f b{{color:var(--fail)}} .tile.w b{{color:var(--warn)}} .tile.p b{{color:var(--ok)}}
.att{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:4px 18px 12px}} .att.ok h2{{color:var(--ok)}} .att li{{margin:4px 0}}
nav ul{{columns:3 220px;padding-left:18px}} .b{{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:999px}}
.b-pass{{background:var(--okb);color:var(--ok)}} .b-warn{{background:var(--warnb);color:var(--warn)}} .b-fail{{background:var(--failb);color:var(--fail)}}
.e{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--ok);border-radius:10px;padding:12px 16px;margin:10px 0}}
.e-warn{{border-left-color:var(--warn)}} .e-fail{{border-left-color:var(--fail)}} .e header{{display:flex;gap:10px;align-items:center}}
.e h3{{margin:0;font-size:16px}} .kind{{margin-left:auto;color:var(--muted);font-size:12px}} .meta{{margin:4px 0;color:var(--muted);font-size:13px;word-break:break-all}}
.notes{{margin:6px 0;padding-left:18px;font-size:14px}} .notes .p{{color:var(--fail)}} .notes .w{{color:var(--warn)}}
.shots{{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-start}} figure{{margin:6px 0 0}} figure img{{display:block;max-height:240px;max-width:100%;border:1px solid var(--line);border-radius:6px}}
figcaption{{font-size:12px;color:var(--muted)}} table{{width:100%;border-collapse:collapse;background:var(--card)}} td{{border-top:1px solid var(--line);padding:6px 8px;font-size:14px;vertical-align:top}}
code{{font-size:12.5px}} a{{color:var(--brand)}}
.filter{{margin:8px 0 0}} .filter label{{margin-right:12px;font-size:14px}} body.only-bad .e-pass{{display:none}}
</style></head><body><div class="wrap">
<h1>Release check</h1>
<p class="sub">{when} · took {took} · a throw-away copy of Softcard with made-up accounts; no real emails or payments.</p>
<div class="sum"><div class="tile f"><b>{failed}</b>Failed</div><div class="tile w"><b>{warned}</b>To check</div><div class="tile p"><b>{passed}</b>Passed</div><div class="tile"><b>{total}</b>Pages and steps</div><div class="tile"><b>{mailcount}</b>Emails</div></div>
{attention}
<nav><h2>Sections</h2><ul>{toc}</ul>
<p class="filter"><label><input type="checkbox" onclick="document.body.classList.toggle('only-bad', this.checked)"> Show only what failed or needs a check</label></p></nav>
{body}
<section><h2>Emails the app sent</h2><table>{mails}</table></section>
</div></body></html>
"""


# ------------------------------------------------------------------ test inbox (Mailpit)

def _get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())


class Inbox:
    def __init__(self):
        self.used = set()

    def wait(self, to, subject_has, timeout=20):
        """The newest unread message to `to` whose subject contains `subject_has`."""
        query = urllib.parse.quote('to:"%s"' % to)
        end = time.time() + timeout
        while time.time() < end:
            found = _get("%s/api/v1/search?query=%s&limit=50" % (MAILPIT, query)).get("messages") or []
            for m in found:
                if m["ID"] not in self.used and subject_has.lower() in m["Subject"].lower():
                    self.used.add(m["ID"])
                    return _get("%s/api/v1/message/%s" % (MAILPIT, m["ID"]))
            time.sleep(0.5)
        raise AssertionError('No email to %s with "%s" in the subject arrived within %d seconds.' % (to, subject_has, timeout))

    @staticmethod
    def links(message):
        return re.findall(r"https?://[^\s\"'<>]+", message.get("Text") or "")

    def save_all(self, report):
        found = _get("%s/api/v1/messages?limit=500" % MAILPIT).get("messages") or []
        for n, m in enumerate(sorted(found, key=lambda m: m["Created"]), 1):
            full = _get("%s/api/v1/message/%s" % (MAILPIT, m["ID"]))
            name = "%02d-%s.html" % (n, slug_of(m["Subject"]))
            body = full.get("HTML") or "<pre>%s</pre>" % html.escape(full.get("Text") or "")
            head = ('<div style="font:14px system-ui;padding:10px 14px;background:#f1f5f9;border-bottom:1px solid #cbd5e1">'
                    '<b>To:</b> {to}<br><b>Subject:</b> {s}<br><b>Sent:</b> {t}</div>').format(
                to=html.escape(", ".join(a["Address"] for a in m["To"])), s=html.escape(m["Subject"]), t=html.escape(m["Created"]))
            (report.emails / name).write_text(head + body, encoding="utf-8")
            report.mails.append({"time": m["Created"][:19].replace("T", " "), "to": ", ".join(a["Address"] for a in m["To"]),
                                 "subject": m["Subject"], "file": name})


# ------------------------------------------------------------------ helpers

def totp(secret, ahead=0):
    """The 6-digit code an authenticator app shows for this key."""
    key = base64.b32decode(secret.replace(" ", "").upper() + "=" * (-len(secret.replace(" ", "")) % 8))
    counter = struct.pack(">Q", int(time.time() // 30) + ahead)
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 15
    return "%06d" % ((struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1000000)


def webhook(event_type, data):
    """A payment message, signed the way Paddle signs it."""
    body = json.dumps({"event_id": "evt_check_%d" % int(time.time() * 1000), "event_type": event_type, "data": data,
                       "occurred_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()
    ts = str(int(time.time()))
    sig = hmac.new(WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(SITE + "/api/paddle/webhook", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})
    with urllib.request.urlopen(req, timeout=10) as r:
        answer = json.loads(r.read())
    if answer.get("result") != "ok":
        raise AssertionError("The app answered the payment message with %s" % answer)


# ------------------------------------------------------------------ people and pages

class Person:
    """One person with their own browser: a guest, a user or an admin."""

    def __init__(self, check, name, email=""):
        self.check = check
        self.name = name
        self.email = email
        self.ctx = check.new_context(DESKTOP)
        self.page = self.ctx.new_page()
        self.watch = check.watch(self.page)

    def phone_page(self):
        """A phone with the same sign-in as this person's laptop."""
        ctx = self.check.new_context(PHONE, storage_state=self.ctx.storage_state())
        return ctx, ctx.new_page()


class Watch:
    """What went wrong on a page while it was open."""

    def __init__(self, page, origins):
        self.problems, self.warnings = [], []
        self.origins = origins
        page.on("pageerror", lambda e: self.problems.append("JavaScript error: %s" % str(e).splitlines()[0][:300]))
        page.on("console", self._console)
        page.on("response", self._response)

    def _console(self, m):
        if m.type == "error" and not m.text.startswith("Failed to load resource"):
            self.problems.append("Console error: " + m.text[:300])

    def _response(self, r):
        if r.url.startswith(self.origins) and r.status >= 400 and r.request.resource_type != "document":
            target = self.problems if r.status >= 500 or r.request.resource_type in ("script", "stylesheet", "image", "font") \
                else self.warnings
            target.append("%s %s answered %d" % (r.request.method, r.url.split("//", 1)[-1], r.status))

    def take(self):
        p, w = self.problems, self.warnings
        self.problems, self.warnings = [], []
        return p, w


class Check:
    def __init__(self, browser, report):
        self.browser = browser
        self.report = report
        self.inbox = Inbox()
        self.external = []
        self.state = {}

    # -- browsers

    def new_context(self, kind, **extra):
        ctx = self.browser.new_context(**dict(kind, **extra))
        ctx.set_default_timeout(15000)
        ctx.route(re.compile(r"^https?://"), self._route)
        return ctx

    def _route(self, route):
        url = route.request.url
        if url.startswith((SITE, ADMIN)):
            route.continue_()
        elif url.startswith("https://cdn.paddle.com/paddle/v2/paddle.js"):
            route.fulfill(content_type="text/javascript", body=PADDLE_JS)
        else:
            self.external.append(url)
            route.abort()

    def watch(self, page):
        return Watch(page, (SITE, ADMIN))

    # -- what goes in the report

    def section(self, name):
        self.report.section = name

    def shot(self, page, name, label, full=True):
        file = self.report.next_name(name) + "-" + slug_of(label) + ".png"
        try:
            page.screenshot(path=str(self.report.shots / file), full_page=full, timeout=20000)
        except Exception:                                    # very long pages: the visible part
            page.screenshot(path=str(self.report.shots / file), timeout=20000)
        return {"file": file, "label": label}

    def _look(self, page):
        """Things a person would notice: broken pictures, a page wider than the phone."""
        problems, warnings = [], []
        info = page.evaluate("""() => ({
            wide: document.documentElement.scrollWidth - window.innerWidth,
            broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.src && !i.src.startsWith('data:')).map(i => i.src).slice(0, 5),
            title: document.title,
            html: document.contentType === 'text/html'
        })""")
        if info["broken"]:
            problems.append("Pictures that don't load: " + ", ".join(s.split("//", 1)[-1] for s in info["broken"]))
        if info["wide"] > 2:
            warnings.append("The page is %d px wider than the screen (sideways scrolling)" % info["wide"])
        if info["html"] and not info["title"]:
            warnings.append("The page has no title")
        return problems, warnings

    def _open(self, page, watch, url, label, name, expect_status, check_size, settle=400):
        external_before = len(self.external)
        started = time.time()
        response = page.goto(url, wait_until="load")
        try:
            page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass
        ms = int((time.time() - started) * 1000)
        page.wait_for_timeout(settle)                        # fade-in and opening animations (not counted)
        status = response.status if response else None
        problems, warnings = watch.take()
        if expect_status and status != expect_status:
            problems.insert(0, "Expected HTTP %s, got %s" % (expect_status, status))
        if check_size:
            p, w = self._look(page)
            problems += p
            warnings += [x + " on the " + label.lower() for x in w] if label == "Phone" else [x for x in w if "wider" not in x]
        if ms > SLOW_MS:
            warnings.append("Slow on the %s: %.1f s" % (label.lower(), ms / 1000))
        for u in self.external[external_before:]:
            warnings.append("Asked for something on the internet (blocked in the check): " + u[:150])
        return status, ms, problems, warnings, self.shot(page, name, label)

    def visit(self, person, name, path, phone=True, expect_status=200, admin=False, settle=400):
        """Open a page on a laptop and on a phone, look at it, and take pictures."""
        url = path if path.startswith("http") else (ADMIN if admin else SITE) + path
        entry = {"kind": "page", "name": name, "url": url.replace(SITE, "").replace(ADMIN, "admin") or "/"}
        try:
            status, ms, problems, warnings, shot = self._open(person.page, person.watch, url, "Laptop", name,
                                                              expect_status, True, settle)
            entry.update(status=status, ms=ms, problems=problems, warnings=warnings, shots=[shot])
            if phone:
                ctx, page = person.phone_page()
                try:
                    _, ms2, p2, w2, shot2 = self._open(page, self.watch(page), url, "Phone", name, expect_status, True, settle)
                    entry["problems"] += [x for x in p2 if x not in entry["problems"]]
                    entry["warnings"] += [x for x in w2 if x not in entry["warnings"]]
                    entry["shots"].append(shot2)
                finally:
                    ctx.close()
        except Exception as exc:
            entry["problems"] = entry.get("problems", []) + ["The page could not be opened: %s" % str(exc).splitlines()[0]]
        self.report.add(**entry)
        return not entry["problems"]

    def step(self, person, name, action, shot=True, note=""):
        """Do something the way a person does it. The step fails if anything goes wrong; the check goes on."""
        person.watch.take()
        external_before = len(self.external)
        started = time.time()
        entry = {"kind": "step", "name": name, "note": note}
        try:
            result = action()
            person.page.wait_for_timeout(300)
            problems, warnings = person.watch.take()
            entry.update(problems=problems, warnings=warnings, ms=int((time.time() - started) * 1000))
            if isinstance(result, str):
                entry["note"] = (note + " · " if note else "") + result
            ok = True
        except Exception as exc:
            problems, warnings = person.watch.take()
            first = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
            entry.update(problems=["Didn't work: " + first[:400]] + problems, warnings=warnings,
                         ms=int((time.time() - started) * 1000))
            traceback.print_exc()
            ok = False
            shot = True
        for u in self.external[external_before:]:
            entry["warnings"].append("Asked for something on the internet (blocked in the check): " + u[:150])
        try:
            entry["url"] = person.page.url.replace(SITE, "").replace(ADMIN, "admin")
            if shot:
                entry["shots"] = [self.shot(person.page, name, "After this step")]
        except Exception:
            pass
        self.report.add(**entry)
        return ok

    def skip(self, name, why):
        self.report.add(kind="step", name=name, warnings=["Not checked: " + why])
