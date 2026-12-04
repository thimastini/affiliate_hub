import type { NavCounts, SettingsData } from "../api/client";
import { parseUTC } from "./format";

/** One line of the "Hoje" strip; tone matches the sidebar badges (todo: waiting on the person, fail: broke). */
export interface TodayItem {
  key: string;
  text: string;
  to: string;
  tone: "todo" | "fail" | "warn" | "quiet";
}

export interface SetupStep {
  key: "shopee" | "telegram" | "live";
  done: boolean;
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

const daySP = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" }); // YYYY-MM-DD
const timeSP = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
const dateSP = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit" });

/** "hoje às 12:00", "amanhã às 09:00", or "dia 05/12 às 09:00", in São Paulo time; "em instantes" once due. */
export function formatNextPost(iso: string, now: Date): string {
  const when = parseUTC(iso);
  if (when <= now) return "em instantes"; // due: the next publishing run sends it
  const day = daySP.format(when);
  const at = `às ${timeSP.format(when)}`;
  if (day === daySP.format(now)) return `hoje ${at}`;
  if (day === daySP.format(new Date(now.getTime() + 86_400_000))) return `amanhã ${at}`;
  return `dia ${dateSP.format(when)} ${at}`;
}

/** What waits on the person today. setup is non-null while Shopee or Telegram isn't set up and on; then it lists all three steps. */
export function todayItems(
  c: NavCounts | undefined,
  failedJobs: number,
  connectors: SettingsData["connectors"] | undefined,
  now = new Date(),
): { setup: SetupStep[] | null; items: TodayItem[] } {
  const items: TodayItem[] = [];
  if (c?.drafts_pending) {
    items.push({ key: "review", text: `${count(c.drafts_pending, "rascunho", "rascunhos")} para revisar`, to: "/rascunhos", tone: "todo" });
  }
  if (c?.drafts_failed) {
    const text = count(c.drafts_failed, "rascunho falhou", "rascunhos falharam");
    items.push({ key: "failed", text: `${text} ao publicar`, to: "/rascunhos", tone: "fail" });
  }
  if (failedJobs) {
    items.push({ key: "jobs", text: count(failedJobs, "rotina falhou", "rotinas falharam"), to: "/rotinas", tone: "fail" });
  }
  if (c?.next_post_at) {
    items.push({ key: "next", text: `Próximo post ${formatNextPost(c.next_post_at, now)}`, to: "/rascunhos", tone: "quiet" });
  }
  const shopee = connectors?.shopee === "configured" && connectors.on.shopee;
  const telegram = connectors?.telegram === "configured" && connectors.on.telegram;
  const setUp = !connectors || (shopee && telegram);
  const setup: SetupStep[] | null = setUp
    ? null
    : [
        { key: "shopee", done: shopee },
        { key: "telegram", done: telegram },
        { key: "live", done: connectors.publish_live },
      ];
  if (connectors && setUp && !connectors.publish_live) {
    items.push({ key: "test", text: "Modo de teste: os posts aprovados só são simulados", to: "/ajustes/publicacao", tone: "warn" });
  }
  return { setup, items };
}
