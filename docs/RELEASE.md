# Release checklist

Everything on `dev` goes live with this release. Follow the steps in order, and don't start a part until the part before it is ticked. Choose a quiet day on which you have a few hours, because parts 3 to 5 belong together.

1. [On your PC](#1-on-your-pc)
2. [In the live Paddle account](#2-in-the-live-paddle-account)
3. [Merge and wait for GitHub](#3-merge-and-wait-for-github)
4. [On the server](#4-on-the-server)
5. [Right after the update](#5-right-after-the-update)
6. [The same day: the refund email](#6-the-same-day-the-refund-email)
7. [The first weeks](#7-the-first-weeks)
8. [If something goes wrong](#8-if-something-goes-wrong)

## 1. On your PC

- [x] On the `dev` branch, `.\run_tests.cmd` ends with **ALL TESTS PASSED**.
- [x] The boxes in [B4 to B7 of the Paddle guide](pg_instructions.md#b4-set-the-prices-and-test-premium) are ticked: Premium, sponsorship, deleting an account, and a link made by Paddle.
- [x] Tested on a real phone:
  - [x] **Save contact**, and scanning a contact QR code
  - [x] the WhatsApp and Telegram buttons
  - [x] **Share your details**, and finding the person on the Contacts page
  - [x] a few profile designs
- [x] An email from the local admin panel, with **Send me a test**, arrives in your inbox and not in spam.
- [x] One visiting card is printed with **Download for printing**, and both codes scan.
- [x] **The dates of the legal pages are the release day.** They are `PRIVACY_UPDATED`, `TERMS_UPDATED` and `REFUNDS_UPDATED` in [softcard/\_\_init\_\_.py](../softcard/__init__.py), now 20 December 2026. The refund date matters most: it decides which payments still have the old 14-day policy.

## 2. In the live Paddle account

You can do this days before the release. It doesn't change the website.

- [x] The website and the account are approved ([C1 and C2](pg_instructions.md#c1-check-the-website)).
- [x] There are five live prices: monthly and yearly **with** the trial, monthly and yearly **without** it, and the sponsorship ([C4](pg_instructions.md#c4-products-and-prices)). Their IDs are in your Live list.
- [x] The live API key has all five permissions ([A7](pg_instructions.md#a7-create-the-api-key)): Customer portal sessions **Write**, Subscriptions **Write**, Customers **Write**, Prices **Read**, Transactions **Read**. If you can't add the missing ones to your key, create a new key and keep the old one until part 5 is done.
- [x] The webhook destination has all nine events, `transaction.completed` too ([C7](pg_instructions.md#c7-webhook)).
- [ ] Since V3/V4: the destination also has `adjustment.created` and `adjustment.updated` (refunds), and the API key may have **Addresses Read** too (the buyer's country in **Analytics**; without it the country shows as "?").

Leave the default payment link as it is. It changes in part 5.

## 3. Merge and wait for GitHub

```bash
git checkout main
git pull
git merge dev
git push origin main
git checkout dev
```

- [ ] On GitHub, the new run under **Actions** is green. A red run publishes nothing, so the website isn't affected.
- [ ] Under **Releases**, note the new version, `2.0.` and a number. If you want this release to be 2.1, change the `VERSION` file on `dev` before you merge.

## 4. On the server

```bash
curl -s https://softcard.online/healthz        # the version that runs now: write it down
cd /opt/qrcontact && sudo git pull             # the new scripts
cd infra
sudo cp -p .env .env.before-paddle             # a copy of the settings
```

- [ ] You have written down the old version number.
- [ ] New API key? Run `sudo nano .env` and replace `PADDLE_API_KEY`. The other live values are explained in [D2](pg_instructions.md#d2-fill-in-the-live-settings).
- [ ] Recommended: backups are also copied to another place, with `BACKUP_REMOTE` ([instructions](../infra/README.md#backups)).

Then update, with the version from part 3:

```bash
sudo ./deploy.sh 2.0.<number>
```

It makes a backup first, and stops without changing anything if the backup fails.

- [ ] You have written down the name of the backup, `backups/qrcontact-db-....dump`. You need it if you have to go back.
- [ ] It ends with **Running version** and the new number, and says that the site is up.
- [ ] `sudo docker compose logs --tail 100 app` shows no errors.

## 5. Right after the update

Do this straight away, in this order. Until step 2 is done, the website sells with the old prices from `.env`.

1. **Payment link.** Open https://softcard.online/checkout, which must load. Then in Paddle: **Checkout > Checkout settings > Default payment link:** `https://softcard.online/checkout`.
2. **Prices.** In the [admin panel](https://admin.softcard.online), open **Settings > Prices**. It must say **Live Paddle account**. Paste the five live price IDs, check them and save. Set how long a sponsor's logo stays and how many sponsors there can be at once.
3. **Payments check.** On the same page, click **Check payments now**. It must finish without an error. This also shows whether the API key may read payments.
4. **A real test.** Do [D4 of the Paddle guide](pg_instructions.md#d4-test-with-a-real-card). It costs nothing. Cancel the test subscription before its trial ends.
5. **Look around**, also on your phone:
   - [ ] the home page, with the right prices
   - [ ] a profile that existed before the release, opened by its old QR code
   - [ ] **Save contact** on that profile
   - [ ] logging in, and saving a change in a profile
   - [ ] https://softcard.online/refunds, with the new policy and the right date

## 6. The same day: the refund email

Send it only when part 5 is finished, because an email can't be taken back.

- [ ] In the admin panel, open **Content > Emails** and set the limit about 20% below what your Hostinger email plan allows in a day: 80 on the free plan (100 a day), 800 on Business Starter (1,000), 2,400 on Business Premium (3,000).
- [ ] Under **New email**, choose **Important notice** and paste the subject below. Then paste the text, and replace **both** `[DATE]` with the release day, the same date as on the [refund page](https://softcard.online/refunds).
- [ ] Click **Send me a test**, then read it on your phone and try the links.
- [ ] Click **Next: check and send**.
- [ ] **Sponsors** don't need an account, so this email may not reach them. If somebody paid for a sponsorship before the release, write to them yourself. Their payment keeps the old policy.

**Subject**

```text
Our refund policy is changing
```

**Text**

```text
Hello,

We have changed the refund policy of Softcard. If you use the free Basic plan, nothing changes for you.

## What changes

From [DATE], payments for Softcard Premium and sponsorships are **not refunded**. Until now, you could ask for a refund within 14 days of a payment.

This also applies to renewals of a subscription you already have.

## What stays the same

- **The free trial.** If you cancel before it ends, you pay nothing.
- **Cancelling.** You can cancel at any time. You keep Premium until the end of the period you paid for, and you aren't charged again.
- **Your legal rights.** If the law of your country gives you a right to a refund, you still have it. A charge made by mistake is also still refunded.

## If you paid before [DATE]

The earlier policy applies to that payment: you can still ask for a full refund within 14 days of the day you paid. Find your order at [paddle.net](https://paddle.net), or write to us.

## If you don't want to renew

Open your [account page](/account#plan), choose **Manage subscription** and cancel before the date of your next payment.

You can read the full text here: [Refund Policy](/refunds).

Thank you for using Softcard.
```

## 7. The first weeks

**The first days**

- [ ] The day after: look at **Prices > Payments check** and at **Emails** in the admin panel, and check that there is a new backup in `backups/`.
- [ ] Articles: add your own experience to the three drafts, then publish them.
- [ ] Add the site to [Google Search Console](https://search.google.com/search-console) and send it `https://softcard.online/sitemap.xml`.
- [ ] In the GitHub settings of the repository, switch on **Dependabot alerts** and **Dependabot security updates**.
- [ ] Optional: Basic users can no longer choose the Classic and Bold card designs. You could tell them.
- [x] Move the list **Done on dev** in [IMPROVEMENTS.md](IMPROVEMENTS.md) to a list of what has been released.

**When everything has worked for a few days**

- [ ] Retire the old Paddle prices and keys ([part E](pg_instructions.md#8-part-e-retire-the-old-setup)). Leave a price alone if somebody is still subscribed to it.
- [ ] On the server: `sudo rm /opt/qrcontact/infra/.env.before-paddle`

**Later**

- [ ] When 10 to 15 articles are online, follow the [AdSense guide](adsense_instructions.md).
- [ ] A week before the Paddle API key expires, [renew it](pg_instructions.md#renew-the-api-key).

## 8. If something goes wrong

| What happened | What to do |
|---|---|
| The GitHub run is red | Nothing is published. Open the failed step, fix the problem on a branch, and merge again |
| `deploy.sh` says the backup failed | Nothing was changed. Solve it first; a full disk is a common cause (`df -h`) |
| The app doesn't become healthy | Read `sudo docker compose logs --tail 100 app`. If you can't solve it quickly, go back (below) |
| A payment problem | See [Problems and fixes](pg_instructions.md#10-problems-and-fixes) in the Paddle guide |
| Something small is broken | Don't go back. Fix it on a branch and release again |

### Going back to the old version

This release changes the database, so going back means restoring the backup from just before the update. **Everything saved after that backup is lost**: new accounts, changed profiles and recorded payments. So go back only in the first hours, and only for something serious.

```bash
cd /opt/qrcontact/infra
sudo ./backup.sh --local                       # keeps today's data too, in case you need it
sudo docker compose stop app
sudo docker compose exec -T db dropdb -U qrcontact --force qrcontact
sudo docker compose exec -T db createdb -U qrcontact qrcontact
sudo docker compose exec -T db pg_restore -U qrcontact -d qrcontact < backups/qrcontact-db-XXXX.dump
sudo cp -p .env.before-paddle .env             # the old settings
sudo SKIP_BACKUP=1 ./deploy.sh <old version>
```

Use the backup and the version number that you wrote down in part 4. Afterwards:

- Change the default payment link in Paddle back to `https://softcard.online/account`. The old version has no checkout page.
- Look in Paddle for payments made after the backup. The old version doesn't know about them.
- The old refund policy is online again. Don't send the refund email yet.
