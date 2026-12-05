---
title: Pinterest setup (API v5, each person's own login, sandbox first)
description: How the hub posts approved drafts as pins, with each person signing in to their own Pinterest account. Starts in the sandbox, where pins are visible only to their owner.
tags: [pinterest, api, oauth, sandbox, setup]
last_verified: 2026-12-02
confidence: medium
sources:
  - https://developers.pinterest.com/docs/getting-started/set-up-authentication-and-authorization/ (OAuth, token endpoint with Basic auth, 30-day tokens, new refresh token on every renewal)
  - https://developers.pinterest.com/docs/developer-tools/sandbox/ (sandbox host, OAuth tokens per environment, boards paging)
  - https://developers.pinterest.com/docs/api/v5/pins-create/
  - https://developers.pinterest.com/docs/key-concepts/access-tiers/
---

# Pinterest setup

When a draft's time comes, the hub also posts it to the person's Pinterest:
- **Pin content:** the pin uses the Pinterest copy (title, description with `#publi`), the person's cover photo (or the store image), and its own tracked link (`pin-…`).
- **One login per person:** each person who uses the hub connects their own Pinterest account and picks their own board. No one posts to someone else's account.
- **Sandbox first:** while `PINTEREST_SANDBOX=true` (the default), everything goes to `api-sandbox.pinterest.com`. Sandbox pins are visible only to their owner, so testing is safe even with sample data.

## 1. The Pinterest app (once, by the hub's owner)

1. At <https://developers.pinterest.com/apps/>, with a Pinterest **business** account, the app is "Grabby App" (registered as "FID Achadinhos Hub" until renamed).
2. **Redirect URI:** add `https://hub.fiders.com.br/api/pinterest/callback`.
3. **Access:** the app needs Trial access before any call works, Standard access to post outside the sandbox. The first Trial request was denied on 2026-12-02; see [15-platform-apps.md](15-platform-apps.md#pinterest) for what to fix before re-applying.

## 2. App keys on the server (once; they never go through chat)

The app ID and app secret are on the app's page. The command asks for each value without showing it on screen, skips one on Enter, and restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in PINTEREST_APP_ID PINTEREST_APP_SECRET; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; sed -i "/^PINTEREST_ACCESS_TOKEN=/d" $f; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

It also removes the old `PINTEREST_ACCESS_TOKEN` line, which the hub no longer reads.

## 3. Each person connects (in the hub)

1. **Connect:** go to Ajustes → Integrações → Pinterest and click **Conectar Pinterest**. Sign in with your own Pinterest account and allow access.
2. **Choose a board:** pick the board ("pasta") for your pins. If you have none, create one in Pinterest first.
3. **Account type:** Pinterest may refuse personal accounts for newer apps. If posting fails with "switch it to a Pinterest business account", convert the account (it's free) and connect again.

The hub asks only for `boards:read`, `boards:write`, `pins:read`, `pins:write` and `user_accounts:read` (creating a pin needs `boards:write` too, per Pinterest's v5 OpenAPI spec).

## Going live later

- **Switch environments:** when Pinterest approves Standard access, set `PINTEREST_SANDBOX=false` on the server.
- **Reconnect:** sandbox and production logins don't work in each other's environment, so after the switch everyone connects again and picks a board again (sandbox boards don't exist in production).
- **Renewal:** tokens last 30 days, and the hub renews them a day early. The refresh token lasts 60 days and is replaced on every renewal, so the login keeps working while the hub posts at least every couple of months. If a renewal is refused, Ajustes shows Pinterest as disconnected and asks to connect again.

## Limits

- **Field limits:** title 100 characters, description 800, link 2048, alt text 500. The hub trims to these.
- **No video pins:** video pins need Pinterest's separate media upload flow, and the sandbox doesn't support them. Pins use photos for now.
