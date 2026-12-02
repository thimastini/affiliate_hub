---
title: YouTube Shorts setup (our own Google Cloud project)
description: How the hub posts Shorts to YouTube through our own Google Cloud project, what it posts, and how to set the project up.
tags: [youtube, shorts, google, api, setup]
last_verified: 2026-12-02
confidence: medium
sources:
  - https://developers.google.com/youtube/v3/docs/videos/insert (unverified projects no longer restricted to private, Nov 2, 2026; parts incl. paidProductPlacementDetails)
  - https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol (resumable upload)
  - https://developers.google.com/identity/protocols/oauth2/web-server (offline access, refresh tokens)
  - https://developers.google.com/identity/protocols/oauth2#expiration (refresh tokens expire after 7 days while the consent screen is in Testing)
---

# YouTube Shorts setup

The hub uploads videos to YouTube through our own Google Cloud project. Since Nov 2, 2026, uploads from unaudited projects are no longer locked to private, so videos go out **public** with no Google audit.

## What gets posted

- **Only drafts with a video of yours.** Drafts with only photos skip YouTube.
- **Short or regular:** the API has no Shorts switch. YouTube files a **vertical (or square) video of up to 3 minutes** as a Short; anything else becomes a regular video.
- **Title:** the Vídeo tab's Shorts title, cut to 100 characters. **Description:** the video caption, ending in "Link no perfil", with #publi.
- **Paid promotion:** each upload is marked as including paid promotion (`paidProductPlacementDetails`), so YouTube shows its "Includes paid promotion" label.
- **Link in bio:** each post also lands on the video page (achados.fiders.com.br/video/). Put that address in the channel's description or links.
- **Sample data:** while the hub runs on sample products (Shopee not connected), YouTube uploads are only simulated, because they would be public.
- **Limit:** the project's default quota allows about 100 uploads a day; the hub posts far fewer.

## Setting up the Google Cloud project

1. **Channel:** sign in to YouTube with the account that owns the channel. Create the channel if the account has none.
2. **Project:** at <https://console.cloud.google.com/>, create a project (for example "FID Achadinhos Hub").
3. **API:** in **APIs & Services → Library**, enable **YouTube Data API v3**.
4. **Consent screen:** in **Google Auth Platform** (OAuth consent screen):
   - **Branding:** app name "FID Achadinhos Hub", your support email, and the home page, privacy and terms links: `https://achados.fiders.com.br/`, `/privacidade/`, `/termos/`.
   - **Audience:** External. Then click **Publish app** so the status is **In production**. In "Testing", Google ends the login after 7 days.
   - Google won't verify the app for this personal use; at login you'll see "Google hasn't verified this app". Click **Advanced → Go to FID Achadinhos Hub**.
5. **OAuth client:** in **Clients**, create one of type **Web application**, with the authorized redirect URI `https://hub.fiders.com.br/api/youtube/callback`. Note the **client ID** and **client secret**.
6. **Keys on the server:** run the command below. It restarts the app.
7. **Connect:** in Ajustes → Integrações → YouTube, click **Conectar YouTube**, pick the channel's account, and allow both permissions (upload videos, see your channel). Ajustes then shows the channel's name.

## Putting the keys on the server

The command asks for each value without showing it on screen. Press Enter to skip one, and it restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in YOUTUBE_CLIENT_ID YOUTUBE_CLIENT_SECRET; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

## Safety

- **Tokens stay server-side:** they're stored in the hub's database and never shown by the API.
- **Login protection:** the sign-in uses a one-time state value, so a forged callback can't connect someone else's channel.
- **Expired login:** if Google refuses to renew the login (access removed, password change, or a consent screen left in Testing), the hub disconnects YouTube and Ajustes asks you to connect again.
