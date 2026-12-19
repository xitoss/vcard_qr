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

To be added by the owner, then ordered together with the list above.

| Improvement | What it should do | Priority |
|---|---|---|
| | | |
