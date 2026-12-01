const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const nbsp = /\u00a0/g;

export function formatBRL(value: number | string | null | undefined): string {
  return brl.format(Number(value ?? 0)).replace(nbsp, " ");
}

export function splitBRL(value: number | string | null | undefined): { whole: string; cents: string } {
  const [whole, cents] = formatBRL(value).replace("R$ ", "").split(",");
  return { whole, cents };
}

const dateSP = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "America/Sao_Paulo",
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

/** API timestamps are UTC; some come without an offset. */
export function parseUTC(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`);
}

export function formatDateSP(iso: string | null | undefined): string {
  if (!iso) return "—";
  return dateSP.format(parseUTC(iso)).replace(",", "");
}

export function formatPercent(rate: number | string | null | undefined): string {
  if (rate === null || rate === undefined) return "—";
  return `${(Number(rate) * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

export function formatDay(isoDay: string): string {
  const [, m, d] = isoDay.split("-");
  return `${d}/${m}`;
}
