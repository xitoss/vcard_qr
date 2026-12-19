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
| **Easier contact saving.** A contact QR code that phone cameras open as a new contact. On Android, the Save contact button asks for the phone's new contact screen, and downloads the contact if the browser refuses | `feature/save-contact` | Nothing |

## On hold

Waiting for the planned changes to how Softcard works with Paddle.

| Change | Status |
|---|---|
| **One free trial per account.** Returning subscribers are sold prices without a trial | Built and tested on `fix/repeat-free-trials`, not merged. Needs two new prices in Paddle, monthly and yearly, and a real sandbox checkout test |
| **Fallback for missed webhooks.** Confirm payments through the Paddle API and check subscriptions daily. Keep unpaid sponsors for longer than Paddle's two days of retries | Not started |

## Planned

In the suggested order.

| # | Improvement | Notes |
|---|---|---|
| 1 | **Custom profile addresses**, such as `/p/jane-doe` | Premium. Printed QR codes must keep working |
| 2 | **Better statistics**: views over time and contact saves | Today there is only one total per profile |
| 3 | **Let users change their email address** | Today only admins can change theirs |
| 4 | **Search and link previews**: preview tags and a sitemap for public pages | Also: `robots.txt` stops search engines from seeing the "noindex" on profiles |
| 5 | **WhatsApp and Telegram** on profiles | |
| 6 | **"Share your details back"**: a visitor sends their contact to the profile owner | Needs spam protection and a privacy policy update |
| 7 | **Apple and Google Wallet cards** | Apple needs a paid developer account |
| 8 | **Maintenance**: automatic dependency updates, browser tests for the editor and checkout | |

## Owner's improvements

Requested by the owner. "Today" and "To decide" are notes from checking the current code.

| # | Improvement | Size | Suggested order |
|---|---|---|---|
| A | [Save contact opens directly on the phone](#a-save-contact-opens-directly-on-the-phone) | Medium | Built, check on Android phones |
| B | [Supporter logos on the home page](#b-supporter-logos-on-the-home-page) | Small | Done |
| C | [New visiting card designs](#c-new-visiting-card-designs) | Large | 3rd |
| D | [Prices managed in the admin panel](#d-prices-managed-in-the-admin-panel) | Large | 4th |

### A. Save contact opens directly on the phone

When a visitor taps **Save contact** on a profile:

- The contact opens directly on the phone, without downloading and opening a `.vcf` file.
- The profile photo is made small enough to fit in the contact with the other details. If the photo can't be included, the contact may open without it.

**Built** on `feature/save-contact`:

- **Contact QR code.** On the Share page, the owner chooses what a scan does: open the profile, or save the contact. Phone cameras open a contact code as a new contact, with no website and no download. Its details are fixed once it is printed, and it has no photo.
- **Save contact button on Android.** An `intent:` link asks for the new contact screen, filled in. If the browser can't open it, it falls back to the `.vcf` file. Test steps are in the [README](../README.md#the-profile-page).
- **iPhone** is unchanged: it opens the contact directly.

**Still to confirm on a phone:** the Android link. In an earlier test (Chrome 158), similar links, without the fallback and with the type `contact` instead of `raw_contact`, did nothing or asked to install an app, and every `.vcf` link was downloaded. Scanning a contact QR code did open the form.

**Next:** offer the contact code on the new visiting cards (C).

### B. Supporter logos on the home page

- Place the logos closer together, in a compact layout.
- Always show the logos fully visible and in their own colours, with no hover effect.

**Done** on `feature/supporter-logos`.

### C. New visiting card designs

- **Basic:** one simple design.
- **Premium:** ten designs.

**Today:** there are two designs, Classic and Bold, and everyone can use both.

**To decide:** whether Basic users keep Classic and Bold or get only the new simple design.

### D. Prices managed in the admin panel

- Store the products, their prices and their Paddle price IDs in the database.
- Change them from the admin panel.

**Today:** they are settings in `.env` on the server, and every change needs a new deployment.

**To decide:** whether the admin panel only stores IDs of prices created in Paddle, or also creates the prices in Paddle.

This also prepares the free trial fix that is on hold, because its two extra price IDs would be managed here too.
