-- A help article about NFC cards, as a draft: read it, add your own experience and publish it in the admin panel.

INSERT INTO articles (draft) VALUES (jsonb_build_object(
    'title', $t$How to make an NFC business card that opens your profile$t$,
    'slug', 'nfc-business-card',
    'description', $t$An NFC card opens your digital profile with one tap. Which cards to buy, how to write them on Android, iPhone or a computer, and why you don't need to lock them.$t$,
    'cover', '',
    'body', $md$An NFC card looks like a normal plastic card, but it has a small chip inside. When someone holds it against their phone, the phone opens the link on the chip. There is no app to install and no code to scan.

With Softcard, the chip holds the link to your profile, not your details. When you change your number, job or photo, the same card shows the new details. You never write it again.

## Which cards to buy

- **NTAG213, NTAG215 or NTAG216.** These work on every phone with NFC. NTAG213 has more than enough room for a profile link.
- **Not MIFARE Classic 1K.** Many cheap cards use it, and iPhones can't read it.
- **Cards, stickers or key rings** all work the same way. A sticker on a metal surface may not work, unless it is sold as "anti-metal".

Blank cards cost about one to three dollars each. Many printers can also print your design on them.

## Write it on an Android phone

1. Open your profile's **Share** page in **Chrome** and choose **NFC card**.
2. Tap **Write to NFC card**.
3. Hold the card flat against the back of the phone, near the camera, until it says it's done.

If the button doesn't appear, the browser can't write NFC. Check that NFC is on in the phone's settings and that you use Chrome.

## Write it on an iPhone

A web page can't write NFC cards on an iPhone, but a free app can:

1. On the **Share** page, choose **NFC card** and copy the link.
2. Install **NFC Tools** from the App Store.
3. Tap **Write**, then **Add a record**, then **URL / URI**, and paste the link.
4. Tap **Write** and hold the card to the top of the iPhone.

## Write it on a computer

No browser can write NFC cards. A USB card writer, such as the ACR122U, with **NFC Tools for PC** works: add a URL record with your link and write it. This is quicker when you prepare cards for a whole team.

## Should you lock the card?

No. A locked card can never be written again, and you don't need to protect anything: the card holds only a link that never changes. Without a lock, you can give the card to someone else later and write their profile on it.

## Try it

Tap the card on your own phone. On an iPhone, hold it near the top. On Android, NFC must be on, and the screen unlocked. Your profile should open in the browser.

On the back of the card, also print the QR code from the **Share** page. People whose phone has no NFC, or has it switched off, can scan the code instead.$md$
));
