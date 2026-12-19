# Improvement plan

What has changed on `dev` since the last release, what comes next, and how changes reach production. Update this file in the same branch as the change it describes.

## How we work

1. Create a branch from `dev`: `feature/...` for something new, `fix/...` for a correction.
2. Build and test it there. To try it locally: `docker compose up -d` in `infra`, then http://localhost:18000.
3. Merge it into `dev` and run the full test suite again.
4. When everything on `dev` is OK, the owner merges `dev` into `main`.

A push to `main` publishes a new Docker image and a GitHub release, so nothing goes there directly.

## Done on `dev`, not released yet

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

## Found, not fixed yet

Nothing at the moment.

## Planned

In the suggested order.

| # | Improvement | Notes |
|---|---|---|
| 1 | **Let users change their email address** | Today only admins can change theirs |
| 2 | **WhatsApp and Telegram** on profiles | |
| 3 | **"Share your details back"**: a visitor sends their contact to the profile owner | Needs spam protection and a privacy policy update |
| 4 | **Apple and Google Wallet cards** | Apple needs a paid developer account |
| 5 | **Maintenance**: automatic dependency updates, browser tests for the editor and checkout | |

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
| G | [Google AdSense](#g-google-adsense) | Medium | Last: Google has to approve the live site first |
| H | [Search engine optimization](#h-search-engine-optimization) | Medium | Next |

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

Getting users is more important than earning from ads.

| Page | Ads |
|---|---|
| Profiles | Never |
| Landing page | Very few |
| Static QR generator | For everybody |
| Account page | For Basic users |
| Statistics page | For Basic users |

**Today:** the site has no ads and allows no scripts from other companies.

**To consider:**

- **Google's rules:** ads aren't allowed on pages [without real content, or that are used for alerts or navigation](https://support.google.com/publisherpolicies/answer/11112688?hl=en). The account page is such a page, and the statistics page has little content. Ads there could put the whole AdSense account at risk. Better places: the static QR page, the landing page, and articles or help pages.
- **Approval:** Google has to approve the live site first, so release before starting this.
- **Consent:** visitors from some countries, such as those in the EU, have to be asked before ads use cookies. This needs a consent message, and changes to the privacy policy.
- **Security rules:** the pages with ads need [looser script rules](https://support.google.com/adsense/answer/16283098?hl=en). Profiles, login and payment pages must stay strict.

**To decide:** leave out the account and statistics pages?

### H. Search engine optimization

- The best possible pages for search: landing page, static QR generator and profiles.
- A `sitemap.xml`.

**Today:** the landing page and the static QR page can be found, but there is no sitemap, and links shared in chats have no preview picture. Profiles ask search engines not to list them, and the privacy policy promises that.

**To decide:** should profiles appear in search engines? They contain phone numbers and addresses, so the suggestion is a switch for each profile, off at first. The owner turns it on, and only those profiles are in the sitemap.

Includes "Search and link previews" from the planned list.
