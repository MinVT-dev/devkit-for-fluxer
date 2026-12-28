# Publishing the pages

The builder writes plain files: `about/`, `terms/`, `privacy/`, `guidelines/`, `contact/`, `security/`, `index.html` and `.well-known/security.txt`. They need no database, cookies, scripts or fonts from elsewhere. Any web server works.

## Where

Use an address of its own, such as `www.example.com` or `about.example.com`, when the chat is on `chat.example.com`. The pages then stay up while the instance restarts, and Fluxer's own paths stay free.

**Caddy**, on a server you already have:

```text
about.example.com {
	root * /srv/pages
	file_server
}
```

**nginx:**

```nginx
server {
    listen 443 ssl;
    server_name about.example.com;
    root /srv/pages;
    location / { try_files $uri $uri/ =404; }
}
```

**GitHub Pages, Cloudflare Pages or Netlify:** publish the output folder. On GitHub Pages, `security.txt` needs one extra step: when you publish with GitHub Actions, set `include-hidden-files: true` on `actions/upload-pages-artifact`, which otherwise leaves out `.well-known`. Publishing from a branch works as it is. The hosting company sees visitors' IP addresses, so add it to the privacy page.

`security.txt` should also be on the chat's own address, at `https://chat.example.com/.well-known/security.txt`. With your own reverse proxy, serve that one path from the pages folder and leave the rest of `/.well-known/` to Fluxer, which needs it for discovery.

## Link them in Fluxer

In the admin panel, open "Instance Config" and find "Legal Documents":

| Field | Address |
| --- | --- |
| Terms URL | `https://about.example.com/terms/` |
| Privacy URL | `https://about.example.com/privacy/` |
| Community Guidelines URL | `https://about.example.com/guidelines/` |

Press "Save Legal Documents". New people then agree to the terms and privacy policy when they register. The guidelines show in the app, the report form and enforcement emails.

Two other places take the same addresses, if you use them:

- Selling premium: `FLUXER_STRIPE_TERMS_CONSENT_REQUIRED=true` makes checkout ask for agreement to the terms.
- Bluesky linking: `FLUXER_AUTH_BLUESKY_TOS_URI` and `FLUXER_AUTH_BLUESKY_POLICY_URI`.

## Check

1. Open each page on a phone and follow every link.
2. Send a test message to each contact address.
3. Open `/.well-known/fluxer` on the instance: `app_public.legal` shows the three addresses.
4. Open the registration page in a private window and look for the links.
5. Run `build_pages.py check site.json --live chat.example.com` once more.
