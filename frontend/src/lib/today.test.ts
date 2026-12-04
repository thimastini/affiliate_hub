import { describe, expect, it } from "vitest";
import { formatNextPost, todayItems } from "./today";

const none = { drafts_pending: 0, drafts_failed: 0, products: 0, posts_today: 0, next_post_at: null };
const ready = {
  shopee: "configured", telegram: "configured", pinterest: "missing", publish_live: true, on: { shopee: true, telegram: true },
} as const;
const now = new Date("2026-12-03T13:00:00Z"); // 10:00 in São Paulo

describe("todayItems", () => {
  it("lists nothing when nothing waits and nothing is scheduled", () => {
    expect(todayItems(none, 0, ready, now)).toEqual({ setup: null, items: [] });
  });
  it("lists drafts to review, failures and routines in that order", () => {
    const { items } = todayItems({ ...none, drafts_pending: 5, drafts_failed: 1 }, 2, ready, now);
    expect(items.map((i) => [i.key, i.text, i.to, i.tone])).toEqual([
      ["review", "5 rascunhos para revisar", "/rascunhos", "todo"],
      ["failed", "1 rascunho falhou ao publicar", "/rascunhos", "fail"],
      ["jobs", "2 rotinas falharam", "/rotinas", "fail"],
    ]);
  });
  it("uses the singular and plural", () => {
    const { items } = todayItems({ ...none, drafts_pending: 1, drafts_failed: 2 }, 1, ready, now);
    expect(items.map((i) => i.text)).toEqual(["1 rascunho para revisar", "2 rascunhos falharam ao publicar", "1 rotina falhou"]);
  });
  it("shows the next post", () => {
    const { items } = todayItems({ ...none, next_post_at: "2026-12-03T15:00:00Z" }, 0, ready, now);
    expect(items).toEqual([{ key: "next", text: "Próximo post hoje às 12:00", to: "/rascunhos", tone: "quiet" }]);
  });
  it("warns about test mode once setup is done", () => {
    const { setup, items } = todayItems(none, 0, { ...ready, publish_live: false }, now);
    expect(setup).toBeNull();
    expect(items).toEqual([
      { key: "test", text: "Modo de teste: os posts aprovados só são simulados", to: "/ajustes/publicacao", tone: "warn" },
    ]);
  });
  it("shows setup steps while Shopee or Telegram is missing, with no test-mode line", () => {
    expect(todayItems(none, 0, { ...ready, telegram: "missing", publish_live: false }, now)).toEqual({
      setup: [
        { key: "shopee", done: true },
        { key: "telegram", done: false },
        { key: "live", done: false },
      ],
      items: [],
    });
    expect(todayItems(none, 0, { ...ready, shopee: "fixture" }, now).setup?.[0]).toEqual({ key: "shopee", done: false });
  });
  it("keeps a step open while its integration is switched off, even when set up", () => {
    const { setup } = todayItems(none, 0, { ...ready, on: { shopee: false, telegram: true } }, now);
    expect(setup?.map((s) => s.done)).toEqual([false, true, true]);
  });
  it("shows no setup before the settings load", () => {
    expect(todayItems(none, 0, undefined, now).setup).toBeNull();
  });
});

describe("formatNextPost", () => {
  it("says today, tomorrow, or the date, in São Paulo time", () => {
    expect(formatNextPost("2026-12-03T15:00:00Z", now)).toBe("hoje às 12:00");
    expect(formatNextPost("2026-12-04T12:00:00Z", now)).toBe("amanhã às 09:00");
    expect(formatNextPost("2026-12-05T12:00:00Z", now)).toBe("dia 05/12 às 09:00");
    expect(formatNextPost("2026-12-04T02:30:00Z", now)).toBe("hoje às 23:30"); // still the 3rd in São Paulo
  });
  it("says a post whose time has passed goes out shortly, not at an hour already gone", () => {
    expect(formatNextPost("2026-12-03T10:00:00Z", now)).toBe("em instantes");
    expect(formatNextPost("2026-12-02T12:00:00Z", now)).toBe("em instantes");
    expect(formatNextPost("2026-12-03T13:00:00Z", now)).toBe("em instantes");
  });
  it("reads timestamps without an offset as UTC", () => {
    expect(formatNextPost("2026-12-03T15:00:00", now)).toBe("hoje às 12:00");
  });
});
