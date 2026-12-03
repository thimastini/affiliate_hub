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

/** Seconds as a stopwatch reads them: 0:07, 1:05, 1:02:03. */
export function formatElapsed(seconds: number): string {
  const s = Math.floor(seconds);
  const mmss = `${Math.floor((s % 3600) / 60)}:${String(s % 60).padStart(2, "0")}`;
  return s >= 3600 ? `${Math.floor(s / 3600)}:${mmss.padStart(5, "0")}` : mmss;
}

export function formatPercent(rate: number | string | null | undefined): string {
  if (rate === null || rate === undefined) return "—";
  return `${(Number(rate) * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

/** Brazil dropped daylight saving in 2019, so São Paulo is a fixed UTC-03:00. */
export function spLocalToISO(datetimeLocal: string): string {
  return new Date(`${datetimeLocal}:00-03:00`).toISOString();
}

/** Days without sales are zero, not missing: otherwise the chart draws lines across them.
 * start/end are São Paulo calendar days from the API; this is plain calendar arithmetic. */
export function fillDays(start: string, end: string, byDay: { day: string; commission: number | string }[]) {
  const known = new Map(byDay.map((d) => [d.day, Number(d.commission)]));
  const out: { day: string; commission: number }[] = [];
  for (let t = Date.parse(`${start}T00:00:00Z`); t <= Date.parse(`${end}T00:00:00Z`); t += 86_400_000) {
    const day = new Date(t).toISOString().slice(0, 10);
    out.push({ day, commission: known.get(day) ?? 0 });
  }
  return out;
}

export function formatDay(isoDay: string): string {
  const [, m, d] = isoDay.split("-");
  return `${d}/${m}`;
}

const usd = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "USD", maximumSignificantDigits: 2 });

/** AI costs are fractions of a cent: two significant digits ("US$ 0,00012") say more than "US$ 0,00". */
export function formatUSD(value: number): string {
  if (value < 0.00001) return "menos de US$ 0,00001";
  return usd.format(value).replace(nbsp, " ");
}
