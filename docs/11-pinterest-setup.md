---
title: Pinterest setup (API v5, sandbox first)
description: How to connect the hub to Pinterest so approved drafts are also posted as pins. Starts in the sandbox, where pins are visible only to you.
tags: [pinterest, api, sandbox, setup]
last_verified: 2026-12-02
confidence: high
sources:
  - https://dev.pinterest.com/docs/developer-tools/sandbox/
  - https://developers.pinterest.com/docs/getting-started/set-up-authentication-and-authorization/
  - https://developers.pinterest.com/docs/api/v5/pins-create/
  - https://developers.pinterest.com/docs/key-concepts/access-tiers/
---

# Pinterest setup

When a draft's time comes, the hub publishes it to Telegram **and** Pinterest:
- **Pin content:** the pin uses the Pinterest copy (title, description with `#publi`), your cover photo (or the store image), and its own tracked link (`pin-…`).
- **Sandbox:** pins go to `api-sandbox.pinterest.com` and are visible only to you, so testing is safe even with sample data.

## 1. Create the app (you, once)

1. Open <https://developers.pinterest.com/apps/> with a Pinterest **business** account and create an app.
2. Request **Trial access**. The first request was denied on 2026-12-02; see [15-platform-apps.md](15-platform-apps.md#pinterest) for what we sent, why it was likely denied, and what to fix before re-applying.

## 2. Get a sandbox token (you, every 30 days)

1. In My Apps, open **Manage**, then **Configure**, then **Generate Access Token**.
2. Choose environment **Sandbox** and scopes `boards:read`, `boards:write`, `pins:read`, `pins:write`.
3. Copy the token (it starts with `pina`). It lasts 30 days.

## 3. Put it on the VPS (you; the token never goes through chat)

```bash
ssh root@100.64.0.1
nano /opt/apps/affiliate_hub/.env
# add:
#   PINTEREST_ACCESS_TOKEN=pina...
#   PINTEREST_SANDBOX=true
```

## 4. Create the board and finish (Claude can do this part)

The container must be recreated to read the new `.env`. Then:

```bash
docker exec affiliate_hub-affiliate_hub-1 python -m scripts.pinterest_boards --create "Achadinhos"
# prints PINTEREST_BOARD_ID=...  ->  add it to .env, recreate again
```

Ajustes → Conexões then shows **Pinterest: Sandbox**.

## Going live later

- **Access:** when Pinterest approves **Standard access**, generate a production token (or set up OAuth) and set `PINTEREST_SANDBOX=false`.
- **New board:** create the board again, because sandbox boards don't exist in production.
- **Token refresh:** production tokens also last 30 days, with a refresh token valid for 60 days. Automatic refresh isn't built yet; add it before going live.

## Limits

- **Field limits:** title 100 characters, description 800, link 2048, alt text 500. The hub trims to these.
- **No video pins:** video pins need Pinterest's separate media upload flow, and the sandbox doesn't support them. Pins use photos for now.
