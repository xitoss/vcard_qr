-- The first three articles, as drafts: read them, add your own experience and publish them in the admin panel.

INSERT INTO articles (draft) VALUES (jsonb_build_object(
    'title', $t$Static or dynamic QR code: which one do you need?$t$,
    'slug', 'static-or-dynamic-qr-code',
    'description', $t$A static QR code can't be changed, a dynamic one depends on a service. What that means for cost, privacy and printed codes, and how to choose.$t$,
    'cover', '',
    'body', $md$The short answer: if the content will never change, use a static code. If it may change after printing, use a dynamic one, and choose its provider with care, because the printed code depends on them.

## The difference in one example

Imagine a café that prints a QR code for its menu on fifty tables.

- With a **static code**, the address of the menu is in the pattern itself. If the menu moves to another address, all fifty codes are wrong.
- With a **dynamic code**, the pattern holds a short address of a service. The service looks up where the menu is today and sends the phone there. If the menu moves, the café changes one entry, and the fifty codes stay on the tables.

You can't see the difference by looking at a code. Scan it and read the address: if it isn't the one you typed in, there is a service in between.

## Side by side

|  | Static | Dynamic |
| --- | --- | --- |
| **Change it after printing** | No | Yes |
| **Depends on a service** | No | Yes. If it stops, the code stops |
| **Cost** | None | Often a subscription |
| **Counts scans** | No | Usually |
| **Works without internet** | Yes, for contacts, text and Wi-Fi | No |
| **Size of the pattern** | Grows with the content | Always small |

## When static is the better choice

- **Wi-Fi.** The phone has to read the password before it is online, so this only works with a [static Wi-Fi code](/qr/wifi).
- **A link on your own website.** You control the page. If it moves, you can forward the old address yourself, without paying anyone.
- **Things that last.** Engravings, machines and signs often live longer than the company that made the code.
- **Privacy.** Nobody stands in between, so nobody can record who scans when.

## When dynamic is worth it

- **Contact details.** People change jobs and numbers more often than they use up their cards.
- **Large print runs.** One wrong letter in a static link means printing everything again.
- **Campaigns.** The same poster can lead to this month's offer, and you see how often it is scanned.

## Questions for a provider of dynamic codes

Some services let you make a code for free and switch it off when the trial ends. By then it may be printed a thousand times. Ask first:

1. What happens to my codes when I stop paying?
2. Is there a limit on the number of scans?
3. Does the visitor see advertising before my page?
4. What do they store about the people who scan?
5. Can I use my own domain, so that I could move to another provider?

## Where Softcard fits in

Softcard makes both kinds, so here are the same questions for us. The [QR code generator](/qr) makes static codes only. They are created in your browser and don't depend on us. A [Softcard profile](/) has a code that opens your page on our website. You can edit the page at any time. It depends on us, like every dynamic code, but it isn't switched off when Premium ends: the profile and its code keep working on the free plan, without a scan limit. We count views, and we don't store who the visitors are.

Softcard profiles are made for contact details. For a campaign with changing links, you need another service.$md$));

INSERT INTO articles (draft) VALUES (jsonb_build_object(
    'title', $t$How big should a QR code be in print?$t$,
    'slug', 'qr-code-size-for-print',
    'description', $t$The right QR code size for cards, menus, posters and signs: two simple rules, a table by content, and the mistakes that stop a code from scanning.$t$,
    'cover', '',
    'body', $md$For something people hold in their hand, 2 cm is enough for a short link and 3 cm for a contact. On a wall, divide the distance by ten. The rest of this page explains why, and when you need more.

## Rule 1: a tenth of the distance

As a rule of thumb, a QR code should be a tenth as wide as the distance from which people scan it. It isn't a law of physics, and good phones manage more. But it leaves room for bad light and for older cameras.

| Where | Distance | Width of the code |
| --- | --- | --- |
| Visiting card, label | About 20 cm | 2 cm |
| Menu, table stand | About 40 cm | 4 cm |
| Poster people walk up to | 1 m | 10 cm |
| Shop window, seen from the pavement | 2 m | 20 cm |
| Last slide of a talk | 10 m | 1 m on the screen |

## Rule 2: count the squares, not the centimetres

A QR code isn't a picture that only gets bigger or smaller. The more it contains, the more squares it needs. A link with 30 characters fits into 29 × 29 squares. A contact with a company and an email address needs about 57 × 57. Printed at the same width, its squares are much smaller.

![Two QR codes of the same width. The one with a short link has few large squares, the one with a full contact has many small ones](/assets/images/guides/qr-density.svg "The same width, but different content: a short link on the left, a full contact on the right.")

For normal printing, each square should be at least 0.4 mm wide. That gives these smallest sizes, without the white border:

| Content | Squares | At 0.4 mm | Better |
| --- | --- | --- | --- |
| Link with about 30 characters | 29 × 29 | 1.2 cm | 2 cm |
| Wi-Fi name and password | 33 × 33 | 1.3 cm | 2 cm |
| WhatsApp chat with a short message | 37 × 37 | 1.5 cm | 2 cm |
| Contact with phone, email and company | About 57 × 57 | 2.3 cm | 3 cm |
| Text with 300 characters | 69 × 69 | 2.8 cm | 3.5 cm |

Use the larger result of the two rules. If that is too big for your design, shorten the content: a short link instead of a long one, or a contact without the job title.

## The white border is part of the code

A phone finds the code by the empty space around it. The standard asks for a border as wide as four squares on every side. On a 2 cm code that is almost 3 mm. No text, no line and no edge of the paper should come closer than that.

## Why codes don't scan

- **Too little contrast.** Dark on light works. Yellow on white, or grey on blue, often doesn't.
- **Light code on a dark background.** Many phones read it, some don't. Put the code in a white box instead.
- **A logo that is too big.** It covers squares. The code can make up for some of them, not for all.
- **A blurry picture.** A small PNG that is stretched gets soft edges. Use the SVG file for print: it is sharp at any size.
- **Shiny film and curves.** Reflections hide part of the code, and on a bottle the sides turn away. Make the code smaller than a third of the bottle's width.
- **Out of reach.** A perfect code behind the bar or above the door can't be scanned by anybody.

## Test it like your readers

1. Print it at its real size, on the real paper if you can. A test on the screen says nothing about print.
2. Scan it with an iPhone and an Android phone, one of them a few years old.
3. Stand where your readers will stand, in the light they will have.
4. If you have to move the phone around before it works, make the code bigger.

You can [make a QR code](/qr) here for free and download it as SVG for print.$md$));

INSERT INTO articles (draft) VALUES (jsonb_build_object(
    'title', $t$What to put on a visiting card$t$,
    'slug', 'what-to-put-on-a-visiting-card',
    'description', $t$What belongs on a visiting card, what to leave out, and the sizes, margins and letter sizes that work in print. With a checklist.$t$,
    'cover', '',
    'body', $md$A visiting card has one job: the person you met should still know, a week later, who you are and how to reach you. Everything on the card should help with that. The rest can go.

## What belongs on every card

- **Your name**, the largest text on the card. Write it the way you want to be addressed.
- **What you do.** A job title works if it says something to people outside your company. “Kitchen fitter” is better than “Senior Solutions Associate”.
- **The company**, as a logo or as text. If the logo doesn't contain the name in readable letters, add the name.
- **One phone number**, with the country code if you ever meet people from abroad.
- **One email address.** An address at your own domain looks more serious than a free one.
- **Your website**, without https:// and www. Nobody needs them to type it.

## What depends on your work

- **Address:** yes for a shop, a practice or an office that people visit. If you work from home, the city and the country are enough.
- **Photo:** useful if people choose you as a person, for example in property, insurance or coaching. In many other jobs it looks unusual.
- **Social profiles:** only the ones where you really answer. One is usually enough.
- **Second language:** if half of your contacts read another script, use the back of the card for it instead of squeezing both onto the front.
- **Blood group:** some people add it for emergencies. Keep in mind that it is health information you hand to strangers.

## What to leave out

- A fax number, unless your customers still use one.
- Three phone numbers. The reader doesn't know which one to call, and calls none.
- A list of everything your company offers. That belongs on the website.
- Opening hours and prices. They change sooner than the box of cards is empty.
- Slogans in small letters. If nobody can read it at arm's length, it is only decoration.

![Visiting card with a logo, name, job title, one line of contact details and a small QR code, with plenty of empty space](/assets/images/landing/card-executive.webp "Name first, then the job, then one quiet block with the contact details. The empty space is part of the design.")

## Sizes that work in print

| What | Good value |
| --- | --- |
| Card in the US, Canada and parts of Asia | 3.5 × 2 in (88.9 × 50.8 mm) |
| Card in most of Europe | 85 × 55 mm |
| Card in Japan | 91 × 55 mm |
| Name | 10 to 14 pt |
| Contact details | 7.5 pt or more |
| Distance of text from the edge | At least 4 mm |
| Bleed (background that is cut off) | 3 mm on each side |
| Paper | 300 to 400 g/m² |

Use the size that is usual where you live, because people keep cards in holders made for it. Ask your print shop about the bleed: without it, a cut that is off by half a millimetre leaves a white line at the edge.

Thin grey letters on white look elegant on a screen and disappear on paper. Print the contact details dark, and look at them in the evening, not only under an office lamp.

## Should there be a QR code?

Yes, if it saves the reader some typing. There are two useful kinds:

- **A contact code** holds your name, number and email. The phone offers to save them, even without an internet connection. After printing, it can't be changed. You can [make one for free](/qr/vcard).
- **A code that opens a page about you** has room for a photo, links and your experience, and you can change the page later. A [Softcard profile](/) is such a page.

Put the code on the back, at least 2 cm wide (3 cm for a contact code), and write next to it what it does: “Scan to save my contact”. The guide about [QR code sizes](/articles/qr-code-size-for-print) explains the numbers.

## Checklist before you order

1. Call the number on the proof, not the one in your head.
2. Send an email to the printed address.
3. Type the website address from the card into a phone.
4. Scan the QR code from a test print, with two different phones.
5. Give the card to someone who doesn't know you and ask: “What do I do, and how would you reach me?”
6. Order a small number first. Most cards are thrown away because something changed, not because they ran out.$md$));
