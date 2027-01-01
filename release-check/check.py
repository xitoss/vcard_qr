"""Softcard release check: uses a throw-away copy of the app like real people do,
page by page, and writes a report with pictures. Started by run.cmd / run.sh.

The people:
  Guest     someone who isn't signed in: the public pages, and a visitor who
            shares details, joins an event, replies to an invitation, applies for a job
  Basic     a new account on the free plan: signs up with the emailed code and
            uses every feature until the free credits run out
  Premium   the same account after a (pretend) payment from Paddle
  Second    another new account: forgot password, set a new one, sign in
  Admin     the admin panel: every page, and approving the first job

Every page is opened on a laptop and on a phone. A step that fails is reported
and the check carries on; later steps that need it are skipped.
"""

import datetime
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, "/src")
sys.path.insert(0, str(Path(__file__).parent))

from playwright.sync_api import expect, sync_playwright  # noqa: E402

from harness import ADMIN, PASSWORD, SITE, Check, Person, Report, totp, webhook  # noqa: E402

ONLY = set(filter(None, os.environ.get("ONLY", "").split(",")))
DAY = (datetime.date.today() + datetime.timedelta(days=20)).isoformat()


def db():
    from softcard.db import Database
    if not hasattr(db, "conn"):
        db.conn = Database(os.environ["DATABASE_URL"], min_size=1, max_size=2)
    return db.conn


# ------------------------------------------------------------------ guest

def public_pages(c):
    c.section("Public pages")
    g = c.state["guest"]
    for name, path in [("Home", "/"), ("Find jobs", "/jobs"), ("Articles", "/articles"),
                       ("Static QR codes", "/qr"), ("Sponsor", "/sponsor"), ("Privacy Policy", "/privacy"),
                       ("Terms", "/terms"), ("Refunds", "/refunds"), ("Log in", "/login"), ("Sign up", "/register"),
                       ("Forgot password", "/forgot-password"), ("Sample Animated Profile", "/sample"),
                       ("Sample Animated Profile, plain view", "/sample?view=plain")]:
        c.visit(g, name, path)
    c.visit(g, "A page that doesn't exist", "/this-page-does-not-exist", expect_status=404)
    for name, path in [("robots.txt", "/robots.txt"), ("Sitemap", "/sitemap.xml"), ("Jobs sitemap", "/sitemap-jobs.xml")]:
        c.visit(g, name, path, phone=False)

    c.section("Static QR codes")
    g.page.goto(SITE + "/qr")
    links = []
    for href in g.page.eval_on_selector_all("a[href^='/qr/']", "a => a.map(x => x.getAttribute('href'))"):
        if href not in links:
            links.append(href)
    for href in links[:12]:
        c.visit(g, "QR code: " + href.rsplit("/", 1)[-1].replace("-", " "), href)
    if not links:
        c.skip("QR code pages", "no links to /qr/... on the Static QR page")

    g.page.goto(SITE + "/articles")
    article = g.page.eval_on_selector_all("a[href^='/articles/']", "a => a.map(x => x.getAttribute('href'))")
    if article:
        c.section("Public pages")
        c.visit(g, "An article", article[0])


# ------------------------------------------------------------------ accounts

def sign_up(c, person):
    page = person.page

    def form():
        page.goto(SITE + "/register")
        page.fill("#email", person.email)
        page.fill("#password", PASSWORD)
        page.check("#accept_terms")
        page.click("#register-form [type=submit]")
        page.wait_for_url("**/verify-email**")
    if not c.step(person, "Sign up with email and password", form):
        return False

    def code():
        mail = c.inbox.wait(person.email, "verification code")
        found = re.search(r"\b(\d{6})\b", mail["Subject"])
        page.fill("#code", found.group(1))
        page.click("#verify-form [type=submit]")
        page.wait_for_url(re.compile(r".*/(dashboard|welcome|onboarding).*"))
        return "code %s from the email" % found.group(1)
    return c.step(person, "Type the 6-digit code from the email", code)


def put(page, selector, value):
    """Fill a field, whether it is a text box or a list to choose from."""
    if page.locator(selector).evaluate("e => e.tagName") == "SELECT":
        page.select_option(selector, value)
    else:
        page.fill(selector, value)


def log_out(person):
    """The "Log out" button in the account menu."""
    page = person.page
    page.wait_for_load_state("load")
    for attempt in range(3):                                 # a page that is still reloading misses the click
        page.locator("[data-logout]").first.evaluate("b => b.click()")
        try:
            page.wait_for_function("() => !document.querySelector('[data-logout]')", timeout=5000)
            return
        except Exception:
            if attempt == 2:
                raise AssertionError("Clicking Log out didn't log out")


def log_in(person, page_after="**/dashboard**"):
    page = person.page
    page.goto(SITE + "/login")
    page.fill("#email", person.email)
    page.fill("#password", PASSWORD)
    page.click("#login-form [type=submit]")
    page.wait_for_url(page_after)


def user_id(email):
    return db().one("SELECT id FROM users WHERE email = %s", (email,))["id"]


# ------------------------------------------------------------------ Basic: profiles

def profiles(c):
    c.section("Profiles")
    u = c.state["basic"]
    page = u.page
    c.visit(u, "Dashboard (empty)", "/dashboard")
    c.visit(u, "Profiles (empty)", "/dashboard/profiles")
    c.visit(u, "Animated Profile (Basic: asks for Premium)", "/dashboard/animated-profile")

    def create():
        page.goto(SITE + "/dashboard/new")
        page.click("#save-btn")
        expect(page.get_by_text("Your full name is required.")).to_be_visible()
        for key, value in [("name", "Your Name"), ("title", "Sales manager"), ("org", "Your Company Name"),
                           ("email", "hello@example.com"), ("phone", "+880 1711-000000")]:
            field = page.locator('[data-field="%s"]' % key)
            if field.count():
                field.first.fill(value)
        page.click("#save-btn")
        expect(page.locator("#qr-dialog-title")).to_have_text("Your profile is live")
    if not c.step(u, "Create a profile (the name is required first)", create):
        return
    slug = db().one("SELECT slug FROM profiles WHERE user_id = %s ORDER BY id DESC LIMIT 1", (user_id(u.email),))["slug"]
    c.state["profile"] = slug

    for name, path in [("Profiles", "/dashboard/profiles"), ("Profile editor", "/dashboard/p/%s" % slug),
                       ("Share: QR, card, signature", "/dashboard/p/%s/share" % slug),
                       ("Visiting card", "/dashboard/p/%s/card" % slug), ("QR code", "/dashboard/p/%s/qr" % slug),
                       ("Statistics", "/dashboard/p/%s/stats" % slug),
                       ("Preview of a Premium design", "/dashboard/p/%s/preview?design=split" % slug)]:
        c.visit(u, name, path)

    g = c.state["guest"]
    c.visit(g, "The public profile", "/p/%s" % slug)

    def contact_file():
        r = g.ctx.request.get(SITE + "/p/%s/contact.vcf" % slug)
        assert r.status == 200, "HTTP %d" % r.status
        assert b"BEGIN:VCARD" in r.body(), "not a contact file"
        return "contact.vcf downloaded"
    c.step(g, "Save the contact (contact.vcf)", contact_file, shot=False)

    def switch_on():
        page.goto(SITE + "/dashboard/contacts")
        box = page.locator('[data-share-back="%s"]' % slug)
        box.check()
        page.wait_for_timeout(800)
        page.reload()
        expect(page.locator('[data-share-back="%s"]' % slug)).to_be_checked()
    c.step(u, 'Switch on the "Share your details" button', switch_on)

    def share_back():
        g.page.goto(SITE + "/p/%s" % slug)
        g.page.wait_for_timeout(2500)                        # people take a moment; robots don't
        g.page.click("#back-btn")
        g.page.fill("#back-form [name=name]", "Your Name")
        g.page.fill("#back-form [name=phone]", "+880 1812-345678")
        g.page.fill("#back-form [name=email]", "visitor@softcard.test")
        g.page.click("#back-send")
        g.page.wait_for_timeout(800)
        expect(g.page.locator("#back-error")).to_be_hidden()
        c.inbox.wait(u.email, "shared their details")
        return "the owner got the email"
    c.step(g, "A visitor shares their details back", share_back)
    c.visit(u, "Contacts", "/dashboard/contacts")
    c.visit(u, "Dashboard (with a profile)", "/dashboard")


# ------------------------------------------------------------------ Basic: events, jobs, invitations

def events(c):
    c.section("Events")
    u = c.state["basic"]
    page = u.page
    c.visit(u, "Events (empty)", "/dashboard/events")

    def create():
        page.goto(SITE + "/dashboard/events/new")
        page.fill("#f-title", "Team dinner")
        page.click("#event-save")
        expect(page.locator("#e-starts")).to_have_text("The start is required.")
        page.fill("#f-starts", DAY)
        page.select_option("#f-starts-time", "19:00")
        page.fill("#f-venue", "Your Company Name office")
        page.click("#event-save")
        page.wait_for_url("**/dashboard/events?created=*")
    if not c.step(u, "Create an event (uses 1 credit)", create):
        return
    slug = db().one("SELECT slug FROM events WHERE user_id = %s ORDER BY id DESC LIMIT 1", (user_id(u.email),))["slug"]
    c.state["event"] = slug
    for name, path in [("Events", "/dashboard/events"), ("The event", "/dashboard/events/%s" % slug),
                       ("Change the event", "/dashboard/events/%s/edit" % slug)]:
        c.visit(u, name, path)
    g = c.state["guest"]
    c.visit(g, "The public event page", "/e/%s" % slug)

    def join():
        g.page.goto(SITE + "/e/%s" % slug)
        g.page.fill("#f-name", "Your Name")
        g.page.fill("#f-email", "guest@softcard.test")
        if g.page.locator("#f-phone").count():
            g.page.fill("#f-phone", "+880 1812-345678")
        g.page.wait_for_timeout(2500)
        g.page.click("#join-send")
        expect(g.page.locator("#join-done")).to_be_visible()
        mail = c.inbox.wait("guest@softcard.test", "on the list")
        c.state["event_pass"] = next((l for l in c.inbox.links(mail) if "/e/pass" in l), "")
        return "the guest got the email with their event card"
    if c.step(g, "A guest joins the event", join) and c.state.get("event_pass"):
        c.visit(g, "The guest's event card", c.state["event_pass"])
    c.visit(u, "The event with a guest", "/dashboard/events/%s" % slug)


def jobs(c):
    c.section("Jobs")
    u = c.state["basic"]
    page = u.page
    c.visit(u, "Jobs (empty)", "/dashboard/jobs")

    def create():
        page.goto(SITE + "/dashboard/jobs/new")
        put(page, "#f-title", "Office assistant")
        put(page, "#f-city", "Dhaka")
        put(page, "#f-country", "BD")
        put(page, "#f-salary_min", "25000")
        put(page, "#f-salary_max", "35000")
        put(page, "#f-experience", "1")
        put(page, "#f-education", "bachelor")
        put(page, "#f-duties", "Help the team with daily office work.\n- Answer phone calls\n- Keep files in order")
        put(page, "#f-requirements", "- Good spoken English\n- Can use Word and Excel")
        page.fill("#f-apply_until", DAY)
        page.select_option("#f-apply_until-time", "18:00")
        put(page, "#f-company", "Your Company Name")
        put(page, "#f-contact_name", "Your Name")
        put(page, "#f-contact_phone", "+880 1711-000000")
        page.click('[data-publish="1"]')
        page.wait_for_url("**/dashboard/jobs?created=*")
    if not c.step(u, "Post a job (uses 1 credit)", create):
        return
    number = db().one("SELECT number FROM job_posts WHERE user_id = %s ORDER BY id DESC LIMIT 1",
                      (user_id(u.email),))["number"]
    c.state["job"] = number
    for name, path in [("Jobs", "/dashboard/jobs"), ("The job", "/dashboard/jobs/%d" % number),
                       ("Change the job", "/dashboard/jobs/%d/edit" % number)]:
        c.visit(u, name, path)
    g = c.state["guest"]
    c.visit(g, "The public job page", "/j/%d" % number)

    def apply():
        p = g.page
        p.goto(SITE + "/j/%d" % number)
        p.fill("#a-name", "Your Name")
        p.fill("#a-email", "applicant@softcard.test")
        p.fill("#a-phone", "+880 1812-345678")
        p.fill("#a-city", "Dhaka")
        p.fill("#a-experience", "3")
        if p.locator("#a-education").count():
            p.select_option("#a-education", "bachelor")
        p.check("#a-agree")
        p.wait_for_timeout(3500)                             # people take a moment; robots don't
        p.click("#apply-next")
        p.click("#apply-send")
        expect(p.locator("#apply-wait")).to_be_visible()
        return "waiting for the email confirmation"
    if not c.step(g, "Apply for the job", apply):
        return

    def confirm():
        mail = c.inbox.wait("applicant@softcard.test", "Confirm your application")
        link = next(l for l in c.inbox.links(mail) if "/track/" in l)
        c.state["track"] = link
        g.page.goto(link)
        g.page.click("#confirm-btn")
        g.page.wait_for_load_state("load")
        return "confirmed with the link in the email"
    if c.step(g, "Confirm the application from the email", confirm):
        c.visit(g, "The applicant's tracking page", c.state["track"])
    c.visit(u, "Applicants", "/dashboard/jobs/%d/applicants" % number)
    c.visit(u, "One applicant", "/dashboard/jobs/%d/applicants/1" % number)


def invitation(c, person, kind, fields, query="", label=None):
    page = person.page

    def create():
        page.goto(SITE + "/dashboard/invitations/new/" + kind + query)
        for selector, value in fields.items():
            page.fill(selector, value)
        page.fill("#f-starts", DAY)
        page.select_option("#f-starts-time", "18:30")
        page.click("#invite-save")
        page.wait_for_url("**/dashboard/invitations/*?created=1")
        return None
    name = label or kind.replace("_", " ")
    if not c.step(person, "Create a %s invitation" % name, create):
        return None
    slug = page.url.split("/dashboard/invitations/", 1)[1].split("?")[0]
    c.visit(person, "The %s invitation" % name, "/dashboard/invitations/%s" % slug)
    c.visit(c.state["guest"], "The public %s invitation" % name, "/i/%s" % slug, settle=3000)
    return slug


def invitations(c):
    c.section("Invitations")
    u = c.state["basic"]
    c.visit(u, "Invitations (empty)", "/dashboard/invitations")
    c.visit(u, "Choose the type", "/dashboard/invitations/new")
    slug = invitation(c, u, "wedding", {"#f-name_0": "Bride Name", "#f-name_1": "Groom Name"})
    if not slug:
        return
    c.visit(u, "Change the wedding invitation", "/dashboard/invitations/%s/edit" % slug)
    g = c.state["guest"]

    def reply():
        g.page.goto(SITE + "/i/%s" % slug)
        g.page.click("#join-button")
        g.page.fill("#r-name", "Your Name")
        g.page.wait_for_timeout(2500)
        g.page.click("#reply-send")
        expect(g.page.locator("#reply-done")).to_be_visible()
        return None
    c.step(g, "A guest replies to the invitation", reply)
    c.visit(u, "The invitation with a reply", "/dashboard/invitations/%s" % slug)


def out_of_credits(c):
    c.section("Credits")
    u = c.state["basic"]
    c.visit(u, "Credits", "/account/credits")

    def none_left():
        u.page.goto(SITE + "/dashboard/invitations/new/birthday")
        text = u.page.locator("body").inner_text()
        assert "credit" in text.lower(), "the page doesn't mention credits"
        return "the 3 free credits are used: event, job, invitation"
    c.step(u, "A new invitation with no credits left", none_left)


# ------------------------------------------------------------------ account and two-step sign-in

def account(c):
    c.section("Account")
    u = c.state["basic"]
    page = u.page
    c.visit(u, "Account", "/account")

    def switch_on():
        page.goto(SITE + "/account#two-factor")
        page.click('[data-two-factor="start"]')
        page.fill("#tf_password", PASSWORD)
        page.click("#tf-proof-submit")
        expect(page.locator("#tf-secret")).not_to_be_empty()
        secret = page.locator("#tf-secret").inner_text().strip()
        c.state["secret"] = secret
        c.state["code_step"] = int(time.time() // 30)
        page.fill("#tf_first_code", totp(secret))
        page.locator("#tf-scan [type=submit]").click()
        expect(page.locator("#tf-codes")).to_be_visible()
        return "the code was worked out from the key, as an authenticator app does"
    if not c.step(u, "Switch on two-step sign-in", switch_on):
        return
    page.click("#tf-done")
    c.inbox.wait(u.email, "Two-step sign-in")

    def again():
        log_out(u)
        log_in(u, "**/login/two-factor**")
        while int(time.time() // 30) <= c.state["code_step"]:     # each code works only once: wait for the next one
            time.sleep(1)
        code = totp(c.state["secret"])
        page.fill("#code", code)
        page.click("#two-factor-form [type=submit]")
        page.wait_for_url("**/dashboard**")
        return None
    c.step(u, "Log out, and log in again with the 6-digit code", again,
           note="waits for a new code: each one works only once")


def second_account(c):
    c.section("Forgot password")
    s = c.state["second"]
    if not sign_up(c, s):
        return
    page = s.page

    def forgot():
        log_out(s)
        page.goto(SITE + "/forgot-password")
        page.fill("#email", s.email)
        page.click("#forgot-form [type=submit]")
        expect(page.locator("#forgot-done")).to_be_visible()
        mail = c.inbox.wait(s.email, "Reset your")
        link = next(l for l in c.inbox.links(mail) if "reset-password" in l)
        page.goto(link)
        page.fill("#password", PASSWORD + " again")
        page.click("#reset-form [type=submit]")
        page.wait_for_url(re.compile(r".*/(dashboard|login).*"))
        return None
    if c.step(s, "Forgot password: the email link, then a new password", forgot):
        def new_login():
            if "/dashboard" in page.url:
                log_out(s)
            page.goto(SITE + "/login")
            page.fill("#email", s.email)
            page.fill("#password", PASSWORD + " again")
            page.click("#login-form [type=submit]")
            page.wait_for_url("**/dashboard**")
        c.step(s, "Log in with the new password", new_login)


# ------------------------------------------------------------------ Premium

def premium(c):
    c.section("Premium")
    u = c.state["basic"]
    c.visit(u, "Checkout (Premium yearly)", "/checkout?plan=year")

    def pay():
        uid = user_id(u.email)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5))
        webhook("subscription.created", {
            "id": "sub_01check000000000000000000", "status": "active", "customer_id": "ctm_01check",
            "custom_data": {"user_id": uid},
            "items": [{"price": {"id": "pri_year", "billing_cycle": {"interval": "year", "frequency": 1}}}],
            "current_billing_period": {"ends_at": "2099-01-06T10:00:00Z"}, "scheduled_change": None,
            "created_at": now, "updated_at": now})
        for _ in range(20):
            if u.page.request.get(SITE + "/api/account/plan").json().get("premium"):
                break
            time.sleep(0.5)
        else:
            raise AssertionError("The account didn't become Premium")
        u.page.goto(SITE + "/account")
        return "Paddle's message was signed and sent by the check"
    if not c.step(u, "Pay for Premium (a pretend Paddle payment)", pay):
        return
    c.visit(u, "Account (Premium)", "/account")
    c.visit(u, "Checkout again (already Premium)", "/checkout?plan=year")
    c.visit(u, "Dashboard (Premium)", "/dashboard")

    animated(c, u)

    c.section("Invitations (Premium)")
    invitation(c, u, "birthday", {"#f-name": "Your Name"})
    invitation(c, u, "house_party", {"#f-host": "Your Name"}, label="house party")
    invitation(c, u, "business", {"#f-company": "Your Company Name", "#f-title": "Opening of our shop"},
               query="?occasion=opening", label="business opening")
    invitation(c, u, "business", {"#f-company": "Your Company Name", "#f-title": "Coffee at our office"},
               query="?occasion=visit", label="business visit")
    c.visit(u, "Invitations", "/dashboard/invitations")
    c.visit(u, "Events", "/dashboard/events")
    c.visit(u, "Jobs", "/dashboard/jobs")


def animated(c, u):
    c.section("Animated Profile (Premium)")
    page = u.page
    c.visit(u, "Animated Profile (none yet)", "/dashboard/animated-profile")
    found = {}

    def create():
        page.goto(SITE + "/dashboard/animated-profile")
        page.click("#alive-new button[type=submit]")
        page.wait_for_url("**/dashboard/animated-profile/*", timeout=15000)
        found["code"] = page.url.rstrip("/").rsplit("/", 1)[-1]
        page.click("[data-gender=female]")
        page.wait_for_timeout(1500)
        if not page.input_value("#d-name"):           # no profile to copy from (only some parts ran)
            page.click("#ac-tab-details")             # the name is in the Details tab
            page.fill("#d-name", "Your Name")
        page.click("#ac-save")
        page.wait_for_timeout(2500)
        return "made from the profile, saved as female"
    if not c.step(u, "Make an Animated Profile", create):
        return
    code = found["code"]
    c.visit(u, "Animated Profile creator", "/dashboard/animated-profile/" + code)
    c.visit(u, "Share: QR code", "/dashboard/animated-profile/%s/share" % code)
    c.visit(u, "Share: visiting card", "/dashboard/animated-profile/%s/share?show=card#card" % code)   # a new address, so the page loads again
    c.visit(u, "Animated Profile (with statistics)", "/dashboard/animated-profile")
    c.visit(c.state["guest"], "The Animated Profile, as a visitor", "/a/" + code)
    c.visit(c.state["guest"], "Its plain view", "/a/%s?view=plain" % code)


# ------------------------------------------------------------------ admin

def admin(c):
    c.section("Admin panel")
    from werkzeug.security import generate_password_hash
    from softcard import repo
    email = "admin@softcard.test"
    if not repo.get_admin_by_email(db(), email):
        repo.create_admin(db(), email, generate_password_hash(PASSWORD + " admin"), "manager")
    a = c.state["admin"]
    page = a.page

    def login():
        page.goto(ADMIN + "/login")
        page.fill("#email", email)
        page.fill("#password", PASSWORD + " admin")
        page.click("form [type=submit]")
        page.wait_for_url(re.compile(r"^%s/(\?.*)?$" % re.escape(ADMIN)))
        return None
    c.visit(a, "Admin log in", "/login", admin=True)
    if not c.step(a, "Log in to the admin panel", login):
        return
    uid = user_id(c.state["basic"].email)
    for name, path in [("Overview", "/"), ("Users", "/users"), ("One user", "/users/%d" % uid), ("Admins", "/admins"),
                       ("Articles", "/articles"), ("Emails to users", "/emails"), ("Jobs to check", "/jobs"),
                       ("Settings: usage", "/usage"), ("Settings: prices", "/prices"), ("Settings: ads", "/ads"),
                       ("Sponsors", "/sponsors"), ("Blocked", "/blocked"), ("Your admin account", "/account")]:
        c.visit(a, name, path, admin=True)

    number = c.state.get("job")
    if number:
        def approve():
            page.goto(ADMIN + "/jobs")
            page.locator('form[action="/jobs/%d/approve"] button' % number).click()
            page.wait_for_load_state("load")
            g = c.state["guest"]
            g.page.goto(SITE + "/jobs")
            expect(g.page.get_by_text("Office assistant").first).to_be_visible()
            return "the job now appears in Find jobs"
        if c.step(a, "Approve the first job", approve):
            c.visit(c.state["guest"], "Find jobs (with the approved job)", "/jobs")
    else:
        c.skip("Approve the first job", "no job was posted")


# ------------------------------------------------------------------ the run

FLOWS = [("public", public_pages), ("profiles", profiles), ("events", events), ("jobs", jobs),
         ("invitations", invitations), ("credits", out_of_credits), ("account", account),
         ("second", second_account), ("premium", premium), ("admin", admin)]


def main():
    name = os.environ.get("REPORT_NAME") or datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
    report = Report(Path(os.environ.get("REPORT_DIR", "/reports")) / name)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        c = Check(browser, report)
        c.state["guest"] = Person(c, "Guest")
        c.state["basic"] = Person(c, "Basic", "basic@softcard.test")
        c.state["second"] = Person(c, "Second", "second@softcard.test")
        c.state["admin"] = Person(c, "Admin")

        c.section("Sign up")
        signed_up = sign_up(c, c.state["basic"])
        for key, flow in FLOWS:
            if ONLY and key not in ONLY:
                continue
            if key not in ("public", "second", "admin") and not signed_up:
                c.skip(key, "signing up didn't work")
                continue
            try:
                flow(c)
            except Exception as exc:                         # a bug in the check itself: report it, go on
                report.add(kind="step", name="%s (stopped)" % key, problems=["The check stopped here: %s" % exc])
        c.section("Emails")
        try:
            c.inbox.save_all(report)
        except Exception as exc:
            report.add(kind="step", name="Collect the emails", problems=[str(exc)])
        browser.close()
    counts = report.write()
    print("\nReport: %s\n%d passed, %d to check, %d failed" % (report.folder / "index.html", counts["pass"],
                                                               counts["warn"], counts["fail"]))
    print("REPORT_FOLDER=" + report.folder.name)


if __name__ == "__main__":
    main()
