"""Browser tests: the editor, the checkout and emails to all users, used as people use them.

They need the same empty database as test_app.py, and a browser:
    python -m pip install -r tests/requirements.txt
    python -m playwright install chromium
    BROWSER_TESTS=1 TEST_DATABASE_URL=postgresql://... python -m unittest discover -s tests -p "test_browser.py" -v
Without BROWSER_TESTS=1 they are skipped.

Nothing leaves the computer: the app runs here, Paddle's script is replaced by
a stand-in (PADDLE_JS), and a test fails if a page asks for anything else on
the internet, reports a JavaScript error or is stopped by the security policy.
When a test fails, a picture of the page is saved in BROWSER_SHOTS (if set).
"""

import datetime
import hashlib
import hmac
import io
import json
import os
import re
import socket
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image
from werkzeug.serving import WSGIRequestHandler, make_server

import test_app as base
from softcard import paddle

ENABLED = os.environ.get("BROWSER_TESTS") == "1"
if ENABLED:
    from playwright.sync_api import expect, sync_playwright

PASSWORD = "correct horse battery"
TXN, SUB = "txn_01h0j589qt1nee24210teqtz57", "sub_01h0j589qt1nee24210teqtz57"
PADDLE_JS = """
window.fake = {environment: null, options: null, opened: []};
window.Paddle = {
  Environment: {set: function (e) { fake.environment = e; }},
  Initialize: function (o) { fake.options = o; },
  Checkout: {open: function (o) { fake.opened.push(o); }, close: function () {}}
};
"""


def picture(size, color, fmt):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, fmt)
    return out.getvalue()


PHOTO = {"name": "me.jpg", "mimeType": "image/jpeg", "buffer": picture((900, 700), (30, 120, 90), "JPEG")}
LOGO = {"name": "logo.png", "mimeType": "image/png", "buffer": picture((600, 200), (190, 18, 60), "PNG")}


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args):
        pass


@unittest.skipUnless(ENABLED, "set BROWSER_TESTS=1 to run the browser tests")
class BrowserTestCase(base.HttpTestCase):
    CONFIG = {"PADDLE_CLIENT_TOKEN": "test_token", "PADDLE_PRICE_MONTHLY": "pri_month", "PADDLE_PRICE_YEARLY": "pri_year",
              "PADDLE_SPONSOR": "pri_sponsor", "SPONSOR_PRICE": "$10", "SPONSOR_DURATION": "5 Months",
              "PADDLE_WEBHOOK_SECRET": base.WEBHOOK_SECRET, "PADDLE_API_KEY": "pdl_sdbx_key", "PADDLE_ENV": "sandbox"}

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        super().setUp()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.url, self.admin_url = "http://127.0.0.1:%d" % port, "http://admin.localhost:%d" % port
        self.app = self.make_app(PUBLIC_BASE_URL=self.url, ADMIN_HOST="admin.localhost", **self.CONFIG)
        self.client = self.app.test_client()
        server = make_server("127.0.0.1", port, self.app, threaded=True, request_handler=QuietHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 10)
        self.addCleanup(server.shutdown)

        self.paddle_blocked = False
        self.problems = []
        self.context = self.browser.new_context(base_url=self.url, viewport={"width": 1280, "height": 900})
        self.context.route(re.compile("^https?://"), self.route)
        self.context.set_default_timeout(15_000)
        expect.set_options(timeout=15_000)
        self.page = self.context.new_page()
        self.watch(self.page)

    def tearDown(self):
        try:
            shots = os.environ.get("BROWSER_SHOTS")
            if shots and (self.problems or self.failing()):
                Path(shots).mkdir(parents=True, exist_ok=True)
                self.page.screenshot(path=str(Path(shots) / (self._testMethodName + ".png")), full_page=True)
        finally:
            self.context.close()
            super().tearDown()
        self.assertEqual(self.problems, [])

    def failing(self):
        result = self._outcome.result
        return any(test is self for test, _ in result.failures + result.errors)

    def watch(self, page):
        page.on("pageerror", lambda e: self.problems.append("JavaScript error: %s" % e))
        page.on("console", lambda m: m.type == "error" and self.problems.append("console: " + m.text))

    def route(self, route):
        url = route.request.url
        if url.startswith((self.url + "/", self.admin_url + "/")):
            route.continue_()
        elif url == "https://cdn.paddle.com/paddle/v2/paddle.js":
            if self.paddle_blocked:
                route.abort("blockedbyclient")
            else:
                route.fulfill(content_type="text/javascript", body=PADDLE_JS)
        else:
            self.problems.append("asked for " + url)
            route.abort()

    def log_in(self, plan="free"):
        """An account, logged in through the login form."""
        self.assertEqual(self.register().status_code, 201)
        self.set_plan("ada@example.com", plan)
        self.page.goto("/login")
        self.page.fill("#email", "ada@example.com")
        self.page.fill("#password", PASSWORD)
        self.page.click("#login-form [type=submit]")
        self.page.wait_for_url("**/dashboard")

    def assert_loaded(self, selector):
        """The picture is visible and really has been loaded."""
        expect(self.page.locator(selector)).to_be_visible()
        self.page.wait_for_function("s => { const i = document.querySelector(s); return i.complete && i.naturalWidth > 0; }",
                                    arg=selector)


class EditorTests(BrowserTestCase):
    def field(self, name):
        return self.page.locator('[data-field="%s"]' % name)

    def save(self):
        self.page.click("#save-btn")
        expect(self.page.locator("#save-status")).to_have_text("All changes saved")

    def test_new_profile(self):
        page = self.page
        self.log_in()
        page.goto("/dashboard/new")
        page.click("#save-btn")                              # the name is missing
        expect(page.get_by_text("Your full name is required.")).to_be_visible()
        self.field("name").fill("Ada Lovelace")
        self.field("title").fill("Analyst")
        page.set_input_files("#photo-input", PHOTO)
        self.assert_loaded("#photo-img")
        page.click("#save-btn")
        expect(page.locator("#qr-dialog-title")).to_have_text("Your profile is live")
        slug = page.locator(".pcard").get_attribute("data-slug")
        page.goto("/p/" + slug)                              # what a visitor sees
        expect(page.locator("h1")).to_have_text("Ada Lovelace")
        self.assert_loaded(".p-avatar img")
        expect(page.locator("#save-btn")).to_be_visible()

    def test_edit_premium_profile(self):
        page = self.page
        self.log_in("premium")
        slug = self.create_profile(self.logged_in_client()).json["slug"]
        page.goto("/dashboard/p/" + slug)
        before = page.locator('[data-list="experience"] > *').count()

        self.field("title").fill("Countess")
        expect(page.locator("#save-status")).to_have_text("Unsaved changes")
        page.fill("#skills-input", "Poetry")
        page.press("#skills-input", "Enter")
        page.click('[data-add="experience"]')
        job = page.locator('[data-list="experience"] > *').last
        job.locator('[data-key="title"]').fill("Translator")
        job.locator('[data-key="company"]').fill("Taylor's Memoirs")
        job.locator('[data-move="-1"]').click()
        page.set_input_files("#logo-input", LOGO)
        self.assert_loaded("#logo-img")
        page.locator('[data-design][value="terminal"]').check(force=True)
        page.locator('[data-profession][value="legal"]').check(force=True)
        expect(page.locator(".swatch.is-suggested")).to_have_count(3)    # themes that suit it
        expect(page.locator('[data-theme="burgundy"] .swatch-tip')).to_be_visible()
        page.locator('[data-accent][value="burgundy"]').check(force=True)
        page.locator("#photo-remove").click()
        self.save()

        page.reload()                                        # everything was kept
        expect(self.field("title")).to_have_value("Countess")
        expect(page.locator("#skills-box .tag", has_text="Poetry")).to_have_count(1)
        jobs = page.locator('[data-list="experience"] > *')
        expect(jobs).to_have_count(before + 1)
        expect(jobs.nth(before - 1).locator('[data-key="title"]')).to_have_value("Translator")
        expect(page.locator('[data-design][value="terminal"]')).to_be_checked()
        expect(page.locator('[data-profession][value="legal"]')).to_be_checked()
        expect(page.locator('[data-accent][value="burgundy"]')).to_be_checked()
        expect(page.locator("#photo-img")).to_be_hidden()

        page.goto("/p/" + slug)
        expect(page.locator(".design-terminal.accent-burgundy").first).to_be_visible()
        self.assert_loaded(".p-org-logo")                    # beside the company name on this design
        expect(page.locator(".p-art svg")).to_be_attached()
        for text in ("Countess", "Translator", "Poetry"):
            expect(page.get_by_text(text).first).to_be_visible()

    def logged_in_client(self):
        """The account of the browser, for preparing things without clicking."""
        client = self.app.test_client()
        self.assertEqual(client.post("/api/auth/login", json={"email": "ada@example.com", "password": PASSWORD}).status_code, 200)
        return client

    def test_mistake_keeps_the_text(self):
        page = self.page
        self.log_in()
        slug = self.create_profile(self.logged_in_client()).json["slug"]
        page.goto("/dashboard/p/" + slug)
        self.field("title").fill("Countess")
        self.field("email").fill("not an address")
        page.click("#save-btn")
        expect(page.locator("#form-error")).to_be_visible()
        expect(self.field("email")).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#e-email")).to_be_visible()
        expect(self.field("title")).to_have_value("Countess")
        self.assertEqual([p for p in self.problems if "400" not in p], [])     # the browser reports the refused request
        self.problems.clear()
        self.field("email").fill("countess@example.com")
        self.save()


class CheckoutTests(BrowserTestCase):
    def step(self, name):
        for other in ("pay", "wait", "done", "late"):
            panel = self.page.locator('[data-step="%s"]' % other)
            (expect(panel).to_be_visible if other == name else expect(panel).to_be_hidden)()

    def pay(self):
        """Press the button, and finish the payment in the stand-in for Paddle's window. Returns what it was opened with."""
        self.step("pay")
        self.page.click("#checkout-pay")
        self.assertEqual(self.page.evaluate("[fake.environment, fake.options.token]"), ["sandbox", "test_token"])
        opened = self.page.evaluate("fake.opened")
        self.assertEqual(len(opened), 1)
        self.page.evaluate("t => fake.options.eventCallback({name: 'checkout.completed', data: {transaction_id: t}})", TXN)
        self.step("wait")
        return opened[0]

    def webhook(self, event_type, data):
        body = json.dumps({"event_id": "evt_browser", "event_type": event_type, "data": data,
                           "occurred_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(base.WEBHOOK_SECRET.encode(), ts.encode() + b":" + body, hashlib.sha256).hexdigest()
        r = self.client.post("/api/paddle/webhook", data=body, content_type="application/json",
                             headers={"Paddle-Signature": "ts=%s;h1=%s" % (ts, sig)})
        self.assertEqual(r.json, {"ok": True, "result": "ok"})

    @staticmethod
    def subscription(user_id):
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5))      # not older than the account
        return {"id": SUB, "status": "trialing", "customer_id": "ctm_01", "custom_data": {"user_id": user_id},
                "items": [{"price": {"id": "pri_year", "billing_cycle": {"interval": "year", "frequency": 1}}}],
                "current_billing_period": {"ends_at": "2099-01-06T10:00:00Z"}, "scheduled_change": None,
                "created_at": now, "updated_at": now}

    def test_premium(self):
        page = self.page
        self.log_in()
        page.goto("/account")
        page.locator('a[href="/checkout?plan=year"]').first.click()
        opened = self.pay()
        self.assertEqual(opened["items"], [{"priceId": "pri_year", "quantity": 1}])
        self.assertEqual(opened["customer"]["email"], "ada@example.com")
        page.reload()                                        # never offers to pay a second time
        self.step("wait")
        self.webhook("subscription.created", self.subscription(opened["customData"]["user_id"]))
        self.step("done")
        page.goto("/checkout?plan=year")
        expect(page.get_by_text("You already have Premium")).to_be_visible()

    def test_premium_without_the_webhook(self):
        """The page must not wait forever: the server asks Paddle."""
        self.log_in()
        self.page.goto("/checkout?plan=year")
        user_id = self.page.evaluate("JSON.parse(document.getElementById('checkout-data').textContent).open.customData.user_id")
        answers = {"/subscriptions/" + SUB: self.subscription(user_id),
                   "/transactions/" + TXN: {"id": TXN, "status": "completed", "subscription_id": SUB,
                                            "custom_data": {"user_id": user_id},
                                            "items": [{"price": {"id": "pri_year"}, "quantity": 1}]}}
        with mock.patch.object(paddle, "_request", side_effect=lambda env, key, method, path, body=None: {"data": answers[path]}):
            self.pay()
            self.step("done")

    def test_paddle_blocked(self):
        self.log_in()
        self.paddle_blocked = True
        self.page.goto("/checkout?plan=month")
        expect(self.page.locator("#checkout-blocked")).to_be_visible()
        expect(self.page.locator("#checkout-pay")).to_be_hidden()
        self.assertEqual([p for p in self.problems if "ERR_BLOCKED_BY_CLIENT" not in p], [])
        self.problems.clear()

    def test_sponsor(self):
        page = self.page
        page.goto("/sponsor")
        page.fill("#sp-name", "Acme Ltd")
        page.fill("#sp-website", "acme.example")
        page.set_input_files("#sp-logo-input", LOGO)
        self.assert_loaded("#sp-logo-img")
        page.check("#sp-accept")
        page.click("#sp-submit")
        page.wait_for_url("**/checkout?sponsor=*")
        opened = self.pay()
        self.assertEqual(opened["items"], [{"priceId": "pri_sponsor", "quantity": 1}])
        self.webhook("transaction.completed", {"id": TXN, "status": "completed", "custom_data": opened["customData"],
                                               "items": [{"price": {"id": "pri_sponsor"}, "quantity": 1}]})
        self.step("done")
        page.goto("/")
        page.locator("#sponsors").scroll_into_view_if_needed()
        self.assert_loaded('#sponsors img[alt*="Acme"]')


class MailingTests(BrowserTestCase):
    def test_write_and_send(self):
        from werkzeug.security import generate_password_hash
        from softcard import mailings, repo
        page = self.page
        repo.create_admin(self.app.extensions["softcard.db"], "boss@example.com", generate_password_hash("first admin password"), "manager")
        self.log_in()
        page.goto("/account")
        page.check("#news")
        expect(page.get_by_text("We'll email you about new features")).to_be_visible()

        page.goto(self.admin_url + "/login")
        page.fill("[name=email]", "boss@example.com")
        page.fill("[name=password]", "first admin password")
        page.click("[type=submit]")
        page.goto(self.admin_url + "/emails")
        page.check('[name=kind][value="news"]')
        page.fill("#m-subject", "New: wallet cards")
        page.get_by_role("button", name="Start writing").click()

        body, email = page.locator("#m-body"), page.frame_locator("#mailing-view")
        body.fill("Hello everybody")
        body.evaluate("b => b.setSelectionRange(0, 5)")
        page.click('[data-tool="bold"]')
        self.assertEqual(body.input_value(), "**Hello** everybody")
        expect(email.locator("strong", has_text="Hello")).to_be_visible()
        expect(email.locator("h1")).to_have_text("New: wallet cards")
        self.assertEqual(email.locator("h1").evaluate("h => getComputedStyle(h).color"), "rgb(11, 61, 58)")    # styles are allowed
        with self.context.expect_page() as opened:
            email.get_by_role("link", name="Stop these emails").click()
        opened.value.close()
        # Playwright's own listeners are stopped by the sandbox of the frame. Chrome without Playwright reports nothing.
        self.problems = [p for p in self.problems if not ("Blocked script execution" in p and "/view'" in p)]
        page.reload()                                        # not saved, but kept in the browser
        page.click("#backup-use")
        page.get_by_role("button", name="Send me a test").click()
        expect(page.locator(".flash-stack")).to_contain_text("Draft saved")
        self.assertEqual(self.outbox[-1]["Subject"], "[Test] New: wallet cards")
        page.get_by_role("button", name="Next: check and send").click()
        expect(page.locator("dl")).to_contain_text("1 person")
        page.on("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Send to 1 person").click()
        expect(page.locator(".mailing-done")).to_have_text("0 of 1 sent")
        with self.app.app_context():
            self.assertEqual([mailings.send_next(), mailings.send_next()], ["sent", "nothing"])
        page.reload()
        expect(page.locator(".mailing-done")).to_have_text("1 of 1 sent")

        page.goto(self.outbox[-1]["List-Unsubscribe"].strip("<>"))
        page.get_by_role("button", name="Stop these emails").click()
        expect(page.locator("h1")).to_have_text("You're unsubscribed")
        page.goto("/account")
        expect(page.locator("#news")).not_to_be_checked()


class InvitationFormTests(BrowserTestCase):
    def test_every_type_saves_from_the_form(self):
        """Each type's form has different fields; the form must still send them all (Business has no first line)."""
        page = self.page
        self.log_in("premium")
        day = (datetime.date.today() + datetime.timedelta(days=20)).isoformat()
        cases = [("wedding", "", {"#f-name_0": "Sara", "#f-name_1": "Imran"}), ("birthday", "", {"#f-name": "Ayesha"}),
                 ("house_party", "", {"#f-host": "Sara"}),
                 ("business", "?occasion=opening", {"#f-company": "Nova Coffee", "#f-title": "Opening of our shop"}),
                 ("business", "?occasion=visit", {"#f-company": "Nova Coffee", "#f-title": "Coffee at our office"})]
        for kind, query, fields in cases:
            with self.subTest(kind=kind + query):
                page.goto("/dashboard/invitations/new/" + kind + query)
                for selector, value in fields.items():
                    page.fill(selector, value)
                page.fill("#f-starts", day)                  # the shared date-and-time field
                page.select_option("#f-starts-time", "18:30")
                expect(page.locator('[name="starts"]')).to_have_value(day + "T18:30")
                expect(page.locator("#s-starts")).not_to_be_empty()     # the moment in words
                page.click("#invite-save")
                page.wait_for_url("**/dashboard/invitations/*?created=1")
        page.goto(page.url.split("?")[0] + "/edit")          # and a change to the last one
        expect(page.locator("#f-starts-time")).to_have_value("18:30")
        page.fill("#f-message", "See you there")
        page.fill("#f-closes", day)                          # a date alone gets the field's own time
        expect(page.locator('[name="closes"]')).to_have_value(day + "T23:45")
        page.click('[data-dt-clear][aria-label="Clear: Reply by"]')
        expect(page.locator('[name="closes"]')).to_have_value("")
        page.click("#invite-save")
        page.wait_for_url("**?saved=1")

    def test_event_form_uses_the_same_date_field(self):
        page = self.page
        self.log_in()
        day = (datetime.date.today() + datetime.timedelta(days=9)).isoformat()
        page.goto("/dashboard/events/new")
        page.fill("#f-title", "Team dinner")
        page.click("#event-save")                            # no date yet
        expect(page.locator("#e-starts")).to_have_text("The start is required.")
        page.fill("#f-starts", day)
        page.select_option("#f-starts-time", "19:15")
        page.click("#event-save")
        page.wait_for_url("**/dashboard/events?created=*")


if __name__ == "__main__":
    unittest.main()
