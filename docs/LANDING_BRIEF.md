# Softcard landing page: design brief

This brief describes the landing page at https://softcard.online: what it must say, in what order, and in which colours. Design it however you think works best; the content and the rules under "Must" are fixed, everything else is your call.

## The product in one paragraph

Softcard is a digital business card. You create a profile page with your photo, job and contact details, and get a QR code for it. You print that code on a visiting card, a desk sign or a slide. Whoever scans it sees your profile and saves your contact in one tap, with no app, and can share their own details back with you. The same account also makes visiting cards for the print shop, email signatures, private event pages with a guest list, and live invitations (wedding, birthday, house party, business) that move as guests scroll.

**Who it's for:** freelancers, small business owners, salespeople and anyone who meets people at fairs, meetings and events. Many visitors come from South Asia and use a phone. They are not technical.

**Tone:** friendly, clear, confident. Short sentences, plain words, no buzzwords ("revolutionary", "seamless", "next-gen").

## Must

1. **The whole first screen (the "cover") fits without scrolling** on a 1366×768 laptop: header, headline, short text, buttons and the animation. Nothing important below the fold on first load.
2. **Compact.** The current page has too much empty space. Keep sections tight; one idea per section; no huge gaps between them.
3. **Placeholder names only.** Never invent people or companies. Use "Your Name", "My Name", "Your Job Title", "Your Company Name", "Client Name", "Guest Name", "Bride Name & Groom Name", "/p/your-name", "+880 1700 000000", "you@example.com".
4. **Works on a phone** (360px wide) as well as a computer.
5. **"Reduce motion" is respected.** When a visitor's device asks for less motion, nothing moves: the cover shows one still picture, and sections simply appear.
6. **No extra fonts or outside services.** The site uses the system font and has strict security rules: no fonts from Google, no outside scripts or trackers.

## Colours

The brand is teal. Use the dark teal for text accents and buttons, the bright teal for highlights, and keep the rest calm (white, very light grey, slate text).

| Use | Name | Hex |
|---|---|---|
| Logo, dark part | Logo deep teal | `#0B3D3A` |
| Logo, light part | Logo teal | `#19A99A` |
| Main button, links | Brand 700 | `#0F766E` |
| Hover, icons | Brand 600 | `#0D9488` |
| Highlights, glow | Brand 500 | `#14B8A6` |
| Soft borders | Brand 200 | `#99F6E4` |
| Tints | Brand 100 / 50 | `#CCFBF1` / `#F0FDFA` |
| Darkest teal (panels) | Brand 900 | `#134E4A` |
| Headings | Ink | `#0F172A` |
| Body text | Ink 3 | `#334155` |
| Secondary text | Muted | `#64748B` |
| Lines | Line | `#E2E8F0` |
| Page background | Background | `#F8FAFC` |
| Cards | Surface | `#FFFFFF` |
| Dark section background | Night | `#0B1220` |
| Premium badge | Gold | `#B45309` on `#FEF3C7` |
| Success | OK | `#047857` on `#ECFDF5` |

- One dark section is fine (Invitations), to break up the page. Everything else is light.
- The invitation examples have their own warm colours (blush, cream, gold); keep those inside the invitation pictures only.
- Corners are rounded: 8px small, 12px normal, 16–22px for big cards. Shadows are soft and slate-coloured, never black.

**Type:** the system font (Segoe UI on Windows, San Francisco on Apple, Roboto on Android). Headings extra-bold with slightly tight letter spacing; body 16–18px.

## The cover animation

The animation is the main visual on the first screen. It explains the **profile feature only** (not events or invitations) in 6 steps, as one loop of about 24 seconds (4 seconds a step). **The title of each step is part of the animation**, shown inside it (for example at the top of the animation's frame), not in a separate list somewhere else. The whole animation is compact and visible together with the headline.

| # | Title | What happens |
|---|---|---|
| 1 | Create your profile | A phone shows a simple form. A photo drops in, then "Your Name", "Your Job Title", "Your Company Name" and a phone number type themselves in. "Save" is tapped. |
| 2 | Share it by QR code | The phone shows the profile's QR code drawing itself, with the link "softcard.online/p/your-name". "Copy link" is tapped. |
| 3 | Customize as you need | The phone shows the profile. Colour dots are tapped one after another and the profile's colour changes with each; a design name changes too. The QR code stays the same. |
| 4 | Scan the QR, the profile opens | A printed visiting card with the QR code appears. The phone camera points at it, the code is found (corners turn green), and the profile opens. |
| 5 | Save the contact, get theirs | "Save contact" is tapped, a "Saved to contacts" message appears, and a note pops up beside the phone: "My Name shared their details with you". |
| 6 | Cards, signatures and more | The phone steps back, and around it appear what the same profile gives you: a printed visiting card, an email signature, the QR code and the profile link. |

- A small progress bar or 6 dots shows which step is playing.
- It pauses when the mouse is over it, and when it's scrolled out of view.
- On a phone it can sit under the headline, smaller.

## Page content, in order

Keep the texts short; the wording below can be shortened further.

1. **Header** (exists): logo left; "Static QR", "Articles" and a sign-in or account menu right.
2. **Cover**
   - Small label: "Digital business card"
   - Headline: "Your professional profile, one scan away."
   - Text: "Create your digital business card, print its QR code, and let people save your contact in one tap, and share theirs with you."
   - Buttons: "Create your free profile" (main) and "Free QR generator".
   - Three ticks: "Free plan, no payment card", "Edit anytime, no reprinting", "No app needed".
   - The animation (above).
3. **Strip of key points** (a slow moving row): No app needed · iPhone and Android · Print-ready PDF · Private links · Two-step sign-in · QR codes with your logo · Events with a guest list · Live invitations · Spreadsheet export · Edit any time.
4. **Everything in one account:** six small tiles: Profiles, Visiting cards, Contacts, Events, Invitations, Free QR codes, each with one line.
5. **It works both ways:** visitors share their details back. A small "Share your details with Your Name" form and the Contacts list with "My Name — New". Three points: easy for the visitor, you get an email, you decide (off until switched on, spam-protected).
6. **Profile designs:** pictures of 6 of the 11 designs (Basic, Split, Midnight, Elegant, Glass, Pop). "Change it whenever you like: the QR code stays the same."
7. **Visiting cards:** pictures of 6 card designs. "PDF at the exact size, with bleed and cut marks, or an image to share online."
8. **Events:** an event page ("Your Event Name", date, venue, "24 people are coming") and a guest's event card with a QR code. Points: private by default, easy joining, a card for every guest, A5 flyer, guest list.
9. **Invitations** (the dark section): 5 picture previews (Wedding, Engagement, Birthday, House party, Business) and 4 short points: made to be scrolled, replies in one tap, know who is coming, gone when it's over.
10. **More than a QR code:** saved in one tap, QR codes in your style (Premium), views and saves, an address with your name (Premium), email signature.
11. **How it works:** 3 steps: build your profile → print or share it → get saved in one tap.
12. **Two ways to share:** Static QR (no account, fixed content) vs Dynamic profile (recommended, editable).
13. **Plans:** Basic (free) and Premium (US$2.80 a month, or US$28 a year, which is 2 months free). Premium lists more designs, custom QR, own address, unlimited events and invitations, spreadsheets, no Softcard branding.
14. **Questions** (FAQ, about 8–10, one open).
15. **Closing band:** "Make your next business card smarter" with the main button.
16. **Footer** (exists).

## Assets you can use

- Logo: `softcard/web/assets/images/brand/logo-light.svg` (and `logo-dark.svg` for dark backgrounds), icon only: `icon-light.svg`, `icon-dark.svg`.
- Profile design pictures: `softcard/web/assets/images/designs/*.webp`.
- Visiting card pictures: `softcard/web/assets/images/landing/card-*.webp`.
- Placeholder person photo: `softcard/web/assets/images/landing/person.webp`.
- Invitation previews: `softcard/web/assets/images/invite/*-preview.jpg`.
- Icons: a single line-icon set, `softcard/web/assets/images/icons.svg` (24px, 2px stroke).
