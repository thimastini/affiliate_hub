---
title: TikTok setup (inbox drafts or Upload-Post)
description: The two ways the hub posts to TikTok, why there are two, and how to set each up. Switch between them in Ajustes → TikTok.
tags: [tiktok, api, upload-post, setup]
last_verified: 2026-12-02
confidence: high
sources:
  - https://developers.tiktok.com/doc/content-sharing-guidelines (unaudited apps are private-only; personal tools are not audited)
  - https://developers.tiktok.com/doc/content-posting-api-reference-upload-video (inbox upload, scope video.upload)
  - https://developers.tiktok.com/doc/content-posting-api-reference-photo-post (photos: PULL_FROM_URL from a verified domain)
  - https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide (chunk rules)
  - https://developers.tiktok.com/doc/oauth-user-access-token-management (access 2 h, refresh 180 days)
  - https://docs.upload-post.com/guides/post-to-tiktok-api/ and /api/upload-photo
---

# TikTok setup

## Why two modes

TikTok only lets audited apps post publicly. It doesn't audit personal tools: its guidelines list "a utility tool to help upload contents to the account(s) you or your team manages" as not acceptable. So our own app can never post publicly, and there are two workarounds:

| Mode | How it works | Cost |
|---|---|---|
| **Rascunho no app** (inbox) | Our own TikTok app sends the video, or the photos, to your TikTok inbox as a draft. You open the notification, paste the caption from the Vídeo tab, turn on "Divulgação de conteúdo" and post. | Free |
| **Automático** (Upload-Post) | Upload-Post's audited app publishes publicly, with TikTok's paid-partnership label. | Their paid plan, from US$ 24/month |

Switch modes any time in **Ajustes → TikTok**.

**What gets posted:**
- Drafts with a video post the video.
- Drafts without a video post your photos as a carousel.
- Drafts with neither skip TikTok.
- TikTok's API drops line breaks, so captions go on one line.

## Mode 1: Rascunho no app (our TikTok app)

1. **Create the app:** at <https://developers.tiktok.com/apps/>, create an app and add **Login Kit** and **Content Posting API**. Use the hub's address as the website if TikTok asks.
2. **Redirect URI:** in Login Kit, set the Redirect URI to `https://hub.fiders.com.br/api/tiktok/callback`.
3. **Scopes:** enable `user.info.basic` and `video.upload`.
4. **Photos:** under Content Posting, verify the URL prefix `https://achados.fiders.com.br/` (the hub serves photo copies from `/m/` there). Videos don't need this.
5. **Keys on the server:** put the Client key and Client secret on the server (command below). The app restarts by itself.
6. **Connect your account:** in Ajustes → TikTok, choose **Rascunho no app** and click **Conectar TikTok** to sign in. The hub renews the login automatically for 180 days; after that, connect again.

## Mode 2: Automático (Upload-Post)

1. **Account and plan:** create an account at <https://app.upload-post.com>. TikTok needs a paid plan; the free plan rejects TikTok.
2. **Profile:** in **Manage Users**, create a profile and click **Connect** for TikTok.
3. **API key:** create one under **API Keys**.
4. **Server:** put the API key and the profile name on the server (command below).
5. **Switch:** in Ajustes → TikTok, choose **Automático (Upload-Post)**.

## Putting the keys on the server

The command asks for each value without showing it on screen. Press Enter to skip one, and it restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in TIKTOK_CLIENT_KEY TIKTOK_CLIENT_SECRET UPLOAD_POST_API_KEY UPLOAD_POST_USER; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

## Safety

- **Tokens stay server-side:** TikTok tokens are stored in the hub's database, never shown by the API, and renewed before they expire. TikTok issues a new refresh token on every renewal.
- **Login protection:** the sign-in uses a one-time state value, so a forged callback can't connect someone else's account.
- **Photo copies:** copies on the public page use random names and are deleted after two days.
