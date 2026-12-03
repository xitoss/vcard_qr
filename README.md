# QR Contact

**Digital business cards with a printable QR code: [qrcontact.top](https://qrcontact.top)**

Anyone can enter their contact details and photo, and get:

- a permanent card link, `https://qrcontact.top/c/<id>`;
- a QR code for that link (SVG for print, or PNG);
- the vCard file (`.vcf`), with the photo embedded.

Scanning the QR code saves the contact, photo included, on iPhone and Android. No account, cookies or tracking.

---

## What happens when someone scans the QR code

The QR code holds only the short card link. The server looks at the device and answers in the way that works best for it:

| Device | Result |
|--------|--------|
| **iPhone / iPad (Camera → Safari)** | The **contact card opens directly**, with photo, name, phone, email, company and position. One tap on **Create New Contact** saves it. |
| **Android (Camera / Google Lens → Chrome, Samsung Internet, …)** | A contact page opens with the photo and all details, and a **Save to contacts** button. Android browsers always *download* contact files and never open them in place (this is how Android works, and no server can change it). So: tap **Save to contacts**, then **Open** on the download, and the Contacts app imports everything, photo included. |
| **In-app browsers, desktop** | The same contact page, with the save button. |

The `.vcf` file is standard vCard 3.0 with the photo embedded as a Base64 JPEG (500 × 500 px). Google Contacts, Samsung Contacts, iOS/macOS Contacts and Outlook import it with the photo.

## Features

- A form with live card preview and validation. Only **full name** and **mobile number** are required. Email, organization, job title and photo are on the main form, and everything else sits in collapsible **More details** sections:

  | Section | Fields | vCard property |
  |---|---|---|
  | Name details | Prefix, suffix, nickname | `N`, `NICKNAME` |
  | Work | Department | `ORG` (second part) |
  | More phones & email | Work phone, home phone, fax, second email | `TEL` (work/home/fax), `EMAIL` |
  | Website & social | Website, LinkedIn, Facebook, Instagram, X, YouTube, TikTok, GitHub (link or just a username) | `URL`, plus `itemN.URL` with an `X-ABLabel` label |
  | Address | Street, city, state/region, postal code, country | `ADR` |
  | Personal | Birthday, note / motto / short bio (multi-line) | `BDAY`, `NOTE` |

  Properties that phone contact apps don't display (`GEO`, `TZ`, `CATEGORIES`, `GENDER`, …) are deliberately left out.
- **Photos:**
  - JPG/PNG/WebP up to 5 MB, with the real content checked, not just the extension.
  - Cropped to a square, resized to 500 × 500 px and compressed to JPEG in the browser.
  - Verified and re-encoded on the server, which strips EXIF/GPS metadata.
- vCard 3.0 with correct escaping, UTF-8 for every language, and line folding at 75 octets.
- QR codes with error-correction level Q, suitable for print. Download as SVG or PNG, or copy the link.
- A private **delete link** for every card. Only a hash of it is stored.
- **Abuse protection:** per-IP rate limit, hidden bot-trap field, size limits, a cap on total cards, and strict input validation.
- **Security headers:** strict Content-Security-Policy, HSTS (via Caddy), `nosniff`, no framing.
- No cookies, analytics or third-party requests. The QR library is bundled locally.

## Architecture

```
Browser ──HTTPS──▶ Caddy (TLS, qrcontact.top) ──▶ app: Flask + Gunicorn (Docker)
                                                     └── /data/contacts/<id>.vcf
```

| Path | Purpose |
|------|---------|
| `qrcontact/` | the Python application (`__init__.py`: routes; `validation.py`, `vcard.py`, `photo.py`, `storage.py`, `ratelimit.py`) |
| `qrcontact/web/` | the single-page front end (HTML, CSS, vanilla JS, vendored QR library) |
| `qrcontact/templates/` | the contact page `/c/<id>` and error page |
| `tests/` | unit and HTTP tests (`test_app.py`), container smoke test (`smoke_test.py`), browser tests |
| `Dockerfile`, `requirements.txt`, `VERSION` | the image |
| `.github/workflows/ci-cd.yml` | test → build → smoke test → publish image + release |
| `infra/` | **everything for the VPS**: Compose, Caddy, install/deploy/backup scripts ([infra/README.md](infra/README.md)) |

### HTTP API

| Method & path | Description |
|---------------|-------------|
| `POST /api/contacts` | JSON with the contact fields (`name`, `phone` required; optional `prefix`, `suffix`, `nickname`, `org`, `department`, `title`, `phone_work`, `phone_home`, `fax`, `email`, `email2`, `website`, `linkedin`, `facebook`, `instagram`, `x`, `youtube`, `tiktok`, `github`, `street`, `city`, `region`, `postal_code`, `country`, `birthday` as `YYYY-MM-DD`, `note`), `photo` (Base64 JPEG) and `consent: true` → `201 {id, url, vcf_url, delete_token}` |
| `DELETE /api/contacts/<id>` | JSON `{token}` → deletes the card |
| `GET /c/<id>` | what the QR code opens (vCard for iPhone Safari, contact page otherwise) |
| `GET /c/<id>.vcf` | the vCard (`?download=1` = download with a readable file name) |
| `GET /healthz` | health check + running version |

### Configuration (environment variables)

| Variable | Default | Meaning |
|----------|---------|---------|
| `PUBLIC_BASE_URL` | request host | Base of the generated links, e.g. `https://qrcontact.top` |
| `DATA_DIR` | `/data` | Holds `contacts/` and `meta/` |
| `RATE_LIMIT_PER_HOUR` | `10` | New cards per client IP per hour (`0` = off) |
| `MAX_CONTACTS` | `100000` | Refuse new cards above this number |
| `TRUST_PROXY` | `1` | Trust one reverse proxy's `X-Forwarded-*` headers (Caddy) |

## CI/CD and versioning

Every push to `main` runs `.github/workflows/ci-cd.yml`:

1. **Test:** Python unit and HTTP tests, plus a JavaScript syntax check.
2. **Build:** the Docker image is built, started, and checked with `tests/smoke_test.py`:
   - create a card;
   - the iPhone user agent receives the vCard with its photo;
   - the Android user agent receives the contact page;
   - the vCard downloads;
   - the card deletes.
3. **Publish** (only if everything passed): a multi-arch image (amd64 + arm64) goes to **`ghcr.io/xitoss/qr-contact`**, and a GitHub release `v<version>` is created.

**Version numbers** are `MAJOR.MINOR.BUILD`:

- `MAJOR.MINOR` comes from the `VERSION` file (currently `1.1`).
- `BUILD` is the workflow run number, so every release gets a new, increasing version (`1.0.1`, `1.0.2`, …).
- Tags: `1.0.<build>`, `1.0`, `1`, `latest`, `sha-<commit>`.

Pull requests run steps 1 and 2 only.

## Deploying on the VPS

See **[infra/README.md](infra/README.md)**. In short:

```bash
sudo git clone --depth 1 --filter=blob:none --no-checkout https://github.com/xitoss/vcard_qr.git /opt/qrcontact
cd /opt/qrcontact && sudo git sparse-checkout set --no-cone /infra/ && sudo git checkout main
cd infra && sudo ./install.sh && sudo nano .env && sudo ./deploy.sh
```

## Local development

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m qrcontact                      # http://127.0.0.1:8000 (cards are stored in ./data)
```

Tests:

```bash
python -m unittest discover -s tests -v              # unit + HTTP tests
python tests/smoke_test.py http://127.0.0.1:8000     # end-to-end against a running server
python -m http.server 8080                           # then open http://localhost:8080/tests/browser-tests.html
```

Container:

```bash
docker build -t qr-contact .
docker run --rm -p 8000:8000 -e TRUST_PROXY=0 -v "$PWD/data:/data" qr-contact
```

(`data/` must be writable by UID 10001: `sudo chown -R 10001 data`.)

## Privacy

- Cards are public to anyone who has the link or QR code. The form says so clearly and needs a consent tick.
- Card pages are marked `noindex`, and IDs are random 8-character strings that can't be guessed.
- Only the submitted fields and photo are stored. The delete link is shown once, and only its SHA-256 hash is kept.
- The app sets no cookies and uses no analytics or third-party services. The web server's access logs (Docker, rotated at 30 MB) contain IP addresses for operational purposes.

## Known limitations

- **Android always downloads `.vcf` files.** Importing needs one extra tap (**Open**) after **Save to contacts**. iPhone opens the contact directly.
- **Name splitting.** The vCard `N` field treats the last word as the family name. The displayed full name (`FN`) is always exactly what was entered.
- **ASCII email addresses only.** Internationalised email addresses are rejected.
- **No editing.** Cards are immutable: delete the card and create a new one. The new card has a new link and QR code.

## Credits

Developed by [Ismail Hossain](https://ismail-hossain.dev/) · Credit: [xitoss](https://xitoss.com/)

## License

[MIT](LICENSE). The bundled [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) is MIT-licensed, © Kazuhiko Arase. "QR Code" is a registered trademark of DENSO WAVE INCORPORATED.
