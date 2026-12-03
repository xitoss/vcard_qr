# vCard Studio

**Create a digital business card: a vCard (.vcf) with your photo embedded, a permanent public link, and a printable QR code.**

vCard Studio is a free, open-source static web app that runs on GitHub Pages. GitHub Actions stores the contact files. You don't need a server, a database, paid hosting or a custom domain.

When someone scans the QR code with an iPhone or Android phone, the phone opens the contact file and offers to save it, photo included.

---

## Contents

1. [Features](#features)
2. [How it works (and the one limitation)](#how-it-works-and-the-one-limitation)
3. [Technologies](#technologies)
4. [Project structure](#project-structure)
5. [Setup: publish your own copy (beginner guide)](#setup-publish-your-own-copy-beginner-guide)
6. [GitHub Pages configuration](#github-pages-configuration)
7. [GitHub Actions configuration and permissions](#github-actions-configuration-and-permissions)
8. [The publishing workflow in detail](#the-publishing-workflow-in-detail)
9. [Privacy and security](#privacy-and-security)
10. [Mobile compatibility](#mobile-compatibility)
11. [Local development](#local-development)
12. [Testing](#testing)
13. [Troubleshooting](#troubleshooting)
14. [License](#license)

---

## Features

- **Contact form:** full name and phone number (required), plus email, organization and position (optional), with validation.
- **Profile photo:**
  - Accepts JPG, PNG or WebP up to 5 MB. The real file content is checked, not just the extension.
  - Shows a preview, with options to replace or remove the photo.
  - The photo is center-cropped to a square, resized to 500 × 500 px and compressed to JPEG **in your browser**.
- **vCard 3.0:** includes `VERSION`, `FN`, `N`, `TEL`, `EMAIL`, `ORG`, `TITLE`, `PHOTO` (Base64 JPEG, embedded) and `UID`. It applies proper text escaping, uses UTF-8 for any language, and folds lines at 75 octets without splitting characters.
- **Permanent public storage:** each card is saved as `contacts/<random-id>.vcf` in the repository and served by GitHub Pages at `https://USERNAME.github.io/REPOSITORY/contacts/<id>.vcf`.
- **Secure publishing:** a GitHub Actions workflow validates every submission and writes the files. No token exists in the website code.
- **Two QR code types** (switch on the success screen):
  - **Contact QR (default):** the contact itself is inside the QR code. Scanning shows **Add contact** straight away on iPhone and Android, with no browser and no download. No photo (it can't fit in a QR code).
  - **Link QR (with photo):** contains only the permanent `.vcf` URL. iPhone shows the contact with the photo; Android downloads the file.
  - Both are generated only after the card has been published **and verified**, and download as SVG (vector, best for print) or PNG (1200 px). The page shows the minimum print size for the chosen code.
- **Reopen a card any time** at `https://USERNAME.github.io/REPOSITORY/#card=<id>`, for example to switch QR type or download it again.
- **Progress tracking:** the page shows each stage (generated → submitted → published → verified) and survives closing the tab. It reports the workflow's own rejection or failure messages.
- **Removal:** the submitter comments `/delete` on their issue and the card is removed from the website.
- **No cookies, analytics or third-party requests.** The QR library is bundled locally.
- Responsive, accessible UI (keyboard, screen readers, reduced motion).
- **Download .vcf only:** creates a card on your device without publishing anything. No account is needed.

---

## How it works (and the one limitation)

### The limitation

A static GitHub Pages site **cannot write to a GitHub repository** for an anonymous visitor. Every GitHub write API needs a credential. A token placed in the website's JavaScript would be public, and anyone could use it to vandalise the repository. GitHub's secret scanning would also revoke it automatically. Every GitHub-native trigger (Issues, Discussions, `repository_dispatch`, `workflow_dispatch`) needs an authenticated GitHub user, and anonymous Gists were discontinued in 2018.

**So a fully anonymous publishing workflow is not possible with GitHub alone without exposing a credential.** This project doesn't pretend otherwise.

### What it does instead

| Step | Who / where | Account needed? |
|------|-------------|-----------------|
| Fill in the form, add a photo, generate the vCard | Browser (GitHub Pages) | **No** |
| Download the .vcf to your own device | Browser | **No** |
| Submit the card for publication | GitHub issue form (one click) | **Yes, a free GitHub account** |
| Validate, store, deploy | GitHub Actions (trusted) | – |
| Verify the public URL, draw the QR code | Browser | No |
| Scan the QR code and save the contact | Any phone | **No** |

The person who **creates** the card signs in to GitHub for one step. The people who **scan** the card never need an account.

The user experience:

1. Fill in the form and click **Generate & publish**. The vCard is generated in the browser.
2. The page prepares a *submission code*:
   - Without a photo, the code is short and goes straight into the GitHub form link.
   - With a photo, you click **Copy submission code** and paste it into the form.
3. Click **Open the GitHub form**, tick the consent box and click **Create**.
4. Go back to the vCard Studio tab. It updates automatically. About 1–3 minutes later it shows **Published and verified** with your QR code.

Alternatives considered and rejected:

- **Token in JavaScript:** insecure.
- **External serverless function, Firebase or a form service:** forbidden by the project constraints.
- **Putting the whole vCard inside the QR code** *instead of* publishing: a photo doesn't fit. It is offered as the default *Contact QR* alongside the published link, because it is the only way to get one-tap "Add contact" on Android.

---

## Technologies

- HTML5, CSS3 and vanilla JavaScript (ES2017+). There is no build step and no framework.
- [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) by Kazuhiko Arase (MIT), vendored and unmodified in `assets/vendor/qrcode-generator/` (source commit and SHA-256 are in `SOURCE.txt`).
- GitHub Pages (deployed with GitHub Actions).
- GitHub Issue Forms (the authenticated submission step).
- GitHub Actions running a Python 3.12 script (standard library + [Pillow](https://python-pillow.org/) for photo verification).

---

## Project structure

```
vcard-studio/
├── index.html                      # the single-page app
├── README.md
├── LICENSE                         # MIT (+ third-party notice)
├── .gitignore
├── .nojekyll
├── assets/
│   ├── css/style.css
│   ├── images/favicon.svg
│   ├── js/
│   │   ├── config.js               # optional owner/repo override
│   │   ├── validation.js           # field rules (mirrored in Python)
│   │   ├── vcard.js                # vCard 3.0 builder/parser (mirrored in Python)
│   │   ├── image.js                # photo validation, crop, resize, JPEG
│   │   ├── qr.js                   # QR → SVG / PNG
│   │   ├── publish.js              # submission, receipt polling, verification
│   │   └── app.js                  # UI controller
│   └── vendor/qrcode-generator/    # MIT QR library + LICENSE + SOURCE.txt
├── contacts/                       # published .vcf files (written only by Actions)
├── receipts/                       # <nonce>.json → tells the browser the new URL
├── scripts/
│   ├── vcard_publisher.py          # trusted publisher (runs in Actions)
│   └── requirements.txt            # pinned Pillow
├── tests/
│   ├── test_publisher.py           # Python unit + integration tests
│   ├── browser-tests.html          # JavaScript tests (open in a browser)
│   └── fixtures/                   # shared vCard fixture (JS ≡ Python)
└── .github/
    ├── ISSUE_TEMPLATE/
    │   ├── publish-contact.yml     # the "Publish my contact" issue form
    │   └── config.yml
    └── workflows/
        ├── publish-contact.yml     # validate → write → commit → deploy; /delete
        └── deploy-pages.yml        # builds and deploys the site to Pages
```

Two additions to the suggested structure, each for a reason:

- `scripts/` and `receipts/`: the trusted publishing code must live outside the website, and the receipt lets the browser learn the server-generated ID without any API token.
- `publish.js`: keeps the publishing protocol separate from the UI.

---

## Setup: publish your own copy (beginner guide)

You need a free GitHub account and Git installed on your computer.

### 1. Create the repository

1. Sign in to <https://github.com> and click **+ → New repository**.
2. Name it, for example `vcard-studio`. Choose **Public**, because GitHub Pages on free accounts needs a public repository and the cards are meant to be public.
3. Don't add a README, .gitignore or license (this project already has them). Click **Create repository**.

### 2. Push the code

In a terminal, inside this project folder:

```bash
git init
git add .
git commit -m "vCard Studio"
git branch -M main
git remote add origin https://github.com/USERNAME/vcard-studio.git
git push -u origin main
```

Replace `USERNAME` with your GitHub username.

### 3. Turn on GitHub Pages (source: GitHub Actions)

1. In the repository, go to **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**. Do **not** choose "Deploy from a branch".
3. Go to the **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
4. Open **Deploy site to GitHub Pages** and click **Run workflow**, or push any commit. When it finishes, the site is live at `https://USERNAME.github.io/vcard-studio/`.

### 4. Allow the workflow to write

1. Go to **Settings → Actions → General**.
2. Under **Workflow permissions**, either option works, because the workflow declares its own minimal permissions. If your organization enforces "Read repository contents" with no override, choose **Read and write permissions** and click **Save**.
3. If you add **branch protection** to `main`, allow `github-actions[bot]` to push, or publishing commits will be rejected.

### 5. Make sure Issues are enabled

Go to **Settings → General → Features** and make sure **Issues** is ticked. The "Publish my contact" form appears automatically at `/issues/new/choose`.

### 6. Test it

1. Open `https://USERNAME.github.io/vcard-studio/`, fill in the form, add a photo and click **Generate & publish**.
2. Follow the on-screen steps and submit the GitHub issue.
3. Watch **Actions → Publish contact** run. The page then shows your QR code.
4. Scan it with a phone.

Nothing in the code needs editing for a `USERNAME.github.io/REPOSITORY/` site. The owner and repository are detected from the address, and the workflow finds the Pages URL through the GitHub API.

---

## GitHub Pages configuration

- **Source:** GitHub Actions (`.github/workflows/deploy-pages.yml`).
  - The site deploys on every push to `main`, on manual runs, and right after every publication.
  - Commits made by the workflow's `GITHUB_TOKEN` don't trigger other workflows, so the publishing workflow calls the deploy workflow itself.
- **Deployed content:** `index.html`, `assets/`, `contacts/`, `receipts/`, `LICENSE`. `scripts/`, `tests/` and `.github/` are not published.
- **Paths:** every asset path is relative, so the site works under `/REPOSITORY/`, at a user site root (`USERNAME.github.io`) and on a custom domain.
- **Default branch not `main`?** Change `branches: [main]` in `deploy-pages.yml`. Everything else uses the repository's default branch automatically.
- **Custom domain:** set `owner` and `repo` in `assets/js/config.js`, because they can't be detected from a custom domain. The workflow reads the domain from the Pages API, or you can set the `VCARD_SITE_URL` variable (below).
- GitHub Pages serves `.vcf` with a vCard content type and `charset=utf-8`, and sends `Access-Control-Allow-Origin: *`, so the page can verify files.

---

## GitHub Actions configuration and permissions

### Workflows

| Workflow | Trigger | Permissions |
|----------|---------|-------------|
| `publish-contact.yml` → `publish` | issue **opened** (or **labeled** `approved`), only if the body contains a submission code | `contents: write`, `issues: write`, `pages: read` |
| `publish-contact.yml` → `delete` | issue comment starting with `/delete` | `contents: write`, `issues: write` |
| `deploy-pages.yml` | push to `main`, manual, or called by the above | `contents: read`, `pages: write`, `id-token: write` |

The workflow's default is `permissions: {}`. Each job asks only for what it needs. Only the automatic, short-lived `GITHUB_TOKEN` is used: **no personal access token and no secrets need to be created.**

### Optional repository variables

Set these in **Settings → Secrets and variables → Actions → Variables**:

| Variable | Default | Meaning |
|----------|---------|---------|
| `VCARD_DAILY_LIMIT` | `5` | Maximum contacts one GitHub user can publish in 24 hours. Owners, members and collaborators are exempt. |
| `VCARD_MIN_ACCOUNT_AGE_DAYS` | `0` | Reject GitHub accounts younger than this many days (anti-spam). |
| `VCARD_REQUIRE_APPROVAL` | `false` | If `true`, valid submissions wait until a maintainer adds the `approved` label. |
| `VCARD_PUBLISHING_ENABLED` | `true` | Set to `false` to pause publishing (kill switch). |
| `VCARD_SITE_URL` | auto | Override the public base URL, e.g. `https://cards.example.com/`. |

### Labels

The workflow creates these labels automatically the first time it uses them:

- `contact-published`
- `contact-rejected`
- `publish-failed`
- `awaiting-approval`
- `contact-removed`

To use approval mode, create an `approved` label yourself.

---

## The publishing workflow in detail

```
Browser                                  GitHub
───────                                  ──────
validate fields, process photo
build vCard (local copy)
create submission code  ── issue form ─▶ Issue #N  (author = submitter's GitHub account)
  { v, nonce(128-bit random), name,           │ issues: opened
    phone, email, org, title, photo }          ▼
                                         publish job (code from default branch)
                                          ├ parse body as data (no shell interpolation)
                                          ├ consent checkbox + payload consent
                                          ├ re-validate every field (same rules as browser)
                                          ├ rate limit / account age / approval / kill switch
                                          ├ decode + verify JPEG with Pillow, re-encode (strips metadata)
                                          ├ rebuild the vCard from validated fields
                                          ├ ID = secrets.token_hex(5)  → contacts/<id>.vcf  (exclusive create)
                                          ├ receipts/<nonce>.json = { id, url, issue }
                                          ├ commit + push (rebase/retry on concurrent pushes)
                                          ├ comment with the URL, label, close the issue
                                          └ deploy-pages (same run)
poll  receipts/<nonce>.json  ◀──────────── GitHub Pages
fetch contacts/<id>.vcf, check FN/TEL/PHOTO match
draw QR code (URL only) ─▶ success screen
```

- **Progress messages:** the page finds the issue through GitHub's public search API (no token needed; the nonce is in the issue title). It shows "submitted", "awaiting approval", "rejected" (with the workflow's reason) or "failed". If GitHub rate-limits the search, the receipt check still works.
- **Duplicate submissions:**
  - The submit button is disabled while processing.
  - Each submission has a unique nonce, and a nonce can be published only once. A second issue with the same code is rejected, and no existing file is ever overwritten.
  - Re-running a workflow on an already-published issue is idempotent.
- **Removal:**
  - The submitter (or a maintainer) comments `/delete` on the issue.
  - The workflow deletes the `.vcf` and its receipt, redeploys the site, replaces the issue body and closes the issue.
  - Earlier versions remain in Git history and in the issue edit history. A maintainer can purge them if needed (see [GitHub's guide to removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)).

---

## Privacy and security

**Everything that is published is public.** That includes the `.vcf` file, the issue containing the submission, and the submitter's GitHub username. The form says this clearly and needs an explicit consent checkbox. The GitHub issue form needs a second consent checkbox, and the workflow checks both.

### Security measures

- **No credentials in the frontend.** Repository writes happen only in GitHub Actions with the automatic `GITHUB_TOKEN`.
- **Trusted code only.** Issue and comment events always run the workflow and script from the default branch, so a submitter can't change the code that runs.
- **No injection.**
  - User data is never placed in `${{ }}` expressions inside shell scripts.
  - The script reads the event JSON from a file.
  - Only validated hex IDs are passed between steps, through environment variables, and are checked again with a regex in bash.
- **No arbitrary writes.**
  - File names are generated by the script, never taken from the submission.
  - Paths are resolved and confined to `contacts/` and `receipts/`.
  - Files are created with exclusive-create (`open(..., "x")`), so an existing file can't be overwritten.
- **Strict validation, mirrored in browser and workflow.**
  - Length limits are enforced.
  - Control characters, zero-width characters and bidi-override characters (spoofing) are rejected.
  - Phone numbers need 7–15 digits. Emails are checked by pattern.
  - The payload is limited to known fields, with a size limit.
  - The vCard structure is generated rather than accepted from the client.
- **Photo checks.**
  - The browser checks magic bytes and size.
  - The workflow checks Base64, JPEG signature and dimensions (32–1024 px), with Pillow's decompression-bomb limit.
  - The photo is fully decoded and re-encoded, which removes EXIF/GPS metadata and any appended data.
- **Abuse controls:** per-user daily limit, optional minimum account age, optional manual approval, and a kill switch. You can also [block users](https://docs.github.com/en/communities/maintaining-your-safety-on-github/blocking-a-user-from-your-organization) on GitHub.
- **Locked-down page.**
  - A Content-Security-Policy allows only same-origin scripts and styles, no inline scripts, and network access only to this site and `api.github.com`.
  - There are no cookies, analytics or external fonts.
  - The photo stays in the browser until you submit.
- **Minimal data.** Only the five contact fields and the photo are collected. The page stores the pending submission in `localStorage` (on your device only) so tracking survives a closed tab, and deletes it after success or "start over".

Note: `robots.txt` can't be applied to project sites (`/REPOSITORY/`), so search engines may index published `.vcf` files that are linked somewhere public.

---

## Mobile compatibility

### Contact QR (default)

The QR code contains a compact vCard 3.0 (name, phone, email, organization, title).

| Platform | Behaviour |
|----------|-----------|
| **iPhone / iPad (iOS 11+) Camera app** | A **Contacts** banner appears. Tap it to see the contact card, then **Create New Contact**. |
| **Android camera / Google Lens** | Shows **Add contact**. One tap opens the Contacts editor, already filled in. |
| **Other QR scanner apps** | Almost all recognise vCard QR codes and offer to add the contact. |

Trade-offs:

- **No photo.** A photo is too large for any QR code.
- **The code is denser** than a URL code (error-correction level M is used to keep it small). Print it at the size the success screen shows, usually 2.5–3 cm.
- **The details are fixed in the printed code.** `/delete` removes the public file but can't change codes that have already been printed.

### Link QR (with photo)

The QR code contains a plain `https://…/contacts/<id>.vcf` URL. GitHub Pages serves it as `text/x-vcard`.

| Platform | Behaviour |
|----------|-----------|
| **iPhone / iPad, Safari** | Opens the contact card **with the photo** and **Create New Contact** / **Add to Existing Contact** buttons. No download. |
| **iOS with another default browser** | Usually downloads the file. Tap it in the Downloads / Files app to import. |
| **Android, Chrome / Samsung Internet** | **Downloads** the `.vcf`. Tap the download notification (or open it from *Files → Downloads*) to import it, photo included. Android browsers always download contact files; no website or server setting can make them open Contacts directly. Use the Contact QR if you want one-tap import on Android. |
| **Desktop** | The file downloads. Double-click to import into Contacts / Outlook. |

Known limitations:

- **Name splitting.** The vCard `N` property is filled by treating the **last word as the family name** (e.g. "Md Aminul Islam" → given "Md Aminul", family "Islam"). This is right for most names but not every culture. `FN`, the displayed full name, is always exactly what was entered.
- **Photo size.** The photo is limited to about 40 KB of JPEG (500 × 500 px, quality adapted automatically) so the submission fits in a GitHub issue (65,536 characters). The quality is plenty for a contact avatar.
- **Email addresses** must be ASCII (internationalised email addresses are not accepted).
- **Default phone app behaviour** varies with vendor customisations. Always test-scan a printed proof on both platforms.

The generated files were checked with an independent vCard parser (`vobject`), and the QR codes were decoded with OpenCV (see [Testing](#testing)). The project author couldn't test on physical devices from the build environment. Please report device-specific issues.

---

## Local development

```bash
# from the project folder
python3 -m http.server 8000
# open http://localhost:8000/
```

On `localhost` the GitHub repository can't be detected, so **Generate & publish** asks you to configure it. To try the full flow locally:

1. Set `owner` and `repo` in `assets/js/config.js` to your repository. Don't commit this change if you deploy on `github.io`; there it isn't needed.
2. Click **Generate & publish** and copy the submission code.
3. Simulate the GitHub side with the real publisher, offline (no API calls):

   ```bash
   python3 -m pip install -r scripts/requirements.txt
   python3 - <<'EOF'
   import json
   code = open("code.txt").read().strip()            # paste the code into code.txt first
   body = "### Submission code\n\n```text\n" + code + "\n```\n\n### Consent\n\n- [X] I confirm that I want these details published."
   json.dump({"action": "opened", "issue": {"number": 1, "body": body, "labels": [],
              "user": {"login": "me"}, "author_association": "OWNER"}}, open("/tmp/event.json", "w"))
   EOF
   python3 scripts/vcard_publisher.py publish --offline --event-file /tmp/event.json --site-url http://localhost:8000/
   ```

4. Within about 5 seconds the page detects `receipts/<nonce>.json`, verifies the file and shows the QR code.
5. Delete the generated test files from `contacts/` and `receipts/` afterwards.

---

## Testing

```bash
# Python: validation, vCard format, photo checks, publish/delete flow, path safety
python3 -m pip install -r scripts/requirements.txt
python3 -m unittest discover -s tests -v

# JavaScript: serve the folder, then open the test page
python3 -m http.server 8000
# → http://localhost:8000/tests/browser-tests.html
```

| Requirement | Covered by |
|-------------|------------|
| Form validation | `browser-tests.html` (validation), `test_publisher.py` (`TextRules`, `PayloadParsing`) |
| Photo processing | `browser-tests.html` (crop/resize/compress, size/type/spoof/tiny rejection), `Photos` (re-encode, EXIF stripping, invalid images) |
| VCF generation / Base64 photo | `VCardFormat`, shared fixture compared **byte-for-byte** between JS and Python |
| Unicode and special characters | fixture with accents, CJK, emoji, `; , \ "`; NFC normalisation; folding never splits a character |
| Unique filenames | `test_ids_are_unique`, exclusive-create, nonce reuse rejected |
| GitHub publishing | `PublishFlow` (publish, idempotent re-run, duplicate, approval, kill switch, delete permissions) |
| Public URL / QR / SVG | browser tests (SVG well-formed, quiet zone, PNG export) |

Before release, the complete flow was also run in headless Chrome against a local server:

1. Form → photo → submission code.
2. The publisher script processed the exact issue body GitHub would produce.
3. The page polled the receipt and verified the VCF.
4. The success screen appeared, and the QR (on screen, PNG and SVG) was decoded with OpenCV and matched the URL.
5. The published VCF was parsed with `vobject`: all fields were present and the photo decoded as a 500 × 500 JPEG.
6. Mobile layout (390 px) and the rejection message flow were checked.

**After deploying, test on real devices:** scan the QR code with an iPhone (Camera app) and an Android phone (Camera / Google Lens), and save the contact.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Publishing is not configured for this address" | You're on `localhost` or a custom domain: set `owner` and `repo` in `assets/js/config.js`. |
| The GitHub form opens without the "Submission code" box / as a blank issue | The issue template isn't on the default branch, or Issues are disabled. Check `.github/ISSUE_TEMPLATE/publish-contact.yml` is pushed and Issues are enabled. |
| The GitHub mobile app opened instead of the browser | Use **Open in browser**. Issue forms with prefilled fields work best in the browser. |
| Nothing happens after submitting the issue | Check **Actions → Publish contact**. If it didn't run, make sure Actions are enabled (forks and new repos need a first manual enable). |
| Workflow fails at "Commit and push" | Branch protection blocks `github-actions[bot]`, or workflow write permission is disabled (see setup step 4). |
| Workflow fails at "Deploy" with an environment error | Pages source must be **GitHub Actions**. Also check **Settings → Environments → github-pages** allows the default branch. |
| Published, but "public URL is not reachable yet" | Pages deployments can take a few minutes. Click **Check again**. Check the latest **Deploy site to GitHub Pages** run. |
| Copy button does nothing | Some browsers block clipboard access. Open **Show submission code**, select all and copy manually. |
| Paste into GitHub was cut off / "could not be read" | The whole code must be pasted unchanged, including the BEGIN/END lines. Create a new submission on the site. |
| "You have reached the limit…" | The daily limit (`VCARD_DAILY_LIMIT`) was reached. Try later, or the owner can raise it. |
| Android downloads the file but doesn't import it | Open it from the Downloads notification or the Files app and choose Contacts. |
| QR doesn't scan when printed | Print at least 2 × 2 cm with the white border intact, use the SVG, and avoid glossy reflective paper. |
| Remove a card | Comment `/delete` on its issue. Maintainers can also delete `contacts/<id>.vcf` and push. |

---

## License

[MIT](LICENSE). The bundled [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) is MIT-licensed, © Kazuhiko Arase (see `assets/vendor/qrcode-generator/LICENSE`). "QR Code" is a registered trademark of DENSO WAVE INCORPORATED.
