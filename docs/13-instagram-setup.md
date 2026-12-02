---
title: Instagram setup (our own Meta app)
description: How the hub posts to Instagram through our own Meta app with Instagram Login, what it posts, and how to set the app up without App Review.
tags: [instagram, meta, api, setup]
last_verified: 2026-12-02
confidence: medium
sources:
  - https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login (login, 60-day tokens, renewal)
  - https://developers.facebook.com/documentation/instagram-platform/content-publishing (containers, Reels, carousels, status, publish)
  - https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media (JPEG only, 8 MB, Reels specs, public URLs)
  - https://developers.facebook.com/docs/instagram-platform/app-review (Standard Access: no review for accounts with a role on the app)
---

# Instagram setup

The hub talks to Instagram through our own Meta app, using "Instagram API with Instagram Login". A Meta app in development mode (Standard Access) may publish to accounts that have a role on the app, with no App Review. Unlike TikTok, posts go out **public**.

## What gets posted

| The draft has | Instagram gets |
|---|---|
| A video of yours (MP4 or MOV) | A Reel, also shown in the feed |
| Two or more photos of yours (JPEG) | A carousel (up to 20) |
| One photo of yours (JPEG) | A photo post |
| Neither | The product photo |

- **Caption:** the Social tab's Instagram caption, ending in "Link na bio". It's cut at Instagram's 2,200 characters.
- **Link in bio:** each post also lands on the link page (achados.fiders.com.br), where the caption sends people.
- **Formats:** Instagram only takes JPEG photos and MP4/MOV videos. PNG and WebP photos and WebM videos are left out of Instagram, while other channels still use them.
- **Public URLs:** Meta downloads the files from a public address, so the hub copies your uploads to `achados.fiders.com.br/m/` under random names and deletes them after two days.
- **Sample data:** while the hub runs on sample products (Shopee not connected), Instagram posts are only simulated, because they would be public.
- **Limit:** Instagram allows 50 to 100 API posts a day per account; the hub posts far fewer.

## Setting up the Meta app

1. **Professional account:** in the Instagram app, switch the account to **Professional** (Creator or Business) if it isn't already. Keep it **public**: Meta's test accounts must be public.
2. **Create the app:** at <https://developers.facebook.com/apps/>, create an app with the use case **"Manage messaging & content on Instagram"**.
3. **Permissions:** in the use case, keep `instagram_business_basic` and add `instagram_business_content_publish`.
4. **Instagram login:** under **API setup with Instagram login** → **Set up Instagram business login**:
   - **Redirect URL:** `https://hub.fiders.com.br/api/instagram/callback`.
   - **Keys:** note the **Instagram app ID** and **Instagram app secret** shown there. They differ from the Meta app ID at the top of the page.
5. **Tester role:** in **App roles → Roles**, add your Instagram account as an **Instagram Tester**. Then accept the invite in Instagram: Settings → Website permissions → Apps and websites → Tester invites.
6. **Keys on the server:** run the command below. It restarts the app.
7. **Connect:** in Ajustes → Integrações → Instagram, click **Conectar Instagram** and sign in. The hub renews the login (60 days) whenever it's used and at least a day old.

## Putting the keys on the server

The command asks for each value without showing it on screen. Press Enter to skip one, and it restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in INSTAGRAM_APP_ID INSTAGRAM_APP_SECRET; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

## Safety

- **Tokens stay server-side:** the token is stored in the hub's database and never shown by the API.
- **Login protection:** the sign-in uses a one-time state value, so a forged callback can't connect someone else's account.
- **Renewal:** if a renewal fails, the hub keeps using the current token and tries again next time. A token unused for 60 days expires, and you connect again.
