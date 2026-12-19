"""The kinds of static QR code: one page each at /qr/<slug>, and the overview at /qr.

Every page has the same tool (static_qr.html, static-qr.js) with another form
open, and its own text: people search for "Wi-Fi QR code", not for "static QR
code generator". Keep these texts true and different from each other; search
engines ignore pages that repeat one another.

key        the form in static_qr.html and the builder in static-qr.js
slug       the address, /qr/<slug>
form       heading of the form, and the start of the file name
questions  (question, answer) pairs
"""

OVERVIEW = {
    "key": "url", "slug": "", "form": "Website URL",
    "title": "Free QR code generator, no account needed",
    "h1": "Free QR code generator",
    "description": "Make free QR codes for links, Wi-Fi, WhatsApp, contacts, email, events and more. No account, no expiry, "
                   "and nothing you type leaves your browser.",
    "intro": "Choose what the QR code should do, fill in the details and download it. Everything is created in your browser: "
             "nothing is sent to our server or stored.",
    "about_title": "How static QR codes work",
    "about": "These are static QR codes: the link, text or contact is stored in the pattern itself. No service stands between the "
             "code and the person scanning it, so the code has no scan limit and never expires. The price for that is that the "
             "content can't be changed once the code is printed.",
    "uses": ("A link, a video or a social profile on a poster, a menu or packaging",
             "The Wi-Fi of a café, an office or a holiday home",
             "A chat, a call or an email that is ready to send",
             "An event that people add to their calendar"),
    "tips": ("Keep the content short. Less text means bigger squares, and those are easier to scan.",
             "As a rule of thumb, make the code a tenth as wide as the distance it is scanned from: 2 cm for a card in the hand, "
             "20 cm for a poster two metres away.",
             "Leave the white border around the code free, and print dark on light.",
             "Scan a test print with two different phones before you order a thousand."),
    "questions": (
        ("Do these QR codes expire?", "No. The content is in the code itself, so it keeps working even without Softcard. "
         "A code with a link works for as long as the page it leads to."),
        ("Can I use the codes for my business?", "Yes, also in print and on products. There is no watermark, and you don't have to "
         "mention us."),
        ("Can I change a code after printing it?", "Not a static one. If your contact details may change, create a free profile "
         "instead: its QR code stays the same while you edit the page behind it."),
    ),
}

QR_TYPES = (
    {
        "key": "url", "slug": "url", "icon": "link", "name": "URL", "form": "Website URL",
        "title": "QR code for a link: free URL QR code generator",
        "h1": "QR code for a link",
        "description": "Turn any web address into a free QR code. Works with every phone camera, never expires and needs no account. "
                       "Download it as PNG or SVG.",
        "intro": "Paste a web address and download a QR code that opens it. The code holds the link itself, with no redirect "
                 "in between.",
        "about_title": "About QR codes for links",
        "about": "This is the most common kind of QR code, and the most reliable one: every phone camera reads it and shows the "
                 "address before opening it. The people who scan it see your own domain, not the one of a QR code service.",
        "uses": ("A menu, a price list or a booking page",
                 "Instructions or a warranty form on a product",
                 "A review page at the till",
                 "A portfolio or an online shop on a flyer"),
        "tips": ("Start the link with https://, otherwise some browsers warn your visitors.",
                 "Remove what you don't need after the question mark in a long link. The code becomes simpler.",
                 "Link to a page that you control. If the page moves later, you can forward the old address.",
                 "Check that the page reads well on a phone, since that is where everyone will see it."),
        "questions": (
            ("Why does my code look more crowded than others?", "The longer the link, the more squares the code needs. A short "
             "address on your own site makes a calmer code that scans from further away."),
            ("Can I see how often the code is scanned?", "Not with a static code, because it opens your page directly. To count "
             "visits, add a parameter such as ?from=poster to the link and look at your website's own statistics."),
        ),
    },
    {
        "key": "text", "slug": "text", "icon": "type", "name": "Text", "form": "Plain text",
        "title": "Text to QR code: free generator",
        "h1": "Text QR code",
        "description": "Put plain text into a free QR code: a note, a serial number or instructions. It can be read without an "
                       "internet connection.",
        "intro": "Write up to 1000 characters. The phone shows the text after the scan, even without an internet connection.",
        "about_title": "About QR codes with text",
        "about": "A text code doesn't open anything. It holds your words, and the phone shows them. That makes it useful where "
                 "there is no reception, or where a web page would be too much.",
        "uses": ("Serial and inventory numbers on equipment",
                 "Short instructions next to a machine",
                 "Clues for a treasure hunt or a classroom task",
                 "A message inside a greeting card"),
        "tips": ("Stay under about 300 characters if the code will be small. Longer text needs a much finer pattern.",
                 "Some phones offer to search the web for the text. People who only want to read it can ignore that.",
                 "Letters outside the Latin alphabet work, but need two to four times the space.",
                 "If the text is only a web address, use the URL type, so the link is checked for mistakes."),
        "questions": (
            ("Is the text secret?", "No. Anyone who scans the code can read it, so don't put passwords or private notes in a code "
             "that others can see."),
            ("What happens with line breaks?", "They are kept. Most phones show the text exactly as you wrote it."),
        ),
    },
    {
        "key": "email", "slug": "email", "icon": "mail", "name": "Email", "form": "Email",
        "title": "Email QR code: address, subject and message ready",
        "h1": "Email QR code",
        "description": "Make a free QR code that opens a new email with the address, subject and message already filled in. "
                       "No account needed.",
        "intro": "Scanning opens a new email with the address, the subject and the message filled in. The person only has to "
                 "press Send.",
        "about_title": "About QR codes for email",
        "about": "Typing an email address on a phone is slow, and one wrong letter loses the message. This code fills in "
                 "everything and leaves the sending to the person, who can still change the text.",
        "uses": ("Requests for a quote, with the product in the subject",
                 "Support for a device, with a place for the serial number",
                 "Applications on a job notice",
                 "Feedback forms for an event, without a website"),
        "tips": ("Write a subject that tells you where the code was, such as “Question from the shop window”.",
                 "Keep the prepared message short and leave room for the answer.",
                 "Use an address that will still exist in a few years, for example info@ instead of a person's name.",
                 "Printed addresses attract spam. An extra address only for this code is easy to switch off."),
        "questions": (
            ("Which app opens?", "The phone's standard mail app, such as Mail on iPhone or Gmail on Android. The person needs to "
             "have an email account set up there."),
            ("Is the email sent automatically?", "No. Nobody can send an email from someone else's phone with a QR code. It is "
             "only prepared."),
        ),
    },
    {
        "key": "phone", "slug": "phone", "icon": "phone", "name": "Phone", "form": "Phone call",
        "title": "Phone number QR code: scan to call",
        "h1": "Phone number QR code",
        "description": "Make a free QR code for a phone number. Scanning it offers to call straight away, without typing. "
                       "No account needed.",
        "intro": "Scanning shows the number and offers to call it. Nothing dials by itself.",
        "about_title": "About QR codes for phone calls",
        "about": "A call code helps when people stand in front of something and want to speak to somebody now. It holds only the "
                 "number. To give people your name and company too, use a contact code instead.",
        "uses": ("Emergency or service numbers on lifts and machines",
                 "“For sale” and “For rent” signs",
                 "Delivery vans and shop doors outside opening hours",
                 "Room information in a hotel, with the number of the reception"),
        "tips": ("Always use the country code, such as +44 or +880, so that it also works for phones from abroad.",
                 "Print the number next to the code, for people who can't scan.",
                 "Add when somebody answers the phone.",
                 "A phone code is short, so it stays readable even at 2 cm wide."),
        "questions": (
            ("Does the call cost extra?", "No. It is a normal call, at the price of the caller's own contract."),
            ("Can I add an extension?", "Not here: the code holds up to 15 digits and no pauses. Print the extension next to it."),
        ),
    },
    {
        "key": "sms", "slug": "sms", "icon": "message", "name": "SMS", "form": "SMS message",
        "title": "SMS QR code: a text message ready to send",
        "h1": "SMS QR code",
        "description": "Make a free QR code that opens a text message with your number and wording filled in. No account needed.",
        "intro": "Scanning opens a text message to your number, with your wording filled in. The person decides whether to send it.",
        "about_title": "About QR codes for text messages",
        "about": "A text message needs no app, no account and no internet connection, so it reaches people that a chat app doesn't. "
                 "It is also a simple way to let people react with one fixed word.",
        "uses": ("Confirming an appointment or a delivery",
                 "Votes and raffles, with the keyword already written",
                 "Reporting a fault, with the number of the machine",
                 "Asking for a call back"),
        "tips": ("Use the number with its country code.",
                 "Stay under 160 characters, or the message is sent in several parts.",
                 "Emoji, and scripts such as Bengali or Arabic, shorten that limit to 70 characters.",
                 "Say next to the code that a message may cost money, especially for visitors from abroad."),
        "questions": (
            ("Does the person see the message first?", "Yes. It is shown in their messages app, where they can change it or close it."),
            ("SMS or WhatsApp?", "SMS works on every phone. WhatsApp is free for both sides and better for pictures and longer "
             "conversations, if your customers use it."),
        ),
    },
    {
        "key": "whatsapp", "slug": "whatsapp", "icon": "message", "name": "WhatsApp", "form": "WhatsApp chat",
        "title": "WhatsApp QR code: start a chat with one scan",
        "h1": "WhatsApp QR code",
        "description": "Make a free WhatsApp QR code that opens a chat with your number and an optional first message. "
                       "People don't have to save your number.",
        "intro": "Scanning opens a WhatsApp chat with you, without saving your number first. You can prepare the first message too.",
        "about_title": "About QR codes for WhatsApp",
        "about": "The code holds an official wa.me link with your number. On a phone with WhatsApp the chat opens right away. "
                 "It works for private numbers and for WhatsApp Business.",
        "uses": ("Orders and questions in a shop or restaurant",
                 "Bookings for a salon, a workshop or a tour",
                 "Help for guests in a holiday home",
                 "The back of a visiting card"),
        "tips": ("Write the number with its country code and without the first zero: +880 17…, not 017….",
                 "Prepare a first message such as “Hello, I have a question about…”. It gets more people to write.",
                 "Anyone who scans the code sees your number. Use a business number if you don't want to share your own.",
                 "If you change your number, the code stops leading to you."),
        "questions": (
            ("What if somebody doesn't have WhatsApp?", "The link opens a WhatsApp page in the browser that offers the app. Print "
             "your phone number next to the code as well."),
            ("Is this the same as the QR code in the WhatsApp app?", "No. The one in the app can be reset, and then the old code "
             "stops working. This one holds your number, so it works for as long as you use that number."),
            ("Can it lead to a group?", "Not with this form. Copy the invite link of the group and use the URL type."),
        ),
    },
    {
        "key": "vcard", "slug": "vcard", "icon": "id-card", "name": "vCard", "form": "Contact (vCard)",
        "title": "vCard QR code: save a contact with one scan",
        "h1": "vCard QR code",
        "description": "Make a free contact QR code with your name, phone, email, company and address. Phones offer to save it "
                       "straight to the contacts.",
        "intro": "Scanning offers to add you to the phone's contacts, with your number, email and company. It works without an "
                 "internet connection.",
        "about_title": "About QR codes for contacts",
        "about": "vCard is the standard format for contacts, and both iPhone and Android understand it. All your details are "
                 "stored in the code, so nobody has to type a number from your visiting card again.",
        "uses": ("Visiting cards and name badges",
                 "Email signatures and the last slide of a presentation",
                 "Stands at trade fairs",
                 "Vans and signs of craftspeople"),
        "tips": ("Every field makes the code finer. Name, mobile number, email and company are enough for most cards.",
                 "Print it at least 3 cm wide if you fill in most of the fields.",
                 "Write the phone number with its country code.",
                 "Details change. When you expect a new job or number, a profile with a code that stays the same is the better choice."),
        "questions": (
            ("Can I add a photo?", "No. A picture needs far more space than a QR code has. A free Softcard profile shows your photo, "
             "and it is saved with your contact."),
            ("vCard or MeCard?", "vCard is understood by more phones and has fields for the company and the job title. MeCard makes a "
             "smaller code, if space is tight."),
        ),
    },
    {
        "key": "mecard", "slug": "mecard", "icon": "user", "name": "MeCard", "form": "Contact (MeCard)",
        "title": "MeCard QR code: a small code for your contact",
        "h1": "MeCard QR code",
        "description": "Make a free MeCard QR code: a compact contact code with name, phone, email and address, for very small prints.",
        "intro": "A contact in a compact format. The code is smaller than a vCard with the same details, which helps on tiny prints.",
        "about_title": "About MeCard",
        "about": "MeCard was made by the Japanese phone company NTT Docomo especially for QR codes. It leaves out the long labels of "
                 "a vCard, so the same name and number need fewer squares.",
        "uses": ("Labels, key rings and other places smaller than 2 cm",
                 "Pet tags with the phone number of the owner",
                 "Engraved codes, where fine patterns get lost",
                 "Badges with only a name and a number"),
        "tips": ("Test it with the phones your readers use. Android and most scanner apps know the format, but not every camera app does.",
                 "Leave out the address and the note if the space is really small.",
                 "There is no field for a company or a job title. Use a vCard if you need them.",
                 "For a normal visiting card there is enough room, so a vCard is the safer choice."),
        "questions": (
            ("How much smaller is it?", "It depends on your details. For a name, a phone number and an email, the text is about "
             "half as long as in a vCard."),
            ("Can I change it later?", "No. Like all codes on this page, it holds the details themselves."),
        ),
    },
    {
        "key": "location", "slug": "location", "icon": "map-pin", "name": "Location", "form": "Location",
        "title": "Location QR code: open a place on the map",
        "h1": "Location QR code",
        "description": "Make a free QR code for a place from its coordinates. Scanning it opens the phone's map, also where there is "
                       "no street address.",
        "intro": "Enter the coordinates of a place, and scanning opens it in the phone's map app.",
        "about_title": "About QR codes for places",
        "about": "Coordinates point to an exact spot, even in a park, on a building site or in a village without street names. "
                 "The code holds the two numbers and leaves the map app to the phone.",
        "uses": ("The entrance or the car park of a venue",
                 "Meeting points for tours and hikes",
                 "Wedding and party invitations",
                 "Delivery points on large sites"),
        "tips": ("Copy the coordinates from Google Maps: press and hold the place on a phone, or right-click it on a computer.",
                 "Four digits after the point are exact to about ten metres, five to about one metre.",
                 "Mark the entrance, not the middle of the building.",
                 "Print the address as well, for people who use a navigation system in the car."),
        "questions": (
            ("Does it work on every phone?", "Android opens the map app directly. Test it with an iPhone too: if the place doesn't "
             "open there, share the place in Google Maps, copy its link and use the URL type."),
            ("Why are my coordinates not accepted?", "Use points, not commas, inside the numbers, and put the latitude first: "
             "23.8103 and 90.4125."),
        ),
    },
    {
        "key": "facebook", "slug": "facebook", "icon": "facebook", "name": "Facebook", "form": "Facebook",
        "title": "Facebook QR code for your page or profile",
        "h1": "Facebook QR code",
        "description": "Make a free QR code that opens your Facebook page, profile, group or event. No account needed.",
        "intro": "Enter the link or the username of a page, and scanning opens it on Facebook.",
        "about_title": "About QR codes for Facebook",
        "about": "Many pages have similar names, and searching for the right one takes time. A code leads straight to yours, where "
                 "people can follow it, write a review or send a message.",
        "uses": ("Asking for reviews at the till or on the receipt",
                 "Posters for an event that has a Facebook page",
                 "Inviting members to a club or neighbourhood group",
                 "Food trucks and market stalls that change places"),
        "tips": ("Choose a username for your page in the Facebook settings. The link gets shorter and the code simpler.",
                 "Copy links of groups and events from the browser's address bar.",
                 "Check that your page is public: open the link in a private browser window.",
                 "Say what people find there: “Today's menu on Facebook” works better than a logo alone."),
        "questions": (
            ("Does it open the app or the browser?", "That depends on the phone. If the Facebook app is installed, many phones open "
             "it. Otherwise the page opens in the browser."),
            ("Can people like the page with the scan?", "No. The code opens the page, and people decide there."),
        ),
    },
    {
        "key": "twitter", "slug": "x", "icon": "x-social", "name": "X (Twitter)", "form": "X (Twitter)",
        "title": "X (Twitter) QR code for a profile or a post",
        "h1": "QR code for X (Twitter)",
        "description": "Make a free QR code that opens your X (Twitter) profile, or a new post with your text already written.",
        "intro": "Open your profile with a scan, or a new post with your text and hashtag already written.",
        "about_title": "About QR codes for X",
        "about": "There are two kinds. One opens a profile, so that people can follow it. The other opens the form for a new post "
                 "with your words in it, which is handy when an audience should use the same hashtag.",
        "uses": ("The last slide of a talk, with your username",
                 "Conference badges and posters with the event's hashtag",
                 "Campaigns where many people post the same message",
                 "Shop windows and packaging"),
        "tips": ("For a post, leave space for the person's own words. The limit is 280 characters.",
                 "Put the hashtag at the end and keep it to one or two.",
                 "Show your username as text too. It is easy to remember.",
                 "If you change your username, an old code no longer leads to you."),
        "questions": (
            ("Is the post published by the scan?", "No. It is only written into the form. People can change it, and they have to be "
             "logged in to post it."),
            ("Does an old twitter.com link still work?", "You can paste one. The code is made with the x.com address."),
        ),
    },
    {
        "key": "youtube", "slug": "youtube", "icon": "youtube", "name": "YouTube", "form": "YouTube",
        "title": "YouTube QR code for a video or channel",
        "h1": "YouTube QR code",
        "description": "Make a free QR code that opens a YouTube video, channel or playlist. Works with every phone camera.",
        "intro": "Paste the link of a video, channel or playlist, and scanning opens it.",
        "about_title": "About QR codes for YouTube",
        "about": "A video explains some things better than a page of text. With a code next to the product or the exercise, people "
                 "see the right video at once instead of searching for it.",
        "uses": ("Assembly and repair instructions on the box",
                 "Exercises in a schoolbook or a gym",
                 "Trailers and music on posters",
                 "Recipes on food packaging"),
        "tips": ("Use Share and then Copy link in YouTube. Those youtu.be links are short and make a simple code.",
                 "Add ?t=90 to a youtu.be link to start the video after 90 seconds.",
                 "Set the video to public or unlisted. A private one doesn't open for others.",
                 "Add subtitles, since many people watch without sound when they are out."),
        "questions": (
            ("Can I replace the video later?", "YouTube gives every new video a new link, so the code keeps leading to the old one. "
             "Link to a playlist instead, and change the videos in it."),
            ("Does it work with Shorts and live streams?", "Yes. Every youtube.com or youtu.be link works."),
        ),
    },
    {
        "key": "wifi", "slug": "wifi", "icon": "wifi", "name": "Wi-Fi", "form": "Wi-Fi network",
        "title": "Wi-Fi QR code: connect without typing the password",
        "h1": "Wi-Fi QR code",
        "description": "Make a free QR code for your Wi-Fi. Guests scan it and are connected, without typing the password. "
                       "Your password never leaves your browser.",
        "intro": "Guests scan the code and join your network without typing the password. The code is made in your browser: we never "
                 "see your network name or password.",
        "about_title": "About QR codes for Wi-Fi",
        "about": "The code holds the name of the network, the kind of security and the password. The iPhone camera and Android "
                 "phones since Android 10 read it without an extra app and ask whether to connect.",
        "uses": ("Cafés, restaurants and waiting rooms",
                 "Holiday homes and guest rooms",
                 "Meeting rooms with a network for visitors",
                 "Your own home, on the fridge"),
        "tips": ("Type the network name exactly as it is, with capital and small letters.",
                 "Use the guest network of your router, so that visitors can't reach your own devices.",
                 "Choose WPA for almost every router. WEP is only for very old ones.",
                 "When you change the password, print a new code."),
        "questions": (
            ("Can somebody read the password from the code?", "Yes. It is stored in the code as plain text, and phones can share it "
             "again. Hang the code only where you would also write down the password."),
            ("Why doesn't the phone connect?", "Most often a letter in the name or the password is different. Also check that the "
             "network is in reach, and choose “Hidden network” if your router doesn't show its name."),
            ("Does it work with a login page, as in hotels?", "The code connects the phone to the network. The login page then opens "
             "as usual. Networks that ask for a username and a password (WPA Enterprise) don't work with it."),
        ),
    },
    {
        "key": "event", "slug": "event", "icon": "calendar", "name": "Event", "form": "Calendar event",
        "title": "Calendar QR code: add an event with one scan",
        "h1": "Event QR code",
        "description": "Make a free QR code for an event. Scanning it offers to add the date, time and place to the phone's calendar.",
        "intro": "Scanning offers to add the event to the phone's calendar, with the date, the time and the place.",
        "about_title": "About QR codes for events",
        "about": "People forget posters, but their calendar reminds them. The code holds the title, the time, the place and a short "
                 "description in the standard calendar format, so it needs no website and no ticket service.",
        "uses": ("Concert and theatre posters",
                 "Wedding invitations and save-the-date cards",
                 "Parents' evenings and club meetings",
                 "Talks at a trade fair"),
        "tips": ("Check the date and the time twice. They can't be corrected after printing.",
                 "The event is saved in the time zone of the phone, which is right for events that people visit in person.",
                 "For an online event with guests from several countries, write the time zone into the description.",
                 "Put the address into Location. Many calendars then show the way."),
        "questions": (
            ("What if a phone only shows text?", "Some camera apps don't know calendar codes. Download the calendar file (.ics) here "
             "as well and offer it on your website or by email."),
            ("What happens if the event is moved?", "The entry in people's calendars doesn't change. If that may happen, link to a "
             "page about the event with the URL type."),
        ),
    },
    {
        "key": "bitcoin", "slug": "bitcoin", "icon": "bitcoin", "name": "Bitcoin", "form": "Bitcoin payment",
        "title": "Bitcoin QR code: address and amount ready to pay",
        "h1": "Bitcoin QR code",
        "description": "Make a free QR code for a Bitcoin address, with an optional amount and message. Created in your browser, "
                       "without an account.",
        "intro": "A wallet app that scans the code fills in your address, and the amount if you add one. Nobody has to copy a long "
                 "address by hand.",
        "about_title": "About QR codes for Bitcoin",
        "about": "The code holds a payment request in the format that Bitcoin wallets share: the address, and if you like an amount, "
                 "a label and a message. It only contains what you need to receive money, never a key to your wallet.",
        "uses": ("Donations on a website or a stand",
                 "An invoice with a fixed amount",
                 "Payments at the till of a small shop",
                 "Tips for musicians and streamers"),
        "tips": ("Scan your own code with a wallet and compare the address before you print it.",
                 "Leave the amount empty for donations.",
                 "Check printed codes from time to time. Somebody could stick their own over yours.",
                 "Everyone can look up the payments to an address. Use a new address for every invoice."),
        "questions": (
            ("Does it work with Lightning?", "No. This form is for normal Bitcoin addresses, which start with 1, 3 or bc1."),
            ("Can I ask for an amount in euros or dollars?", "Not in the code, because the format only knows BTC. Wallets show the "
             "value in other currencies while paying."),
        ),
    },
)

BY_SLUG = {t["slug"]: t for t in QR_TYPES}
