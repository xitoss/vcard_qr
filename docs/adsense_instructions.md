# Google AdSense

How to bring Google ads to Softcard. Everything is done in AdSense and in the admin panel: no new release and no change to `.env`.

Checked against Google's help pages and the Softcard code in December 2026. Google sometimes moves menus: if a menu isn't where this guide says, use the search in AdSense.

## How it works

| In the admin panel, under **Settings > Ads** | What happens on the website |
|---|---|
| Nothing saved | No trace of Google |
| Publisher ID saved, switch off | `/ads.txt` and a meta tag tell Google who owns the site, for its check. No ads, no Google scripts, no cookies |
| Switch on | Ads in every place that has an ad unit ID |

**Where ads appear:**

- In an article: after the first part, in the middle, and at the end. Articles under 200 words have no ads, and the middle ad only comes in long articles.
- Below the list of articles, once there are three.
- On the home page, above the footer: a low banner.
- On the static QR pages, at the very bottom: a low banner, far from the download buttons. The pages for Wi-Fi and contacts (vCard, MeCard) have none, because people type private details there.

**Where they never appear:** for Premium users, on profiles, and on the pages for signing up, paying, statistics and account settings.

## Part A: before you apply

1. Release `dev`, so that the new Privacy Policy and Terms are online.
2. Publish 10 to 15 articles with your own experience in them. Google rejects sites with little or copied content.
3. Wait until Google lists the articles. Search for `site:softcard.online/articles` to see them.

## Part B: apply

1. Create an account at [adsense.google.com](https://adsense.google.com), and add the site `softcard.online`.
2. In AdSense, open **Account > Settings > Account information** and copy the **publisher ID** (`pub-` and 16 numbers).
3. In the Softcard admin panel, open **Settings > Ads**, paste the publisher ID, leave the switch **off**, and save.
4. Open `https://softcard.online/ads.txt`. It must show one line with your publisher ID.
5. In AdSense, choose **Meta tag** or **Ads.txt snippet** as the way to prove that the site is yours, confirm that it is in place, and request the review. The review can take some days, sometimes a few weeks.

## Part C: prepare while you wait

**The consent message.** Google requires one before it shows personalised ads in the EU, the UK and Switzerland.

1. In AdSense, open **Privacy & messaging > European regulations**.
2. Create a message with Google's own tool, for `softcard.online`. Turn on the **Do not consent** button, so that saying no is as easy as saying yes.
3. Enter `https://softcard.online/privacy` as the privacy policy, and publish the message.

Softcard needs no extra code for it. With ads on the home page, visitors from these countries see the message there too, as the first thing on your site. If you don't want that, leave the home page field empty. The message comes with the ads, and people it applies to get a link "Privacy and cookie settings" at the bottom of the page.

**The ad units.**

1. Open **Ads > By ad unit > Display ads**.
2. Create a unit with the size **Responsive** for each place, and name them like the places: `article-top`, `article-middle`, `article-end`, `article-list`, `home` and `static-qr`. Separate units show you which place earns what. One unit for all places works too: use its ID in every field. Softcard itself makes the ads on the home page and the QR pages low banners.
3. From the code of each unit, copy the number after `data-ad-slot`. You can also paste the whole code into the admin panel: it keeps only the number.

**Auto ads: leave them off.** With Auto ads, Google chooses the places itself and puts more ads on the pages, also near buttons. Check under **Ads > By site > Edit**.

**Tell your users.** The Privacy Policy promises to announce important changes in advance. Ads with Google's cookies are one. Send a short email some days before you switch them on.

## Part D: go live

1. Wait until AdSense shows the site as **Ready**.
2. In the admin panel, open **Settings > Ads**, enter the ad unit IDs, tick **Show ads on the website**, and save. A place without an ID has no ad.
3. Log out of Softcard, or use a private window, and open an article. The first ads can take an hour or more. Until then the places can be empty.
4. Check that the ads are gone when you log in with a Premium account.

To stop the ads, remove the tick and save. They are gone at once.

## Part E: after that

- **Never click ads on your own site**, and don't ask others to do it. Google closes accounts for this.
- **The PIN:** when you have earned about 10 US dollars, Google posts a PIN to your payment address. It can take some weeks. Enter it in AdSense, or payments stop.
- **Compare the sign-ups** of the month before and after. If they drop, empty one of the places, or switch the ads off.

## Problems

| Problem | What to do |
|---|---|
| No ads on an article | Is the switch on? Are you logged in with Premium? Does your browser have an ad blocker? Is the article longer than 200 words? A new ad unit needs time too |
| AdSense says "ads.txt not found" | Open `/ads.txt` yourself. If it's correct, wait: Google can take some days to read it again |
| No "Privacy and cookie settings" link | It is only shown where the European rules apply, and only after the consent message is published |
| "Another admin changed the ads while you were here" | Somebody else saved first. Look at the current values and make your change again |
