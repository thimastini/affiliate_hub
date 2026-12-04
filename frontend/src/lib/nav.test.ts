import { describe, expect, it } from "vitest";
import { navBadges } from "./nav";

const none = { drafts_pending: 0, drafts_failed: 0, products: 0, posts_today: 0, next_post_at: null };

describe("navBadges", () => {
  it("shows nothing when there's nothing to count", () => {
    expect(navBadges(none, 0)).toEqual({});
    expect(navBadges(undefined, 0)).toEqual({});
  });
  it("asks for review of pending drafts", () => {
    expect(navBadges({ ...none, drafts_pending: 1 }, 0)["/rascunhos"]).toEqual({ n: 1, tone: "todo", label: "1 para revisar" });
  });
  it("adds failed publications to the drafts badge and marks it as a failure", () => {
    expect(navBadges({ ...none, drafts_pending: 2, drafts_failed: 1 }, 0)["/rascunhos"]).toEqual({
      n: 3,
      tone: "fail",
      label: "2 para revisar e 1 falhou ao publicar",
    });
    expect(navBadges({ ...none, drafts_failed: 2 }, 0)["/rascunhos"]?.label).toBe("2 falharam ao publicar");
  });
  it("flags routines whose last run failed, even before the counts load", () => {
    expect(navBadges(undefined, 2)["/rotinas"]).toEqual({ n: 2, tone: "fail", label: "2 rotinas falharam na última execução" });
    expect(navBadges(none, 1)["/rotinas"]?.label).toBe("1 rotina falhou na última execução");
  });
  it("gives products and today's posts a quiet count", () => {
    const b = navBadges({ ...none, products: 24, posts_today: 1 }, 0);
    expect(b["/produtos"]).toEqual({ n: 24, tone: "quiet", label: "24 produtos na lista" });
    expect(b["/publicados"]).toEqual({ n: 1, tone: "quiet", label: "1 publicado hoje" });
  });
});
