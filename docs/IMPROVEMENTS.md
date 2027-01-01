# Improvement plan

What has been released, what is waiting on `dev`, what comes next, and how changes reach production. Update this file in the same branch as the change it describes.

## How we work

1. Create a branch from `dev`: `feature/...` for something new, `fix/...` for a correction.
2. Build and test it there. To try it locally: `docker compose up -d` in `infra`, then http://localhost:18000.
3. Merge it into `dev` and run the full test suite again.
4. When everything on `dev` is OK, the owner merges `dev` into `main`.

A push to `main` publishes a new Docker image and a GitHub release, so nothing goes there directly.

## Done on `dev`, not released yet

To release it, follow the [release checklist](RELEASE.md).

| Change | Branch | Before deploying |
|---|---|---|
| **Two-step sign-in (2FA)** for users and admins (O): an authenticator app code after the password or Google, 10 recovery codes, an email for every change. Editors can switch it off for a user who lost their phone (**People > Users**), and managers for another admin (**Settings > Admins**) | `feature/two-factor` | Database change (migration 024, runs by itself). The privacy policy changed: set its "Last updated" date on release day |
| **Email limit text** under **Content > Emails** no longer names a provider | `feature/two-factor` | — |
| **Events** (R): create an event, share its private link or QR code, guests join without an account and get an email with a "Can't come" link; the owner sees the guest list. Basic: 3 events in total (now: credits, see T), Premium: no limit; 5 changes per event | `feature/events` | Database change (migration 025, runs by itself). The privacy policy changed: set its "Last updated" date on release day. Optional settings `FREE_EVENT_QUOTA` and `EVENT_EDIT_LIMIT` (default 3 and 5) |
| **New dashboard layout.** `/dashboard` is now an overview (totals, busiest profiles, next events, newest contacts; views per day with Premium); the profiles list moved to `/dashboard/profiles`. A sidebar on the signed-in pages has Dashboard, Profiles, Events, Contacts and Account, with the plan and its limits. The header has Static QR, Articles and an account menu (the account picture, or initials until one is uploaded on the Account page; name from the email, Dashboard, Log out). Profile photos aren't used for it, because a profile can be for someone else. On phones the sidebar opens from the menu button | `feature/events` | — |
| **Events, more (R2):** in person / online / both, venue and address with a map, price note, agenda, good-to-know lines, up to 3 questions for guests, phone required, contact for questions (person, email, phone, WhatsApp, Softcard profile as @handle). The online link only for guests. A card for each guest after joining (a phone-sized picture with their own QR code). The owner shares an A5 flyer (picture and PDF). Premium: 3 layouts, colours and a logo | `feature/events-more` | Migration 027 runs by itself. The privacy policy changed (answers to the host's questions): set its date on release day |
| **Invitations, step 1 (S): Wedding.** A live wedding invitation in 9 scenes that move as the guest scrolls (cover through an arch, names, couple photo, our story as photo cards, the date from day to evening, programme, place, reply, closing). 3 colour palettes; scenes in the middle can be hidden or moved; a phone preview on the owner's page. A Join button opens a form (coming or not, how many, a message); the owner sees the replies and gets an email. After the end, the link only says that the invitation has ended; replies and photos are deleted 90 days later. Basic: 1 invitation, Premium: no limit; 5 changes each. A new "Invitations" item in the sidebar | `feature/invitations` | Migration 028 runs by itself. The privacy policy changed (replies to invitations, invitation photos): set its date on release day. Optional settings `FREE_INVITATION_QUOTA` and `INVITATION_EDIT_LIMIT` (default 1 and 5) |
| **Invitations, step 2 (S): Engagement and Birthday.** Engagement: the wedding page with rings instead of the arch, in 5 scenes plus the place (cover, names, photo and message, date, place, closing), 3 palettes (Rose gold, Champagne, Emerald). Birthday: balloons rise at three depths, the age (or the first letter of the name) fills with up to 4 photos, up to 6 photos drop in like prints with a caption, candles light one by one before the date, then the place and a confetti closing; 3 palettes (Confetti, Pastel, Party night). Own link-preview pictures. "Made with Softcard" now simply follows the plan: always on Basic, never on Premium (the switch is gone). Migration `029_invitation_kinds.sql`. | `feature/invitations-more` | — |
| **Invitations, step 3 (S): House party and Business.** House party: a house at dusk whose windows light up, the door opens, the room, what's on with icons, a clock that turns to the time, and a warm reply; 3 palettes (Dusk, Cosy, Garden); "A house party" or "Our new home" wording; the address can be shown only to guests who reply that they're coming. Business: the occasion (Opening, Visit, Get-together) is chosen when it's created and sets the scenes: the logo comes together (Opening) or glass doors slide open (Visit, Get-together), the invitation from a named host, the building draws itself, who we are with photos and facts that count up, a tour through photos, what's on, a programme with who leads each part, getting there, and a reply (Opening cuts a ribbon). One company colour instead of palettes, adjusted so text stays readable; Formal or Friendly wording; the reply asks for company and job title, and optionally dietary needs and a vehicle number. Own link-preview pictures. Migration `030_invitation_party_business.sql`. | `feature/invitations-step3` | — |
| **One date-and-time field everywhere.** Events and Invitations (6 fields) now share one field (`datetime_field` in `templates/_macros.html`, script in `common.js`): a calendar for the day (the whole box opens it), a list of times every 15 minutes, the chosen moment written out in words underneath, and a clear button on optional fields. A date without a time gets a sensible time (start 18:00, end 21:00, reply by 23:45). Changing it once changes it everywhere. | `feature/datetime-field` | — |
| **A livelier landing page.** The cover (the designer's version) fits one laptop screen and tells the profile story in 6 steps of 4 seconds (create, share by QR code, customize, scan to open, save and get theirs, cards and signatures), with the step's title inside the animation, bars that jump to a step, and a pause button; it also pauses off screen (not on hover: the pause button is there for that). The landing page describes the planned free credits and no branding on any plan (T). Sections are compact (tighter spacing, FAQ in two columns). The design brief for a designer is `docs/LANDING_BRIEF.md`. Sections fade in as you scroll, a moving strip of key points, a dark Invitations section, a line that joins the three steps, and a moving closing band. Everything stands still with "reduce motion". Styles in `css/landing.css`, scroll reveal in `js/landing.js`. | `feature/landing-alive` | — |
| **`deploy.sh` loads a changed `Caddyfile`.** It compares the Caddyfile in the Caddy container with the one on the server. When they differ, it checks the new file and restarts Caddy with it; a file with an error is refused and the old one stays in use | `fix/caddy-reload` | Run `sudo git pull` before `sudo ./deploy.sh <version>`, as usual |
| **Free credits for Basic, no branding (T).** Basic accounts get free credits, set by a manager under **Settings > Usage** (3 at first). A new event or invitation uses 1 credit, from the same credits; deleting one doesn't give it back, and what was made before uses none. Premium has no limit. The sidebar, the Events and Invitations pages and the create forms show the credits left. On a user's page in the admin panel, editors see the credits and can add some, with a note and a history. **Settings > Usage** also switches off the optional emails (shared contact details, event: somebody joined, event: the guest's confirmation, invitation: a guest replied); emails about the account itself are always sent. "Made with Softcard" is gone from profiles, events, invitations and the event card, on every plan. **Settings > Usage** also holds the limits: profiles on Basic and Premium, changes to an event's or invitation's details, and how many days a Basic event or invitation stays live (90 at first). Its date must fall within those days, so it can't be moved and used again; after them, guests see that it has ended. Premium has no end, and what was made before has none either | `feature/credits` | Database changes (migrations 031 and 032, run by themselves). The privacy policy, terms and refund policy changed: set their "Last updated" dates on release day. After deploying, set the credit packs under **Settings > Prices**. Check **Settings > Usage** after deploying. These lines can be removed from `infra/.env`, they are no longer read: `FREE_EVENT_QUOTA`, `FREE_INVITATION_QUOTA`, `FREE_MAX_PROFILES`, `PREMIUM_MAX_PROFILES`, `EVENT_EDIT_LIMIT`, `INVITATION_EDIT_LIMIT` |
| **Jobs (U) and Find jobs (U2).** Owners post jobs (drafts are free; publishing uses 1 credit on Basic; 5 changes; live 90 days on Basic, both under **Settings > Usage**) with a public page, an application form they can set up (fields optional or required, up to 5 questions) and "Report this job". Applicants need no account: one email with a link confirms the application, which only then reaches the owner; the same link is the tracking page with the status, the interview (answer, add to calendar), withdraw and the application as a PDF. Without emails (switch **Job application confirmations**, or near the day's email limit) it goes straight through, marked "Email not confirmed". Owners see applicants with filters, sorting, search, a spreadsheet, bulk status, a 1–5 rating and private notes; invite to interviews (a time clash warning, change, cancel); and "Update applicant" writes a ready message for the email app, Gmail, Outlook or WhatsApp, with the tracking link. Sharing: a ready post, a square picture and an A4/A5 flyer, with the short link `/j/<number>`. **Find jobs** (`/jobs`, in the menu and footer): search, filters, pages, fixed pages for countries, cities, remote and job types; similar jobs on a job page. A listed job has JobPosting data and is in `/sitemap-jobs.xml`. The first public job of an account waits for a check under **Content > Jobs** in the admin panel (Approve, Hide, Block account); 3 reports hide a job until then. | `feature/jobs` | Database change (migration 033, runs by itself). The privacy policy (applying for a job) and terms (5c. Jobs) changed: set their "Last updated" dates on release day. After deploying, check **Content > Jobs** in the admin panel, and add `/sitemap-jobs.xml` in Google Search Console |
| **Free trial uses credits (V1).** During the trial, events, invitations and jobs follow the Basic rules (a credit each, the Basic number of days, the date within them); everything else in Premium is unlocked. Unlimited use starts with the first payment, and what was made before loses its end then. The sidebar and the Events, Invitations and Jobs pages say "Premium trial" and show the credits; the checkout, account page and Terms explain it. Credit packs can be bought during the trial | `feature/trial-basic-rules` | The Terms changed (free trial): set its "Last updated" date on release day. In Paddle, create **Premium monthly, no trial** and **Premium yearly, no trial** and add them under **Settings > Prices**, so an account can't start a second trial |
| **No "Made with Softcard" on job pages (V2).** The public job page's footer only has "Report this job" now, as no page on any plan carries Softcard branding | `feature/trial-basic-rules` | — |
| **Analytics in the admin panel (V3).** A new **Analytics** page for managers: where sign-ups come from (Google, Google Ads, Facebook, WhatsApp, other sites, Softcard's own `?ref=` links, invite links, direct) and which page they opened first; month by month sign-ups, accounts that made something, trials, first payments, credit packs, cancellations and income; for one month the steps from sign-up to payment, and income per product, source and country; Premium customers now and MRR. A user's page shows where they came from. Payments are saved from Paddle's webhooks | `feature/trial-basic-rules` | Migration 034 runs by itself. The privacy policy changed (how you found Softcard, payments): set its date on release day. In Paddle, add `adjustment.created` and `adjustment.updated` to the webhook destination; optional: **Addresses Read** on the API key for the country |
| **Invite friends (V4).** An invite link on the Account page. When an invited account pays for Premium, the inviter gets 1 credit per month paid (12 for a yearly payment). The trial and credit packs give nothing, the inviter's own Paddle customer gives nothing, and a refund takes back unused credits. The page shows how many joined, how many pay and the credits earned | `feature/trial-basic-rules` | Same migration (034) |
| **Alive profile, step W1** (W): `/sample` shows a 3D character (General, Simple theme) that greets the visitor, talks in speech boxes (8 wordings per moment) and opens 11 sections from a menu, pointing at them or holding up a contact card. Save contact and Plain view work before any 3D; a still picture shows first and stays when WebGL is missing, slow (5 s) or below 25 frames a second. Own layouts for portrait and landscape, from phone to wide screen. three.js 0.180.0 and the Kenney Mini Characters (CC0) are served from our own server. First visit about 195 KB compressed | `feature/alive-w1` | — (`/sample` isn't linked anywhere yet; that's W6) |
| **Alive profile, step W2** (W): Dashboard > Alive profile. Premium accounts (trial included) make 1 (set in Settings > Usage), copied from a profile or started empty. The creator: male or female, job search (205 jobs in English and Malay, every one shows General until W3), 5 male and 6 female faces, skin, hair colour, hijab, wheelchair, outfit colour or "Match my profile colour", sections and their order, own greeting, details with Copy again, own address `/a/your-name`, listed or not; the live preview saves a still picture. When Premium ends the page goes out of energy (no contact, Wish me luck once a visitor a day) and thanks the wishers when it comes back. Job searches with no match show to managers in the admin panel (Alive job searches). Basic users see a Premium page with a link to `/sample` | `feature/alive-w2` | — |
| **Alive profile, step W3** (W): the 30 launch characters, male and female: General, the first character of every group, plus Tutor, Ethical hacker and Chess player. 10 outfits made from the Kenney bodies by recolouring (suit, smart, casual, white coat, hi-vis with hard hat, sport, chef with chef's hat, overalls, plain uniform with no badge, apron), each character with its own prop from simple shapes and its group's signature move (a handshake, typing, unrolling a blueprint, flipping a pan, turning the OPEN sign…). The move plays after the greeting, with the 20-second nudge and on Work. Hats hide only the hair above the face; the hood and the hijab hide all of it; every move works in a wheelchair. Jobs whose character comes later show their group's first one, and the creator says so. The page loads only the body of its outfit | `feature/alive-w3` | — |
| **Alive profile, step W4** (W): the Office (window, desk with a screen and lamp, plant, wooden floor) and Park (trees, bench, path, bushes and flowers, grass) themes, made from simple shapes behind and beside the character, with matching page backgrounds. The creator suggests the theme for the job (W.4 table) until the owner picks one, and the preview changes at once. The chosen colour (all 19 profile colours) now sets the page's menu, speech boxes, buttons and cards | `feature/alive-w4` | — |
| **Animated Profile, step W7** (W): all 91 characters are built, so every job shows its own character (the 61 new ones each with their own prop and move, which also work in a wheelchair). 4 more themes, 11 in all: Classroom (chalkboard, desk with books and a globe), Kitchen (tiles, a shelf of jars, a counter with a stove), Workshop (a pegboard of tools, a workbench with a toolbox) and Studio (wall panels in the owner's colour, a big light, a speaker and a microphone). They are suggested for education and students, food, trades, and music, creative, photography and gaming; saved themes don't change | `feature/alive-w7` | — |
| **Animated Profile, step W7.1** (W): "Browse all jobs" under the job search in the creator lists every character under its group, and typing narrows the list. When a search has no match, the owner can keep their own words as the job title and pick a similar character. Female characters in casual clothes no longer hold a stick | `fix/alive-female-arms` | — |
| **Animated Profile, step W7.2** (W): in the Character tab, "Standing or sitting" (Standing, Wheelchair, Sofa, Office chair, Bean bag), Glasses (none, glasses, sunglasses), Beard (male: none, short, full) and Hearing aids. The privacy policy and the landing page name the new choices | `feature/alive-extras` | Update the legal date when releasing (the privacy policy changed) |
| **NFC cards** (Q): an **NFC card** tab on each profile's Share page. In Chrome on Android, **Write to NFC card** writes the profile's permanent link to a card (never locked); other devices get the steps for iPhone (NFC Tools) and computers (a USB writer), and which cards work. A help article as a draft | `feature/nfc-cards` | Database change (migration 039 adds the article draft). Test writing a real NTAG card with an Android phone. Publish the article under **Content > Articles** if you want it |
| **Wish cards, steps X1 and P1** (X): a private wish for one person, shared as a link (`/w/<code>`) and open for 7 days on every plan, with no branding. It's a **motion poster** (X.11): a rich still picture where 2 or 3 parts move, shown at once when the link opens. 19 wishes (birthdays, anniversaries, love and family, Deepavali, Wesak, Mid-Autumn, New Year, work, "A wish"), each with at least 3 designs and 4 themes per design; Birthday and New Year have their own special designs. Suggested words, To optional, age or year where it fits. Share as a link (its preview picture shows the design and greeting, no names) or as a picture (PNG). Premium: no limit; Basic and trial: 1 credit each. The sidebar has **Wish cards** after Invitations | `feature/wish-cards` | Database changes (migrations 040 and 041). Legal text and the landing page follow in X3 |

## Released in 2.0.14

On 20 December 2026. Google Wallet is in it, but off until it is set up ([google_wallet.md](google_wallet.md)).

| Change | Branch | Before deploying |
|---|---|---|
| **Themes, logo and profession drawing.** 19 themes of two colours in place of 8 single colours. The company logo never covers the photo. Premium owners can pick one of 16 professions for a small drawing in the header, and the themes that suit it are suggested | `feature/appearance` | Nothing. Saved profiles keep their colour |
| **Fix: the real visitor address behind Cloudflare.** With Cloudflare's proxy on, the app saw Cloudflare's addresses, so many visitors shared one limit for logins, sign-ups and codes. Caddy now passes on the visitor's own address, from Cloudflare only. `deploy.sh` also loads a changed `Caddyfile` | `fix/cloudflare-real-ip` | Only infra files: no new image needed. On the VPS: `git pull`, then `sudo ./deploy.sh` (or reload Caddy), then check as in the [server guide](../infra/README.md#cloudflare) |
| **Cloudflare: what may be cached.** Versioned styles, scripts and images are kept for a year. Sign-in, dashboard, API, the admin panel and anything that sets a cookie are never kept. Public files never carry the session cookie. Profiles stay uncached, so every visit is still counted. New guide: [cloudflare-setup.md](cloudflare-setup.md) | `feature/cloudflare-cache` | In Cloudflare: switch off **Email Address Obfuscation** and **Rocket Loader**, set **Browser Cache TTL** to **Respect Existing Headers**, and add the cache rule from the guide. After deploying, check as in the guide |
| **Admin menu in groups.** People (Users, Sponsors, Blocked), Content (Articles, Emails) and Settings (Prices, Ads, Admins), each a small menu, with the current group marked. On phones the groups are headings. Each admin sees only what their role may open. The guides now say, for example, **Settings > Prices** | `feature/admin-menu` | Nothing |
| **Company registration number.** A new field under Department, free for everyone. Shown in small print next to the company on the profile, and under the company on the back of the visiting card | `feature/company-number` | Nothing |
| **"2 months free" for yearly.** The home, account and checkout pages say "2 months free" when a year saves a whole number of months ($2.80 a month and $28 a year), and still "save 17%" when it isn't a whole number of months | `feature/two-months-free` | Nothing. It follows the prices in the admin panel |
| **Google Wallet card.** A **Wallet** tab on the Share page adds the profile to Google Wallet on Android: QR code, name, job title and contact details in the profile's colour. Basic shows Softcard's name and logo, Premium the company and photo instead. Cards follow edits and plan changes within about 5 minutes, and expire when the profile is deleted. The privacy policy says what Google receives | `feature/google-wallet` | New package `cryptography` and migration 023. Off until set up: follow [google_wallet.md](google_wallet.md) (Google account, then `.env`). Keep `GOOGLE_WALLET_ONLY` on your email until Google approves |

## Released in 2.0.10

On 20 December 2026. The steps of the last column are in the [release checklist](RELEASE.md).

| Change | Branch | Before deploying |
|---|---|---|
| **Safer image uploads.** Pillow updated from 11.1.0 to 13.0.0. Uploads are only read as JPEG (photos) or PNG, JPG and WebP (logos) | `fix/image-upload-security` | Nothing |
| **Safer backups.** `deploy.sh` backs up the database before every update and stops if that fails. Dumps are checked, they can be copied off the server, and the restore instructions are corrected | `fix/backups` | Run `git pull` on the VPS to get the new scripts. Optional: set up `BACKUP_REMOTE` ([instructions](../infra/README.md#backups)) |
| **No Softcard branding on Premium profiles.** Basic profiles keep the "Made with Softcard" footer | `feature/premium-no-branding` | Nothing |
| **Supporter logos on the home page.** Closer together, always in full colour, no hover effect. Also applies to the sponsor page | `feature/supporter-logos` | Nothing |
| **Easier contact saving.** A contact QR code that phone cameras open as a new contact. On Android, the Save contact button explains the download and also offers to open the number in the phone app. Contact photos are under 20 KB | `feature/save-contact` | Nothing |
| **Visiting card designs.** One simple design on Basic, ten more on Premium, and a choice of code for the back | `feature/visiting-cards` | Basic users lose Classic and Bold: consider telling them |
| **Profile designs.** Today's page on Basic, ten more on Premium, with a preview of each | `feature/profile-designs` | Nothing |
| **Print-ready visiting cards.** A PDF for the print shop, with exact size, bleed and cut marks | `feature/print-ready-cards` | Print one card and scan both sides |
| **One checkout page.** Premium and sponsorships are paid on `/checkout`, and links made by Paddle open there too | `feature/checkout-page` | Test payments in sandbox. After deploying, set the live default payment link to `https://softcard.online/checkout` ([guide](pg_instructions.md#c3-settings)) |
| **Prices in the admin panel.** Managers paste a price ID, and the amount, billing period and trial are read from Paddle. With a history of who changed what | `feature/admin-prices` | After deploying, set the live prices under **Prices** ([guide](pg_instructions.md#d3-apply-them)). Until then the prices in `.env` are used |
| **One free trial per account.** Whoever has subscribed before is sold the same prices without a trial | `feature/one-free-trial` | Create the two live prices without a trial and set them under **Prices**. Until then, returning subscribers get the trial again |
| **Fallback for missed webhooks.** The checkout page asks Paddle when the webhook is late, and once a day subscriptions and recent payments are compared with Paddle. Unpaid sponsor forms are kept for about a week | `feature/missed-webhooks` | The live API key needs **Transactions: Read** |
| **Custom profile addresses**, such as `/p/jane-doe`, for Premium. Each address exists only once, and works for 30 days after Premium ends. QR codes keep the permanent link | `feature/custom-addresses` | Nothing |
| **Better statistics.** Everyone sees the total views and contact saves of a profile. Premium adds charts per day for the last 30 days | `feature/statistics` | Nothing. Numbers per day and contact saves are counted from the day it is deployed |
| **New landing page.** Shows the profile and card designs, contact saving, statistics, own addresses and the email signature, and answers common questions | `feature/landing-page` | Nothing |
| **Articles.** Written, previewed and published in the admin panel, and shown at `/articles`. The first three are included as drafts | `feature/guides` | After deploying, open **Articles** in the admin panel, add your own experience to the three drafts and publish them |
| **Share your details.** Visitors of a profile can send their name, phone or email and a message to its owner, who finds them on the new Contacts page. Off until the owner switches it on. Basic shows the newest 10, Premium all of them and a spreadsheet | `feature/share-back` | Nothing. The privacy policy and the terms have new sections about it |
| **New refund policy.** Payments are not refunded, except where the law requires it. Cancelling keeps Premium until the end of the paid period, and sponsors keep their logo for the booked period | `feature/refund-policy` | Consider telling paying users |
| **WhatsApp and Telegram on profiles.** Buttons that open a chat, also saved in the contact. WhatsApp for everyone, Telegram with Premium | `feature/chat-links` | Nothing |
| **Change the email address.** On the account page, with the password and a code sent to the new address. The old address is told and can undo the change for 3 days. Paddle's receipts follow | `feature/change-email` | The live API key also needs **Customers: Write** |
| **Google ads, switched off.** Managers enter the AdSense IDs and switch the ads on in the admin panel, without a new release. On articles, and as a low banner at the bottom of the home page and the static QR pages. Never for Premium users. The Privacy Policy and Terms explain them | `feature/adsense` | After 10 to 15 articles are online, follow the [AdSense guide](adsense_instructions.md) |
| **Easier to find.** A page for each of the 15 QR code types with its own guide, a new WhatsApp type, a sitemap, and pictures in link previews. Each profile has a switch to appear in search engines, off at first | `feature/seo` | After deploying, add the site to [Google Search Console](https://search.google.com/search-console) and send it `https://softcard.online/sitemap.xml` |
| **Maintenance.** Library updates are offered as pull requests into `dev`. `run_tests.cmd` runs every test on your PC, with new ones that use the editor and the checkout in a real browser | `feature/maintenance` | After merging to `main`, switch on **Dependabot alerts** and **security updates** in the GitHub settings |
| **Fix: messages next to a field in the profile editor.** A missing name or a wrong email only got a red box, without the text saying what is wrong | `feature/maintenance` | Nothing |
| **Emails to all users.** Managers write them in the admin panel: important notices for everybody, and news about features for users who switched it on | `feature/email-users` | Nothing. After deploying, check your Hostinger email plan and set the limit under **Emails**. Your first email could be about the new refund policy |

## Found, not fixed yet

Nothing at the moment.

## Planned

In the suggested order. Add new points at the bottom.

| # | Improvement | Size | Notes |
|---|---|---|---|
| 1 | ~~**"2 months free" for yearly** in place of "save 17%", on the home page and the checkout page~~ | Small | **Released in 2.0.14.** $2.80 × 12 = $33.60, and yearly is $28. The text must follow the prices in the admin panel, so keep the percentage when the saving isn't a whole number of months |
| 2 | ~~**Google Wallet card**~~ | Large | **Released in 2.0.14, switched off** until the Google Wallet account is ready: then follow [google_wallet.md](google_wallet.md). Free with Softcard's name and logo, Premium without |
| 3 | **Apple Wallet card** | Large | Needs a paid Apple developer account, about $99 a year (will be done after a yer in 2028)|
| 4 | **Scan a paper card** into the Contacts page | Large | HiHello and Blinq have it. To decide: how the text is read, what that costs, and what it means for the privacy policy |
| 5 | **Send contacts to sales software (CRM)**, such as HubSpot | Large | Mostly for companies. Wait until customers ask for it; the spreadsheet already covers the simple case |

**Prices, no code needed:**

- Ask Paddle for a lower fee: their pricing page offers custom pricing for products under $10. Today the fee is about 23% of a $2.80 payment.
- Look at the prices again around March 2027: how many trials became paying customers, and do people choose monthly or yearly?
- Raise the sponsor price when there are visitor numbers to show.
- Before setting a lower price for a country in Paddle, check how Softcard shows it. The site shows one price to everybody.

## Owner's improvements

Requested by the owner. "Today" and "To decide" are notes from checking the current code.

| # | Improvement | Size | Suggested order |
|---|---|---|---|
| A | [Save contact opens directly on the phone](#a-save-contact-opens-directly-on-the-phone) | Medium | Done, with a limit on Android |
| B | [Supporter logos on the home page](#b-supporter-logos-on-the-home-page) | Small | Done |
| C | [New visiting card designs](#c-new-visiting-card-designs) | Large | Done |
| C2 | [New profile designs](#c2-new-profile-designs) | Large | Done |
| C3 | [Print-ready visiting cards](#c3-print-ready-visiting-cards) | Medium | Done |
| D | [Prices managed in the admin panel](#d-prices-managed-in-the-admin-panel) | Large | Done |
| E | [One checkout page for all payments](#e-one-checkout-page-for-all-payments) | Medium | Done |
| F | [New landing page](#f-new-landing-page) | Medium | Done |
| G | [Google AdSense](#g-google-adsense) | Medium | Done, switched off until Google approves the site |
| H | [Search engine optimization](#h-search-engine-optimization) | Medium | Done |
| I | [Articles in the admin panel](#i-articles-in-the-admin-panel) | Large | Done, more articles to follow |
| J | [Emails to all users](#j-emails-to-all-users) | Medium | Done |
| K | [Improve appearance](#k-improve-appearance) | Large | Done |
| L | [Cloudflare](#l-cloudflare-cdn-https-security) | Medium | App changes done. The dashboard steps in L.1 are still to do |
| M | [Company registration number](#m-new-field-in-profile) | Small | Done |
| N | [Emails through Resend](#n-resend-email-api) | Small | Done, no code change |
| O | [Two-step sign-in (2FA)](#o-2fa-for-admins-and-users) | Large | Done on dev |
| P | [Affiliate program](#p-affiliate-program-postponed) | Large | Postponed |
| Q | [NFC cards](#q-nfc-cards) | Small | Done on `feature/nfc-cards`, waiting for the owner's test with a real card |
| R | [Events](#r-events) | Large | Done on dev |
| R2 | [Events: more fields, guest card, designs, sharing](#r2-events-more-fields-guest-card-designs-sharing) | Large | Done on dev |
| S | [Invitations](#s-invitations) | Large | All 3 steps (all 5 types) done on dev |
| T | [Free credits for Basic, no branding](#t-free-credits-for-basic-no-branding) | Large | Free credits, emails, limits and buying credits done on dev |
| U | [Jobs](#u-jobs) | Large | Done on `feature/jobs`, waiting for the owner's test |
| U2 | [Find jobs and SEO](#u2-find-jobs-public-job-list-and-seo) | Large | Done on `feature/jobs`, waiting for the owner's test |
| W | [Animated Profile](#w-alive-profile-premium) | Large | Done on dev (W1 to W7.2); pets on hold |
| X | [Wish cards](#x-wish-cards) | Large | Done: X1, P1, P2, P3 (motion posters: 85 wishes, each with its own special design; 63 designs) and X3 (landing page, Terms, Privacy, admin count, Deepavali article draft in `docs/articles/`) |

### A. Save contact opens directly on the phone

When a visitor taps **Save contact** on a profile:

- The contact opens directly on the phone, without downloading and opening a `.vcf` file.
- The profile photo is made small enough to fit in the contact with the other details. If the photo can't be included, the contact may open without it.

**Done** on `feature/save-contact`, as far as Android allows:

- **Contact QR code.** On the Share page, the owner chooses what a scan does: open the profile, or save the contact. Phone cameras open a contact code as a new contact, with no website and no download. Its details are fixed once it is printed, and it has no photo.
- **Save contact button on Android.** A sheet offers two options: download the contact, with the instruction to tap **Open**, or open the number in the phone app. Test steps are in the [README](../README.md#the-profile-page).
- **iPhone** is unchanged: it opens the contact directly.

**Limit:** Chrome on Android doesn't let a web page open the contact form. On a real phone (Chrome 158), every direct link we tried did nothing, asked to install an app, or fell back to the download. Scanning a contact QR code did open the form.

The visiting cards (C) can carry the contact code too.

### B. Supporter logos on the home page

- Place the logos closer together, in a compact layout.
- Always show the logos fully visible and in their own colours, with no hover effect.

**Done** on `feature/supporter-logos`.

### C. New visiting card designs

- **Basic:** one simple design.
- **Premium:** ten designs.

**Done** on `feature/visiting-cards`:

- **Basic:** Simple, a new design without a photo.
- **Premium:** Simple, plus Classic, Bold, Portrait, Corner, Wave, Executive, Glass, Ribbon, Mono and Terminal. Classic and Bold used to be open to everyone.
- Every design is shown with the owner's own details, including the locked ones on Basic.
- **Code on the back:** the owner chooses between opening the profile and saving the contact. The front always has the profile code.
- **Details:** the card shows the blood group and the full address (or only the city and country), and doesn't print the profile link as text.

### C2. New profile designs

- **Basic:** the basic profile design only.
- **Premium:** a choice of several profile designs (about ten).

**Done** on `feature/profile-designs`:

- **Basic:** the profile page as it was, so nobody loses anything.
- **Premium:** Basic, plus Split, Midnight, Minimal, Portrait, Glass, Elegant, Pop, Terminal, Magazine and Stack. They all follow the colour theme.
- The owner chooses in the profile editor, under Appearance, from a picture of each design. **Preview** shows their own profile in that design before saving, also for the locked designs on Basic.

### C3. Print-ready visiting cards

- A **Download for printing** button that gives a file the user can send to a print shop.

**Done** on `feature/print-ready-cards`:

- A PDF with the front and back at the exact size, 3.5 × 2 in (88.9 × 50.8 mm), 1/8 in (3.2 mm) bleed and cut marks, at 600 dpi. It works for every design, on Basic and Premium.
- Text, frames and codes stay clear of the edges, so a cut that is slightly off doesn't touch them.

**Limit:** colours are RGB, like on a screen. Print shops convert them to ink, so very bright colours can look a little duller on paper.

### D. Prices managed in the admin panel

- Store the prices, their Paddle price IDs and the sponsorship settings in the database.
- Change them from the admin panel, without a new deployment.

**Done** on `feature/admin-prices`. Before, they were settings in `.env` on the server, and every change needed a new deployment.

**What moved to the admin panel:**

| Setting | Before in `.env` |
|---|---|
| Premium price IDs, monthly and yearly | `PADDLE_PRICE_MONTHLY`, `PADDLE_PRICE_YEARLY` |
| Sponsorship price ID | `PADDLE_SPONSOR` |
| Prices and trial shown on the site | `PREMIUM_PRICE_MONTHLY`, `PREMIUM_PRICE_YEARLY`, `PREMIUM_TRIAL_DAYS`, `SPONSOR_PRICE` |
| How long a logo stays, and how many sponsors | `SPONSOR_DURATION`, `SPONSOR_MAX` |

**How it works:**

1. The owner creates the price in Paddle and pastes its `pri_` ID in the admin panel.
2. Softcard asks Paddle for that price and shows its amount, billing period and trial. The site then shows those values, so they can't differ from what Paddle charges.
3. A wrong ID is refused: one that doesn't exist, belongs to the other Paddle account, or has the wrong billing period.
4. The change is live after **Save**. The panel keeps a record of who changed what, and when.

- Until the first save, the values in `.env` are used, so nothing stops working.
- Only managers can change prices.
- Subscribers keep their price, and their account page shows what they pay. A sponsor who is paying the old price when it changes still gets the sponsorship.
- It also holds the two prices without a trial, for returning subscribers (`feature/one-free-trial`).
- The API key needs the permission **Prices: Read**.

**Stays in `.env`:** `PADDLE_ENV`, `PADDLE_CLIENT_TOKEN`, `PADDLE_API_KEY` and `PADDLE_WEBHOOK_SECRET`.

**Sandbox or live:** the admin panel clearly shows which one is in use, but doesn't switch it. In sandbox mode anyone can get Premium on the real site with Paddle's public test card, and real subscribers can't manage their subscription. The PC always uses sandbox and softcard.online always uses live. Each has its own database, so each keeps its own prices.

### E. One checkout page for all payments

- Every payment is completed on one page, `/checkout`: Premium monthly, Premium yearly and sponsorships.

**Done** on `feature/checkout-page`. Before, Premium was paid on the account page and sponsorships on the sponsor page, each with its own payment code.

**How it works:**

1. The account page and the sponsor form send the buyer to the checkout page.
2. It shows what they are buying, the price, the trial and the date of the next payment.
3. **Pay** opens Paddle's secure window on that page.
4. The same page confirms the payment, then says that Premium is active or that the logo is live.

- **Login:** needed to buy Premium, so that the right account is upgraded. Not needed for sponsorships or for links from Paddle.
- **Links from Paddle**, such as updating a card, open on this page too, also for people who already have Premium.
- **Reloading** the page after paying doesn't offer to pay again. It keeps waiting for Paddle's confirmation.
- **The account page** keeps showing the plan and **Manage subscription**.

**When it is released:** set the default payment link in the live Paddle account to `https://softcard.online/checkout`. See step C3 of the [Paddle guide](pg_instructions.md#c3-settings).

### F. New landing page

- Show the many new features.
- Make the page attractive for new users.

**Done** on `feature/landing-page`:

- **Pictures of the real designs:** six profile designs and six visiting cards, with a made-up person.
- **Features:** saving the contact in one tap, the contact QR code, QR codes in your own style, statistics, an address with your name, and the email signature. Each one that needs Premium says so.
- **Questions and answers** about the price, changes, printing and privacy.
- The example QR codes open the home page. Before, the example code led to a page that doesn't exist.

### G. Google AdSense

Premium is the main income. Ads come second, and never where people may sign up or pay. Premium users see no ads anywhere.

| Page | Ads |
|---|---|
| Articles (see I) | 2 to 3 on each, and one below the list of articles |
| Static QR pages | One low banner at the very bottom. None on the pages for Wi-Fi and contacts |
| Landing page | One low banner above the footer |
| Account, statistics, login, checkout | Never |
| Profiles | Never |

**Why:**

- **Account and statistics** were planned for Basic users, but Google doesn't allow ads on pages [without real content, or that are used for navigation](https://support.google.com/publisherpolicies/answer/11112688?hl=en). They could put the whole AdSense account at risk.
- **Static QR pages:** an ad script could technically read what people type there, such as a Wi-Fi password, while the page promises that nothing leaves the browser. That is why the Wi-Fi and contact pages have none. An ad near the download buttons would also get clicks by mistake, and Google can [suspend accounts](https://support.google.com/adsense/answer/1346295?hl=en) for those.

**Done** on `feature/adsense`, switched off until the owner turns it on:

- **Admin panel, Ads** (managers only): the publisher ID, an ad unit for each place, and the switch, with a history. No new release is needed after Google's approval.
- **For Google's check:** `/ads.txt` and a meta tag appear as soon as the publisher ID is saved. They load nothing from Google.
- **Places:** up to three in an article, depending on its length, and one below the list of articles. Low banners at the bottom of the home page and the static QR pages. A place without an ad unit ID has no ad.
- **Safety:** Google's script and the looser script rules it needs are only on pages with ads. All other pages keep the strict rules.
- **Consent:** Google's own message for the EU, the UK and Switzerland, with a link to change the choice later.
- **Privacy Policy and Terms** explain the ads, the cookies and how to opt out. The texts are correct before and after the switch.

**Next:** follow the [AdSense guide](adsense_instructions.md): release `dev`, write 10 to 15 articles, apply, and switch the ads on. Then compare sign-ups for a month. If they drop, remove ads.

### H. Search engine optimization

- The best possible pages for search: landing page, static QR generator and profiles.
- A `sitemap.xml`.

**Done** on `feature/seo`:

- **Static QR pages:** each type has its own address, such as `/qr/wifi`, with the form open and its own guide, tips and questions. New type: **WhatsApp**. Old links such as `/qr#wifi` lead to the new pages.
- **Sitemap** at `/sitemap.xml`. `robots.txt` points to it.
- **Link previews:** links to the site show a title and a picture in chats. Each page names its one right address, so Google doesn't see copies.
- **Profiles:** a switch under **Share > Link**, "Show in search engines", off at first and free for everyone. Only profiles with the switch on are in the sitemap. The privacy policy says so.

**Next:** more articles (see I).

### I. Articles in the admin panel

- Articles instead of fixed guides, and the owner can keep adding them in the admin panel.

**Done** on `feature/guides`:

- **Writing:** buttons for headings, lists, links, tables and pictures, with a preview that looks like the public page. Text that wasn't saved is kept in the browser.
- **Drafts:** an article is private until it is published. A published article can be changed without visitors seeing the unfinished version.
- **Pictures** are made smaller, and lose the place where they were taken. One of them can be the main picture, also for link previews.
- **Addresses:** if an article gets a new address, the old one leads to it.
- **Sitemap, link previews and the links on the QR pages** follow by themselves. The footer shows "Articles" once the first one is published.
- **Roles:** managers and editors write, viewers only look.
- **Safety:** no HTML or scripts in the text, and no pictures from other websites.

**Next:** publish the first three, then write 7 to 12 more before applying for AdSense (see G).

### J. Emails to all users

- Write an email in the admin panel and send it to all registered users.
- Mostly for changes to the privacy policy and the terms.
- Also for new features, but only to users who switched this on in their account. Off by default.

**Done** on `feature/email-users`, under **Emails** in the admin panel (managers only):

| Kind | Who gets it | Can users stop it? |
|---|---|---|
| **Important notice**: privacy policy, terms, refunds, prices | Every user with a confirmed email address | No |
| **New features** | Only users who switched it on | Yes: on the account page, or with a link in every email |

- **Writing:** the buttons known from Articles, with a preview of the real email. Text that wasn't saved is kept in the browser.
- **Before sending:** a test email to yourself. Then the page shows how many people will get it and how long it takes, and asks once more.
- **Sending:** one email every 15 seconds in the background, and at most 80 in 24 hours. The limit can be changed on the same page. It goes on after a restart, and nobody gets the same email twice.
- **Problems:** if the mail server is busy, Softcard tries again later. If it refuses the email, the sending stops and the page shows the reason.
- **Privacy policy:** it now explains the emails about new features.

**Mail provider:** Resend (see N), 100 emails a day on the free plan. Verification codes and password links count too, so keep the daily limit on the Emails page about 20% below the provider's.

### K. Improve appearance

**Now**
User chooses a design and a color, and the profile is built from those. Terminal, Pop and Basic look good with this approach, but the others don't. Profiles are made for professional people, so every design needs to look attractive and professional.

**To do**

#### 1. Themes instead of single colors
- Instead of choosing a color, the user chooses a **theme** (a combination of colors) and a **design**.
- Offer 10–20 themes.
- The profile is built from the chosen theme + design.

#### 2. Fix profile picture and company logo layout
- Profile picture position is good. Keep it large and centered.
- The company logo must **never overlap or float on top of** the profile picture.
- New logo position (pick one per design):
  - Small logo next to the company name, in the "Title · Company" line, **or**
  - Small logo in the top-left corner of the header.

#### 3. Profession option (small graphic touch)
The user also chooses a **profession**. The profile gets a small graphic element based on it.

**Rules for every profession graphic**
- One element only, placed in the header area (top-right corner or a faint pattern behind the cover).
- Never behind text or the profile picture.
- Drawn in the theme's colors at about 8–15% opacity, so it works with every theme.
- Thin line style (SVG), same stroke weight for all professions, so they look like one family.
- "None" is the default option.
- Theme controls colors; profession controls only the graphic. Any theme + profession combination must work.
- When a user picks a profession, show matching themes as "suggested" (not restricted).

**Profession list**

| Profession | Graphic touch | Suggested themes |
|---|---|---|
| None (default) | Nothing | Any |
| Business & corporate | Thin rising line chart or subtle grid | Navy, charcoal, slate |
| Technology & coding | Faint `</>` brackets or circuit lines | Dark, teal, indigo |
| Finance & accounting | Small bar chart or upward arrow | Navy, green, gold |
| Legal | Balanced scale or column outline | Burgundy, navy, black |
| Healthcare & medical | Pulse line (heartbeat) | White, teal, light blue |
| Education & training | Open book or graduation cap outline | Blue, green, warm grey |
| Engineering & construction | Blueprint grid or gear outline | Steel blue, orange, grey |
| Real estate & property | Skyline or roof outline | Navy, gold, earth tones |
| Sales & marketing | Megaphone or target rings | Red, orange, purple |
| Creative & design | Brush stroke or pen-tool curve | Coral, purple, pastel |
| Photography & media | Camera aperture | Black, warm grey |
| Music & entertainment | Sound wave or a few notes | Purple, black, magenta |
| Sports & fitness | Dynamic diagonal lines or track lanes | Red, black, energetic blue |
| Food & hospitality | Leaf, cup or fork-and-spoon outline | Warm brown, olive, cream |
| Agriculture & farming | Leaves or field rows | Green, earth, sky blue |
| Logistics & transport | Route line with dots | Orange, blue, grey |

**Why this list**
- Covers the main professions in Malaysia and Bangladesh, including agriculture (KebunTrade users).
- Each graphic is recognizable even when small and faint.
- Under 20 options keeps the picker simple. Add more later based on user requests.

#### 4. Acceptance check
- Every design × theme × profession combination looks professional (check a sample grid of screenshots).
- Logo and profile picture never overlap on any design.
- Text contrast stays readable on every theme (WCAG AA).
- Profile loads fast: graphics are small inline SVGs, no large images.

**Done** on `feature/appearance`:

- **Themes:** 19, each of two colours: the 8 from before (saved profiles keep theirs) and Navy & Gold, Charcoal & Copper, Burgundy & Cream, Forest & Earth, Steel & Orange, Plum & Coral, Clinic Blue, Olive & Sand, Espresso, Sunset and Warm Grey. The visiting cards and the email signature use them too. The second colour appears in the cover, the photo's ring and small details of Split, Glass, Elegant, Magazine and Portrait. Only Premium chooses, as before.
- **Logo:** in the top-left corner of the cover on Basic, Midnight and Pop; small, beside the company name, on the other designs.
- **Profession:** the 16 of the list above, Premium, "None" at first. One thin line drawing, at 13–35% strength depending on the background (faint on white, a little stronger on coloured covers so it can be seen), on the cover or in a corner of the header. In the editor, choosing a profession marks its three themes as **Suggested**.
- **Checked:** every design × every theme, with professions, at 320 to 1280 px: no overlaps of the logo or the drawing with text or the photo (407 screenshots, checked by a script). The tests check the contrast of every theme on white, on the dark designs and on Stack's coloured background.

### L. Cloudflare (CDN, HTTPS, security)

**Now**
Nameservers for softcard.online changed from Hostinger (hermes/artemis.dns-parking.com) to Cloudflare (audrey/quincy.ns.cloudflare.com). Waiting for Cloudflare to show the domain as active. Website and email stay hosted at Hostinger; only DNS moved to Cloudflare.

Backup: original Hostinger DNS export saved. To leave Cloudflare later: copy current records back to Hostinger, switch nameservers back, wait for propagation, THEN remove the domain from Cloudflare (never the other way round).

**To do**

#### 1. Finish setup (Cloudflare dashboard, no code)
- [ ] Wait for the "softcard.online is active" email (check NS at whatsmydns.net).
- [ ] Check all DNS records were imported, especially mail (MX, SPF, DKIM, DMARC).
- [ ] Mail-related records set to **grey cloud (DNS only)**.
- [ ] Fix "hostname not covered by a certificate" warnings: set those records (two levels deep, e.g. `x.y.softcard.online`) to grey cloud, or rename to one level if they serve web pages.
- [ ] App record (`softcard.online` / `www`) set to **orange cloud (Proxied)**.
- [ ] SSL/TLS mode: **Full** (or **Full (strict)** with a valid certificate on the server; Cloudflare Origin Certificate is free).
- [ ] Turn on **Always Use HTTPS**.
- [ ] Add a Cache Rule: **bypass cache** for `/dashboard*`, `/api*`, `/login*`, `/admin*`. The admin panel is `admin.softcard.online`, so the rule checks that host: copy it from [cloudflare-setup.md](cloudflare-setup.md#3-caching).
- [ ] **Browser Cache TTL**: Respect Existing Headers.
- [ ] Switch off **Email Address Obfuscation** (on now: it hides emails on pages with ads) and **Rocket Loader**.
- [ ] Test email: send to and from the Hostinger mailbox.
- [ ] Verify caching: check `cf-cache-status` header (HIT on CSS/JS/images).

#### 2. App changes (one Claude Code task, when time allows)
- Cache headers:
  - Static assets (hashed CSS/JS/fonts): `Cache-Control: public, max-age=31536000, immutable`
  - Public profile `/p/:slug` and `/p/:slug/contact.vcf`: `Cache-Control: public, max-age=60, s-maxage=300`
  - Login, dashboard, API, admin, anything with a session: `Cache-Control: private, no-store`
  - Never cache responses that set cookies.
- Read the real visitor IP from the `CF-Connecting-IP` header (rate limiting, logs, analytics). Trust it only from Cloudflare IP ranges.
- Force HTTPS. All generated URLs (QR codes, vCard links, emails) use `https://softcard.online`, never localhost or an IP.
- Write `docs/cloudflare-setup.md` with the dashboard steps above and how to verify caching.

Done on `dev` (`feature/cloudflare-cache`, and `fix/cloudflare-real-ip` for the visitor address). One change from the plan: profiles get `private, no-cache`, not `s-maxage=300`. A copy at Cloudflare would skip the view and save counts, and edits would show late. See [cloudflare-setup.md](cloudflare-setup.md#what-may-be-cached).

#### 3. Later, only when needed
- **Move uploads to Cloudflare R2** when server disk or bandwidth becomes a problem, or when adding a second server.
  - Free tier: 10 GB storage, 1M uploads, 10M reads per month, no egress fees.
  - Serve from `https://cdn.softcard.online`.
  - On upload: resize (max 800px; profile photo 400x400), convert to WebP, strip EXIF, target < 100 KB, content-hashed file names.
  - One-time migration script for existing uploads (safe to re-run), updates database URLs.
  - Config via `.env`: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_URL`.
- **Purge cache on profile edit** (only if profile pages are cached): call the Cloudflare API to purge `/p/<slug>` and `/p/<slug>/contact.vcf`. Token in `.env` (`CF_API_TOKEN`, `CF_ZONE_ID`), scoped to "Cache Purge" only.
- **Cloudflare Pro** ($20/mo annual, $25/mo monthly): only if image optimization or bot protection becomes necessary. Not needed now.

**Notes**
- Free plan: unmetered bandwidth, DDoS protection, free SSL, global CDN. Large files like videos aren't allowed on the free plan.
- Edit DNS records in Cloudflare from now on, not in Hostinger.

### M. New field in profile
- Company reg number
- inlcude this in profile and visiting card (small font)

Done on `dev` (`feature/company-number`). Free for everyone, up to 50 characters, shown as "Reg. No. ...". On the card it is on the back, under the company name, in all 11 designs. It isn't added to the saved contact, because contact files have no field for it.

### N. RESEND email api

- Send Softcard's emails through Resend, from `no-reply@softcard.online`. Before, they went through the Hostinger mail server.
- Changing the email provider later must need only new values in `.env`, not a new version of the app.

**Done, no code change:** Softcard sends email over SMTP, the standard way that every provider accepts. Resend works with these lines in `.env`: `SMTP_HOST=smtp.resend.com`, `SMTP_PORT=587`, `SMTP_USER=resend`, the API key as `SMTP_PASS`, and `MAIL_FROM=Softcard <no-reply@softcard.online>`. Another provider later works the same way. Replies still reach the support mailbox, because every email has it as Reply-To.

### O. 2FA for admins and users

- Users and admins can switch on two-step sign-in in their account, and switch it off when they like.

**Done** on `feature/two-factor`:

- **Authenticator app:** after the password or Google, a 6-digit code from an app such as Google Authenticator or Microsoft Authenticator. A "Forgot password" link doesn't skip it.
- **Recovery codes:** 10 codes that each work once, for a lost phone, with Copy and Download. New ones replace the old ones.
- **Changes** need the password (if the account has one) and a current code. Every change sends an email, and switching it on or off logs out other devices.
- **Lost phone and no codes:** an editor can switch it off for a user (**People > Users**), after checking it's really them; a manager can do it for another admin (**Settings > Admins**).
- **Safety:** each code works once, 10 wrong codes in 15 minutes block more tries, and recovery codes are stored only as hashes.

### P. Affiliate program (postponed)

- Users register as affiliates to promote Softcard and share an affiliate link or promo code with their audience.
- When someone they bring takes Premium and the payment arrives in Paddle (after the 7-day trial), the affiliate earns a commission.
- The commission, and for how many payments it's paid, are set in the admin panel.
- Affiliates get their own panel: statistics, earnings, settings and payout requests.
- Affiliates get a level based on their results (levels managed in the admin panel).
- From the admin panel we issue a certificate to an affiliate: a PDF, and a digital certificate that can be checked online.

**Postponed:** paying affiliates needs more preparation first. Decisions so far, for when we pick it up again:

- **Commission:** 30% of the first 3 months of a subscription. For a yearly plan: 30% of 3/12 of the yearly price.
- **Discount for the buyer:** 20% with the affiliate's link or code, for the first 3 months (a Paddle discount; the API key then needs the Discounts permission).
- **Commission based on:** what Softcard receives after Paddle's fee, not the price.
- **Joining:** right away, no approval. **Levels:** a title only (for example Bronze, Silver, Gold).
- **Payouts:** Paddle can't pay affiliates. Plan: affiliates enter payout details once; every month the admin panel lists everyone over the minimum ($20, after a 30-day wait) and makes one batch file for **Wise** (a Wise Business account is needed), uploaded and paid in one go, then marked as paid. PayPal could be a second option for other countries.
- All numbers are changeable in the admin panel. Taxes on payouts: check with an accountant.

### Q. NFC cards

- A guide for using an NFC card with Softcard, and a way to write a card from the app, so that the owner can also prepare NFC cards for customers.

**Plan:**

- **What's written:** the profile **link** (not the contact details), so the card always shows the current profile and fits even the smallest cards.
- **Write from the app:** a **Write to NFC card** button on the Share page. It works in **Chrome on Android** (Web NFC): tap the button, hold the card to the back of the phone. Other browsers don't show the button; they show the guide instead.
- **iPhone:** reads cards without any app (tap and the profile opens), but can't write from a web page. The guide explains writing with a free app such as NFC Tools.
- **Computer:** no browser can write NFC. A USB writer (for example ACR122U) with NFC Tools for PC works, as the guide explains.
- **Cards:** NTAG213, NTAG215 or NTAG216 work. MIFARE Classic 1K doesn't work with iPhones.
- **Locking:** the app never locks a card (a locked card can't be changed again). The guide explains why it isn't needed.
- **Guide:** a help article in Articles, and a short "NFC card" section on the Share page with the link to copy.
- **Testing:** the real write needs an Android phone with NFC; the owner tests it with their NFC cards before release.

**Built** (`feature/nfc-cards`): an **NFC card** tab on the profile's Share page (`#nfc`). It shows the permanent link (never the own address, which can stop working when Premium ends) with Copy, and in Chrome on Android a **Write to NFC card** button (`js/nfc.js`, Web NFC, one URL record, `overwrite: true`, never `makeReadOnly`). It waits up to 60 seconds and can be cancelled, and it explains the errors (NFC not allowed or off, card moved away or locked). Other browsers see a note and the steps for iPhone (NFC Tools) and computers (a USB writer), which cards work, and why locking isn't needed. The help article "How to make an NFC business card that opens your profile" (`nfc-business-card`) is added as a **draft** by migration 039: read it and publish it under **Content > Articles**.

### R. Events

- The owner creates an event and shares it as a link or QR code. Anyone with the link sees the event details and can join. The owner sees how many people join and the guests' details.
- Event pages can't be found in search engines; they are meant to be shared privately.

**Plan:**

- **Events page** in the app, next to Profiles. An event has a title, date and time, a place or an online link, a description, an optional cover image and the host's name.
- **Private link:** a random ID and a QR code, like profiles. Event pages are always `noindex` and never in the sitemap.
- **Joining** (no account needed): name, email, optional phone, how many people are coming, and a note. Joining is accepted right away.
- **The owner sees** the number of people coming and the guest list, and can export it as a spreadsheet (Premium).
- **Places:** optional maximum; when it's reached the page shows "Full".
- **Closing:** joining closes at a set time if given, otherwise when the event starts.
- **Emails:**
  - The guest gets a confirmation with the details and a "Can't come" link to cancel.
  - The owner gets an email when someone joins, and can switch it off.
  - These count toward the daily email limit. No reminder the day before at first.
- **Not at first:** approving guests one by one, check-in at the door, reminders.
- **Plans (quota):**

  | | Basic | Premium |
  |---|---|---|
  | Events created | 3 in total: deleting one doesn't give it back | No limit |
  | Changes to an event's details | 5 per event | 5 per event |
  | Guests per event | No limit | No limit |
  | Spreadsheet of guests | | ✓ |
  | "Made with Softcard" on the event page | ✓ | |

  Switching the owner's emails on or off isn't a change. The number of changes is set in **Settings > Usage**; how many events Basic can create depends on its credits (T).

- **Spam:** a hidden trap field for bots and a limit per visitor, as for "Share your details".
- **Privacy:** guests' details are deleted automatically 90 days after the event. The privacy policy gets a short section about event guests.
- **Sidebar:** the signed-in pages get a sidebar with every part of the app and what the account uses.

**Done** on `feature/events`, as planned above, plus:

- **Add to calendar** on the event page and in the guest's email (a calendar file), and a **Map** link for the place.
- The owner can **remove a guest**, and `forget-visitor` also deletes event guests.
- Times are shown as the owner typed them, with the time zone (for example "18:30 (GMT+6)").
- The admin panel's user page shows how many events the user has and has created.

### R2. Events: more fields, guest card, designs, sharing

- Events are incomplete: they need more fields, and contact details for the host.
- Contact person, contact email, contact number, contact WhatsApp, and a Softcard profile. Show the Softcard profile like WhatsApp: the Softcard logo and @handle.
- After joining, the guest can download an event card, keep it, and show it when they arrive at the event.
- Premium users can customize events.
- Share an event as a link, a QR code or a small event card (event name, venue, QR code), and as a printable event card like the profile visiting card.

**Plan:**

**1. More fields** (all optional except the title and the start time)

| Field | What it does |
|---|---|
| **Event type:** in person, online, or both | The page shows only what matters: the place and map for in person, the link for online |
| **Venue name + address** | Replaces the one "place" line. A **Map** button opens the address in Google Maps |
| **Online link only for guests** | The meeting link isn't on the page. Guests get it after joining, on the confirmation and in their email |
| **Price note** | Text only, for example "Free" or "$10 at the door". No payment in the app |
| **Agenda** | Up to 10 lines, each with a time and a title |
| **Extra info** | Dress code, what to bring, parking: short optional lines |
| **Questions for guests** | Up to 3 of the owner's own questions, for example "Food allergies?" or "Company name". Each can be required. Answers appear in the guest list and the spreadsheet |
| **Phone required** | On or off. Off by default, as today |

**2. Contact for questions** (shown on the event page, all optional)

- **Contact person** (name), **email**, **phone number**, **WhatsApp** (opens a WhatsApp chat).
- **Softcard profile:** the owner picks one of their own profiles (not any handle, so an event can't point to someone else's profile). The page shows the Softcard logo and **@handle** (the profile's custom address, or its ID), like the WhatsApp line, and links to the profile.
- Emails and phone numbers are shown as buttons, not as plain text, to make them a little harder for bots to collect.

**3. Event card for guests**

- After joining, the guest can **download their event card** (a picture they can keep on their phone, and a PDF to print).
- It shows the event name, date and time, venue, the guest's name, how many people are coming, and a **QR code**.
- The QR code holds a link only for that guest. Today it opens the event page with "You're on the list". Later it can be used for **check-in at the door**.
- The confirmation email also has a link to the card.

**4. Designs for Premium**

- Premium owners choose a **design** for the event page and its cards: the **colours of the visiting card designs**, one of **3 event layouts**, and their own logo. The event card then matches the owner's visiting card.
- Basic events use the standard design with "Made with Softcard", as today. Premium events don't show "Made with Softcard".

**5. Sharing**

- On the owner's event page, a **Share** section like the profile's Share page:
  - **Link:** copy, or share with the phone's share menu.
  - **QR code:** download as PNG or SVG.
  - **Small event card:** a picture with the event name, venue, date and QR code, made for messaging apps and social posts.
  - **Printable event card:** a PDF like the profile visiting card, to print and hand out or put on a poster.

**Done** on `feature/events-more`, as planned above. Also:

- The Basic standard design is the "banner" layout in teal, on the event page and on the cards.
- When Premium ends, the standard design is shown again; the owner's choice and logo are kept for when Premium comes back.
- Changed after the first review: only a front side. The owner gets an **A5 flyer** (a picture to share, and a simple one-page PDF to print, without bleed or cut marks); the guest's card has the **shape of a phone screen** (a picture to keep on the phone, no PDF). The cards are drawn in the browser.
- On the owner's page, "Share…" opens the phone's share menu where it exists.

**Later, not now:** show who's coming (first names), a waiting list when the event is full, a reminder email the day before, check-in at the door with the guest's QR code.

**Good to know:**

- Database changes: new columns on events and guests (the guests' answers). The privacy policy gets a line about the answers to the owner's questions.
- Changing these fields counts as one of the 5 changes per event, as today. Changing the design doesn't.

### S. Invitations

**Owner's request:** a live invitation that the owner shares by link or QR code. As the guest scrolls, photos, names and details come forward, move and change. Guests press **Join**, and the owner sees in the dashboard how many people are coming.

**Plan, agreed in discussion:**

- **Own place in the app:** an "Invitations" item in the dashboard sidebar, its own pages and its own reply. Behind the scenes it reuses what already works for Events: private random links, the guest list, the spreadsheet export, spam protection and the emails.
- **Quota:** Basic can create and share **1** invitation in total (deleting it doesn't give it back). Premium: no limit. Every invitation can be changed **5 times**. Choosing a palette or hiding scenes doesn't count.
- **"Made with Softcard":** always shown on Basic, never on Premium (changed in step 2: there is no switch).
- **No music or sound.**
- **Order of work:** 1. the base plus **Wedding** (it has the most scenes and proves the whole system); 2. Engagement and Birthday; 3. House party and Business. Each step can be released by itself.

**Step 1 done on `dev`** (`feature/invitations`): the base and Wedding, as planned below. Two things differ from the technical notes:

- No GSAP. A small script of our own (`invite.js`, about 60 lines for the scroll part) gives each scene its progress, and the CSS does the movement. It is lighter, needs no outside library under the strict CSP, and avoids GSAP's licence terms for products that let users build animated pages.
- The WhatsApp preview picture is the couple photo, or a designed picture for weddings (`images/invite/wedding-preview.jpg`) when there is none. A preview made for each invitation (with the names) can come later.
- **Drawings:** clean, flat SVG layers drawn by us, starting with Wedding. The owner judges them before the other types are built.

**Types and scenes:**

**Wedding** (9 scenes):

| Scene | What happens as the guest scrolls |
|---|---|
| 1. Cover | Layers of flowers and an arch move apart at different speeds, and we travel through the arch |
| 2. Names | The two names come from each side and meet; a gold line draws itself between them |
| 3. Couple photo | A small framed photo grows until it fills the screen, then the message appears over it |
| 4. Our story | The page holds still while photos come forward one by one like cards, each with a date and a line of text |
| 5. The date | Day, month and year roll into place, and the background turns from day to evening |
| 6. Programme | A line draws down the screen, and each ceremony lights up when it reaches it |
| 7. Place | The venue drawing builds up in layers, then the map button appears |
| 8. Reply | Petals settle, and the Join card rises |
| 9. Closing | All layers come back together around a thank-you message |

**Engagement / Save the date** (5 scenes): cover, names, photo, date, closing. **Done in step 2**, plus the place scene when a venue is given; Join is in the bar at the bottom.


**Birthday:** balloons rise at different depths, the age number fills with photos, photos drop in like prints, and candles light one by one before the details appear. **Done in step 2.** Without an age, the first letter of the name is filled instead.

**House party** (warm, playful, 6 scenes):

| Scene | What happens as the guest scrolls |
|---|---|
| 1. Cover | A house at dusk; its windows light up one by one as we move closer |
| 2. The door | The front door opens and we go inside, where the party title appears |
| 3. The room | String lights, plants, a speaker and a table slide in at different depths |
| 4. What's on | Food, music and games come forward one by one, each with a short line |
| 5. When and where | A wall clock turns to the party time, then the address and map button appear |
| 6. Reply | Lights dim to a warm glow and the Join card rises |

- Extra fields: what to bring, dress code, kids or pets welcome, parking.
- Option: show the full address only after the guest joins, since it is a private home.
- Also suits a housewarming, with an "Our new home" wording choice.

**Done in step 3**, as above.

**Business** (any business invitation, for example "New shop opening" or "Coffee at our office"). The owner picks an occasion, which sets the wording and the scenes:

| Occasion | Example | Scenes |
|---|---|---|
| **Opening** | "New shop opening" | 1. The logo comes together from separate pieces · 2. "You are invited", with a message and the host's name and title · 3. The building draws itself in lines, then fills with colour and light · 4. Who we are: photos and 2–3 key facts, the numbers count up · 5. Programme: a line moves down the schedule, lighting up each item and speaker · 6. Date and place: the date locks into place, then the map and parking · 7. Reply: a ribbon crosses the screen and is cut, showing the Join card |
| **Visit** | "Coffee at our office", "Visit our factory" | 1. Glass doors slide open to show the logo and a welcome · 2. Purpose: why we are inviting you, from a named host · 3. The tour: we travel through photos of the places the guest will see · 4. The day: schedule from arrival to finish · 5. Getting there: map, parking, entrance, what to bring, contact person · 6. Reply: the Join card rises |
| **Get-together** | "End-of-year dinner", "Customer evening" | Like Visit, with "What's on" instead of the tour |

- Uses the company's own logo and colours instead of the 3 palettes. The text colour adjusts so it stays readable.
- Wording: **Formal** or **Friendly**.
- Scenes without content (no programme, no photos) are skipped, so a casual invitation stays short.
- Join also asks for company and job title. Optional: dietary needs, vehicle number.

**Done in step 3**, as above. The occasion can't be changed after the invitation is created (it decides the scenes and fields). There is no separate closing scene: the reply scene ends the page with the closing words.

**Photos:** as many as each design needs, no more. For example: Wedding has a couple photo plus up to 6 story photos; Engagement 1; Birthday up to 6; House party none; Business a logo plus up to 6. Every scene must also look good with no photo, a poor photo or a very long name. Photos are made small on upload (longest side 1600 px) and loaded just before they are needed.

**Creating one:**

- Choose type → fill in names, date, place, message and photos → choose one of 3 colour palettes → preview on a phone → share.
- Scenes can be hidden or reordered in the middle. The movement can't be edited, so it always looks right.

**Join:**

- A **Join** button is always on screen. It opens a floating form, so the guest doesn't have to scroll to the end.
- The form asks for name, coming or not, how many people, and an optional short message for the host (only the owner sees it).
- The owner sees in the dashboard how many are coming and the list of replies, and can download it as a spreadsheet. Join can be switched off.

**When it ends:**

- The owner sets the date (and end time). After that, the link shows only a simple "This invitation has ended" page. No names, photos or details.
- Replies stay in the owner's dashboard for 90 days after the date, then they are deleted with the photos. The owner can download the list before that.

**Scroll rules:**

- Normal phone scrolling is never slowed down or taken over. Only the content responds.
- The page holds still for at most 2 scenes in a row, so guests never feel stuck.
- Important details are readable whenever the guest stops.
- A small button jumps straight to date and place.
- The whole invitation takes about 60–90 seconds to scroll.

**Technical:**

- GSAP with ScrollTrigger for the scroll control (free to use, served from our own site because of the strict CSP). Layered SVG and images, no video.
- Animate only position, size, rotation and opacity, to stay smooth on mid-range Android phones.
- Allow for the phone's address bar hiding and showing, which can make scenes jump.
- People who switch off motion on their phone get gentle fades.
- Private random link, `noindex`, never in the sitemap, with a designed preview image for WhatsApp.

**Not at first:** more types, music, a guest's name on the cover, a photo wall or public wishes, video download.

**Good to know:** new database tables for invitations, their photos and replies. The privacy policy gets a short section about guests' replies and when they are deleted.

### T. Free credits for Basic, no branding

Basic users get a number of free credits to spend on any feature except profiles (profiles keep their own limit, 3 on Basic), for example an event or an invitation. When the credits run out, they can buy more and keep using the features without becoming Premium. Because of this, there is no Softcard branding on any plan, Basic included.

**Done on dev (`feature/credits`):**
- A manager sets the free credits under **Settings > Usage** (3 at first). Credits left = free credits + credits added − credits used. A change to the setting applies to every Basic account at once.
- A new event costs 1 credit, a new invitation 1 (`COSTS` in `softcard/usage.py`). Deleting one doesn't give its credit back. Events and invitations made before credits use none. Premium has no limit and uses none.
- Every use and every addition is a line in `credit_entries`, so the admin panel shows each user's history. Editors can add credits on a user's page, with a note.
- **Settings > Usage** also switches the optional emails on or off: shared contact details, event: somebody joined, event: the guest's confirmation, invitation: a guest replied. Sign-up codes, password links, a new email address and two-step sign-in are always sent. When an email is off, users don't see the option to get it.
- No Softcard branding on any plan.
- **Settings > Usage** also holds the limits that were server settings before: profiles on Basic (3) and Premium (25), changes to an event's or invitation's details (5 each), and the days a Basic event or invitation stays live (90 each). The days count from when it was made, and its date must fall within them, so an event can't be moved to a new date and used again. After them, guests see that it has ended and the owner can't change it. Premium has no end; when an account becomes Premium, what it made on Basic has no end either. What was made before this release has no end.

- **Account > Credits** shows what's left, the history (free credits, gifts, purchases, each event or invitation; gift notes stay admin-only) and the packs to buy.
- **Buying credits:** up to 3 packs, set in the admin panel under **Prices > Credit packs**: one product in Paddle with a one-time price per pack, and the number of credits typed next to each price ID. Checkout is `/checkout?credits=pack1` (Basic only). The webhook (or the daily payments check) adds the credits of the price, times the quantity, with the Paddle transaction ID as the reference, so a payment counts once. The number of credits always comes from our saved prices, never from the browser, and a pack that was replaced still counts for payments already started. Bought credits don't expire and aren't refundable (Terms 4b, Refund Policy 4). A refund in Paddle doesn't remove credits by itself.

### U. Jobs

**Decisions (agreed before building)**

- **Plans:** on Basic, publishing a job costs 1 credit (a draft is free), and the last date to apply must fall within the days a Basic job stays live (90 by default). Premium has no limit. Settings > Usage gets "Days a Basic job stays live" and "Changes to a job's details", like events.
- **Applicants confirm their email.** An application reaches the employer only after the applicant clicks the link in the one email Softcard sends. That link confirms the application and is also the tracking link. The PDF is downloaded from the tracking page, never attached. Unconfirmed applications are deleted after 48 hours and don't count for "one application per email", so a stranger's email can't be used to block the real person. The page after submitting says "Check your email" and offers "Send the email again" (2 tries).
- **Switch "Job application confirmations"** in Settings > Usage (emails). On (default): applicants confirm by email as above. Off, or when the day's emails are near the limit: no email is sent, the application goes straight to the employer marked "Email not confirmed", and the page shows the tracking link and document right away.
- **No Softcard account needed** to apply. Later, signing in could fill in the form, but it will never be required.
- **Bot check:** a hidden trap field and a minimum time to fill in the form, plus rate limits per visitor and per email. Cloudflare Turnstile later, if spam still gets through.
- **The owner can delete a fake application**, which frees that email for the job.
- **Legal pages:** the Privacy Policy and Terms get a Jobs section before release: the employer decides about the applications, Softcard stores them and deletes them 6 months after the job closes, and employers may not ask for money.
- These decisions replace section 3's "the page shows the document and tracking link" and "the document attached": with confirmation on, both come through the email's tracking link.

**Order of work** (each step merged into dev on its own)

1. Job post, public job page, "Report this job", "Never pay money". One migration with all the jobs tables.
2. Application form, confirm email, tracking page and document
3. Applicant list and detail page, export
4. Interviews and "Update applicant"
5. Text, image and flyer
6. Find jobs list, filters, fixed country, city, remote and job type pages (U2)
7. SEO (JobPosting data, jobs sitemap), admin approval and reports (U2)

**Plan**

- Tables (migration 033): `job_posts` (the post; `jobs` was already taken by background tasks; contacts with "show on page" switches, form settings and up to 5 questions, status, Find jobs switch, approval, live until, posting and closing dates), `job_applications` (number, hashed tracking code, fields, answers, status, rating, notes; one confirmed application per email per job), `job_events` (status history, with what the applicant sees), `job_interviews`, `job_reports`.
- Owner pages: `/dashboard/jobs`, `/dashboard/jobs/new`, `/dashboard/jobs/<number>`, `/dashboard/jobs/<number>/applicants`, `/dashboard/jobs/<number>/applicants/<seq>`, and Jobs in the dashboard sidebar.
- Addresses: the job number identifies the job, so `/jobs/<any words>-1042` redirects to the current words; no table of old addresses is needed.
- Tracking codes are made from `SECRET_KEY` and the application (only a hash is stored), so "Update applicant" can send the link again. Changing `SECRET_KEY` makes every tracking link stop working.
- Public pages: `/jobs/<title-company-city-1042>` (job and form), `/track/<code>`, `/jobs`, `/jobs/<country>[/<city>]`, `/jobs/remote`, `/jobs/<job type>`, `/sitemap-jobs.xml`. Admin: `/admin/jobs`.

---

**Purpose**

- Companies often post jobs on social media and get replies in Messenger, WhatsApp and phone calls, which are hard to organize. With Jobs, the owner posts a job vacancy on Softcard and shares it anywhere. Anyone can apply without an account. The owner sees, sorts and tracks all applicants in one place.
- Names: "Jobs" in the app menu, "Job vacancy" on the public page, "Apply on Softcard" on images and flyers.
- Professional look, the same for every job. No themes or customization, only the company logo.
- No file uploads from applicants.
- Softcard sends one email per application: the confirmation to the applicant. All later messages are sent by the owner from their own email or WhatsApp.

---

**1. Job post**

| Field | Required | Type |
|---|---|---|
| Job title | Yes | Text |
| Company name | Yes | Text, filled from the owner's profile |
| Company logo, website, about the company | No | |
| Job type | Yes | Full-time, part-time, contract, internship, temporary |
| Workplace | Yes | On-site, hybrid, remote |
| City and country | Yes, unless remote | Text and choice |
| Number of vacancies | No | Number, default 1 |
| Salary | Yes | Range, fixed amount or "Negotiable", with currency and period |
| Minimum experience | No | Years, or "Freshers welcome" |
| Education needed | No | Choice |
| Duties | Yes | Text with simple lists |
| Requirements and skills | Yes | Text with simple lists |
| Benefits, working hours | No | Text |
| Last date to apply | Yes | Date and time zone |

Contact details:

| Field | Required | Notes |
|---|---|---|
| Contact person | Yes | Name, and job title if wanted |
| Email | Yes | Used in messages to applicants |
| Tel | No | With country code |
| WhatsApp | No | "Same as tel" checkbox |
| Softcard | No | The owner picks one of their own profiles |

- Each contact detail has a "Show on job page" switch. Contact person is on by default, the others are off.
- All filled-in contact details appear in messages to applicants and on the tracking page.
- Every job gets a job number and a permanent link and QR code.
- Job status: Draft, Open, Paused, Closed. The job closes by itself after the last date. A paused or closed job page stays online and says that applications are paused or closed.

**2. Application form**

Always required: full name, email, phone with country code, current city, total experience in years.

The owner sets each of these to Required, Optional or Hidden:

- Highest education
- Work history: up to 3 jobs (title, company, from, to)
- Skills
- Profile link: LinkedIn, Softcard, portfolio or an online CV
- Expected salary (number, in the job's currency)
- Can start from (now, 2 weeks, 1 month, 2 months or more)
- Short message (up to 500 characters)

Rules:

- The owner can add up to 5 questions: yes/no, choice, number or short text.
- Do not include fields for ID number, bank details, religion, marital status, age or photo.
- Before submitting, show the email address and ask "Is this email correct?"
- One application per email for each job. A second try says that this email has already been used, and shows no earlier details.
- The form must be quick and easy on a phone.

**3. After applying**

- The page shows the application number, a large "Download application document" button and "Track your application".
- Softcard sends one confirmation email with the job title, application number, tracking link and the document attached.
- If the email is delayed or the address is wrong, the document download still works on the page.

**4. Application document (PDF, A4, one page if possible)**

- Title "Job application", application number, date and time applied.
- Job: title, job number, company, location, job type, salary, date posted, last date, job page address as text.
- Applicant: everything they submitted.
- QR code that opens the tracking link, with the text "Scan the QR code to check your application status".
- Notes at the bottom:
  - "Keep this document private. Anyone who scans the code can see your application status."
  - "This confirms that the application was submitted. It is not a job offer."

**5. Tracking page**

- Opens only with the applicant's private link or its QR code. There is no form anywhere to look up an application.
- The link contains a long random code, not the application number. The page is `noindex`, never in the sitemap, and repeated wrong attempts are limited.
- Shows: applicant name, job title, company, application number, date applied, current status, status history with dates, interview details and the employer's contact details.
- Does not show the applicant's email, phone or answers, because other people may see the document.
- The applicant can:
  - answer an interview invitation: "I will come", "I can't come" or "Ask for another time"
  - add the interview to their calendar
  - withdraw the application
- Each answer, and withdrawing, asks for confirmation.
- The page works after the job closes, until the application is deleted.
- If the owner scans the code while signed in, it opens that applicant's detail page in their account.
- If an applicant loses the link, they contact the employer, who can send it again with "Update applicant". The job page never offers to find it.

**6. Applicant list**

- Columns: name, experience, expected salary, can start from, city, applied on, rating, status, interview.
- Sort by any column. Filter by status, experience, education and answers to the owner's questions.
- Search by name, email, phone or application number.
- Count for each status at the top. New applicants show as a number in the app, not by email.
- Selecting several applicants is only for changing their status. Their tracking pages update immediately, but no email is sent. Ask for confirmation first, and show how many applicants will be changed.
- Export as a spreadsheet.
- On a phone, the table becomes cards.

**7. Applicant detail page**

- All submitted details, interview, applicant's answer, private notes, a 1–5 rating and the history with dates.
- "Previous" and "Next" move through the applicants in the current sort and filter order.
- Status, rating, notes, "Invite to interview", "Update applicant", Call and WhatsApp are always easy to reach, also on a phone.
- Notes and ratings are never shown to the applicant.

**8. Applicant status**

| Owner's status | What the applicant sees |
|---|---|
| New | Application received |
| Shortlisted | Shortlisted |
| Invited | Invited to an interview |
| Interviewed | Interview completed |
| Selected | Selected |
| Hired | Hired |
| Not selected | Not selected this time |
| Withdrawn | Withdrawn |

- When the owner changes the status, the tracking page shows it immediately.
- Changing to "Not selected" asks first: "[Name] will see this on the tracking page. Continue?"
- After changing one applicant's status, offer "Update applicant" so the owner can also send a message. This is optional.
- The owner can move an applicant to any status, forwards or back.
- If a status is corrected, the applicant's page shows only the correct one. The owner's history keeps both.

**9. Inviting to an interview**

1. The owner opens an applicant's detail page, reviews the details and clicks "Invite to interview".
2. They enter date, time, time zone, type (in person, phone, video), place or link, and a note for the applicant.
   - The form remembers the type, place, link and note from the last invitation for the same job.
   - It warns if another applicant for this job already has that time.
3. Softcard saves the interview, sets the status to Invited and opens "Update applicant" with the invitation ready.

- The interview appears on the tracking page as soon as it is saved.
- The applicant's answer shows on the detail page and in the applicant list.
- Changing or cancelling an interview updates the tracking page and opens "Update applicant" with the right message ready.

**10. "Update applicant" button**

- Only on the applicant's detail page. Applicants are contacted one at a time. There are no group emails.
- It creates a message from the latest status, with the applicant's name, job, interview, contact details and tracking link filled in. The owner can choose another message type and edit the text.
- The tracking page is already up to date, so the message is only to tell the applicant.
- Send from: email app, Gmail, Outlook or WhatsApp. The address, subject and text are already filled in. "Copy message" is always available.
- Keep messages short, because email links have a length limit.
- Softcard can't know if the email was sent, so the history says "Email opened", not "Email sent", with the message type and date.

Every message ends with:

Track your application: [tracking link]
[Contact person], [Company name]
[Email] [Tel] [WhatsApp] [Softcard link]

Leave out contact details that are empty.

Message types:

| Type | Subject | Text |
|---|---|---|
| Under review | Your application for [Job title] | Dear [Name], we are reviewing your application for [Job title], which we received through Softcard on [date]. We will contact you when there is news. |
| Shortlisted | You are shortlisted: [Job title] | Dear [Name], good news. You are shortlisted for [Job title]. We will contact you soon about the next step. |
| Interview invitation | Interview invitation: [Job title] | Dear [Name], thank you for applying for [Job title] through Softcard (job no. [number], posted on [date]). We would like to invite you to an interview on [date] at [time], [place or link]. Please open your tracking link and tell us if you can come. |
| Interview changed | New interview time: [Job title] | Dear [Name], your interview for [Job title] has changed. It is now on [date] at [time], [place or link]. We are sorry for the change. Please confirm on your tracking link. |
| Interview reminder | Reminder: your interview for [Job title] | Dear [Name], this is a reminder of your interview on [date] at [time], [place or link]. |
| Interview cancelled | Interview cancelled: [Job title] | Dear [Name], we are sorry, but your interview on [date] at [time] is cancelled. We will contact you if there is a new date. |
| Selected | You are selected: [Job title] | Dear [Name], congratulations. You are selected for [Job title]. We will contact you about the next steps. |
| Not selected | Your application for [Job title] | Dear [Name], thank you for your interest in [Job title] and for the time you gave us. We are sorry to tell you that you are not selected this time. We wish you success in your search. |
| Own message | [Empty] | The owner writes it. |

**11. Sharing the job**

- **Text:** a ready post with title, company, location, salary, last date and link, with a Copy button.
- **Image:** job highlights, QR code, short link and "Apply on Softcard". Square, for social media. Next to the download, remind the owner to add the link in the post text too.
- **Flyer:** A4 and A5 PDF with more details, a large QR code and the link in print, to hand out or put on a notice board. It must also be clear in black and white.
- The QR code on the image and flyer opens the job page.
- Links shared on social media show a preview with title, company and location.
- Job pages are `noindex` by default. The owner can switch on "Show in search engines".

**12. Safety and privacy**

- Only the owner can see the applicants of a job, after signing in.
- The form says who receives the details and when they are deleted, and asks for agreement.
- Applications are deleted 6 months after the job closes. The owner sees a notice in the app 14 days before.
- Rate limit and bot check on the application form.
- "Report this job" on every job page.
- Every job page shows: "Never pay money to apply for a job."
- The owner's email must be verified before publishing a job.
- Escape all text from applicants. Allow only http and https links. In spreadsheets, block cells that start with = + - @.

**13. Not at first**

- Team members managing the same job
- A public list of all jobs
- Interview times that applicants choose themselves
- Automatic scoring of applicants

**14. How to build it**

- Follow the app's existing design, code style and security rules.
- Before writing code, show me your plan: database tables, pages, routes and the order of work.
- Suggested order:
  1. Job post and public job page
  2. Application form, confirmation email, document and tracking page
  3. Applicant list and detail page
  4. Interviews and "Update applicant"
  5. Text, image and flyer
- Test each part on a phone and a computer before starting the next.

### U2. Find jobs (public job list) and SEO

This part is added to "U. Jobs". Where the two are different, follow this part. It replaces:
- Section 11: "Job pages are noindex by default. The owner can switch on Show in search engines."
- Section 13: "A public list of all jobs" is now included.

**E1. Employer's choice**

- One switch when publishing a job: "Show in Find jobs and on Google". On by default, and easy to see before publishing.
- On: the job is in the Find jobs list, in the sitemap and open to search engines.
- Off: only people with the link or QR code can find the job. It is `noindex`, and not in the list or the sitemap.
- The owner can change it at any time.

**E2. Find jobs page**

- Add "Find jobs" to the main menu of the home page, on computer and phone, and to the footer. No account needed.
- Search box: job title, skill or company. Second box: city or country.
- Filters: job type, workplace, country, city, minimum experience, education, salary range, date posted. Remote jobs are easy to select.
- Salary filter works only within one currency. Jobs with "Negotiable" salary can be included or left out.
- Sort by newest (default) or last date to apply.
- Each job in the list shows: logo, title, company, location, job type, salary, date posted, last date.
- Show the number of results, the active filters and a "Clear all" button. If nothing is found, suggest removing a filter.
- On a phone, filters open in a panel.
- Only open jobs with the switch on are listed. Paused, closed and reported jobs that are hidden are not shown.
- Clicking a job opens its normal job page, where the visitor applies as in section 2.
- "Post a job" button for employers.

**E3. Job page additions**

- Links back to Find jobs and to the city page, up to 5 similar open jobs, and a Share button.
- If the switch is off, do not show similar jobs or links to the list.
- When a job is remote, ask the owner one more required field: "Applicants can be from" (one or more countries).

**E4. SEO for each job page (switch on)**

- Readable, permanent address: `/jobs/job-title-company-city-1042`. If the title changes, old addresses redirect to the new one.
- Page title: "[Job title] at [Company], [City] | Softcard". Unique description with job type, salary and last date.
- One H1 with the job title, clear headings, and all job text in the HTML from the server, not loaded later by JavaScript.
- Canonical address, breadcrumbs, and a preview image for social media.
- Add `JobPosting` structured data (JSON-LD), only on single job pages:
  - title, description (the full text), datePosted, validThrough, employmentType
  - hiringOrganization with name, logo and website
  - jobLocation, or for remote jobs jobLocationType and applicantLocationRequirements
  - baseSalary only when a real salary is given, never for "Negotiable"
  - identifier (job number), directApply
- Structured data must always match what visitors see on the page.
- Never change the posting date unless the job is really posted again.
- When a job is paused, closed or past its last date: remove the structured data at once, set `noindex` and remove it from the list and sitemap. The page itself stays online and says it is closed.

**E5. SEO for the list pages**

- `/jobs` is indexable, with its own title, description and short introduction.
- Create fixed pages for useful searches, for example `/jobs/malaysia`, `/jobs/bangladesh/dhaka`, `/jobs/remote` and `/jobs/internship`. Each has its own title, heading, short introduction and links to related pages.
- A fixed page is indexable only when it has at least 5 open jobs. Below that it is `noindex`.
- Pages with filters or search words in the address are `noindex`, so search engines don't find thousands of similar pages.
- Page numbers are normal links that search engines can follow.
- Do not put `JobPosting` structured data on list pages.

**E6. Technical SEO**

- A separate jobs sitemap that updates when a job is published, changed or closed, with real change dates.
- Fast pages: small images, little JavaScript, good Core Web Vitals on a phone.
- Never index application forms, tracking pages, application documents or the owner's pages.
- Test with Google's Rich Results Test, and check Search Console after launch.

**E7. Quality and safety of the public list**

- The first public job from each new account is checked by an admin before it appears in Find jobs and on Google. The job link works immediately, so the owner can already share it.
- After one approved job, later jobs appear immediately.
- Admin page: jobs to check, reported jobs, with Approve, Hide and Block account.
- After 3 reports from different visitors, a job is hidden from the list until an admin checks it.
- Not allowed: jobs that ask for money, jobs without a real company or duties, copies of the same job, and adverts that are not jobs.
- "Report this job" and "Never pay money to apply for a job" stay on every job page.

**E8. Not at first**

- Job alerts by email
- Saved jobs
- Public company pages with all their jobs

### V. Loopholes and profit (from the financial report, 27 December 2026)

The financial report (kept on this PC only) says profit depends most on, in this order: **more free sign-ups, more upgrades to Premium, more yearly plans, then fewer cancellations**. Each point was checked against the code on 27 December 2026.

Free credits for a new account are now **1** (set by the owner under **Settings > Usage**; the code's default is still 3).

**To do now, in this order:** V1, V2, V3, V4. The other ideas are kept further down, hidden in a comment, to study later.

#### V1. Trial: events, invitations and jobs follow the Basic rules until the first payment

- **The loophole today:** a trial counts as Premium (`trialing` is in `ACTIVE_SUBSCRIPTION`, [repo.py](../softcard/repo.py)). Events, invitations and jobs made during it use no credits and get no end (`usage.live_until`, [usage.py](../softcard/usage.py)), and starting a trial also removes the end of what was made before (`_sync_premium`). When the trial is cancelled, nothing puts an end back, and without an end the date can be moved anywhere within the 5 changes.
- **It can be repeated with another email:** the trial is refused only when *the same account* had a subscription before (`offer_to`, [pricing.py](../softcard/pricing.py)). A new account is a new Paddle customer, and as far as we know Paddle doesn't stop the same card on another customer. Email codes, the sign-up limit per visitor address and Paddle asking for a card slow it down, but don't stop it.
- **The rule:** during the trial, **events, invitations and jobs follow the Basic rules**:
  - each new one uses a credit (or needs a credit pack);
  - it ends after the Basic number of days (90, **Settings > Usage**), and its date must fall within them (`check_live`, as on Basic);
  - starting a trial no longer removes the end of what was made before.
- **Everything else in Premium stays in the trial:** designs, sections, themes, custom QR, own address, 25 profiles, spreadsheets, statistics charts.
- **At the first payment** (the subscription becomes `active`) the account is unlimited, as today: what was made before loses its end (the existing step in `_sync_premium`, moved to the first payment). Credits used during the trial are not given back.
- **Complimentary Premium** (given in the admin panel) stays unlimited at once.
- **Where:** one check "is this account Premium **and paid**" (a paid subscription: `active` or `past_due`, or complimentary Premium) used by `usage.py` (credits, end date), `events.py`, `invitations.py`, `jobs.py` and `_sync_premium`. The plan box in the sidebar and the create forms say "Trial: uses credits until your first payment".
- **Text for the customer:** on the checkout and account pages, and in the Terms: "Unlimited events, invitations and jobs start after your first payment. During the free trial they use credits, like on Basic."
- **Set-up, no code:** create **Premium monthly, no trial** and **Premium yearly, no trial** in Paddle and add them under **Settings > Prices**, so an account can't start a second trial.
- **What is already made during trials before this release** keeps working as it is.
- **Tests:** trial → event uses a credit and has an end; trial with 0 credits → asked for credits or the first payment; first payment → ends removed; cancelled trial → items keep their Basic end; complimentary Premium → unlimited.
- **Measure:** share of trials that become paid (V3).
- **Size:** medium. **Legal pages:** Terms (trial) change: set the date on release day.

#### V2. Job page: remove "Made with Softcard"

- The footer of the public job page ([job_public.html](../softcard/templates/job_public.html), line 120) still links "Made with Softcard". Every other page lost it (T: no branding on any plan). Remove it; "Report this job" stays.
- **Size:** small.

#### V3. Analytics in the admin panel: where sign-ups and income come from

- **Today:** there is no record of where a sign-up came from, and no income report in the admin panel (income is only in Paddle).
- **Where a visitor came from:** on the first visit, remember the source in a first-party cookie for 30 days, and save it on the account at sign-up:
  - `?ref=...` on Softcard's own links (for example `ref=job`, `ref=event`, `ref=invitation`, `ref=profile`, `ref=friend` for V4);
  - `?utm_source` / `utm_campaign` from ads (Google Ads adds `gclid`: counted as "Google Ads");
  - otherwise the site that sent the visitor (Google search, Facebook, WhatsApp, another site) or "direct";
  - the first page they opened (home, an article, a job, a profile, an event, an invitation, static QR).
- **Income**, from the Paddle webhooks that already arrive (`subscription.*`, `transaction.completed`): save each payment with its product (monthly, yearly, credit pack, sponsor), amount, currency, Paddle's fee and tax if Paddle sends them, and the buyer's country.
- **A new admin page (Overview > Analytics)**, per month (and this month so far):
  - income: total, after Paddle's fee, per product, per source, per country;
  - sign-ups per source and first page;
  - the steps: sign-up → first profile / event / invitation / job → trial started → first payment → monthly or yearly → credit packs → cancellations, with the share at each step, per source;
  - Premium customers now (monthly, yearly, trial, complimentary), MRR, cancellations this month.
- **Privacy:** a line in the privacy policy (how the visitor found Softcard is saved with the account). First-party only, no outside service, nothing about guests.
- **Size:** medium (migration: source columns on users, a payments table; the webhook; one admin page).

#### V4. Referral: invite people, get a credit for each month they pay

- **The idea:** every account gets a personal invite link (Account page). When someone signs up with it and **pays** for Premium, the person who invited them gets **1 credit for each month the new customer pays**. Credits cost Softcard nothing, and there is no money to pay out (unlike the affiliate program, P).
- **How it works:**
  - the link is `softcard.online/?ref=friend&by=<code>`; the code is saved on the new account at sign-up (V3);
  - a credit is added when the friend's payment arrives (`transaction.completed` for their subscription), in the credit history with the note "Invited <first name or email start> paid for Premium";
  - trial days give nothing: only payments count;
  - the inviter sees how many people joined with their link, how many pay, and the credits earned.
- **Rules against abuse:** no credit for inviting yourself (the same account, or the same Paddle customer or email); the friend must confirm their email; a refunded payment takes the credit back if it isn't used yet.
- **Decided:** 1 credit for each month the friend pays.
- **To decide before building** (see the questions below).
- **Size:** medium.

**Questions for V4** (built with these answers, to change if you want: yearly = 12 credits at once; Premium users can invite too and the credits wait for later; no limit; credit packs don't count; nothing extra for the friend):

1. A friend who pays **yearly**: 12 credits at once, or 1 a month for 12 months?
2. Can **Premium** users invite too? They have no use for credits while they're Premium (the credits stay for later), or should they get something else?
3. A limit, for example at most 10 paying friends, or 50 credits a year?
4. Do credit packs the friend buys count too, or only Premium?
5. Should the friend get something for joining with a link (for example 1 extra free credit)?

<!--
Kept aside for later, to study. Not planned yet.

**Also found: extra profiles stay after a trial.** During a trial up to 25 profiles can be made. When it ends, the Basic limit only stops new ones (profiles.py, create); all 25 stay live without the Premium sections. Idea: profiles beyond the Basic limit pause, newest first, until Premium or until the owner picks which stay.

**Disposable email addresses** aren't blocked at sign-up. A list of throw-away email domains would make repeated accounts harder.

**V1.2 One trial per account: needs the "no trial" prices**

- **Today:** the code only gives a second trial when **Premium monthly, no trial** and **Premium yearly, no trial** aren't set ([pricing.py](../softcard/pricing.py)). No code needed: create those two prices in Paddle (same amount, no trial) and add them under **Settings > Prices**.
- **Later, if it happens:** new accounts with a new email get a new trial. Paddle asks for a card, which limits this. If it becomes common, check the Paddle customer's email and earlier subscriptions before giving a trial.
- **Effect:** medium. **Effort:** none now (settings).

**V1.3 New accounts for free credits**

- **Today:** each new account gets the free credits (now 1). An email must be confirmed (code) or come from Google, and sign-ups are limited per visitor address.
- **Suggestion:** nothing now. Watch the admin numbers: many accounts with one event each and no profile is the sign. Then lower the free credits (a setting) or give the free credits only after the email is confirmed and a first profile exists.
- **Effect:** low for now. **Effort:** none (setting).

**V2.2 Sell the yearly plan first**

- **Today:** the account page already shows yearly first and marks it as best. The landing page shows the monthly price large and yearly as "or $28/year".
- **Change:** on the landing page and the checkout, show yearly first with its price per month ("$2.33 a month, billed $28 a year", or "$3.25 a month" at $39), and monthly as the other choice. One yearly sale keeps about $36.55 at once against about $28.74 over a year from an average monthly customer.
- **Improves:** share choosing yearly (rank 3).
- **Effect:** medium. **Effort:** small (templates only).
- **Risks:** none if both prices stay clearly visible.
- **Measure:** share of yearly among new Premium (V3).

**V2.3 Invite guests to make their own, at the right moment, without branding the pages**

- **Today:** nothing on the public pages points to Softcard (no branding on any plan). Every guest, applicant and visitor sees a Softcard page, and that is the largest free source of sign-ups.
- **Change:** no badge on the pages themselves. Instead, one quiet line **after** the guest has done something, on Softcard's own confirmation screens and emails:
  - after replying to an invitation: "Planning your own celebration? Make a free invitation" (`?ref=invitation`)
  - after joining an event, and on the event card: "Make a free event page"
  - after applying for a job, on the tracking page: "Make your own free profile" (job seekers need one)
  - after saving a contact or sharing details on a profile: "Get your own free card"
  - the ended-invitation page (`invite_ended.html`): "Make your own invitation"
- **Improves:** free sign-ups (rank 1).
- **Effect:** high. **Effort:** small (a line in 5–6 templates and 3 emails).
- **Risks:** the owner's guests must not feel used: one line, no pop-up, never on the invitation or profile itself, never using the guest's details for marketing.
- **Measure:** sign-ups per `ref` (V3).

**V2.4 Trial reminder on day 5**

- **Today:** no email during the trial ([email templates](../softcard/templates/email/)).
- **Change:** one email 2 days before the first charge: what the person has made so far (profiles, events, invitations, jobs, views), the date and amount of the charge, the yearly offer, and a clear "Cancel" link. This also keeps the trial honest.
- **Improves:** trials that become paid; yearly share; fewer refund requests.
- **Effect:** medium. **Effort:** small (a daily job, one email). One email per trial.
- **Measure:** trial → paid, and refunds in Paddle.

**V2.5 Email limit: keep sign-up codes safe**

- **Today:** job confirmations stop near the day's limit ([job_applications.py](../softcard/job_applications.py)), and emails to all users have a day limit. Other optional emails (contact shared, guest joined, reply, guest confirmation) don't check the limit, so a busy event could use the day's emails and block sign-up codes.
- **Change:** one rule for all optional emails: stop them when the day is near the limit (for example 80%), and keep the rest for codes, password links and payment emails.
- **Improves:** free sign-ups (protects them). **Effect:** medium (a busy day is when it matters). **Effort:** small.
- **Measure:** no sign-up code ever skipped (log).

**V2.6 Before cancelling: ask why, offer yearly**

- **Today:** cancelling happens in Paddle's page (Account > Manage subscription).
- **Change:** a "Cancel Premium" button on the account page that opens one short screen: an optional reason (5 choices), the yearly plan if they're monthly, and **Cancel** as the main button. Then cancel at the end of the period through Paddle's API. Cancelling must stay one click from that screen.
- **Improves:** fewer cancellations, yearly share, and the reasons tell what to build.
- **Effect:** medium over time (low before June: few customers yet). **Effort:** medium.
- **Risks:** must not feel like a trap (Paddle's rules and the owner's own "no tricks").

**V2.8 Search pages for invitations, cards and hiring**

- **Today:** articles and the Find jobs pages exist.
- **Change:** a few fixed landing pages that answer searches: "online wedding invitation", "birthday invitation with RSVP", "digital business card with QR code", "free job post", each with a real example (placeholder names) and a "Make yours free" button, in the sitemap. Then articles in the same topics for Malaysia, Bangladesh and the Philippines.
- **Improves:** free sign-ups. **Effect:** medium, slow (months). **Effort:** medium (pages) plus writing.

**V2.9 One pass for one event or wedding (decide later)**

- The report suggests a one-time pass at about $9.99. But one month of Premium costs less and gives everything, so nobody would buy the pass today. It only makes sense after V1.1, or if Premium is priced higher. **Wait for real numbers** (V3) before building it.

**V2.10 No code: settings and set-up**

- Off-server backups: `BACKUP_REMOTE` already exists in `backup.sh`. Set it up with rclone, for example to Cloudflare R2 (10 GB free), as in [infra/README.md](../infra/README.md#backups). One failure could lose all data today.
- Free credits: already lowered to 1 (**Settings > Usage**); look again once there are real numbers.
- Reviews: ask the first happy customers for a review (Google or Trustpilot), by a personal email from the owner, not an automatic one.
- Ask Paddle for a lower fee on small prices (see "Prices, no code needed" above).
-->

### W. Alive profile (Premium)

**Shown to users as "Animated Profile"** (decided 29 December 2026). The code, the tables and the links (`/a/…`, `/dashboard/alive`) keep the name "alive". In the sidebar it comes right after Profiles.

An **alive profile** is a profile page with a 3D character that stands for the owner and introduces them: "Hi, I'm Your Name. This is my profile. Would you like to know more about me?" Then it shows a menu (photo, about me, contact, skills, work, education, certifications, ...). When the visitor picks something, the character steps aside, points and opens it, and the menu stays on screen for the next choice. Nothing like this exists in Blinq, Popl, HiHello or Linq. It's meant to be the feature people share, and the main reason to choose Premium.

Agreed with the owner on 28 December 2026:

- **It's a separate product**, not a mode of a normal profile. It has its own link, QR code, card and statistics, and normal profiles, their QR codes and visiting cards stay as they are.
- **Details can be copied from a normal profile** when it's made ("Start from profile: [pick one]" or "Start empty"). After that the two are separate: changing one doesn't change the other. A **Copy again from profile** button brings the details over again, after asking first.
- **Link:** `/a/<id>`, short so the QR code stays simple when printed small. **Own address** on Premium: `/a/your-name`, with the same rules as `/p/your-name`.
- **Plans:** Premium (the free trial included) can have **1** alive profile. It can be changed as often as needed (no limit of 5 changes) and deleted, and deleting it frees the place for a new one. The number is a setting under **Settings > Usage** (default 1). Basic: the creator page explains the feature, links to **/sample** and asks for Premium.
- **When Premium ends:** the page shows the character tired, saying (worded differently each time) "Hi, I'm Your Name. Currently I'm out of energy. Wish me luck so I can be available again." It shows **no contact details**. Its details are kept, and when Premium starts again it comes back as it was.
- **Wish me luck:** a button on the out-of-energy page, counted once per visitor per day. The owner sees "23 people wished you luck" on the dashboard and in the Premium email. When it's live again, the character thanks them once: "Thanks to the 23 people who wished me luck!"
- **No voice.** Speech boxes only, no sound.
- **Characters from a free CC0 pack** (free to use and change, also commercially, no credit needed). There's no designer.
- **/sample:** a public sample alive profile with "Your Name" and placeholder details, linked from the landing page and the creator page. It isn't counted in statistics.

#### W.1 Character style

- **Pack:** Kenney **Mini Characters** (CC0): 6 male and 6 female models. Its source and licence go in `softcard/web/assets/alive/CREDITS.md`. Check the licence file and the model list when W1 starts.
- **Head and body:** separate meshes on the same bone names, so **any head works on any body** of the same pack. A swapped head is bound to the body's bones with the head's own inverse bind matrices.
- **Recolouring by colour area:** skin, hair, top, trousers, shoes. One skin tone setting always colours the head, neck and hands together.
- **Made in code from simple shapes:** props, hats, the hijab and the wheelchair.
- **Moves:**
  - The pack has idle, walk, sit, nod and wheelchair moves.
  - It has no wave or point, so those are made in code by turning the arm bones.
  - Every move also works in a wheelchair (walking becomes rolling).
  - Out of energy: sit down tired. Thank you: a happy nod and a wave.
- **Hats and hijab:** they hide any hair that would show through. Tall hair is hidden under the hard hat, so it doesn't poke through.
- **Uniforms are generic:** no real police, army, airline, club or brand badges or logos. The religious leader has no symbol of any faith by default.
- **Reference:** the owner's `alive-sample/` folder has ideas for props, the hijab, recolouring, the head swap and moves. It's reference only: we follow our own code style and the strict CSP (no CDN, no inline scripts), and the folder is never shipped.

#### W.2 Jobs and characters

**A job is separate from a character.** A job is one line of data that points to a character. A character = an outfit + a prop + its group's signature move. Adding a job never needs a new 3D model.

- **Picking a job:** the owner searches by job title or keyword. They can also type their own title and pick any character, outfit and prop.
- **Visitors** always see the owner's own job title, never the group name.
- **No match:** General is used, and only the search text is saved (no user id), so we know which jobs to add next. It's cut to 60 characters and visible to managers in the admin panel.
- **Normal profiles don't change.** The 16 existing profession ids (`business` … `logistics`, [professions.py](../softcard/professions.py)) are reused as group ids. The new groups live only in the alive job data, so the profession list, drawings and visiting cards of normal profiles stay exactly as they are.
- **Data:** the groups, characters and job list are one data file (`softcard/alive_jobs.py`), with no database table.

**Outfits (10):** suit, smart (smart casual), casual (hoodie or T-shirt), coat (white coat), hivis (vest and hard hat), sport, chef, overalls, uniform (plain), apron.

Format: name (outfit, prop). The first one in each group is its default.

| # | Group (id) | Characters | Signature move |
|---|---|---|---|
| 0 | General (`general`) | General (smart, none) | Waves |
| 1 | Business & corporate (`business`) | Manager (suit, briefcase); Founder (smart, tablet); Admin/HR (smart, clipboard) | Handshake toward the visitor |
| 2 | Technology & coding (`technology`) | Developer (casual, laptop); Ethical hacker (casual, laptop with shield); Data/AI (smart, chart screen); IT support (casual, network cable) | Types or taps on the prop |
| 3 | Finance & accounting (`finance`) | Accountant (suit, calculator); Banker/insurance (suit, folder) | Points at a rising chart |
| 4 | Legal (`legal`) | Lawyer (suit, law book); Judge (suit, gavel); Notary (suit, stamp) | Opens the book or uses the prop |
| 5 | Healthcare & medical (`healthcare`) | Doctor (coat, stethoscope and clipboard); Nurse (uniform, clipboard); Dentist (coat, tooth model); Pharmacist (coat, medicine bottle); Vet (coat, pet carrier); Therapist (smart, notebook) | Checks the prop and nods |
| 6 | Education & training (`education`) | Teacher (smart, pointer); Tutor (casual, book); Lecturer (suit, small board); Trainer (smart, marker) | Points at a small board |
| 7 | Engineering & construction (`engineering`) | Engineer (hivis, blueprint); Architect (smart, scale model); Factory worker (hivis, wrench) | Shows the prop to the visitor |
| 8 | Real estate & property (`realestate`) | Agent (suit, house keys); Interior designer (smart, colour samples) | Holds out the prop |
| 9 | Sales & marketing (`sales`) | Salesperson (suit, phone); Marketer (smart, megaphone) | Gives a thumbs up |
| 10 | Creative & design (`creative`) | Designer (casual, drawing tablet); Artist (apron, brush); Writer (smart, notebook); Fashion/tailor (smart, tape measure) | Sketches in the air |
| 11 | Photography & media (`photography`) | Photographer (casual, camera); Videographer (casual, video camera); Journalist (smart, microphone) | Aims the prop, small flash for the camera |
| 12 | Music & entertainment (`music`) | Guitarist (casual, guitar); Singer (smart, microphone); DJ (casual, headphones); Actor/dancer (casual, spotlight) | Short performance, no sound |
| 13 | Sports & games (`sports`) | Football player (sport, football); Cricketer (sport, bat); Badminton player (sport, racket); Gym coach (sport, dumbbell); Martial artist (sport, belt); Runner (sport, stopwatch); Chess player (smart, chess board) | Plays with the prop; chess moves a piece |
| 14 | Food & hospitality (`food`) | Chef (chef, pan); Baker (chef, bread tray); Barista (apron, cup); Waiter (apron, serving tray) | Flips the pan or serves the prop |
| 15 | Agriculture & farming (`agriculture`) | Farmer (overalls, basket); Gardener (overalls, plant); Fisherman (overalls, net) | Lifts the prop |
| 16 | Students (`students`, new) | University student (casual, backpack and books); School student (uniform, books); Graduate (smart, graduation cap) | Raises a hand; graduate throws the cap |
| 17 | Gaming & content creation (`gaming`, new) | Gamer (casual, headset and controller); Streamer (casual, headset); Content creator (casual, ring light) | Plays, then celebrates a win |
| 18 | Trades & repair (`trades`, new) | Electrician (overalls, tester); Plumber (overalls, pipe wrench); Mechanic (overalls, spanner); Carpenter (overalls, hammer); Cleaner (overalls, mop) | Uses the tool, then thumbs up |
| 19 | Transport & logistics (`logistics`, already a profession) | Driver (smart, steering wheel); Delivery rider (casual, parcel); Warehouse worker (hivis, box) | Turns the wheel or hands over the prop |
| 20 | Beauty & personal care (`beauty`, new) | Hairdresser/barber (apron, scissors and comb); Makeup artist (apron, makeup brush); Spa therapist (uniform, towel) | Uses the prop with a flourish |
| 21 | Shops & small business (`shops`, new) | Shop owner (apron, open sign); Online seller (casual, parcel and phone) | Turns the sign or shows the parcel |
| 22 | Public service & safety (`public`, new) | Civil servant (smart, folder); Police (uniform, radio); Firefighter (uniform, hose); Military (uniform, plain cap); Security guard (uniform, torch) | Salutes; civil servant nods |
| 23 | Science & research (`science`, new) | Scientist (coat, flask); Researcher (smart, magnifying glass) | Looks closely at the prop |
| 24 | Travel & tourism (`travel`, new) | Tour guide (casual, small flag); Pilot (uniform, model plane); Cabin crew (uniform, trolley case); Hotel staff (uniform, service bell) | Shows the way |
| 25 | Community & faith (`community`, new) | Volunteer (casual, heart sign); Charity worker (smart, donation box); Religious leader (smart, plain book) | Hand on heart |
| 26 | Home & personal life (`home`, new) | Homemaker (casual, house model); Retired (smart, teacup); Job seeker (smart, CV) | Friendly nod while showing the prop |

That's 90 characters plus General.

**Launch set (30):** General, the default character of all 26 groups, plus Tutor, Ethical hacker and Chess player. The other 61 were built in W7, so all 91 are ready at launch.

**Job list:** at least 200 job titles in the data file. Each has a title, keywords (common English and Malay words), a group id and a character id, and every character is covered. Examples:

- "white hat hacker", "penetration tester", "cyber security" → Ethical hacker
- "cikgu", "school teacher" → Teacher
- "home tutor", "tuition teacher" → Tutor
- "footballer", "soccer player" → Football player
- "chess coach" → Chess player
- "esports player" → Gamer
- "Grab driver", "lorry driver" → Driver

#### W.3 The creator, with a live 3D preview

1. **Male or female:** two large pictures, nothing preselected. Never guessed from the name or the job.
2. **Job:** search, or type your own. It's filled in already when copied from a normal profile (from its job title).
3. **Face and hair:**
   - the 6 heads for that gender, skin tone (6), hair colour;
   - a hijab (on every female head) and a wheelchair;
   - beards and glasses come only on some heads, so they're part of the head choice.
4. **Outfit colour:** ready-made colours, plus "Match my profile colour" (only when it was copied from a profile: it uses that profile's colour theme).
5. **Theme, sections and their order, and the owner's own greeting** (W.5, W.6).
6. **Preview:** the character waves and says the greeting, then **Save**.

Rules:

- **"Surprise me"** changes only the face, hair and colours. It never changes gender, job, skin tone, hijab or wheelchair.
- **Changing the job** keeps the face, hair, skin tone, hijab and wheelchair.
- **Changing gender** keeps the job, skin tone, wheelchair and outfit colour.
- Everything can be changed later. On a phone, the preview stays at the top; on a tablet or laptop it sits beside the choices.
- Each choice is saved separately. Gender is never shown as text on the public page.

#### W.4 Themes (where the character stands)

All themes use the same soft daylight. The greeting still follows the visitor's clock ("Good morning", "Good evening"). There are no seasons or weather.

**At launch: 11 themes** (Terminal, Lab, Stadium and Space added in W6.1; Classroom, Kitchen, Workshop and Studio in W7, on 29 December 2026).

| Theme | What's in it | Suggested for groups |
|---|---|---|
| Simple | A soft-coloured floor and background only (the lightest to load) | Beauty, and General |
| Office | Desk, window, plant | Business, finance, legal, engineering, real estate, sales, shops, public |
| Park | Trees, bench, path | Agriculture, logistics, travel, community, home |
| Terminal (dark) | A desk with two screens of code, a server rack with lights, neon lines | Technology |
| Lab | A lab bench with flasks and a microscope, a shelf of jars, a molecule | Healthcare, science |
| Stadium | A pitch with lines, a goal, stands in the character's colour, floodlights | Sports |
| Space (dark) | Stars, a planet with a ring, the moon, a rocket, a moon-rock floor with craters | None: anyone can choose it |
| Classroom | A chalkboard, a desk with books, an apple and a globe | Education, students |
| Kitchen | Wall tiles, a shelf of jars and plates, a counter with a stove, a pot and a pan | Food |
| Workshop | A pegboard of tools, a workbench with a toolbox and planks | Trades |
| Studio | Wall panels in the owner's colour, a big light on a stand, a speaker and a microphone | Music, creative, photography, gaming |

Technology, healthcare, science, sports, education, students, food, trades, music, creative, photography and gaming have their own themes; the suggestion only applies when the owner picks a job, so saved themes don't change. On Terminal and Space the name and job title on the page are white, and the visiting card and link preview use light text. In landscape the 3D scene fades out at its right edge.

Any theme works with any character. Each theme has a **colour** (the 19 profile colour themes), which sets the menu, the speech boxes and the cards.

**Later, if people ask:** Clinic, Stage, Field, City.

#### W.5 What the character presents

The owner chooses which sections to show and in what order: **Photo, About me, Contact (with Save contact), Work** (job title, company), **Experience, Education, Skills, Projects, Certifications, Languages, Links** (website and social networks).

- For each section the character moves aside and opens a panel, using a move that fits: it points at the panel, holds up a card for contact, or nods while reading. Long sections scroll inside the panel.
- **Save contact** and **Skip to plain view** buttons are always on screen. "Plain view" is the same details as a simple page, for a visitor in a hurry.

#### W.6 What it says: different every time

- A bank of lines for every moment: greeting, the menu question, each section, a nudge when the visitor waits 20 seconds, after Save contact, goodbye, out of energy, and the thank-you after wishes. Each moment has **8–10 wordings**, picked at random, never the same one twice in a row, with the owner's details filled in ("I've been a teacher for 6 years", "Most people call me about ...").
- The greeting follows the visitor's clock ("Good morning", "Good evening") and a returning visitor gets "Welcome back".
- The text appears letter by letter in the speech box, and a tap shows it all at once.
- **No AI:** costs nothing per visit and can never say something wrong. The owner can add **one greeting of their own**, used now and then among the others.

#### W.7 Sharing

- **Link** and **own address**, with a share button on the page.
- **Alive QR code:** SVG and PNG, with the custom QR design (colours, shapes, logo).
- **Alive visiting card:** its own design with the character in a pose, a speech box ("Hi, I'm Your Name. Scan me to say hello!"), the name, the job title and the alive QR code. PNG and a print-shop PDF (actual size, bleed, cut marks, 600 dpi, front and back), the same quality as the current cards. The character is taken from the 3D scene as a picture, so it matches what visitors see.
- **Link preview picture** (for WhatsApp and social media): the character and the name.
- **Search engines:** off by default, with the same "show in search engines" switch as profiles.

#### W.8 Statistics for the owner

Views, Save contact, which sections visitors open most, and wishes (when out of energy). It's shown on the alive profile's own page and as a total on the dashboard.

#### W.9 Every screen size

The alive profile must work just as well on a **phone, tablet, laptop and wide screen**, in portrait and landscape. Don't build it for phones first and stretch it.

- **Phone (portrait):** the character fills the top of the screen, and the speech box sits just under it. The menu is a row of buttons along the bottom, reachable with a thumb, and sections open as a sheet from the bottom.
- **Tablet and laptop:** the character stands on one side, with the menu beside it. Sections open as a panel on the other side, so the character stays in view and can point at the panel.
- **Wide screen:** the scene and the content keep a sensible maximum width, and nothing stretches. The theme's background fills the extra space, so there are no empty bars and the text never runs too wide to read.
- **Landscape phone:** the same side-by-side layout as a tablet, made smaller.
- **Scaling:** the camera frames the character for each screen shape, so it's never cut off or too small. Text sizes follow the screen, and speech boxes never cover the character's face.
- **Controls:** buttons are big enough for a finger and work with a mouse and keyboard (Tab, Enter, Esc closes a section). Hover effects are only extras.
- **Still picture:** made in the right shape for each layout, so swapping in the 3D doesn't move anything.
- **Creator:** the live preview stays at the top on a phone, and sits beside the choices on a tablet or laptop.
- **Tests:** screenshots of /sample at 360×740 (phone), 740×360 (phone landscape), 820×1180 (tablet), 1366×768 (laptop) and 2560×1080 (wide screen).

#### W.10 Loading speed and how it's built

- **First, without 3D:** the name, Save contact, Skip to plain view and a **still picture** of the character. They work before the 3D loads.
- **Then the 3D** loads and is swapped in without the page jumping (same size box).
- **Only the chosen character and theme** are loaded. Files are served compressed (zstd or gzip) with long caching (the `?v=<hash>` asset links).
- **Size limit:** under **1 MB in total** for the first visit. For reference, three.js with its loader is about 204 KB and one character about 15 KB, compressed.
- **Fallback:** if the 3D fails, takes more than 5 seconds, or runs below 25 frames per second, the page keeps (or goes back to) the still picture.
- **Battery:** the 3D pauses when the tab is hidden. With "reduce motion", the character stands still.
- **3D library:** three.js, a fixed version, served from our own server under `assets/vendor/` (strict CSP: `script-src 'self'`, no CDN, no inline scripts). Models are plain `.glb` files with no Draco or meshopt, because their decoders need WebAssembly or workers, which the CSP blocks. The models are small enough without them.
- **Data:** a new `alive_profiles` table (copied details and the choices: gender, head, skin tone, hair colour, hijab, wheelchair, job title, character, outfit, prop, outfit colour, theme, colour, sections, own greeting), plus `alive_wishes` and `alive_job_misses` (search text, count, last seen). Migrations run by themselves.

#### W.11 Steps

| Step | What | Done when |
|---|---|---|
| W1 (done) | 3D page with General, the Simple theme, greeting, menu, sections, Save contact, plain view, still picture first, fallback, `/sample` | `/sample` works on a cheap Android phone, a tablet, a laptop and a wide screen; the name and Save contact show within 2 seconds on slow 4G |
| W2 (done) | The creator (W.3), job search, copy from a profile, 1 per Premium, delete, own address, out of energy, Wish me luck, the page Basic users see | A Premium account can make, change and delete one, and it goes out of energy when Premium ends |
| W3 (done) | The 30 launch characters | A screenshot of each, male and female |
| W4 (done) | Office and Park themes | A screenshot of each |
| W5 (done) | Alive QR code, visiting card (PNG and PDF), link preview picture | The PDF opens at actual size with bleed |
| W6 (done) | Statistics, landing page section, Terms and Privacy text, release check | The release check passes |
| W6.1 (done) | Terminal, Lab, Stadium and Space themes | A screenshot of each |
| W6.2 (done) | The Animated Profile card as a real visiting card (the 11 card designs with the owner's details; on the back the character with "Scan the code to visit my Animated Profile"); Department, Address and Blood group in the creator; /dashboard/animated-profile (old addresses redirect); an animated sidebar icon; the company logo (copied from the profile or uploaded; on the card and with the work); the creator in 3 tabs: Details (a menu with one group at a time: basics with photo and logo, contact, about, experience, education, skills, projects, certifications, languages, links), Character, and Page (theme, sections and their order, greeting, link), with one Save bar that says when there are unsaved changes | A screenshot of every card design; the creator on a laptop and a phone |
| W7 (done) | The other 61 characters (all 91 built), and the Classroom, Kitchen, Workshop and Studio themes | A screenshot of each, male and female, standing and in a wheelchair |
| W7.1 (done) | Browse all jobs in the creator: a "Browse all jobs" link under the job search opens every character under its group (26 groups); typing narrows it; when nothing matches, "Keep *your words* as your job title and pick a similar character" opens it, and the typed title stays. The female characters in casual clothes no longer hold a stick (the pack's female_a gauntlets and blades are left out) | Screenshots on a phone and a laptop |
| W7.2 (done) | Standing or sitting: Standing, Wheelchair, Sofa, Office chair, Bean bag (every move works seated; older looks with a wheelchair keep it). Glasses or sunglasses, a short or full beard (male faces), hearing aids. Faces that already have glasses or a beard in the pack don't get a second one; a hijab covers the hearing aids. Pets (cat, dog, bird, butterfly) are on hold | A screenshot of every face with the extras, and moves on the sofa |

#### W.12 Tests

- Every job points to a group and a character that exist. Every character has an outfit, a prop (or "none") and a move.
- The example searches return the right character. An unknown job gives General and saves only the search text.
- All 12 heads on every outfit: no gap at the neck, and the skin matches on the head and hands.
- Every hat on every head, and the hijab on every female head: no hair showing through.
- Every move works in a wheelchair.
- Changing job or gender keeps the choices listed in W.3.
- Existing profiles, drawings and cards for the 16 professions are unchanged.
- The first visit stays under 1 MB.
- The 5 screen sizes in W.9 look right: nothing cut off, overlapping or stretched.

#### W.13 Still to decide

- How long the details of an out-of-energy alive profile are kept before they're deleted (for example 12 months).
- Whether the menu sections are fixed, or the owner can add a section of their own.

### X. Wish cards

A wish for one person, sent privately as a link: a birthday, an anniversary, Deepavali, Hari Raya and many more. It opens as a moving scene made for the occasion, with the receiver's name, the sender's message and name, and a photo if the sender adds one. It's meant to be seen a few times, so it's live for **7 days** and then ends.

**Decided with the owner (30 December 2026):** no reply from the receiver, no music, no Animated Profile character, a fixed 7 days (no extending), no Softcard branding on any wish card, and the sender can change it as often as they like while it's live. Every occasion people send wishes for should be there, and adding more later must be easy.

**Changed on 1 January 2027: motion posters (X.11).** A wish card is now a premium still picture where only 2 or 3 parts move, with at least 3 designs for every wish and 4 themes for every design. **No photo**, and **no tap to open**: the link shows the moving card at once. It can be shared as a link or as a picture. As many occasions as possible (all of X.5 and more), because every wish is a reason to visit Softcard. X.11 replaces the cover, the photo, the palettes and the scenes in X.2 to X.6.

#### X.1 Who can make them

| Plan | Wish cards |
|---|---|
| **Premium** (paid) | No limit |
| **Basic** | 1 credit each (`usage.COSTS["wish"] = 1`), taken when the wish card is created |
| **Trial** | 1 credit each, as for events, invitations and jobs (V1) |

- A wish card always ends 7 days after it's **created**, also for Premium. Changing it doesn't move the end. The dashboard shows "Ends on 6 January, 18:00".
- Deleting it doesn't give the credit back (as everywhere else).
- When Premium ends, wish cards that are still live stay live until their own end. They are one-time and already shared.
- An admin can see the count per user in **People > Users**, as for events.

#### X.2 What the receiver sees

1. **The cover:** a closed envelope (or the occasion's own cover, for example a gift box or a lantern) with **For Your Name** and the occasion, such as "A birthday wish". A soft "Tap to open" line. Nothing of the message shows before it's opened, so the surprise is kept.
2. **The opening:** the envelope opens into the occasion's scene, which keeps moving gently (floating lamps, rising balloons, falling petals, fireworks).
3. **The words:** the greeting ("Happy Deepavali, Your Name"), then the sender's message line by line, then "From Your Name".
4. **The photo** (if any) in a frame that suits the occasion.
5. **The end:** the scene stays and can be replayed with **Open again**. Nothing else: no buttons, no reply, no Softcard line.

- **Every screen size:** phone first, but it must look right on a tablet, a laptop and a wide screen (the same 5 sizes as W.9). Nothing cut off or stretched.
- **Reduce motion:** the scene shows still, and the words appear at once.
- **Fast:** the first visit stays under 500 KB on a phone. Scenes are drawn by code (SVG and CSS, like the invitations), no video, no 3D.
- **Private:** the address is long and random (`/w/<code>`, like `/i/<code>` for invitations), `noindex`, not in the sitemap, and the page never shows the sender's email or phone.
- **After 7 days:** the address shows a kind "This wish has ended" page in the occasion's colours, with no details of the wish. The link preview changes to the occasion's picture without the name.

#### X.3 The link preview (thumbnail)

When the link is shared (WhatsApp, Telegram, Messenger, email), the preview shows:

- **A picture made for the wish (1200 × 630):** the occasion's picture with **A wish for Your Name** on it, in the chosen palette. Made on the server (Pillow, like the Animated Profile picture in W5) and saved, made again when the name, occasion or palette changes.
- **Title:** "A birthday wish for Your Name". **Description:** "Open it to see your wish from Your Name". Never the message itself.

#### X.4 What the sender fills in

One page (`/dashboard/wishes/new`), with a live preview beside it (under it on a phone):

1. **Occasion:** a grid of cards with a small picture, grouped as in X.5, with a search box ("eid", "raya", "diwali" all find the right one).
2. **For:** the receiver's name (required, up to 60 characters). An optional relation that changes the suggested messages: friend, partner, parent, child, brother or sister, colleague, boss, teacher, customer, other.
3. **Message:** 3 to 6 suggested messages for the occasion (and the relation), or the sender's own (up to 600 characters, line breaks kept). The greeting line is filled in but can be changed ("Happy 30th birthday, Your Name!").
4. **For birthdays and anniversaries:** an optional number ("30th", "10 years") that the scene shows big.
5. **From:** the sender's name (from the account, can be changed), for example "Your Name and family".
6. **Photo (optional):** one picture, cropped in the page, saved as WebP like the invitation photos.
7. **Look:** 3 palettes per occasion, plus a choice between the occasion's own cover and the plain envelope.
8. **Language of the fixed words:** English at launch. Room for Malay, Tamil and Chinese later (X.8).

Then **Create wish card** (Basic: "Uses 1 credit, you have 2"). After that the page shows the link with **Copy**, **Share** (the phone's share menu), **WhatsApp**, and **Open** to see it as the receiver will.

- **Changes:** all fields can be changed while the wish card is live, as often as the sender wants. The link stays the same.
- **The list** (`/dashboard/wishes`): each wish card with its occasion, receiver, "Live, ends 6 January" or "Ended", and how many times it was opened (only a count, never who or when). Ended wish cards stay in the list for 30 days, then they're deleted with their photo.
- **The sidebar:** "Wish cards" after Invitations.

#### X.5 Occasions

All of them at launch (85 since P2, 1 January 2027). Each one has its own name, greeting, 3 designs and suggested messages. Added beyond this list so more people find their wish: Jumma Mubarak, Tamil New Year (Puthandu), Songkran, Men's Day, Boss's Day, Grand opening, Company anniversary, Good morning and Good night. Get well, Thinking of you and Sorry are marked serious, so they get calm designs only, like Sympathy.

Dates are only filled in where they were checked (January 2027): fixed days every year, and for 2027 only Hari Raya Aidilfitri (10 March), Hari Raya Haji (17 May), Maal Hijrah (6 June), Holi (22 March), Ugadi (7 April), Vaisakhi (14 April), Raksha Bandhan (17 August), Onam (12 September) and Durga Puja (5 October). Thaipusam, Ramadan and Navratri have no date yet. Check and add them once a year; the Islamic dates can move by a day after the moon sighting.

| Group | Occasions |
|---|---|
| **Birthdays and milestones** | Birthday, Belated birthday, First birthday, Retirement, Graduation, New job, Promotion, Exam results, New home, Farewell / good luck, Welcome back |
| **Love and family** | Anniversary (wedding), Anniversary (relationship), Wedding wishes, Engagement, Valentine's Day, New baby, Baby shower, Mother's Day, Father's Day, Grandparents' Day |
| **Kindness** | Thank you, Congratulations, Get well soon, Thinking of you, Sorry, Miss you, Good luck, Well done |
| **Sympathy** | Condolences, Remembering (calm scenes, no celebration, muted palettes) |
| **Festivals** (one group for every country and faith, the next one first; changed from two groups on 1 January 2027) | Deepavali, Pongal, Thaipusam, Hari Raya Aidilfitri, Hari Raya Haji (Eid al-Adha), Ramadan Kareem, Maal Hijrah, Chinese New Year, Mid-Autumn Festival, Vesak Day, Christmas, Gawai Dayak, Kaamatan, Holi, Raksha Bandhan, Onam, Vaisakhi, Navratri, Durga Puja, Pohela Boishakh, Ugadi / Gudi Padwa, Lohri |, New Year, Easter, Hanukkah, Rosh Hashanah, Nowruz, Lunar New Year, Thanksgiving |
| **Days** | Merdeka Day (Malaysia), Malaysia Day, Independence Day (with the country chosen), Teachers' Day, Women's Day, Labour Day, Children's Day, Friendship Day, Doctors' Day, Nurses' Day |
| **Work** | Work anniversary, Welcome to the team, Thank you to a customer, Season's greetings (for businesses), Happy holidays |
| **Anything else** | "A wish" with a plain scene, the sender's own greeting and message |

- **Respect:** festival scenes use the season's symbols, never figures of gods, prophets or saints, and no holy writing. Deepavali: oil lamps (diyas) and kolam; Pongal: the boiling pot, sugarcane and kolam; Thaipusam: kavadi colours and peacock feathers (no deity); Hari Raya and Eid: crescent moon, lanterns (pelita) and ketupat; Chinese New Year: lanterns, mandarin oranges and plum blossom; Vesak: lotus and lanterns; Christmas: tree, snow, stars and gifts; Gawai and Kaamatan: rice sheaves and traditional patterns; Hanukkah: the menorah; Holi: colour powder clouds.
- **Dates:** festivals that move each year (Deepavali, Hari Raya, Chinese New Year and others) show their date for the next 3 years in the occasion picker ("Deepavali, 8 November 2026"), from a small table in the code that's updated once a year. The picker puts the festivals of the coming 30 days first.

#### X.6 Scenes

Scenes are built so that one scene can serve several occasions, with the occasion's own symbols and words:

| Scene | Moves | Used by, for example |
|---|---|---|
| **Lights** | Lamps or lanterns float up and glow | Deepavali, Vesak, Mid-Autumn, Hanukkah, Hari Raya, Loy Krathong later |
| **Balloons** | Balloons rise at three depths, confetti | Birthdays, First birthday, Graduation, Children's Day |
| **Fireworks** | Bursts in the palette's colours | New Year, Merdeka, National days, Lunar New Year |
| **Petals** | Petals or hearts fall slowly | Anniversary, Wedding wishes, Engagement, Valentine's, Mother's Day |
| **Kolam** | A pattern draws itself, then the scene's symbol appears | Pongal, Onam, Ugadi, Deepavali (second cover) |
| **Crescent** | The moon rises, lanterns sway, stars appear | Hari Raya, Eid al-Adha, Ramadan, Maal Hijrah |
| **Blossom** | Branches grow, blossoms open, oranges or lanterns hang | Chinese New Year, Lunar New Year, Spring festivals |
| **Snow** | Snow falls, lights twinkle | Christmas, Happy holidays, Season's greetings |
| **Colours** | Colour clouds burst and drift | Holi, Navratri, Pride later |
| **Garden** | Flowers grow from the ground | Get well, Thank you, Thinking of you, Easter |
| **Calm** | A candle or a lotus on still water, slow light | Condolences, Remembering |
| **Sky** | Paper planes or birds cross a sky | Farewell, Good luck, New job, Miss you, Retirement |
| **Plain** | Soft shapes in the palette | A wish, Work, and any occasion without its own scene yet |

#### X.7 Room for more

Adding an occasion must be one entry, not new code:

- **One list in `softcard/wishes.py`**, `OCCASIONS = {key: {...}}`, with: the group, name, search words, greeting (with the receiver's name), scene, symbols, 3 palettes, cover, suggested messages by relation, whether it has a number (age, years), and the dates table for festivals that move.
- **Scenes in one script** (`js/wish.js`), each scene a function that takes the symbols and palette. A new occasion that fits an existing scene only needs its symbols (small SVG shapes) and words.
- **A new scene** is one function and its CSS, and every occasion can switch to it later.
- **Saved wish cards keep their occasion key.** If an occasion is renamed, old wish cards still open. An unknown key falls back to Plain.
- **Admin panel later:** turn occasions on and off, and change the suggested messages, without a release.

#### X.11 Motion posters (decided 1 January 2027)

A wish card is a **motion poster**: a richly illustrated portrait card (4:5) where only 2 or 3 parts move, gently, and the words stay still. The quality and style follow the owner's sample (`wish-card-sample`: golden New Year, birthday cake and balloons, lanterns, flowers).

**What the sender does:** chooses the wish (the full list), then a design (at least 3 for every wish), then a theme (4 for every design), then fills in the details with a live moving preview. Once it's created (and paid for), it can be shared as a link or as a picture.

**Designs** (`softcard/wish_designs.py`, drawn by `js/wish-poster.js` on a 1080 × 1350 canvas):

- A design is **one entry**: its background (drawn once), its moving parts, its text layout and its 4 themes. A new wish or design needs only an entry and its art. A new kind of moving part is one function in `js/wish-poster.js`.
- Each wish has at least **1 special design** with its own main art (cake for birthday, lanterns for Eid, rings for weddings, a cap for graduation), and at least **2 shared designs** that suit it.
- **Serious wishes** (sympathy, get well, sorry) get calm designs only: no confetti, fireworks or balloons, and slow movement. The tests check this.
- Religious and cultural wishes use the right symbols and never mix symbols from different faiths. The night sky has a full moon, never a crescent, so it stays neutral.
- The art is made with `tools/wish-art` (three.js, in headless Chrome; `node make.mjs <names>`, then `python to_webp.py`) into `assets/images/wish-art/*.webp`. No copied pictures, brands or known characters. The tool is not in the app's image.

**Shared designs:**

| Design | Main art | Themes | What moves | Calm |
|---|---|---|---|---|
| Balloons | round and foil balloons, bunting | Sunshine, Sky, Blush, Cherry | balloons float, confetti | no |
| Ribbon and gift | gift box, silk ribbons | Ruby, Gold, Mint, Navy | ribbons ripple, sparkles | no |
| Night sky | full moon, stars, hills | Indigo, Dusk, Deep teal, Plum | stars twinkle, a shooting star | yes |
| Golden frame | ornate gold frame, gold stars | Midnight, Emerald, Burgundy, Ivory | stars glow, sparkles, shine on the greeting | yes |
| Flower garden | roses, peonies, leaves | Blush, Sage, Lilac, Ivory | petals drift, flowers sway | yes |
| Soft paper | watercolour wash, pressed leaves | Cream, Rose, Mist, Sand | light drifts, a few specks float | yes |

**Special designs so far:** Birthday cake (birthday: cake with candles, balloons, confetti; Cherry, Royal blue, Teal, Lilac) and Golden night (New Year: gold year numbers, fireworks, city, confetti; Plum, Midnight blue, Crimson, Emerald), and from P3 group 1: Lanterns and oranges (Chinese New Year and Lunar New Year: red lanterns swinging, plum blossom petals, mandarins), Hearts and roses (Valentine's Day and our anniversary: a big heart, hearts floating up, petals), Pelita and ketupat (Hari Raya Aidilfitri and Haji: a crescent moon, lanterns and ketupat swinging, twinkling stars, a soft 8-point star lattice), Mosque and lanterns (Eid al-Fitr and al-Adha first, also Ramadan, Maal Hijrah and Jumma; from the owner's designer's sample, added 1 January 2027: a mosque with lit windows, four lanterns swinging with a flickering light, the moon and star floating, twinkling stars; Teal, Indigo, Amber, Ivory), Crescent and lanterns (Ramadan, Maal Hijrah, Jumma: the same without ketupat, calm), Cap and diploma (graduation: caps tossed, confetti) and Rings and flowers (wedding, engagement, wedding anniversary: a flower arch that sways, petals, gold rings, calm). Lanterns hang on a cord from the top of the screen, however tall it is. P3 group 2: Diyas and rangoli (Deepavali: five clay diyas with flickering flames on a rangoli, marigold strands swinging), Tree and snow (Christmas: a decorated tree, gifts, baubles swinging, snow falling around the words), Teddy and clouds (new baby, baby shower: a teddy, a mobile of stars and hearts, bubbles, calm), Bouquet (Mother's Day, Grandparents' Day, Women's Day: a wrapped bouquet that sways, hearts floating up, petals, calm), Tie and trophy (Father's Day, Men's Day, Boss's Day: ties swinging, a gold trophy with sparkles) and Tea and tulips (get well, thinking of you, good morning: steam rising from a cup, tulips, soft light, calm), and from P3 group 3: Pongal pot (Pongal: a clay pot boiling over with steam, sugarcane, a kolam, marigold strands; Sunrise, Turmeric, Banana leaf, Maroon), Jalur Gemilang (Merdeka Day, Malaysia Day: flags waving over a city, fireworks and bunting in the flag's colours; Night, Sky, Crimson, Gold), Lanterns and mooncakes (Mid-Autumn: a full moon, paper lanterns swinging, mooncakes, twinkling stars), Candles and lilies (condolences, remembering: three candles with soft flames, white lilies, calm; Dusk, Slate, Ivory, Sage) and Gold rosette (congratulations, well done, exam results, promotion, work anniversary: a rosette that bobs, confetti, sparkles; Royal blue, Emerald, Burgundy, Ivory). Thank you now uses Bouquet. From P3 group 4: Lotus and lanterns (Wesak: paper lanterns bobbing on still water under the full moon, lotus flowers; Moonlit, Dawn, Saffron, Teal), Colours (Holi: puffs of coloured powder, confetti, bowls of gulal; White, Sunny, Violet, Teal), Books and apple (Teachers' Day: books, a pencil and an apple that bobs, sparkles; Chalkboard, Paper, Navy, Blush), House and keys (new home: a little house on green hills, keys swinging from the top, hearts floating up; Sky, Sage, Sunset, Night) and Paper planes (good luck, new job, farewell, welcome back: planes flying across with dotted trails, twinkling stars; Sky, Sunset, Navy, Mint). From P3 group 5: Big number one (first birthday: a gold foil 1 and balloons bobbing on strings, confetti; Baby blue, Blush, Mint, Cream), Clock and cupcake (belated birthday: an alarm clock that rocks as if ringing, a cupcake, sparkles; Lemon, Sky, Plum, Peach), Deck chair and sun (retirement: a deck chair on the sand under a warm sun, palm leaves rocking; Beach, Sunset, Sage, Navy), Kites and windmills (Children's Day: kites flying, paper windmills on green hills; Sky, Sunny, Mint, Lilac) and Moon and stars (good night, missing you: a crescent moon, stars hanging on threads, twinkling, calm; Midnight, Lavender, Deep teal, Dusk). From P3 group 6: Alpona and marigolds (Pohela Boishakh: white alpona line art, marigold strands swinging, marigold petals drifting; Red and white, Crimson, Mustard, Leaf green), Ribbon and scissors (grand opening: a red satin bow, gold scissors that rock, balloons on strings, confetti; Gold, Navy, White, Emerald), Gold seal (customer thanks, company anniversary: a gold seal with a laurel wreath that bobs gently, sparkles, soft light; Navy, Emerald, Ivory, Charcoal), Heart and stethoscope (Doctors' Day, Nurses' Day: a stethoscope round a red heart, hearts floating up, sparkles; Mint, Sky, White, Teal) and Little flower (sorry: a single flower in a small pot that sways slowly, soft light, calm; Blush, Sage, Cream, Dusk). From P3 group 7: Rice and basket (Gawai, Kaamatan: golden rice stalks rocking beside a woven basket of grain, grain drifting, sparkles; Golden field, Sunset, Forest, Earth), Shiuli and dhak (Durga Puja: shiuli flowers falling, kash grass rocking, a dhak drum with white feathers; Red and white, Autumn sky, Vermilion, Night), Water and jasmine (Songkran: water splashing up from a silver bowl, jasmine garlands swinging; Sky, Aqua, Sunny, Lilac), Eggs and lilies (Easter: painted eggs rocking on the grass, white lilies, petals drifting; Spring, Lavender, Butter, Sky) and Bracelets and hearts (Friendship Day: two friendship bracelets, hearts floating up, confetti; Sunny, Peach, Teal, Violet). From P3 group 8: Wreath and snow (season's greetings, happy holidays: a pine wreath with berries and a red bow, snow, sparkles, no religious symbols; Pine, Snow, Navy, Burgundy), Dandelion wish (a wish: seeds blowing off a dandelion, twinkling stars; Dusk, Night, Sky, Peach), Bunting and plant (welcome to the team: bunting, a potted plant that sways, confetti, sparkles; Fresh, Sunny, Navy, Coral), Pumpkins and leaves (Thanksgiving: autumn leaves falling, pumpkins and wheat, sparkles; Harvest, Rust, Forest, Night) and Pookalam (Onam: a flower carpet, marigold strands swinging, petals drifting, a gold border like a kasavu sari; Kasavu, Green, Maroon, Saffron). From P3 group 9: Dandiya and garba (Navratri: dandiya sticks rocking beside a glowing garba lamp, sparkles, confetti; Rani pink, Peacock, Saffron, Night), Rakhi (Raksha Bandhan: a red and gold rakhi with a flower charm that bobs, petals, sparkles; Saffron, Rose, Royal, Cream), Bonfire (Lohri: a bonfire with flickering flames and sparks rising, twinkling stars; Night, Dusk, Maroon, Smoky), Wheat and dhol (Vaisakhi: golden wheat rocking, a dhol drum, grain drifting; Golden, Kesri, Sky, Green), Haft-sin (Nowruz: wheat sprouts, a goldfish bowl and a painted egg, blossom petals, soft light; Spring, Turquoise, Rose, Ivory) and Gear and laurel (Labour Day: a gear in a laurel wreath that turns back and forth, sparkles; Navy, Red, Steel, Olive), and from P3 group 10: Peacock feather and vel (Thaipusam: peacock feathers rocking beside a golden vel, petals, sparkles; Saffron, Peacock, Maroon, Cream), Mango leaves and neem (Ugadi: a toran of mango leaves, neem flowers falling, a brass bowl; Leaf green, Turmeric, Cream, Maroon), Fruit tray and kolam (Puthandu: mango, banana and jackfruit on a brass tray over a kolam, marigold strands; Sunrise, Turmeric, Banana leaf, Maroon), Menorah (Hanukkah: all nine candles flickering, a dreidel that rocks, twinkling stars; Midnight, Silver, Royal, Teal), Apples and honey (Rosh Hashanah: an apple, a honey jar and a pomegranate, sparkles, soft light; Honey, Pomegranate, Ivory, Navy) and Fireworks and stars (Independence Day, for any country: fireworks, twinkling stars, confetti over a city; Night, Navy, Crimson, Emerald). With group 10 every one of the 85 occasions has its own special design (62 designs in all). The plan for the others is in the table the owner approved (1 January 2027): belated birthday (alarm clock and cupcake), first birthday (a big foil 1), graduation (cap and scroll), anniversaries (two rings, two hearts), wedding (rings and a flower arch), engagement (a ring), Valentine's (roses and a heart), Mother's Day (carnations), Deepavali (diyas and kolam), Wesak (lotus and lanterns on water), Mid-Autumn (paper lanterns and the moon), Children's Day (kites and paper planes), work anniversary (a gold star trophy), welcome (bunting and a plant), thank you to a customer (a gold seal with laurel), a wish (dandelion seeds and stars), and one for every occasion added from X.5.

**Themes:** a theme changes the background, text and accent colours together, never the layout, and every theme keeps the words easy to read.

**Details:** To (optional: the card says "Dear …,"), From, the message (up to 240 characters, 3 ready-made ones for each wish and relation) and a greeting filled in for the wish that the sender can change. Extra fields only where the wish needs them: age or years (they go into the greeting, "Happy 30th Birthday"), the year (New Year shows it in big numbers). Empty fields leave no gap. Fonts, sizes and positions are fixed per design; long text gets smaller to fit its box and never covers the art. Fonts are served by Softcard (`vendor/wish-fonts`, all SIL Open Font License): Great Vibes, Pacifico, Marcellus, Parisienne, Nunito and Cormorant Garamond for English and Malay, with Galada and Noto Serif Bengali for Bangla (downloaded only when the text has Bangla).

**Share as a picture:** a 1080 × 1350 PNG made in the sender's browser from the same drawing code, so it matches the preview. Phones open the share menu with the picture (WhatsApp and others); computers save it. Only after the card is created, so a Basic user can't skip the credit.

**Share by link:** the private link opens the moving card at once, without an account.

- **Link preview picture:** saved when the card is made or changed, 1200 × 630 JPEG under 300 KB, drawn from the same code: the card in the middle (a square crop keeps it) on a soft copy of its background, showing the **whole card** as it's drawn, names and message too (the person knows who sent the link, so there's no surprise to keep).
- The server checks it: a real JPEG, exactly 1200 × 630, under 300 KB, and only from the card's owner.
- Every change gives the picture a new address (`?v=`), because apps keep the old one. A chat where the link was already pasted may keep its old picture.
- The preview tags (`og:image` with the full address, its size and type, `og:title`, `twitter:card` large image) are in the HTML the server sends. The title is the card's greeting ("Happy Birthday"), and there's no description.
- `noindex` on the page and the picture, not in the sitemap, and not blocked in robots.txt, so preview services can open them.
- Before a picture is saved (and after the end), the preview uses the design's own picture (`assets/images/wishes/<design>.jpg`).

**Speed and safety:** the strict CSP (no CDN, no inline scripts). A visit loads only the chosen design's art (for New Year only the digits it shows): 156 KB for the birthday cake and 235 KB for New Year on a first visit. It pauses when the tab is hidden, and stays still with "reduce motion". Everything typed is drawn as plain text and is also in the page as text for screen readers.

**Cards made before** (X1 was never released): migration 041 drops the palette, cover and photo and adds the design and theme. A card without a design opens with its wish's first design, theme 1 (tested).

#### X.8 Later, not now

- The fixed words in Malay, Tamil, Chinese, Hindi and Bengali (greeting, "Tap to open", "From"). The occasion list and messages are ready for it: every text is looked up by key.
- A wish card sent at a set time (for example at midnight on the birthday): the link is sent, but the cover says "Opens on 12 March" until then.
- A group wish: several people add their message to one card (for a colleague's farewell).
- Animated Profile character, music and a reply: decided **not** to do (30 December 2026).

**Built in X1** (`feature/wish-cards`, replaced by the motion posters in P1, see X.11): `softcard/wishes.py` (routes and rules), `softcard/wish_occasions.py` (the occasions, groups, palettes and festival dates), migration 040 (`wishes`, and `wish` as a credit reason), `js/wish.js` and `css/wish.css` (the card, drawn the same way on the page and in the preview), `js/wish-edit.js` and `css/wish-creator.css` (the creator), `js/wishes.js` (the list). 18 occasions with the scenes Plain, Balloons, Petals and Lights, 19 palettes, and the covers envelope, gift box, heart, lantern and oil lamp (Deepavali). The photo is saved as a JPEG (like the invitation photos), not WebP. The link preview picture is drawn in the browser when the wish card is saved; before that, and after the end, the page uses `assets/images/wishes/<scene>.jpg`. Festival dates: only the ones the sources agree on (Wesak 2028 and 2029 aren't confirmed yet); check `dates` in `wish_occasions.py` every year.

#### X.9 Tests

- Every occasion has a group, a name, a scene that exists, 3 palettes and at least 3 suggested messages; every festival that moves has dates for the next 3 years.
- Basic: creating takes 1 credit; with no credits it's refused with the "buy credits" message; Premium takes none; trial takes credits.
- Ends after exactly 7 days, also for Premium, and changes don't move the end; the ended page shows no name or message; the preview changes.
- The page is `noindex`, not in the sitemap, and never shows the sender's email; other users get 404 on the edit page.
- No Softcard branding on the wish page, for every plan.
- The link preview picture is 1200 × 630 and has the receiver's name.
- The 5 screen sizes look right, reduce motion works, and the first visit stays under 500 KB.

#### X.10 Steps

| Step | What | Done when |
|---|---|---|
| X1 (done) | The wish card itself: `wishes` table (migration), `/w/<code>` page with the cover, opening, words, photo and ended page; the creator, list, edit, delete, credits, 7 days, sidebar; the link preview picture; the scenes Plain, Balloons, Petals and Lights with their occasions | A Basic and a Premium account can make, change, share and delete a wish card, and it ends after 7 days |
| P1 (done) | Motion posters (X.11): the design system, the Birthday cake and Golden night (New Year) special designs, the shared Balloons, Ribbon and gift, Night sky and Golden frame, 4 themes each, the details, share as a picture, share by link with its preview picture. Migration 041 | Birthday and New Year each have 3 designs with 4 themes, and a link shows the right preview picture |
| P2 (done) | The shared Flower garden and Soft paper, and every occasion in X.5 (and more) as entries with 3 shared designs, their messages and festival dates | A test fails if any wish has fewer than 3 designs or any design fewer than 4 themes; a screenshot of every wish |
| P3 | The special design for every remaining wish, in groups of 5, with the owner's check after each group | A screenshot of every wish and design; a link shows the right picture in WhatsApp on a real phone |
| X3 | Landing page section, Terms and Privacy text (the receiver's name, deleted 30 days after the end), the admin count, an article idea ("Deepavali wishes") | The landing page and the legal pages describe wish cards; the owner runs the release check. **Done 1 January 2027** on `feature/wish-x3`: landing section, FAQ and pricing lines; Terms 5e and Privacy (dated 1 January 2027); a Wish cards card on the admin overview; the article draft `docs/articles/deepavali-wishes.md`, whose link opens the creator with Deepavali chosen (`?occasion=deepavali`) |

