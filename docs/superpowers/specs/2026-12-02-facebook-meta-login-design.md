# Facebook publishing with one Meta login — design (short)

**Why:** cross-post approved drafts to Facebook (Reels first) as in the channel plan (docs/04-other-channels.md), with
each person (owner, wife, brother) posting to their own Facebook Page.

**Decided with the user (2026-12-02):**
- One Meta login for Instagram and Facebook: one button, "Conectar Instagram e Facebook". Each person picks their
  Instagram account and their Facebook Page in Meta's window.
- After the login the hub checks what it actually got, per channel, and each tab says it plainly:
  ready / not picked in the login / picked but without permission to post. A toast right after the login lists what
  connected and what is missing. "Conectar de novo" runs the same login to add what was missing.
- Instagram and Facebook keep separate tabs, switches and "O que publicar" pickers; only the login is shared.
  "Desconectar" drops both; the per-channel switch stops just one.

**Approaches considered:** a separate Facebook login next to Instagram's (independent, but two Meta login
configurations and two steps per person) vs one shared login (picked: one step and one approval; nobody has
connected Instagram yet, so no one has to reconnect).

**How (builder's calls):**
- Meta keys become `META_APP_ID`, `META_APP_SECRET`, `META_CONFIG_ID` (were `INSTAGRAM_*`; never set on the server,
  so renaming is free). Redirect: `/api/meta/callback`.
- Login configuration permissions: `instagram_basic`, `instagram_content_publish`, `pages_show_list`,
  `pages_read_engagement`, `pages_manage_posts`.
- After the code exchange: `debug_token` gives `granular_scopes` (a permission's `target_ids` list the assets it
  covers; no list means all), `/me/assigned_instagram_accounts` gives the Instagram account, `/me/accounts` gives the
  Page and its Page token (fallback: the `target_ids` of `pages_manage_posts`, read one by one).
- Facebook formats: Reel (video), photo post, text post with the tracked link. Text: the Social caption with the
  tracked link (Facebook posts may carry links).
- Reels: `POST /{page}/video_reels` start → upload by `file_url` (the public copy, as for Instagram) → finish with
  `video_state=PUBLISHED`. Meta allows 30 API Reels per Page per 24 h.
- Posts are public, so sample data stays out (the same guard as Instagram).

**Not in scope:** Facebook groups or personal profiles (the API can't post there), Stories, multi-photo albums.
**Unverified until live:** the exact Page-token route for Login for Business tokens; the server has no Meta keys yet.
