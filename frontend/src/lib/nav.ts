import type { NavCounts } from "../api/client";

/** todo: waiting on the person; fail: something broke there; quiet: just how many there are. */
export interface NavBadge {
  n: number;
  tone: "todo" | "fail" | "quiet";
  label: string;
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** The sidebar's badges by route. A filled badge asks for something; products and posts only get a quiet number. */
export function navBadges(c: NavCounts | undefined, failedJobs: number): Record<string, NavBadge> {
  const out: Record<string, NavBadge> = {};
  if (failedJobs) {
    out["/rotinas"] = { n: failedJobs, tone: "fail", label: `${count(failedJobs, "rotina falhou", "rotinas falharam")} na última execução` };
  }
  if (!c) return out;
  const drafts = c.drafts_pending + c.drafts_failed;
  if (drafts) {
    const parts = [
      c.drafts_pending && `${c.drafts_pending} para revisar`,
      c.drafts_failed && `${count(c.drafts_failed, "falhou", "falharam")} ao publicar`,
    ].filter(Boolean);
    out["/rascunhos"] = { n: drafts, tone: c.drafts_failed ? "fail" : "todo", label: parts.join(" e ") };
  }
  if (c.products) out["/produtos"] = { n: c.products, tone: "quiet", label: count(c.products, "produto na lista", "produtos na lista") };
  if (c.posts_today) out["/publicados"] = { n: c.posts_today, tone: "quiet", label: count(c.posts_today, "publicado hoje", "publicados hoje") };
  return out;
}
