---
title: TikTok setup (direct private posts or inbox drafts)
description: How the hub posts to TikTok through our own TikTok app, why posts start private, and how to set the app up. Switch modes in Ajustes → Integrações → TikTok.
tags: [tiktok, api, setup]
last_verified: 2026-12-02
confidence: high
sources:
  - https://developers.tiktok.com/doc/content-sharing-guidelines (unaudited apps are private-only; personal tools are not audited)
  - https://developers.tiktok.com/doc/content-posting-api-reference-direct-post (direct post, scope video.publish, creator_info)
  - https://developers.tiktok.com/doc/content-posting-api-reference-upload-video (inbox upload, scope video.upload)
  - https://developers.tiktok.com/doc/content-posting-api-reference-photo-post (photos: PULL_FROM_URL from a verified domain)
  - https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide (chunk rules)
  - https://developers.tiktok.com/doc/oauth-user-access-token-management (access 2 h, refresh 180 days)
---

# TikTok setup

All our integrations are direct: the hub talks to TikTok through our own TikTok app, with no third party.

## Why posts start private

TikTok only lets audited apps post publicly, and it doesn't audit personal tools: its guidelines list "a utility tool to help upload contents to the account(s) you or your team manages" as not acceptable. So our app posts privately, and you make each post public by hand.

| Mode | How it works |
|---|---|
| **Postagem direta (privada)**, the default | At the post's time, the hub posts to your profile as "Só eu". In the TikTok app, switch the post to public and turn on "Divulgação de conteúdo". Your TikTok account must be private, or TikTok refuses the post. |
| **Rascunho no app** (inbox) | The hub sends the video, or the photos, to your TikTok inbox as a draft. You open the notification, paste the caption from the Vídeo tab, turn on "Divulgação de conteúdo" and post. |

Switch modes any time in **Ajustes → Integrações → TikTok**.

**What gets posted:**
- Drafts with a video post the video.
- Drafts without a video post your photos as a carousel.
- Drafts with neither skip TikTok.
- TikTok's API drops line breaks, so captions go on one line.

## Setting up the TikTok app

1. **Create the app:** at <https://developers.tiktok.com/apps/>, create an app. Basic info:
   - **Category:** Shopping.
   - **Website:** `https://achados.fiders.com.br/`.
   - **Terms:** `https://achados.fiders.com.br/termos/`.
   - **Privacy:** `https://achados.fiders.com.br/privacidade/`.
   - **Platform:** Web.
2. **Products:**
   - Add **Login Kit** and **Content Posting API**.
   - In Content Posting, turn on **Direct Post**.
   - The scopes become `user.info.basic`, `video.upload` and `video.publish`.
3. **Redirect URI:** in Login Kit, set it to `https://hub.fiders.com.br/api/tiktok/callback`.
4. **Verify the domain:**
   - In URL properties, choose **Domain** and enter `fiders.com.br`.
   - Add the TXT record TikTok shows to the domain's DNS in Cloudflare, then click **Verify**.
   - This covers the website, terms and privacy links, and the photo URLs (the hub serves photo copies from `achados.fiders.com.br/m/`).
5. **Use the Sandbox:**
   - A personal tool won't pass TikTok's app review, so don't submit it.
   - Switch the app to **Sandbox** and click **Import** to copy the settings above.
   - Add your TikTok account as a **target user**.
   - Use the Sandbox's own Client key and Client secret.
6. **Keys on the server:** put the Client key and Client secret on the server (command below). The app restarts by itself.
7. **Connect your account:**
   - In Ajustes → Integrações → TikTok, turn TikTok on and click **Conectar TikTok** to sign in.
   - The hub renews the login automatically for 180 days; after that, connect again.
   - A connection made before Direct Post existed lacks `video.publish`: click **Conectar de novo**.

## Putting the keys on the server

The command asks for each value without showing it on screen. Press Enter to skip one, and it restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in TIKTOK_CLIENT_KEY TIKTOK_CLIENT_SECRET; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

## Safety

- **Tokens stay server-side:** TikTok tokens are stored in the hub's database, never shown by the API, and renewed before they expire. TikTok issues a new refresh token on every renewal.
- **Login protection:** the sign-in uses a one-time state value, so a forged callback can't connect someone else's account.
- **Private check:** before a direct post, the hub asks TikTok which privacy levels the account allows. If "Só eu" isn't one of them, the post fails with a clear message instead of going out public.
- **Photo copies:** copies on the public page use random names and are deleted after two days.
