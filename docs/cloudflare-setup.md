# Cloudflare setup

How softcard.online runs behind Cloudflare: the settings in the Cloudflare dashboard, what the app already does itself, and how to check that it works.

The server (Caddy) and the app take care of the important parts on their own:

- **The real visitor address.** Caddy believes the `CF-Connecting-IP` header only when the request really comes from Cloudflare, so sign-in limits still count per visitor. See [infra/README.md](../infra/README.md#cloudflare).
- **What may be cached.** The app tells Cloudflare and browsers what they may keep, with the `Cache-Control` header (the table below). You don't need a "Cache Everything" rule, and you shouldn't add one.
- **HTTPS.** Caddy sends every `http://` request to `https://`, and sets HSTS. Links in QR codes, contact files and emails are built from `PUBLIC_BASE_URL`, which `docker-compose.yml` sets to `https://<DOMAIN>`. They never use `localhost` or the server's IP address.

## What may be cached

| Response | `Cache-Control` | Why |
|---|---|---|
| Styles, scripts, fonts and images under `/assets/` with `?v=` | `public, max-age=31536000, immutable` | The `v` is a fingerprint of the file. When the file changes, its address changes, so a year is safe. |
| The same files without `?v=` (favicon, icons, preview pictures) | `public, max-age=3600` | Their address never changes, so they are only kept for an hour. |
| Profile photos and logos with `?v=` | `public, max-age=31536000, immutable` | A new photo gets a new address. |
| Your account picture `/account/picture.jpg?v=` | `private, max-age=31536000, immutable` | Only your own browser keeps it; Cloudflare never does. A new picture gets a new address. |
| Invitation photos: the owner's `/dashboard/invitations/photos/<key>.jpg`, the guests' `/i/<id>/p/<key>.jpg` | `private, max-age=31536000, immutable` · `private, max-age=86400` | Only the browser keeps them; Cloudflare never does. A key never changes its photo. Guests' copies last a day, because the photos stop being served when the invitation ends. |
| Sign-in, sign-up, dashboard, account, checkout, `/api/`, the whole admin panel | `private, no-store` | Personal. Nothing may keep a copy. |
| **Any response that sets a cookie** | `private, no-store` | A shared copy would hand one person's session to somebody else. Public files (assets, photos, logos) never carry a cookie at all. |
| Public profiles `/p/<address>` and their contact files | `private, no-cache` | Not cached by Cloudflare, on purpose (see below). |
| Every other page (home, articles, legal pages) | `private, no-cache` | Pages can show ads, and the ads use a code that is new for each visit. |
| Sitemap / sponsor logos | `public`, 1 hour / 1 day | Public and the same for everyone. |

**Why profiles aren't cached by Cloudflare.** The improvement plan suggested `s-maxage=300` (Cloudflare keeps a profile for 5 minutes). That would make Softcard worse:

- Views and saved contacts are counted when the app answers. With a copy at Cloudflare, most visits would never be counted, and the statistics would be wrong.
- An edit, a new photo or the end of Premium would take up to 5 minutes to show.
- "Share your details" puts a fresh form code in each page, and a cached page would hand out an old one.

A profile page is small and quick for the app to build. The heavy parts (styles, scripts, photo, logo) are cached, so this costs little.

## The Cloudflare dashboard

Go through these in order. Each step says where to find it.

### 1. DNS (DNS > Records)

1. At the top of **Overview**, the site must say **Active**. That means your domain's nameservers point to Cloudflare.
2. Check that all records came over from your old DNS provider, especially the mail ones: **MX**, and the **TXT** records for **SPF** (`v=spf1 ...`), **DKIM** (`..._domainkey`) and **DMARC** (`_dmarc`). Compare them with your email provider's setup page. If one is missing, email stops arriving or lands in spam.
3. Set the **proxy status** (the cloud icon):

   | Record | Proxy |
   |---|---|
   | `softcard.online` (A) | Orange (Proxied) |
   | `www` | Orange |
   | `admin` | Orange |
   | Anything for mail (`mail`, `smtp`, `imap`, `autodiscover`, ...) | **Grey (DNS only)**. Cloudflare doesn't pass email through. |
   | MX and TXT | No cloud. These are never proxied. |

4. If Cloudflare warns **"This hostname is not covered by a certificate"**, the record is two levels deep (such as `a.b.softcard.online`), and the free certificate covers only one level. Switch that record to grey, or delete it if nothing uses it.

### 2. SSL/TLS

1. **SSL/TLS > Overview:** choose **Full (strict)**. Caddy has a real certificate from Let's Encrypt, so strict works and checks it.
   - **Never choose Flexible.** Cloudflare would then talk to the server over plain HTTP, Caddy would redirect to HTTPS, and every page would end in a redirect loop.
2. **SSL/TLS > Edge Certificates:** switch on **Always Use HTTPS**. Caddy does this too, but Cloudflare answers sooner.
3. On the same page, leave **HSTS** off. Caddy already sends it.

**Certificate renewal.** Caddy renews its certificate on its own, about 30 days before it runs out. Behind the orange cloud, Let's Encrypt reaches Caddy through Cloudflare, which normally works, but I couldn't test a real renewal from here. Check it once a month for the first months:

```bash
cd /opt/qrcontact/infra
sudo docker compose logs caddy | grep -iE "certificate obtained|renew|error" | tail -5
```

You can see the certificate's end date with:

```bash
echo | openssl s_client -connect 127.0.0.1:443 -servername softcard.online 2>/dev/null | openssl x509 -noout -enddate
```

If it ever gets close to the end date without renewing, switch the records to grey for an hour. Caddy then renews directly, and you can switch them back afterwards.

### 3. Caching

1. **Caching > Configuration > Browser Cache TTL:** choose **Respect Existing Headers**. Otherwise Cloudflare replaces the app's short times with its own (today it turns 1 hour into 4 hours).
2. **Caching > Cache Rules:** one rule as a safety net, so that personal pages can never be cached, even if someone adds a broad rule later:
   - **Rule name:** `Never cache personal pages`
   - **When incoming requests match:** choose **Edit expression** and paste:
     ```text
     (http.host eq "admin.softcard.online") or starts_with(http.request.uri.path, "/dashboard") or starts_with(http.request.uri.path, "/api") or starts_with(http.request.uri.path, "/login") or starts_with(http.request.uri.path, "/register") or starts_with(http.request.uri.path, "/account") or starts_with(http.request.uri.path, "/checkout") or starts_with(http.request.uri.path, "/auth")
     ```
   - **Cache eligibility:** **Bypass cache**
   - **Deploy**

   The admin panel is its own address, `admin.softcard.online`, not `/admin`. That's why the rule checks the host.
3. Don't add a "Cache Everything" rule.

### 4. Settings that change your pages: switch them off

Cloudflare can rewrite pages on the way to the visitor. Softcard has a strict security policy (CSP), and these settings fight with it:

| Setting | Where | Choose |
|---|---|---|
| **Email Address Obfuscation** | Security > Settings (or Scrape Shield) | **Off** |
| **Rocket Loader** | Speed > Optimization > Content Optimization | **Off** |

**Email Address Obfuscation is on now.** It replaces every email on your pages, including the emails on profiles, with a link to Cloudflare and a script that shows it again. On pages with ads, the security policy blocks that script, and visitors see "[email protected]" instead of the address. Profile emails are meant to be seen, so this protection doesn't help.

### 5. Security

- **Paddle notifications must get through.** Paddle sends payments to `https://softcard.online/api/paddle/webhook`. Don't turn on **Bot Fight Mode** or **I'm Under Attack** for the whole site, because they can block Paddle. If you need **Under Attack** for a while, add a rule that skips it for `/api/paddle/webhook`, and check in the admin panel under **Settings > Prices > Check payments now** afterwards.
- **Security level** "Medium" (the default) is fine.

### 6. Test email

After the DNS move, send an email to your Hostinger mailbox from another account, and reply to it. Then use Softcard's **Forgot password** with your own email, to check that the app's emails still arrive.

## How to check caching

Run these on your PC. `curl` is in Windows' own terminal and in Git Bash.

**A versioned style file.** Open https://softcard.online, view the page source, and copy one address that starts with `/assets/css/` and has `?v=`. Then:

```bash
curl -sI "https://softcard.online/assets/css/app.css?v=PASTE" | grep -iE "cache-control|cf-cache-status"
```

Run it twice. The second time it should say:

```text
cache-control: public, max-age=31536000, immutable
cf-cache-status: HIT
```

**A page.**

```bash
curl -sI https://softcard.online/ | grep -iE "cache-control|cf-cache-status"
```

```text
cache-control: private, no-cache
cf-cache-status: DYNAMIC
```

`DYNAMIC` means Cloudflare asked the server, as it should for pages. The same goes for `/login` (`private, no-store`) and for any profile.

**The admin panel.**

```bash
curl -sI https://admin.softcard.online/login | grep -iE "cache-control|cf-cache-status"
```

It must say `private, no-store` and `DYNAMIC` or `BYPASS`, never `HIT`.

**HTTPS.**

```bash
curl -sI http://softcard.online/ | grep -iE "^HTTP|^location"
```

It should show a `301` or `308` redirect to `https://softcard.online/`.

If a personal page ever shows `cf-cache-status: HIT`, go to **Caching > Configuration > Purge Everything** at once, then check the Cache Rules for a rule you didn't expect.

## Later, only when needed

- **Store uploads in Cloudflare R2** when photos and article images make the server's disk too full.
- **Clear a profile's copy on edit**: not needed, because profiles aren't cached.
- **Cloudflare Pro** (paid): only for its extra security rules, or image resizing, if the site grows.
