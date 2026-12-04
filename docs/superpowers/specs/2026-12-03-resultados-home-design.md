# Resultados as the home page — design

## Why

Resultados (`/`) is the first page a person sees after signing in. Today it only shows commission totals, so a
new account sees an empty page and an active account sees money but not what needs doing. It should answer two
questions at a glance: "what do I do now?" and "is this paying off?".

## Goals

1. **A "Hoje" strip at the top** with the things that are waiting on the person:
   - drafts to review and drafts that failed to publish (links to Rascunhos);
   - routines that failed (links to Rotinas);
   - the next scheduled post ("Próximo post às 12:00");
   - test mode, when it is on, with a link to Ajustes › Publicação.
   For an account that isn't set up yet, the strip shows the setup steps in order: Shopee keys, a Telegram channel,
   then real posting. Finished steps are ticked.
2. **Confirmed vs pending commission.** An order counts as confirmed when its status is `completed`. Any other
   status that isn't cancelled (`CANCELLED` in `services/earnings.py`) counts as "a confirmar".
3. **Posts in the period, R$ per post, and change vs the previous period** ("+18% vs 30 dias antes"). The previous
   period is the same number of days just before `start`. When the previous total is 0, no comparison is shown.
4. **Link-page clicks on "Posts que mais renderam"**, from `bio.clicks`. Only the link page's owner has clicks,
   so the column only appears when the data has them.

## Non-goals

- Best posting days and hours: this needs months of data first.
- Turning real posting on from the home page. That switch sends real posts, so it stays in Ajustes.
- A new visual style. The page keeps the hub's existing components (`Panel`, `Stat`, `Ranking`, `SetupSteps`).

## Approaches

- **Chosen: grow the two endpoints the page already uses.** `/api/overview` gains the period figures (goals 2–4).
  `/api/counts` gains `next_post_at`. The strip reuses queries the browser already loads (nav counts, jobs,
  settings).
- Rejected: **a new `/api/home`**. It would repeat `/counts`, and it would mix the period figures with today's
  data, so switching 7/30/90 would reload both.
- Rejected: **computing it in the browser.** That needs every conversion and post sent to the client, which gets
  slow over 90 days.

## The how

- `earnings(...)` adds:
  - `confirmed` and `pending`, which together equal `total`;
  - `posts`, the posts published between `start` and `end`;
  - `previous_total`, the same sum for the previous period.
  Each top post gains `clicks` when `bio.clicks` has a count for its number.
- `/api/counts` adds `next_post_at`: the earliest `scheduled_for` among approved drafts, or `null`.
- The page shows `R$ por post` only when `posts > 0`.

Layout:

```
Resultados                              [7 dias | 30 dias | 90 dias]
┌ Hoje ─────────────────────────────────────────────────────────┐
│ 5 rascunhos para revisar      Próximo post às 12:00            │
│ Modo de teste: os posts só são simulados   [Abrir Publicação]  │
└────────────────────────────────────────────────────────────────┘
R$ 84,20 em 30 dias          +18% vs 30 dias antes
R$ 31,50 confirmado          R$ 52,70 a confirmar
23 pedidos    41 posts    R$ 2,05 por post
[gráfico por dia]
Posts que mais renderam (+ cliques)    Produtos que mais renderam
Por canal                               Por programa
```

When nothing is waiting and setup is done, the strip shows only the next post. If there is no next post either,
the strip is hidden.

## Left to the builder

- The exact copy of each line in the strip, in the tone of the existing pages.
- Where the comparison sits next to the total.
- Whether the setup steps reuse `SetupSteps` as is or a compact version of it.
