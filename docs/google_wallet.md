# Google Wallet

Softcard users can keep a profile as a card in the Google Wallet app on Android. The card shows the QR code of the profile, the name, job title and contact details, in the profile's colour.

- **Basic:** Softcard's name and logo are at the top of the card.
- **Premium:** the company (or the person's name) and their photo or company logo instead. Nothing from Softcard.
- **Up to date:** when the owner edits the profile, or their plan changes, the server sends the new card to Google within about 5 minutes. When a profile is deleted, its card is marked as expired.

The button is on the **Share** page of a profile, in the **Wallet** tab. It appears only when the settings below are filled in. Google Wallet costs nothing.

## 1. Google Pay & Wallet Console: the issuer account

1. Open https://pay.google.com/business/console and sign in with the Google account that should own Softcard's cards.
2. Fill in the **business profile**: business name **Softcard**, the address and the website `https://softcard.online`.
3. In the menu, open **Google Wallet API** and accept the terms.
4. Copy the **Issuer ID**: a long number at the top of that page.

The account starts in **demo mode**. Cards then show **[TEST ONLY]**, and only test accounts can add them (step 4).

## 2. Google Cloud: a service account and its key

The server uses a service account to talk to Google Wallet.

1. Open https://console.cloud.google.com and create a project, for example **Softcard Wallet**.
2. Open **APIs & Services > Library**, search for **Google Wallet API**, and click **Enable**.
3. Open **IAM & Admin > Service accounts > Create service account**. Name: `softcard-wallet`. It needs no roles: click **Done**.
4. Open the new service account, then **Keys > Add key > Create new key > JSON**. A `.json` file is downloaded.

That file is a password. Keep it in your password manager. Never put it in Git, and never paste it into a chat.

## 3. Let the service account make cards

1. Back in the Google Pay & Wallet Console, open **Users** (or **Google Wallet API > Users**) and **Invite a user**.
2. Enter the service account's email: it ends in `.iam.gserviceaccount.com`, and it is shown in Google Cloud and inside the key file as `client_email`.
3. Access level: **Developer**. Save.

## 4. Test accounts

In **Google Wallet API > Manage > Set up test accounts**, add the Google accounts that may add test cards, one per line. Your own account is usually there already. Add the account that is signed in on your Android phone.

## 5. The server

1. Turn the key file into one line of text, on your PC in Git Bash:

   ```bash
   base64 -w0 softcard-wallet-key.json
   ```

   Copy the long line it prints.
2. On the server, open the settings:

   ```bash
   cd /opt/qrcontact/infra
   sudo nano .env
   ```

   Add these lines. Use your issuer ID, the long line from step 1, and the email address of **your Softcard account**:

   ```text
   GOOGLE_WALLET_ISSUER_ID=3388000000012345678
   GOOGLE_WALLET_KEY=eyJ0eXBlIjoic2Vydml...
   GOOGLE_WALLET_ONLY=you@example.com
   ```

   `GOOGLE_WALLET_ONLY` shows the button only to these Softcard accounts, comma-separated. Keep it while the Google account is in demo mode: other people couldn't add the card anyway.
3. Save with **Ctrl+O**, **Enter**, and close with **Ctrl+X**. Then restart the app with the new settings:

   ```bash
   sudo docker compose up -d
   ```

   This needs a Softcard version with Google Wallet (after the next release).

## 6. Try it

1. On your Android phone, log in to Softcard with the account from `GOOGLE_WALLET_ONLY`.
2. Open a profile's **Share** page, then the **Wallet** tab, and tap **Add to Google Wallet**.
3. Google shows the card with **[TEST ONLY]**. Add it, and open it in Google Wallet.
4. Edit the profile, for example the job title. After about 5 minutes the card in Google Wallet shows the change.

If the button leads back with "Google Wallet didn't answer", look at the reason:

```bash
sudo docker compose logs app | grep "Google Wallet" | tail -5
```

| What the log says | What to do |
|---|---|
| `answered 401` or `403` | The service account isn't invited in step 3, or the Google Wallet API isn't enabled in step 2.2 |
| `answered 404` with "issuer" | The issuer ID is wrong |
| `GOOGLE_WALLET_KEY is not a service account key` | Copy the whole line from step 5.1 again |

## 7. Open it to everyone

1. In the Google Pay & Wallet Console, open **Google Wallet API** and click **Request publishing access**.
2. Google asks for screenshots of the card. Make them on your phone: one Basic card and one Premium card.
3. It can take a few days. Once approved, **[TEST ONLY]** disappears, also from cards already added.
4. On the server, empty `GOOGLE_WALLET_ONLY=` in `.env`, then run `sudo docker compose up -d`. Now every user sees the **Wallet** tab.

## Good to know

- **Brand rules.** Google allows only its own "Add to Google Wallet" button, unchanged. It's in `softcard/web/assets/images/google-wallet-add.svg`, from [Google's brand guidelines](https://developers.google.com/wallet/generic/resources/brand-guidelines).
- **Pictures on the card.** Google downloads the logo and photos from softcard.online itself, so they only work on the live website, not on your PC.
- **A new key.** If the key leaks, delete it in Google Cloud (**Keys**), create a new one, and repeat step 5.
- **iPhone.** Apple Wallet is a separate item on the improvement plan.
