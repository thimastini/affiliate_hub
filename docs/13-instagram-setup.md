---
title: Instagram and Facebook setup (our own Meta app, one login)
description: How the hub posts to Instagram and to a Facebook Page through our own Meta app with one login, what it posts, and how to set the app up without App Review.
tags: [instagram, facebook, reels, meta, api, setup]
last_verified: 2026-12-02
confidence: medium
sources:
  - https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started (configuration, login dialog, code exchange, assigned_instagram_accounts)
  - https://developers.facebook.com/documentation/facebook-login/facebook-login-for-business (system-user tokens never expire by default)
  - https://developers.facebook.com/documentation/instagram-platform/content-publishing (containers, Reels, carousels, status, publish)
  - https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media (JPEG only, 8 MB, Reels specs, public URLs)
  - https://developers.facebook.com/docs/instagram-platform/app-review (Standard Access: no review for accounts with a role on the app)
  - https://developers.facebook.com/docs/video-api/guides/reels-publishing (Page Reels: start, upload by file_url, finish; Pages only; 30 a day)
  - https://developers.facebook.com/docs/graph-api/reference/debug_token/ (granular_scopes and target_ids)
---

# Instagram and Facebook setup

**One login for both (since 2026-12-02):** each person clicks **Conectar Instagram e Facebook** once and, in Meta's window, picks their Instagram account and their Facebook Page. After the login the hub checks what it got for each channel (the account or Page, and the permission to post on it), and the Instagram and Facebook tabs each say what is ready or missing: not picked in the login, or picked without permission to post. Each channel keeps its own on/off switch and "O que publicar".

The hub talks to Instagram through our own Meta app, using "Instagram API with Unified Login": Facebook Login for Business with a login configuration made in the App Dashboard. New Meta apps can't use the older "Instagram Login" setup. A Meta app in development mode (Standard Access) may publish to accounts that have a role on the app, with no App Review. Unlike TikTok, posts go out **public**.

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

## What gets posted on Facebook

Facebook only takes Reels and posts from a **Page**, not a personal profile.

| The format chosen | The Page gets |
|---|---|
| Video (MP4 or MOV) | A Reel |
| Photo (yours or the product's) | A photo post |
| "Só texto com link" | A text post with the tracked link |

- **Caption:** the Social tab's caption with the tracked link (Facebook posts may carry links), then the hashtags.
- **Limit:** Meta allows 30 API Reels per Page per 24 hours.
- **Sample data:** simulated, as for Instagram.

## Setting up the Meta app

1. **Professional account:** in the Instagram app, switch the account to **Professional** (Creator or Business) if it isn't already. Keep it **public**.
2. **Create the app:** at <https://developers.facebook.com/apps/>, create an app with the use case **"Manage messaging & content on Instagram"**.
3. **Business portfolio:** Unified Login needs the app to belong to a business portfolio. Create one from the use case's **API setup with Unified login** page (an unverified portfolio is enough for your own account).
4. **Login configuration:** on that page, click **Create new configuration**:
   - **Token:** system-user access token that never expires.
   - **Assets:** Instagram account and Page.
   - **Permissions:** `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`.
   - **Redirect URL:** register `https://hub.fiders.com.br/api/meta/callback`.
   - Note the configuration's **ID**.
5. **Tester role:** in **App roles → Roles**, add your Instagram account as an **Instagram Tester**. Then accept the invite in Instagram: Settings → Website permissions → Apps and websites → Tester invites.
6. **Keys on the server:** the **Meta app ID** and **app secret** (App settings → Basic) and the configuration ID. Run the command below; it restarts the app.
7. **Facebook Page role:** the person connecting must be an admin of the Page, and their Facebook account needs a role on the app (App roles → Roles) while the app is in development mode.
8. **Connect:** in Ajustes → Integrações → Instagram (or Facebook), click **Conectar Instagram e Facebook**, sign in, and pick your Instagram account and your Page. The token doesn't expire; if you remove the app from the portfolio, connect again.

## Putting the keys on the server

The command asks for each value without showing it on screen. Press Enter to skip one, and it restarts the app at the end:

```powershell
ssh -t root@100.64.0.1 'f=/opt/apps/affiliate_hub/.env; [ -n "$(tail -c1 $f)" ] && echo >> $f; for k in META_APP_ID META_APP_SECRET META_CONFIG_ID; do read -rsp "$k (Enter pula): " v; echo; [ -z "$v" ] && continue; sed -i "/^$k=/d" $f; printf "%s=%s\n" "$k" "$v" >> $f; echo "  $k salvo"; done; R=$(cat /var/lib/droplets-docker-update/app-affiliate_hub-current-release); cd $R && APP_DATA_DIR=/opt/apps/affiliate_hub docker compose -p affiliate_hub -f docker-compose.yml --env-file .env up -d --force-recreate --wait >/dev/null 2>&1 && echo "App reiniciado"'
```

## Safety

- **Tokens stay server-side:** the token is stored in the hub's database and never shown by the API.
- **Login protection:** the sign-in uses a one-time state value, so a forged callback can't connect someone else's account.
- **Sharing:** the login shares only the Instagram account and Page you pick. The hub checks each one and its permission to post, and the tabs say what is missing.
