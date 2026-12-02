---
title: Public link-in-bio page, security design
description: How the public achadinhos page is exposed without exposing the Achadinhos Hub app or the VPS. Threats, decisions, and the exact Caddy and Docker setup.
tags: [security, vps, caddy, csp, bio, link-in-bio]
last_verified: 2026-12-01
confidence: high
sources:
  - droplets/DROPLET_SETUP.md (DNS split, loopback-only ports, Tailnet gate)
  - droplets/control-center/Caddyfile (security-headers, rate-limit, tailnet-only snippets)
  - droplets/docs/security/droplet-security-review-2026-08-15.md
  - OWASP Cheat Sheets: Content Security Policy, XSS Prevention, HTTP Headers (2026)
  - Caddy docs: file_server (hide, browse off by default), header, method matchers
---

# Public link-in-bio page: security design

## What gets exposed

Only a folder of static files: `index.html` (Instagram), `video/index.html` (TikTok, Reels, Shorts, Kwai), one stylesheet, one script and two font files. The app writes them and **Caddy serves them read-only**.

The Achadinhos Hub app itself stays Tailnet-only: no API route, no proxy and no app port is reachable from the internet. A bug in the app can't be exploited from the page, because the page never talks to the app.

**Click counts** keep that split. A click on a card sends `POST /c/<number>` to the page's own site. Caddy answers `204` itself and writes one JSON line to `/opt/apps/affiliate_hub/clicks/clicks.log`, with the IP, port and headers filtered out. The hub mounts that folder read-only (`CLICK_LOG_DIR=/clicks`) and counts the lines when the Publicados list is opened. Nothing travels from the internet to the hub.

```
Internet → Caddy (achados.fiders.com.br) → /srv/achados (read-only bind mount) ← written by the hub container
                     ✗ no reverse_proxy to 127.0.0.1:15177
```

## Threats and decisions

| Threat | Decision |
|---|---|
| Exposing the hub or its API | Static files only; the site block has no `reverse_proxy`. The hub keeps `tailnet-only`. |
| XSS through product titles (seller-controlled) or AI text | Server-side rendering with `html.escape` on every text and attribute. Links and images must be `https://`, so `javascript:` URLs can't appear. A strict CSP is the second line of defense. |
| Injected scripts and styles, clickjacking | CSP: `default-src 'none'`, scripts, styles and fonts only from `'self'`, images from `'self'` and the Shopee CDN, `base-uri 'none'`, `form-action 'none'`, `frame-ancestors 'none'`. The page has no inline script or style. |
| Leaking internal data | The page shows only a product name, image, price, link, post number and date. It shows no draft text, no costs, no models and no settings. The tracked sub-ID is visible inside the Shopee link anyway. |
| Writing outside the folder, symlink tricks | The app writes only fixed file names into its own folder, atomically (temp file plus rename). Caddy mounts the folder read-only and hides dotfiles. |
| Directory listing, odd methods | `file_server` without `browse`; anything other than GET or HEAD gets `405`. |
| Abuse and DoS | The droplet's `rate-limit` snippet (120 req/min per IP). Static files are cheap to serve and cached for 5 minutes (assets for a day). |
| Visitor privacy (LGPD) | No cookies, no third-party scripts, so no consent banner. Click counts log only the card number and time, never the IP. Product images load from Shopee's CDN; the `Referrer-Policy` limits what's sent. |
| Disclosure (CONAR) | A visible "links de afiliado" line at the top and in the footer. |
| DNS mistakes exposing private apps | One explicit `A` record for `achados` only. The `*.fiders.com.br → 100.64.0.1` wildcard stays private. |

## Setup on the VPS

1. **DNS (Cloudflare):** `A achados → <droplet public IP>`, **DNS only (grey cloud)**, like `headscale`. Behind Cloudflare's proxy, Caddy would see Cloudflare's IPs, and the per-IP rate limit would throttle many visitors as one.
2. **Folder:** `install -d -o 10001 -g 10001 -m 0755 /opt/apps/affiliate_hub/bio`. The hub runs as uid 10001.
3. **Hub:** `docker-compose.yml` mounts `${APP_DATA_DIR}/bio:/bio`, outside the per-commit release folder, and sets `BIO_DIR=/bio`.
4. **Caddy:** the control-center compose mounts `/opt/apps/affiliate_hub/bio:/srv/achados:ro`, and `sites/achados.caddy` serves it (see that file for the headers).
5. **Click log:** `install -d -m 0755 /opt/apps/affiliate_hub/clicks`. Caddy mounts it read-write at `/var/log/achados` and writes `clicks.log` with mode 0644; the hub mounts it read-only at `/clicks`.

## Moving to a brand domain later

Change the address in `sites/achados.caddy` and in Ajustes → Página de links, then add the DNS record for the new domain. Nothing else changes.
