# Softcard

**Professional profiles and contact cards behind a printable QR code: [softcard.online](https://softcard.online)**

Softcard is for professionals who put a QR code on their visiting card, flyer or email signature. There are two ways to use it:

| | **Static QR** (`/qr`) | **Dynamic profile** (account) |
|---|---|---|
| What the QR code contains | The content itself: URL, text, email, phone, SMS, vCard, MeCard, location, social links, Wi-Fi, event or Bitcoin payment | A short link, `https://softcard.online/p/<id>` |
| Account | Not needed | Email + password |
| Stored on the server | Nothing: built entirely in the browser | Profile in PostgreSQL |
| Change details after printing | No (make a new code) | Yes: edit at any time, same QR code |
| What a scan shows | The phone's "add contact" screen | A professional profile page with **Save contact** |
| Downloads | SVG, PNG, `.vcf` / `.ics` | SVG, PNG, profile link; vCard generated from the profile |

## Plans

Every account starts on **Basic**. An account is **Premium** while it has an active Paddle subscription (see [infra/README.md](infra/README.md#payments-paddle-maintenance)), or complimentary Premium granted by an administrator (see [Administration](#administration)).

| | Basic | Premium |
|---|---|---|
| Profiles | 3 | 25 |
| Photo, name, job title, company, department | ✓ | ✓ |
| Mobile, email, website, city, country, short bio | ✓ | ✓ |
| LinkedIn, WhatsApp | ✓ | ✓ |
| Prefix, suffix, pronouns, work phone, second email, full address | | ✓ |
| Telegram, X, GitHub, Instagram, Facebook, YouTube, TikTok | | ✓ |
| About, experience, education, skills, projects, certifications, languages, custom links | | ✓ |
| Profile page designs | Basic | Basic and ten more |
| Themes and a profession drawing for the profile page | | ✓ |
| Own profile address (`/p/jane-doe`) | | ✓ |
| Details that visitors share with the owner | Newest 10 | All, and a spreadsheet |
| Statistics: profile views and contact saves | Totals | Totals and charts per day |
| Custom QR design (colours, body and eye shapes, logo) for profiles and static codes | | ✓ |
| Visiting card designs | Simple | Simple and ten more |
| Events with a private link and a guest list | 1 credit each, from the free credits (3 at first); live for 90 days after it was made | No limit |
| Changes to an event's details | 5 per event | 5 per event |
| Guest list as a spreadsheet | | ✓ |
| Live invitations (Wedding, Engagement, Birthday, House party, Business) with replies | 1 credit each, from the same free credits; live for 90 days after it was made | No limit |
| Changes to an invitation's details | 5 per invitation | 5 per invitation |
| Replies as a spreadsheet | | ✓ |

The numbers in this table are the defaults: a manager changes them in the admin panel under **Settings > Usage** (profiles per plan, free credits, changes per event or invitation, days a Basic event or invitation stays live). There is no "Made with Softcard" on any plan.

**Analytics (admin panel, managers).** `/analytics` shows where sign-ups and income come from (`softcard/analytics.py`): month by month (sign-ups, accounts that made something, trials, first payments, credit packs, cancellations, income and earnings), and for one month the sign-ups per source and first page, the steps of that month's accounts, and income per product, source and country. The source comes from a first-party cookie (`qrc_from`, 30 days) set on a visitor's first public page: `?ref=` on Softcard's own links, Google Ads (`gclid`), `utm_source`, the referring site, or direct. It is copied onto the account at sign-up. Payments are saved from `transaction.completed` (and the daily check) in `payments`, refunds from `adjustment.*`.

**Invite friends.** Each account has an invite link `/r/<code>` on the Account page (`softcard/referrals.py`). An account made within 30 days of opening it is saved as invited by its owner. Each Premium payment of an invited account gives the inviter 1 credit per month paid (1 for monthly, 12 for yearly); the trial and credit packs give nothing, a payment from the inviter's own Paddle customer gives nothing, and a refund takes back what isn't used yet.

**Free trial.** During the 7-day trial the account has every Premium feature, except that events, invitations and jobs follow the Basic rules: each new one uses a credit and stays live for the Basic number of days. Unlimited use starts with the first payment (the subscription becomes `active`): what was made before then loses its end. Credits used during the trial aren't given back. Complimentary Premium is unlimited at once. A subscription whose payment failed (`past_due`) keeps Premium but uses credits until the payment goes through. In the code: `plan_info["unlimited"]` and `plan_info["trial"]` in `softcard/plans.py`.

The server enforces the plan. `profiles.premium` follows the owner's current Premium status: when Premium ends, premium content and the QR design are kept but hidden (the plain QR code is shown), and they come back when the account is Premium again.

## The profile page

`/p/<id>` shows **only the profile**, without the site header or navigation. On Basic, a small "Made with Softcard" footer links to the site; Premium profiles have no Softcard branding. The page has:

- the photo, name, role and company, location and bio;
- a **Save contact** button, plus Share and the first three of Call, WhatsApp, Telegram, Email and Website;
- the sections the plan allows.

**Designs.** The owner picks the page's design in the profile editor, under Appearance. Every design shows the same page: the template adds `design-<key>` to `<body>`, and `profile-designs.css` restyles it, in the profile's theme. The designs are listed in `DESIGNS` in `softcard/profile_schema.py`; all but `basic` are Premium, and a profile goes back to `basic` while its owner is on Basic. `/dashboard/p/<id>/preview?design=<key>` shows the owner their own profile in any design, locked ones included. The pictures in the editor are screenshots (`images/designs/<key>.webp`, 260 × 420), so take new ones after changing a design.

**Themes.** A theme is two colours that go together, with lighter and darker shades: `THEMES` in `softcard/profile_schema.py` (stored in the profile as `accent`). The visiting cards and the email signature get them from the page; `profile.css` and `app.css` have them too, and `test_app.Themes` checks that those match and that text stays readable (WCAG AA) on every design.

**Profession drawing.** Premium owners can pick one of 16 professions (`softcard/professions.py`). Its line drawing appears faintly in the header, in the theme's colours: on the cover of Basic, Midnight and Pop, in a corner of the header on the others, never behind text or the photo. Each profession marks three themes as suggested in the editor. The company logo follows the same rule: in the top-left corner of the cover on Basic, Midnight and Pop, beside the company name on the others.

**Custom addresses.** Premium owners can choose an address such as `/p/jane-doe` on the Share page, under Link. The rules are in `softcard/addresses.py`, and the primary key of `profile_addresses` makes sure that an address belongs to one profile only. Copied links, the email signature and link previews use it; QR codes always keep the permanent `/p/<id>`. After a change, the last three addresses redirect to the new one. After the owner's Premium ends, the address works for 30 more days (`GRACE_DAYS`); then it doesn't open the profile any more but stays reserved. Removing it, or deleting the profile, makes it free for others.

**Save contact** serves a vCard 3.0 that is generated from the current profile on each request, so it is always up to date. It includes the photo, phones, WhatsApp and Telegram links, emails, address, website, social profiles and custom links, but not the profile link. The button is a plain link to `/p/<id>/contact.vcf`, which iPhone opens as a contact. Its photo is kept under 20 KB. Android browsers download contact files, and Chrome refuses links to the contact form (several `intent:` forms were tried on a phone). So on Android the button opens a sheet with two options: **Download contact**, followed by the instruction to tap **Open**, or **Open number in phone app**.

**Testing Save contact on a real phone.** Emulated phones in desktop browsers can't show this. Put the phone on the same Wi-Fi as the PC, run `docker compose up -d` in `infra`, and open `http://<PC address>:18000/p/<id>` (or test on the live site).

- *Android (Chrome, then Samsung Internet if you have it):* tap **Save contact**, then **Download contact**, then **Open** on the browser's message. Pass: the contact opens, filled in, with the photo. Tap **Save contact** again and choose **Open number in phone app**. Pass: the dialer shows the number.
- *iPhone (Safari):* tap **Save contact**. Pass: a contact preview opens with **Create New Contact**.
- Check the name, phone, email, company, job title, address and note. Repeat with a profile that has only a name and phone, and with one that has accents or Bangla text.

**Contact QR code.** On the Share page, the owner can choose what a scan does: open the profile (the link, editable after printing) or save the contact. The contact code holds a short vCard with the name, company, job title, phone and email, but not the profile link, so the phone's camera opens the contact form with no website or download. Its details are fixed once printed. Long details are shortened (`contact_qr_text` in `softcard/vcard.py`) so that the code stays easy to scan.

**Visiting card.** The Share page draws a 3.5 × 2 in card in the browser, in the profile's colour theme, and exports it as PNG, or as a PDF for a print shop (`card-print.js`): front and back at actual size with 1/8 in bleed, cut marks, and trim and bleed boxes. The PDF holds 600 dpi RGB pictures; print shops convert them to their own ink colours. It shows the phone, email, website, address and blood group. The address is every part that is filled in, so it may be only the city and country. It wraps onto as many lines as it needs and is never cut. The profile link isn't printed as text. The front always has a small code with the profile link. The owner chooses what the large code on the back does: open the profile or save the contact. A contact code holds more text, so it is only offered there, 3 cm wide. The designs are in `card-designs.js`, and `CARD_DESIGNS` in `softcard/profiles.py` says which are Premium. The plan only limits the choices on the page, because the card is drawn from details that are already public.

Profile IDs are random 8-character strings. Profile pages are `noindex` unless the owner switches on "Show in search engines", and the owner's own visits are not counted.

**Share your details.** On the Contacts page, the owner can switch on a button for each profile. Visitors then send their name, phone or email and a message without an account, and the owner gets an email with the name only. The details are in `received_contacts` and belong to the account, so they stay when the profile is deleted. Basic shows the newest 10, Premium all of them (up to 5,000) and a spreadsheet. The code is in `softcard/contacts.py`. Against spam there are a signed form token, a hidden field, limits per visitor, profile and owner, and links are refused. If a visitor asks you to delete their details, run `python -m softcard.manage forget-visitor <email or phone>`.

**Events.** Under Events (`softcard/events.py`), the owner creates an event: name, start and end, place or online link, host, description, an optional cover picture, an optional number of places and closing time. It gets a private link `/e/<id>` and a QR code. Event pages are always `noindex`, never in the sitemap, and send no referrer. Guests join without an account (name, email, optional phone, people with them, message) and get an email with the details, a calendar file and a "Can't come" link; the owner gets an email too, unless switched off for that event. Joining closes at the closing time, or when the event starts. Times are stored in UTC with the owner's offset, so the page shows them as typed ("18:30 (GMT+6)"). on Basic each new event uses a credit (`softcard/usage.py`; deleting one doesn't give it back) and stays live for the set number of days, Premium has no limit; every event's details can be changed a set number of times (**Settings > Usage**). Guests' details are deleted 90 days after the event (hourly, in the background), keeping how many people came. Against spam: the same signed form token, hidden field, refused links and limits as "Share your details". `forget-visitor` also deletes event guests.

An event can also have: in person, online or both; a venue and address with a map button; a price note; an agenda; "good to know" lines (dress code, what to bring, parking); up to 3 of the owner's questions for guests (answers in the guest list and the spreadsheet); a required phone number; and a contact for questions (person, email, phone, WhatsApp, and one of the owner's Softcard profiles shown as @handle). The online link isn't on the page: guests get it when they join and in their email. After joining, each guest has their own card (`/e/pass?t=...`, a picture the shape of a phone screen) whose QR code is that link, for check-in later. The owner shares the event as a link, a QR code or an A5 flyer (a picture, or a one-page PDF to print). The cards are drawn in the browser (`event-card.js`). With Premium the owner picks a layout (banner, split, minimal), one of the profile colour themes and a logo for the event page and the cards, without "Made with Softcard"; when Premium ends, the standard design is shown again.

**Invitations.** Under Invitations (`softcard/invitations.py`), the owner creates a live invitation that tells its story as the guest scrolls. All five types are built: Wedding, Engagement, Birthday, House party and Business. A wedding has the two names, a first line, a couple photo and message, "our story" (up to 6 moments with a date, a line and a photo), the date and time, a programme, the venue and address, and closing words, shown in 9 scenes: cover, names, couple photo, our story, the date, programme, place, reply, closing. An engagement uses the same page (`invite_wedding.html`) with rings instead of the arch and no story, programme or reply scene. A birthday (`invite_birthday.html`) has the name, an optional age, up to 6 photos with captions and the same details, in the scenes cover (balloons), the big number (the age, or the first letter of the name, filled with the photos), photos (dropping in like prints), cake and date, place and closing. A house party (`invite_house.html`) has the host, the title ("A house party" or "Our new home"), up to 6 "What's on" lines with an icon, good-to-know lines (bring, dress code, parking, kids, pets) and the details, in the scenes cover (a house at dusk whose windows light up), the door opening, the room, what's on, when and where (a clock turns to the time) and reply; the owner can show the address only to guests who reply that they're coming (it comes back with the reply and is kept in the guest's browser). A business invitation (`invite_business.html`) has an occasion chosen when it's created (Opening, Visit or Get-together, which sets the scenes), Formal or Friendly wording, the company, its logo (a PNG that keeps its transparency, `kind: "logo"`), a host with a job title, photos, up to 3 key facts that count up, what's on, a programme with who leads each part, and getting-there details; the reply also asks for company and job title, and, if the owner wants, dietary needs and a vehicle number. Instead of palettes it uses one company colour: `/i/<id>/theme.css` turns it into the page's colours, darkening it until text reaches a contrast of 4.5:1. The parts every type shares are in `templates/_invite.html`. The owner picks one of the type's 3 colour palettes, and can hide or move the scenes in the middle; scenes without content are skipped. The page `/i/<id>` is private like an event page (`noindex`, no referrer) and may only be framed by our own pages (the phone preview on the owner's page). Each scene gets its progress `--p` from `invite.js` as the guest scrolls and `invite.css` turns it into movement (only position, size, rotation and opacity); scrolling itself is never changed, and with "reduce motion" the scenes only fade in. The drawings are inline SVG, coloured by the palette; the font is Cormorant Garamond (`web/assets/vendor/cormorant-garamond`, OFL). A Join button is always on screen and opens a form: name, coming or not, how many people, an optional message; the owner sees the replies and gets an email, unless switched off. Photos are uploaded as soon as they are chosen (`POST /api/invitations/photos`, made smaller first, re-encoded on the server) and attached when the invitation is saved; unsaved ones are deleted after a day. After the invitation ends (by default at the end of its day), its page only says that it has ended; 90 days later its replies and photos are deleted, keeping how many people came. on Basic each new invitation uses a credit and stays live for the set number of days, Premium has no limit; every invitation's details can be changed a set number of times (**Settings > Usage**), while colours and scenes can be changed any time. "Made with Softcard" is shown on Basic invitations only.

**Statistics.** Softcard counts profile views and uses of Save contact, as a total on the profile and per day (UTC) in `profile_daily`. It stores numbers only, nothing about visitors. Bots, link previews, prefetching and the owner aren't counted, and the same visitor's contact download counts once in 20 seconds (some phones ask twice; this is remembered in memory only). Scans of a contact QR code never reach the server, so they can't be counted. `/dashboard/p/<id>/stats` shows the totals to everyone and the last 30 days to Premium owners.

## Architecture

```
Browser ──HTTPS──▶ Caddy (TLS) ──▶ app: Flask + Gunicorn (Docker) ──▶ PostgreSQL 17 (Docker)
                                         └── /data/contacts/*.vcf  (cards from QR Contact 1.x)
```

| Path | Purpose |
|------|---------|
| `softcard/__init__.py` | app factory, security headers, CSRF guard, landing and legal pages |
| `softcard/seo.py`, `softcard/qr_types.py` | `/qr` and its page for each QR type with their texts, `/robots.txt`, `/sitemap.xml` |
| `softcard/auth.py` | registration, login, sessions, account settings |
| `softcard/profiles.py` | dashboard, editor, profile JSON API, public profile, vCard and photo |
| `softcard/profile_schema.py` | profile fields, validation, plan gating, presentation, vCard mapping |
| `softcard/plans.py` | Basic and Premium limits |
| `softcard/db.py`, `softcard/migrations/` | connection pool and versioned SQL migrations, applied at start-up |
| `softcard/repo.py` | all SQL; owner queries are always scoped by `user_id` |
| `softcard/legacy.py`, `storage.py` | read-only serving of 1.x cards at `/c/<id>` |
| `softcard/admin.py` | admin panel, a separate app served only on the admin host |
| `softcard/articles.py`, `softcard/admin_articles.py` | articles: Markdown, pictures and public pages; the editor in the admin panel |
| `softcard/mailings.py`, `softcard/admin_mailings.py` | emails to all users: sending in the background and switching them off; writing them in the admin panel |
| `softcard/ads.py` | Google AdSense, set up in the admin panel ([guide](docs/adsense_instructions.md)) |
| `softcard/manage.py` | admin CLI (users, plans, admin accounts) |
| `softcard/templates/`, `softcard/web/assets/` | Jinja pages, CSS, vanilla JS, vendored QR library, icon sprite |
| `tests/` | unit and HTTP tests (`test_app.py`), browser tests of the editor, the checkout and emails to all users (`test_browser.py`), end-to-end smoke test (`smoke_test.py`) |
| `infra/` | **everything for the VPS**: Compose, Caddy, install, deploy and backup scripts ([infra/README.md](infra/README.md)) |

### Routes

| Method & path | Description |
|---|---|
| `GET /`, `/qr`, `/qr/<type>`, `/login`, `/register`, `/forgot-password`, `/reset-password?token=…`, `/privacy`, `/terms` | public pages |
| `GET /articles`, `/articles/<slug>`, `/articles/media/<name>` | published articles and their pictures |
| `GET /robots.txt`, `/sitemap.xml` | for search engines; the sitemap has the public pages, the articles and the profiles switched on for it |
| `GET /ads.txt` | for Google AdSense, once a publisher ID is saved in the admin panel |
| `GET /verify-email` | enter the emailed 6-digit code (accounts that haven't confirmed their email) |
| `GET /auth/google` → `/auth/google/callback` → `/auth/google/finish` | sign in with Google; new users confirm the Terms on the last page |
| `GET /dashboard` | the overview after logging in (`softcard/overview.py`): totals, busiest profiles, next events, newest contacts; views per day with Premium |
| `GET /dashboard/profiles`, `/dashboard/new`, `/dashboard/p/<id>`, `/account` | signed-in pages, with a sidebar (Dashboard, Profiles, Events, Invitations, Contacts, Account, and the plan's limits). The header has Static QR, Articles and the account menu (picture or initials, name from the email, Dashboard, Log out) |
| `GET /dashboard/contacts`, `/dashboard/contacts.xlsx`, `/dashboard/contacts/<n>.vcf` | details that visitors shared; the spreadsheet is Premium |
| `POST /api/share-back/<id>` | the "Share your details" form on a profile |
| `GET /dashboard/events`, `/dashboard/events/new`, `/dashboard/events/<id>`, `/dashboard/events/<id>/edit`, `/dashboard/events/<id>/guests.xlsx` | the owner's events and guests; the spreadsheet is Premium |
| `POST /api/events` · `PUT/DELETE /api/events/<id>` · `PUT /api/events/<id>/notify` · `DELETE /api/events/<id>/guests/<n>` | create · change (counts toward the changes limit) or delete · email the owner about guests? `{on}` · remove a guest |
| `PUT /api/events/<id>/design` · `GET /e/<id>/logo.png` | Premium design `{accent, layout, logo / remove_logo}` (not counted as a change) · the event's logo |
| `GET /e/pass?t=<token>` | the guest's event card (a phone-sized picture), from the link they get after joining |
| `GET /e/<id>` · `/e/<id>/cover.jpg` · `/e/<id>/event.ics` · `POST /api/e/<id>/join` | the private event page (never indexed), its cover, a calendar file, joining |
| `GET /e/cancel?t=…` · `POST /api/e/cancel` | the "Can't come" link from the guest's email |
| `GET /dashboard/invitations`, `/dashboard/invitations/new`, `/dashboard/invitations/new/<type>`, `/dashboard/invitations/<id>`, `/dashboard/invitations/<id>/edit`, `/dashboard/invitations/<id>/replies.xlsx` | the owner's invitations: choose a type, the form, one invitation with its preview, colours, scenes and replies; the spreadsheet is Premium |
| `POST /api/invitations/photos` · `GET /dashboard/invitations/photos/<key>.jpg` | upload a photo for the form `{photo}` (or a business logo, `{photo, kind: "logo"}`) · one of the owner's photos |
| `POST /api/invitations` · `PUT/DELETE /api/invitations/<id>` · `PUT /api/invitations/<id>/design` · `PUT /api/invitations/<id>/notify` · `PUT /api/invitations/<id>/replies` · `DELETE /api/invitations/<id>/replies/<n>` | create · change (counts toward the changes limit) or delete · `{palette, scenes, branding}` (not counted) · email the owner about replies? · can guests reply? `{on}` · remove a reply |
| `GET /i/<id>` · `/i/<id>/p/<key>.jpg` · `/i/<id>/theme.css` · `POST /api/i/<id>/reply` | the private invitation page (never indexed; only "This invitation has ended" after its end), its photos, a business invitation's colours, replying |
| `GET /dashboard/p/<id>/stats` | views and contact saves; per day with Premium |
| `GET /dashboard/p/<id>/share` | share kit: QR code and its design, visiting card, email signature |
| `GET /checkout?plan=month\|year`, `?sponsor=<token>`, `?_ptxn=<id>` | every payment is completed here, in Paddle's window; a login is needed for `plan` only |
| `GET /sponsor`, `POST /api/sponsors` | sponsorship: one-time Paddle payment, logo on the home page |
| `POST /api/auth/register` · `/login` · `/logout` | `{email, password}` (`accept_terms: true` to register) |
| `POST /api/auth/verify` · `/verify/resend` | `{code}` · send a new code (once a minute) |
| `POST /api/auth/forgot` · `/reset` | `{email}` (same answer whether or not the account exists) · `{token, password}` |
| `POST /api/auth/google/finish` | `{accept_terms: true}`: create the account after a new Google sign-in |
| `POST /api/account/email` · `/email/confirm` | `{email, password}`: send a code to the new address · `{code}`: change it |
| `GET /restore-email?token=…`, `POST /api/auth/restore-email` | the link in the notice to the old address: undo the change, then choose a new password |
| `PUT` / `DELETE /api/account/picture` · `GET /account/picture.jpg` | the account picture in the header's account menu (only the account itself sees it; profile photos aren't used, because a profile can be for someone else) |
| `POST /api/account/password` · `/password-link` · `DELETE /api/account` | change password (logs out other devices) · email a link to set/reset it · delete the account |
| `POST /api/profiles` · `PUT/DELETE /api/profiles/<id>` | `{label, data, photo}`; on update, omit `photo` to keep it, or send `remove_photo: true` |
| `PUT/DELETE /api/profiles/<id>/address` | `{address}`: the profile's own address (choosing one needs Premium) |
| `PUT /api/profiles/<id>/share-back` · `DELETE /api/received/<n>` · `DELETE /api/received` | `{on}`: show the "Share your details" button? · delete one received contact · delete all |
| `PUT /api/profiles/<id>/listed` | `{listed}`: may search engines show the profile? |
| `GET /p/<id>` · `/p/<id>/contact.vcf` (inline) · `/p/<id>.vcf` (`?download=1`) · `/p/<id>/photo.jpg` | public profile, vCard, photo |
| `GET /c/<id>` · `/c/<id>.vcf` · `DELETE /api/contacts/<id>` | 1.x cards (creating them is no longer possible) |
| `GET /healthz` | health check, including the database, plus the running version |

The admin panel answers only on the admin host (`admin.<domain>`): `/login`, `/` (overview), `/users`, `/users/<id>`, `/blocked`, `/prices` and `/ads` (managers), `/admins`, `/account` (change email and password), and signed out `/forgot-password`, `/reset-password`, `/confirm-email`. Admins sign in with email and password only (no Google). "Forgot password" sends a single-use link valid for 30 minutes. Changing the email needs the current password and a link sent to the new address, and the old address is told. Both end every admin session. The main site has no admin routes and no link to it.

Validation errors come back as `{"error": "...", "field": "experience.2.title"}`. The editor uses the field path to place the message under the right input.

### Security

- Passwords are hashed with scrypt. Sessions are signed, `HttpOnly` and `SameSite=Lax` cookies (`Secure` over HTTPS) that last 30 days. Changing the password invalidates every other session.
- API writes must be same-origin `application/json` requests, with the `Origin` header checked.
- Rate limits apply per IP to registration and login. Failed logins never reveal whether an email exists.
- Every page has a strict CSP with no inline scripts or styles, and there are no third-party requests, with two exceptions: the checkout page loads Paddle's script, and pages with ads load Google's under a nonce-based CSP, the only kind AdSense supports. Profile pages also block `connect-src`.
- Photos are decoded and re-encoded by the server, which strips EXIF and GPS data.
- The admin panel has its own cookie (`qrc_admin`, `SameSite=Strict`, 12 hours) signed with a key derived from `SECRET_KEY`, so a site session never works there. Its forms carry a CSRF token, logins are rate limited, and every page is `noindex`.
- Suspended accounts cannot log in, and their profiles answer 404 until reactivated.
- **Email verification:** password accounts start unverified and can only use the app after entering a 6-digit code sent by email (15 minutes, 5 attempts, a new code once a minute). Codes are stored as an HMAC keyed with `SECRET_KEY`. Registering again with the email of a never-verified account takes it over, so nobody can reserve an address they don't control. Accounts created before verification existed were marked verified.
- **Google sign-in** is the OpenID Connect code flow with state, nonce and PKCE, and accepts only emails Google has verified. Accounts are matched by Google's account id, then by email: signing in with Google using the email of an existing account connects Google to it, and if that account was never verified its password is removed (it may have been set by someone else). A security email is sent either way. A Google-only account has no password; a password login tells the user to use Google, and "Forgot password" sends a link to set one.
- **Password reset** is a single-use link (1 hour, stored as a SHA-256 hash). Using it confirms the email, ends every session and sends a notice. `/api/auth/forgot` answers the same for unknown emails.
- **Emails** are listed in `softcard/mailer.py` (`EMAILS`), one HTML and one text template each in `softcard/templates/email/`. Without `SMTP_HOST` they are printed in the log instead of sent.
- Registration requires accepting the Terms of Use and Privacy Policy (the time is stored in `users.terms_accepted_at`) and is refused for emails on the block list (`blocked_emails`).

### Configuration (environment variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `DATABASE_URL` | (required) | `postgresql://user:password@host:5432/db` |
| `SECRET_KEY` | (required) | signs session cookies |
| `PUBLIC_BASE_URL` | request host | base of profile links, e.g. `https://softcard.online` (`https://` also makes cookies `Secure`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | empty, `587` | outgoing mail server (465 = SSL, otherwise STARTTLS). Empty host: emails are only logged |
| `MAIL_FROM` | `Softcard <SMTP_USER>` | sender of every email |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | empty | enable "Continue with Google" (redirect URI `<PUBLIC_BASE_URL>/auth/google/callback`) |
| `GOOGLE_WALLET_ISSUER_ID`, `GOOGLE_WALLET_KEY` | empty | enable the Google Wallet card: the issuer ID and the service account key (JSON in base64). See [docs/google_wallet.md](docs/google_wallet.md) |
| `GOOGLE_WALLET_ONLY` | empty | while Google hasn't approved the issuer: only these account emails (comma-separated) see the Wallet tab |
| `SUPPORT_EMAIL` | `support@softcard.online` | contact address in the footer, Privacy Policy, Terms of Use and suspension messages |
| `UPGRADE_URL` | empty | target of the "Upgrade to Premium" button (payment page or `mailto:`) |
| `REGISTER_RATE_PER_HOUR` / `LOGIN_RATE_PER_15MIN` | `10` / `20` | per-IP limits |
| `DATA_DIR` | `/data` | 1.x cards |
| `TRUST_PROXY` | `1` | trust one reverse proxy's `X-Forwarded-*` headers (Caddy) |
| `ADMIN_HOST` | `admin.` + host of `PUBLIC_BASE_URL` | host name the admin panel answers on |
| `ADMIN_LOGIN_RATE_PER_15MIN` | `10` | per-IP admin login limit |

## Administration

Open **https://admin.&lt;your domain&gt;** (type it in; nothing links to it). The panel shows user and profile statistics and lists accounts with search and filters. For each account you can see its profiles and views, switch it between Basic and Premium, suspend or reactivate it, or delete it. Deleting offers to put the email on the **block list** so it cannot register again; **Blocked** lists those addresses, and lets editors block an address in advance or unblock one. Admins have roles: **manager** (everything, including other admins), **editor** (manage users and sponsors, write articles) and **viewer** (read only). Admins created on the server are managers, and there is always at least one manager.

No admin credentials are stored in configuration. On the first deployment, `infra/deploy.sh` asks in the terminal for the first admin's email and password (hidden input, at least 10 characters) and stores only the password hash in the database. Once an admin exists, the question is skipped. Further admins are added in the panel.

The same tasks from the command line:

```bash
cd /opt/qrcontact/infra
sudo docker compose exec app python -m softcard.manage users
sudo docker compose exec app python -m softcard.manage set-plan someone@company.com premium
sudo docker compose exec app python -m softcard.manage set-plan someone@company.com free
sudo ./create-admin.sh                                                                  # add an admin (e.g. forgot password)
sudo docker compose exec app python -m softcard.manage admin-password you@company.com   # locked out
```

## CI/CD and versioning

Every push to `main`, and every pull request, runs `.github/workflows/ci-cd.yml`:

1. **Test:** unit tests and HTTP tests against a PostgreSQL service, plus a JavaScript syntax check.
2. **Build:** builds the image, starts it next to PostgreSQL and runs `tests/smoke_test.py`. The smoke test registers an account, creates a profile, checks the page, vCard and photo, edits the profile, and deletes the account.
3. **Publish** (only if everything passed): pushes a multi-arch image to **`ghcr.io/xitoss/qr-contact`** and creates a GitHub release `v<version>`.

Version numbers are `MAJOR.MINOR.BUILD`. `MAJOR.MINOR` comes from `VERSION` (now `2.0`) and `BUILD` is the workflow run number. Pull requests run steps 1 and 2 only.

The browser tests don't run on GitHub: run `run_tests.cmd` on your PC before merging into `main` (see [Tests](#tests)).

### Library updates

Dependabot (`.github/dependabot.yml`) looks for new versions of the Python packages every Monday, and of the GitHub Actions once a month. It opens pull requests into `dev`, and GitHub runs the tests on them. Nothing changes until you merge one.

- It starts once the file is on `main`.
- For known security holes, switch on **Dependabot alerts** and **Dependabot security updates** once, in the repository's settings on GitHub. GitHub always opens those pull requests into `main`, and merging one there publishes a release. Merge `main` back into `dev` afterwards.
- A new major version (`13.x` to `14.x`) gets its own pull request. Read its release notes first.

## Deploying on the VPS

See **[infra/README.md](infra/README.md)**, including **upgrading an existing 1.x server**. In short: `cd /opt/qrcontact && sudo git pull && cd infra && sudo ./deploy.sh <version>`. The deploy script generates the database password and session secret on its first run.

## Local development

**Easiest:** with Docker Desktop, in the `infra` folder: `copy .env.local.example .env` once, then `docker compose up -d` (http://localhost:18000) and `docker compose down`. See [infra/README.md](infra/README.md#running-on-your-pc-windows-macos-linux).

Without Docker for the app (Python 3.12):

```bash
docker run -d --name qrc-db -p 5432:5432 -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=qrcontact postgres:17-alpine
python3 -m venv .venv && . .venv/bin/activate        # Python 3.12
pip install -r requirements.txt
python -m softcard                                   # http://127.0.0.1:8000
python -m softcard.manage set-plan you@example.com premium   # with DATABASE_URL set, to try Premium
```

### Tests

On Windows, with Docker Desktop running, in the project folder:

| Command | What it does |
|---|---|
| `run_tests.cmd` | Everything, about 3 minutes |
| `run_tests.cmd browser` | Only the browser tests: a real browser uses the editor and the checkout, with a stand-in for Paddle. About 1 minute |
| `run_tests.cmd app` | Only the unit and HTTP tests |

In PowerShell, write `.\run_tests.cmd`. It ends with **ALL TESTS PASSED** or with what failed; pictures of the pages that failed are put in `test-pictures`. It uses its own empty database, so your local accounts and profiles are safe. The first run downloads a browser and takes a few minutes longer.

On macOS and Linux, see the top of `tests/test_app.py` and `tests/test_browser.py`. They wipe the database they are given.

## Roadmap

See [docs/IMPROVEMENTS.md](docs/IMPROVEMENTS.md) for what is done, on hold and planned, and for how changes get from a branch to production. To release, follow the [release checklist](docs/RELEASE.md).

## Credits

Developed by [Ismail Hossain](https://ismail-hossain.dev/) · Credit: [xitoss](https://xitoss.com/)

## License

[MIT](LICENSE). The bundled [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) is MIT-licensed, © Kazuhiko Arase. The icons are adapted from [Lucide](https://lucide.dev) (ISC). "QR Code" is a registered trademark of DENSO WAVE INCORPORATED.
