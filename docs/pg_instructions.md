# Paddle

How to set up Paddle for Softcard from the beginning. Follow the steps in order, and don't start a part until the checks of the part before it pass.

Checked against Paddle's documentation and the Softcard code in December 2026. Paddle sometimes moves menus: if a menu isn't where this guide says, use the search in the Paddle dashboard.

**Contents**

1. [How it works](#1-how-it-works)
2. [Decide these first](#2-decide-these-first)
3. [Before you start over](#3-before-you-start-over)
4. [Part A: set up the sandbox (test) account](#4-part-a-set-up-the-sandbox-test-account)
5. [Part B: connect Softcard on your PC and test](#5-part-b-connect-softcard-on-your-pc-and-test)
6. [Part C: set up the live account](#6-part-c-set-up-the-live-account)
7. [Part D: connect softcard.online and test](#7-part-d-connect-softcardonline-and-test)
8. [Part E: retire the old setup](#8-part-e-retire-the-old-setup)
9. [Later: changing prices and renewing the key](#9-later-changing-prices-and-renewing-the-key)
10. [Problems and fixes](#10-problems-and-fixes)

---

## 1. How it works

### What happens when someone buys Premium

1. The person clicks a buy button on their Softcard account page and comes to the **checkout page**, `/checkout`. Sponsors come there from the sponsor form. Every payment is completed on this page.
2. They check the order and click the button. Paddle's payment window opens on top of the page. Softcard never sees the card number.
3. Paddle takes the payment and creates a **subscription**.
4. Paddle sends Softcard a message, called a **webhook**: "this account now has a subscription".
5. Softcard checks that the message is really from Paddle and turns Premium on.

Renewals, failed payments and cancellations also arrive as webhooks. That makes webhooks the most important thing to test. If one gets lost, Softcard still finds out: the checkout page asks Paddle about the payment after some seconds, and once a day Softcard compares everything with Paddle.

### Two separate Paddle accounts

| | Sandbox | Live |
|---|---|---|
| For | Testing, with fake money | Real customers, real money |
| Dashboard | https://sandbox-vendors.paddle.com | https://vendors.paddle.com |
| Used by | Softcard on your PC | softcard.online |
| Cards | Only Paddle's test cards | Only real cards |

Nothing is shared between them. Products, prices, keys and webhooks are created **twice**, and each account gives different IDs.

> **The rule that prevents most problems:** never mix the two. All the values in one `.env` file must come from the same account.

### The words Paddle uses

| Word | Meaning | Starts with |
|---|---|---|
| **Product** | What you sell, such as "Softcard Premium". Softcard doesn't need its ID | `pro_` |
| **Price** | How much a product costs and how often. One product can have several prices | `pri_` |
| **Client-side token** | Lets the website open the payment window. It is public | `test_` or `live_` |
| **API key** | Lets our server give orders to Paddle, such as "cancel this subscription". **Secret** | `pdl_sdbx_` or `pdl_live_` |
| **Notification destination** | The address Paddle sends webhooks to | `ntfset_` |
| **Webhook secret key** | Proves that a webhook came from Paddle. **Secret** | `pdl_ntfset_` |
| **Default payment link** | A page of our site that Paddle needs before any payment window can open | |

---

## 2. Decide these first

| Decision | Today's default | Your choice |
|---|---|---|
| Monthly price | $2 | |
| Yearly price | $10 | |
| Free trial | 7 days | |
| Sponsorship price | $10 | |
| How long a sponsor's logo stays | 5 months | |

### Check the fee before choosing a price

Paddle's standard fee is **5% + $0.50 for each payment**. On small amounts the $0.50 is a big part:

| Price | Paddle's fee | Left for you |
|---|---|---|
| $2 per month | $0.60 (30%) | $1.40 |
| $3 per month | $0.65 (22%) | $2.35 |
| $5 per month | $0.75 (15%) | $4.25 |
| $10 per year | $1.00 (10%) | $9.00 |

This is before any tax, currency or payout costs. For products under $10, [Paddle's pricing page](https://www.paddle.com/pricing) says you can contact them for a custom fee, so it is worth asking. Paddle can't charge less than $0.70.

### Tax

Paddle calculates and pays sales tax for you. You choose how it is shown:

- **Tax added on top:** a customer may see $2 on our site and pay a little more.
- **Tax included:** the customer pays exactly $2, and the tax comes out of your part.
- **Automatic, by location** (recommended): Paddle follows what is usual in the customer's country.

Use the same choice in both accounts.

---

## 3. Before you start over

You can start over without opening a new Paddle account.

**Keep:**

- **Your live Paddle account.** Its business verification and website approval are still valid, and existing subscriptions belong to it.
- **The live notification destination**, if it exists and has the right address. You will check it in step C7. Deleting it also deletes its secret key and its history, for good.

**Make new:** products, prices, client-side token and API key.

**Don't remove anything old yet.** The website may still be using it. Part E removes it, after the new setup works.

### Look for real subscribers

In the **live** dashboard, open **Subscriptions** and look for `active`, `trialing` or `past due`.

| What you find | What it means |
|---|---|
| None, or only your own tests | Cancel your tests, then continue |
| Real customers | Continue too, but **don't archive their product or prices, and don't delete the notification destination**. They keep the price they signed up for, and Softcard keeps their Premium on |

### Prepare a safe place for the values

Keep the keys in a password manager. **Never** put them in this file, in Git, in a chat or in a screenshot. `infra/.env` is already ignored by Git, so that file is safe.

Make two lists, **Sandbox** and **Live**, each with these lines:

| Value | Setting in `.env` | Secret? | Created in step |
|---|---|---|---|
| Monthly price ID | Admin panel, **Prices** | No | A4 / C4 |
| Yearly price ID | Admin panel, **Prices** | No | A4 / C4 |
| Monthly price ID, no trial | Admin panel, **Prices** | No | A4 / C4 |
| Yearly price ID, no trial | Admin panel, **Prices** | No | A4 / C4 |
| Sponsorship price ID | Admin panel, **Prices** | No | A5 / C4 |
| Client-side token | `PADDLE_CLIENT_TOKEN` | No | A6 / C5 |
| API key, and its expiry date | `PADDLE_API_KEY` | **Yes** | A7 / C6 |
| Webhook secret key | `PADDLE_WEBHOOK_SECRET` | **Yes** | B2 / C7 |

---

## 4. Part A: set up the sandbox (test) account

Everything here is done at **https://sandbox-vendors.paddle.com**. Look at the address before every step: it must start with `sandbox-`.

### A1. Log in

Log in to your sandbox account, or create one at https://sandbox-vendors.paddle.com/signup. It is separate from the live account, even with the same email address. It needs no approval.

If old test products are there, archive them, so that you can't copy an old ID by mistake. This doesn't affect the live account.

### A2. Set the default payment link

1. Open **Checkout > Checkout settings** and expand **Default payment link**.
2. Enter `https://softcard.online/checkout`. Don't use `localhost`. In sandbox the website doesn't need approval.
3. Click **Save**.

This is our checkout page, where every payment is completed. In sandbox it doesn't matter that the page isn't on softcard.online yet: Paddle only needs the field to be filled in, and your tests run on your own PC.

Without a default payment link, the payment window only says "Something went wrong".

### A3. Set the tax choice

Open **My account > Settings > Sales tax** and choose what you decided in part 2.

### A4. Create the Premium product and its four prices

1. Open **Catalog > Products** and click **New product**.
2. Fill in:
   - **Name:** `Softcard Premium`. Customers see this name.
   - **Tax category:** the one for **SaaS** (software used online). It needs no approval.
   - **Description:** for example `All profile sections, profile designs, visiting card designs and custom QR codes`.
3. Click **Save**, open the product, and under **Prices** click **New price** for each of these:

| Name | Amount | Type and billing period | Trial |
|---|---|---|---|
| `Monthly` | your monthly price, in USD | Recurring, monthly | Free, 7 days |
| `Yearly` | your yearly price, in USD | Recurring, yearly | Free, 7 days |
| `Monthly (no trial)` | same as Monthly | Recurring, monthly | **None** |
| `Yearly (no trial)` | same as Yearly | Recurring, yearly | **None** |

If a price form asks about **tax**, keep the account default. Set the **quantity** to minimum 1 and maximum 1. Otherwise buyers can change it in the payment window and pay several times.

**Why the prices without a trial?** In Paddle a trial belongs to the price, so someone can cancel, subscribe again and get another free trial. So Softcard sells the prices without a trial to everybody who has subscribed before. They must cost the same as the prices with a trial.

4. Copy the **price** IDs: click **…** next to each price, then **Copy price ID**.

**Check:** you have four different IDs, and all of them start with `pri_`. An ID that starts with `pro_` is the product, which is the wrong one.

### A5. Create the Sponsorship product

1. **Catalog > Products > New product**. Name: `Softcard Sponsorship`.
2. Tax category: start with the same one. A logo on a website is advertising, not software, so ask Paddle support which category they want before you sell it live.
3. Add **one** price: your sponsorship price in USD, type **One-time** (no billing period), no trial. Quantity 1 to 1.
4. Copy its `pri_` ID.

### A6. Create the client-side token

1. Open **My account > Settings > Authentication** and the **Client-side tokens** tab.
2. Click **New client-side token**. Name: `Softcard website`. Save.
3. Copy the token from the **…** menu.

**Check:** it starts with `test_`.

### A7. Create the API key

1. On the same page, open the **API keys** tab and click **New API key**.
2. **Name:** `Softcard server`.
3. **Permissions:** only these five:
   - **Customer portal sessions: Write**, for the Manage subscription button
   - **Subscriptions: Write**, to cancel a subscription when its account is deleted
   - **Prices: Read**, so that the admin panel can read your prices
   - **Customers: Write**, so that receipts go to the new address when somebody changes their email address
   - **Transactions: Read**, to notice a payment when Paddle's webhook gets lost
4. **Expiry:** Paddle suggests 90 days and allows up to one year. Choose the longest, and note the date.
5. Leave **Rotatable** off.
6. Click **Save** and copy the key **now**. Paddle shows it only once. If you lose it, revoke it and create another.

**Check:** it contains `_sdbx_`.

The webhook comes next, because it needs an address that is created on your PC.

---

## 5. Part B: connect Softcard on your PC and test

Paddle can't reach `localhost`. A small free program, the **Hookdeck CLI**, gives your PC a public address and passes the webhooks on. Paddle's own documentation recommends it.

### B1. Start Softcard and the tunnel

1. Start Docker Desktop. Then in a terminal:

   ```bat
   cd /d "d:\Desktop\web project\qrcontact\infra"
   docker compose up -d
   ```

2. Install the Hookdeck CLI, once. It needs [Node.js](https://nodejs.org):

   ```bat
   npm install -g hookdeck-cli
   ```

3. Open a **second** terminal, start the tunnel, and leave it open while you test:

   ```bat
   hookdeck listen 18000 paddle-local --path /api/paddle/webhook
   ```

4. It prints an address like `https://hkdk.events/abc123xyz`. Copy it.

### B2. Create the sandbox webhook

1. In the **sandbox** dashboard, open **Events > Notifications** and click **New destination**.
2. Fill in:
   - **Description:** `Softcard on my PC`
   - **Notification type:** Webhook (URL)
   - **URL:** the Hookdeck address, unchanged
   - **API version:** 1
   - **Usage type**, if shown: platform and simulation
3. Choose **only** these events:

   - [ ] `subscription.created`
   - [ ] `subscription.updated`
   - [ ] `subscription.activated`
   - [ ] `subscription.trialing`
   - [ ] `subscription.past_due`
   - [ ] `subscription.paused`
   - [ ] `subscription.resumed`
   - [ ] `subscription.canceled`
   - [ ] `transaction.completed` (needed for sponsors)

4. Save it. Then open **…** > **Edit destination** and copy the **Secret key**.

**Check:** the secret starts with `pdl_ntfset_`. The whole value is the secret, including that beginning.

### B3. Fill in the settings on your PC

Open `infra/.env` on your PC and set these lines. Everything comes from your **Sandbox** list:

```ini
PADDLE_ENV=sandbox
PADDLE_CLIENT_TOKEN=test_...
PADDLE_API_KEY=pdl_sdbx_...
PADDLE_WEBHOOK_SECRET=pdl_ntfset_...
```

- No spaces around `=`, and each name only once in the file.

The prices aren't in this list: you set them in the admin panel, in the next step. Is your `.env` from before that? Its price lines, such as `PADDLE_PRICE_MONTHLY` and `PREMIUM_PRICE_MONTHLY`, are used only until your first save in the panel. After that you can delete them.

Apply the changes. `docker compose restart` isn't enough:

```bat
docker compose up -d
```

### B4. Set the prices and test Premium

**First set the prices:**

1. Open the admin panel, http://admin.localhost:18000, and log in as a **Manager**. No admin yet? Create one as described in the [local setup](../infra/README.md).
2. Open **Settings > Prices**. It must say **Sandbox Paddle account**.
3. Paste the IDs of the five prices: monthly and yearly **with** the trial, monthly and yearly **without** it, and the sponsorship. Enter how long a sponsor's logo stays and how many sponsors can be live at once.
4. Click **Check with Paddle**. Softcard reads the amounts and the trial from Paddle and shows them next to the current ones. Nothing has changed yet.
5. Compare them with your decisions from part 2, then click **Save and use these prices**.

- [ ] The home page shows the new prices.
- [ ] The history on the Prices page shows your change.

**Then test a payment:**

Use these details in the payment window, with any name, any future expiry date and security code `100`:

| Test card | Number |
|---|---|
| Payment works | `4242 4242 4242 4242` |
| Payment is declined | `4000 0000 0000 0002` |
| First payment works, renewals fail | `4000 0027 6000 3184` |

Open http://localhost:18000 and log in with a **Basic** account. An account with complimentary Premium doesn't see the buy buttons.

- [ ] The account page shows the right prices and trial.
- [ ] The buy button opens the checkout page, with the right price, trial and date of the first payment.
- [ ] The button there opens Paddle's window, marked **Test Mode**.
- [ ] The name, price and trial in that window are the same as on the checkout page, for monthly **and** yearly.
- [ ] The declined card shows an error, and the account stays Basic.
- [ ] The working card succeeds, and within a minute the checkout page says **Premium is active**.
- [ ] The account page says **Premium** too.
- [ ] The Hookdeck terminal shows the webhooks with answer `200`.
- [ ] In Paddle, **Subscriptions** shows the subscription as `trialing`.
- [ ] **Manage subscription** opens Paddle's customer portal.
- [ ] After cancelling there, the account page says Cancelled, with the date Premium ends.
- [ ] In Paddle, cancel the subscription **immediately**. The account goes back to Basic.
- [ ] With the same account, open the checkout page again. It no longer offers a free trial, and the full price is due today.
- [ ] Pay again. In Paddle the new subscription is `active`, not `trialing`.

To see what Softcard received:

```bat
docker compose logs app | findstr /i paddle
```

**Test a lost webhook:** stop Hookdeck, then buy Premium with another Basic account.

- [ ] After about 10 seconds the checkout page says **Premium is active** anyway.
- [ ] Start Hookdeck again. In the admin panel, **Prices > Check payments now** says that everything is up to date.

### B5. Test the sponsorship

- [ ] http://localhost:18000/sponsor shows the form, the price and the duration.
- [ ] **Continue to payment** opens the checkout page, with your logo and the price. You don't need to log in.
- [ ] After paying with the working card, the checkout page thanks you and the logo is on the home page.
- [ ] The sponsor is listed in the admin panel, under **People > Sponsors**.

### B6. Test deleting an account

- [ ] Subscribe with a second test account, then delete that account in Softcard. In Paddle its subscription becomes `canceled`.

### B7. Test a link made by Paddle

Paddle sometimes sends people a link to our checkout page, for example to pay an invoice or update a card.

1. In Paddle, open **Transactions** and copy the ID (`txn_...`) of a transaction that isn't paid yet. The one from your declined card works.
2. Open `http://localhost:18000/checkout?_ptxn=txn_...` with that ID, in a private window where you aren't logged in.

- [ ] Paddle's window opens by itself and shows that order.

**Don't start part C until every box is ticked.**

---

## 6. Part C: set up the live account

Everything here is done at **https://vendors.paddle.com**, **without** `sandbox-` in the address. You repeat part A, plus the steps that only exist for real money.

### C1. Check the website

Paddle reviews https://softcard.online before it allows payments. These must be easy to find on the site:

- [ ] A clear description of Softcard, and what Premium includes
- [ ] The prices, the same as in Paddle
- [ ] [Terms](https://softcard.online/terms), [privacy policy](https://softcard.online/privacy) and [refund policy](https://softcard.online/refunds), linked from the menu or footer
- [ ] Your business name **in the terms**. They say xitoss now, so it should be the name you gave Paddle. If you registered as a person, Paddle prefers your legal name there
- [ ] A contact email address

### C2. Get the account and website approved

1. Open **My account > Settings > Website approval**. `softcard.online` must be **Approved**. If it isn't listed, add it and submit it.
   - Use `softcard.online` without `www`. Subdomains need their own approval, but we don't sell from any.
2. Open **Get started** and finish anything Paddle still asks for, such as identity or business details.

Paddle often does this quickly, but it can take days if they need documents. **Without both approvals, live payments don't work.** You can do C3 to C7 while you wait, except the default payment link, which needs the approved website and the checkout page.

### C3. Settings

- [ ] **Checkout > Checkout settings > Default payment link:** `https://softcard.online/checkout`. **Wait with this one** until https://softcard.online/checkout opens, so until you have released the version with the checkout page. Until then, leave the link that is there now, or use `https://softcard.online/account` if it is empty
- [ ] **Checkout > Checkout settings > Payment methods:** turn on what you want. Cards are always on
- [ ] **Checkout > Checkout settings:** allow buyers to add a discount code. Needed for the test in D4
- [ ] **My account > Settings > Sales tax:** the same choice as in sandbox
- [ ] **My account > Settings > Currencies:** your balance currency, ideally that of your bank account
- [ ] **Business account > Payouts > Payout settings:** where Paddle sends your money
- [ ] **Retain > Payment Recovery:** the emails about failed payments should send customers to the **Customer portal**. That works without a login on Softcard

### C4. Products and prices

Repeat **A4** and **A5** with exactly the same names, amounts and trials. Copy the new IDs to your **Live** list.

If the live account has old products, add ` (old)` to their names now, so you don't mix them up. Don't archive them yet.

### C5. Client-side token

Repeat **A6**. **Check:** it starts with `live_`.

### C6. API key

Repeat **A7**, with the same five permissions. **Check:** it starts with `pdl_live_`. Put a reminder in your calendar **one week before it expires**.

### C7. Webhook

Open **Events > Notifications** and look for a destination with exactly this address:

```
https://softcard.online/api/paddle/webhook
```

**If it exists, keep it.** Open **… > Edit destination** and check that:

- [ ] it is active, and all nine events from B2 are ticked
- [ ] the usage type, if shown, includes **platform** events
- [ ] you copied its secret key again, so that you are sure it is the right one

**If it doesn't exist**, create it as in B2, with the address above and the description `Softcard website`.

Only one active destination may use this address. If there are two, both send every webhook but only one secret can be right. Deactivate the extra one.

---

## 7. Part D: connect softcard.online and test

### D1. Make a copy of the current settings

On the VPS:

```bash
cd /opt/qrcontact/infra
sudo cp -p .env .env.before-paddle
```

If something goes wrong, put the old file back with `sudo cp -p .env.before-paddle .env` and run `sudo ./deploy.sh`. If you have already saved new prices in the admin panel, change those back there too.

### D2. Fill in the live settings

```bash
sudo nano .env
```

Set the same lines as in B3, with the values of your **Live** list, and with this first line:

```ini
PADDLE_ENV=production
```

Don't copy the `.env` of your PC to the VPS. The rest of that file is different.

Before saving, check every line:

- [ ] `PADDLE_ENV` is `production`
- [ ] the token starts with `live_` and the API key with `pdl_live_`

### D3. Apply them

```bash
sudo ./deploy.sh
```

This also backs up the database, and it downloads the Softcard version set in `APP_VERSION`. If that is `latest`, you may get a newer version at the same time.

**Now set the live prices.** Open https://admin.softcard.online, then **Prices**, and do the same as in step B4, with the price IDs of your **Live** list. It must say **Live Paddle account**. An ID from the sandbox account is refused.

### D4. Test with a real card

**Premium costs nothing to test, because of the free trial:**

1. Log in to https://softcard.online with a Basic account of your own, and buy **Monthly** with a real card. The amount due today must be **$0**.
   - If you sell **without** a trial, use a 100% discount code as described below.
2. Check:
   - [ ] The checkout page says **Premium is active** within a minute.
   - [ ] In Paddle, **Events > Notifications** shows the webhooks as delivered.
   - [ ] **Manage subscription** opens the customer portal.
3. **Cancel the subscription in Paddle before the trial ends**, or your card is charged.

**The sponsorship, with a 100% discount code:**

1. In Paddle: **Catalog > Discounts > New discount**. Percentage, `100`, with a code that nobody can guess, usable **once**, and limited to the sponsorship product if you can.
2. Sponsor on https://softcard.online/sponsor and enter the code in Paddle's window. The total must be **$0**.
3. Check that the logo appears on the home page.
4. **Archive the discount**, and hide the test sponsor in the admin panel.

Paddle recommends this instead of paying and refunding, because refunds can hurt your standing with them.

**You are live when every box is ticked.**

---

## 8. Part E: retire the old setup

Do this a few days after part D, when the new setup has worked without problems.

1. **Old API keys:** **Authentication > API keys**, revoke every key except the new `Softcard server`. Look at the last used date first: a key that is still used may belong to something you forgot.
2. **Old client-side tokens:** revoke every token except the new `Softcard website`.
3. **Extra notification destinations:** deactivate those that don't go to `softcard.online`, if nothing else uses them.
4. **Old products and prices:**
   - nobody subscribed to them: archive them
   - somebody is subscribed: leave them, with ` (old)` in the name
5. On the VPS, delete the copy with the old keys: `sudo rm .env.before-paddle`

Archiving hides something and stops new sales, and you can undo it. Revoking a key or token is permanent.

---

## 9. Later: changing prices and renewing the key

### Change a price

1. In Paddle, **create a new price** with the new amount. Don't edit the old one, so that you can always see who pays what.
2. Do the same for the version without a trial, and in the sandbox account.
3. In the admin panel, open **Settings > Prices**, paste the new IDs and click **Check with Paddle**. Check the result and save it. No deployment is needed.
4. Buy it once to check it.
5. Archive the old price in Paddle only if nobody is subscribed to it.

People who already subscribed keep paying their old price, and their account page keeps showing it. Somebody who is paying for a sponsorship at that moment still gets it.

Did you edit an existing price in Paddle anyway? Open **Settings > Prices** and check it again, so that the website shows the new amount.

| In the admin panel | Stays in `.env` |
|---|---|
| Price IDs: monthly, yearly, the same without a trial, sponsorship | `PADDLE_ENV` (sandbox or live) |
| Sponsorship duration and number of sponsors | `PADDLE_CLIENT_TOKEN` |
| | `PADDLE_API_KEY` |
| | `PADDLE_WEBHOOK_SECRET` |

The amounts and the trial come from Paddle, so you don't enter them anywhere.

### Renew the API key

See [Renew the API key](../infra/README.md#renew-the-api-key-before-it-expires). If it expires, payments keep working. Only **Manage subscription** and deleting a subscribed account fail until you replace it.

---

## 10. Problems and fixes

### The payment window

| Problem | Check |
|---|---|
| No buy button on the account page | `PADDLE_CLIENT_TOKEN` is empty, the prices aren't set in the admin panel, or the account already has Premium |
| Somebody gets a free trial a second time | The prices without a trial aren't set in the admin panel. Or the person used a new account: the trial is once per account |
| The admin panel refuses a price | The message says why. "No price with this ID" usually means that it belongs to the other Paddle account. "Refused our API key" means that the key is wrong, expired, or misses **Prices: Read** |
| "Something went wrong" | The default payment link is missing. Or sandbox and live values are mixed. Or a `pro_` ID was used instead of `pri_`. Or, on live, the website or account isn't approved |
| It says Test Mode on softcard.online | The VPS has `PADDLE_ENV=sandbox` |
| "Paddle's payment window could not load" | An ad blocker stops Paddle's script |
| "We are unable to take payment at this time" | This message doesn't give the reason. In Paddle, open **Transactions**, then that transaction, and look at its payment attempts for an error. Test cards never work on live, and real cards never work in sandbox. If the error isn't clear, send the transaction ID (`txn_...`) to sellers@paddle.com |
| "This payment link isn't valid any more" | The sponsor form was filled in more than a week ago, or the sponsorship has ended. Fill in the form again |
| The price is different from our site | The price was edited in Paddle: check it again in the admin panel, under **Settings > Prices**. Or tax is added on top |

### After the payment

| Problem | Check |
|---|---|
| Paid, but still Basic | In the admin panel, open **Settings > Prices** and click **Check payments now**. That corrects it. Then find out why the webhook didn't arrive: in Paddle, open **Events > Notifications** and look at the answer our site gave, using the table below |
| Sponsor paid, but no logo | `transaction.completed` isn't ticked, or a price was bought that was never set in the admin panel |
| Manage subscription fails | The API key is wrong, expired, or misses the customer portal permission |
| Receipts still go to the old address after somebody changed their email address | The API key misses **Customers: Write**, or another Paddle customer already has the new address. Change it in Paddle under **Customers** |
| An account can't be deleted | The API key is wrong, expired, or misses the subscriptions permission |

| Answer in Paddle | Meaning |
|---|---|
| `200` | Softcard received it. The reason is in the logs |
| `401` | `PADDLE_WEBHOOK_SECRET` isn't the secret of this destination |
| `503` | `PADDLE_WEBHOOK_SECRET` is empty |
| `404` | The address is wrong. It must end with `/api/paddle/webhook` |
| No webhooks at all | The destination is inactive, has no events ticked, or is in the other account. On your PC: Hookdeck isn't running |

After fixing it, send the webhook again from the destination's log in Paddle. On live, Paddle also retries by itself for about two days. In sandbox it tries only 3 times, within about 2 minutes.

Logs on the VPS:

```bash
cd /opt/qrcontact/infra
sudo docker compose logs app | grep -i paddle
```

### A link from Paddle doesn't open the payment window

Links made by Paddle open our default payment link with `?_ptxn=txn_...` at the end, and the payment window should open by itself. They work without a login, and also for people who already have Premium.

If the window doesn't open, check that the default payment link is `https://softcard.online/checkout`. With the old address, `/account`, these links don't work.

### Paddle's own pages

- [Go-live checklist](https://developer.paddle.com/build/go-live-checklist)
- [Sandbox and test cards](https://developer.paddle.com/sdks/sandbox)
- [Create products and prices](https://developer.paddle.com/build/products/create-products-prices)
- [Notification destinations](https://developer.paddle.com/webhooks/about/notification-destinations)
- [Website approval](https://www.paddle.com/help/start/account-verification/what-is-domain-verification)
- Support: sellers@paddle.com
