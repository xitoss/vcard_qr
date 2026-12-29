# Release check

Before a release, this uses a throw-away copy of Softcard like real people do,
page by page, on a laptop and on a phone, and writes a report with a picture of
every page.

## Run it

Needs Docker Desktop, nothing else. From the project folder:

```
release-check\run.cmd
```

(or `bash release-check/run.sh`). It takes about 8 minutes, the first time a few
minutes more. When it's done, the report opens in your browser:

```
release-check/reports/<date and time>/
├── index.html      the report: start here
├── shots/          every picture
├── emails/         every email the app sent
└── results.json    the same results for tools
```

To run only some parts, name them: `release-check\run.cmd public,admin`. The
parts are `public profiles events jobs invitations credits account second
premium admin` (signing up always runs).

## What it does

A separate copy of the app is built from the code in this folder, with its own
empty database and a test inbox (Mailpit), and deleted at the end. Your local
copy (port 18000) and the live site are not touched, and no email leaves the
computer.

| Who | What they do |
|---|---|
| Guest | Every public page (also the sample Animated Profile), the static QR codes, a 404 page, robots.txt and the sitemaps |
| Basic | Signs up with the 6-digit code from the email, makes a profile, an event, a job and a wedding invitation until the 3 free credits are used, switches on two-step sign-in and logs in again with it |
| Visitors | Save the contact, share their details, join the event, apply for the job and confirm it from the email, reply to the invitation |
| Second | Signs up, uses "Forgot password" and the email link, logs in with the new password |
| Premium | The Basic account after a pretend Paddle payment (a signed message, like Paddle sends), then an Animated Profile (creator, share page and the public page) and the other invitation types |
| Admin | Every admin page, and approving the first job so it appears in Find jobs |

On every page it notes:

- **Fail:** the wrong HTTP status, a JavaScript error, a server error, a script,
  style, picture or font that doesn't load, a picture that is broken, or a step
  that doesn't work.
- **Check:** a page wider than the phone, a slow page (over 3 seconds), a page
  without a title, a smaller request that answered with an error, or anything it
  asked for on the internet (blocked in the check).

## What it can't check

Test these by hand before a release:

- Paying with a card on Paddle (the sandbox), and the Paddle checkout window
- Buying credit packs (needs Paddle's prices)
- Emails arriving in a real inbox, and how they look in Gmail or Outlook
- Signing in with Google
- Scanning QR codes with a real phone, and printing cards and flyers
- Downloads: PDFs, pictures, spreadsheets, calendar files
- Whether a page feels right: the pictures are there for you to look at. Invitation
  scenes that move as you scroll show their first picture (the "visit" invitation's
  doors are closed, for example)

## Adding to it

`check.py` has the flows, one function per part (see `FLOWS` at the end).
`harness.py` has the tools: `c.visit(person, name, path)` opens a page on a
laptop and a phone and checks it; `c.step(person, name, action)` does something
and checks it worked. Use placeholder names ("Your Name", "Your Company Name")
in anything that appears in a picture.
