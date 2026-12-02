/** Routine schedules in plain words. The server stores cron; the editor reads and writes these shapes, and
 * anything that doesn't fit one of them stays as raw cron ("custom"), so no schedule is ever lost. */

export const EVERY_MINUTES = [5, 10, 15, 20, 30];
export const EVERY_HOURS = [1, 2, 3, 4, 6, 8, 12];
export const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]; // 0 = Sunday, as in cron
export const DAY_NAMES = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const SHORT = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];

export type Schedule =
  | { kind: "daily"; time: string; days: number[] }
  | { kind: "minutes"; every: number; days: number[] }
  | { kind: "hours"; every: number; minute: number; days: number[] }
  | { kind: "custom"; cron: string };

const int = (s: string, max: number) => (/^\d{1,2}$/.test(s) && Number(s) <= max ? Number(s) : null);
const step = (s: string, options: number[]) => {
  const n = s === "*" ? 1 : /^\*\/\d+$/.test(s) ? Number(s.slice(2)) : null;
  return n !== null && options.includes(n) ? n : null;
};

function parseDays(field: string): number[] | null {
  if (field === "*") return ALL_DAYS;
  const days = new Set<number>();
  for (const part of field.split(",")) {
    const m = /^(\d)(?:-(\d))?$/.exec(part);
    if (!m) return null;
    const [a, b] = [Number(m[1]), Number(m[2] ?? m[1])];
    if (a > 7 || b > 7 || a > b) return null;
    for (let d = a; d <= b; d++) days.add(d % 7); // 7 is Sunday too
  }
  return [...days].sort((x, y) => x - y);
}

function daysToCron(days: number[]): string {
  if (days.length === 7) return "*";
  const parts: string[] = [];
  for (let i = 0; i < days.length; ) {
    let j = i;
    while (j + 1 < days.length && days[j + 1] === days[j] + 1) j++;
    parts.push(j - i >= 2 ? `${days[i]}-${days[j]}` : days.slice(i, j + 1).join(","));
    i = j + 1;
  }
  return parts.join(",");
}

export function fromCron(cron: string): Schedule {
  const custom: Schedule = { kind: "custom", cron };
  const f = cron.trim().split(/\s+/);
  if (f.length !== 5 || f[2] !== "*" || f[3] !== "*") return custom;
  const [m, h, , , dow] = f;
  const days = parseDays(dow);
  if (!days) return custom;
  const minute = int(m, 59);
  const hour = int(h, 23);
  if (minute !== null && hour !== null) {
    return { kind: "daily", time: `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`, days };
  }
  if (h === "*" && m.startsWith("*/")) {
    const every = step(m, EVERY_MINUTES);
    return every ? { kind: "minutes", every, days } : custom;
  }
  const every = step(h, EVERY_HOURS);
  return minute !== null && every ? { kind: "hours", every, minute, days } : custom;
}

export function toCron(s: Schedule): string {
  if (s.kind === "custom") return s.cron.trim();
  const dow = daysToCron(s.days);
  if (s.kind === "minutes") return `*/${s.every} * * * ${dow}`;
  if (s.kind === "hours") return `${s.minute} ${s.every === 1 ? "*" : `*/${s.every}`} * * ${dow}`;
  const [h, m] = s.time.split(":").map(Number);
  return `${m} ${h} * * ${dow}`;
}

function describeDays(days: number[]): string {
  if (days.length === 7) return "Todo dia";
  if (daysToCron(days) === "1-5") return "Dias úteis";
  if (daysToCron(days) === "0,6") return "Fins de semana";
  const names = days.map((d) => SHORT[d]);
  const list = names.length > 1 ? `${names.slice(0, -1).join(", ")} e ${names.at(-1)}` : names[0];
  return list.charAt(0).toUpperCase() + list.slice(1);
}

export function describeSchedule(s: Schedule): string {
  if (s.kind === "custom") return `Cron: ${s.cron}`;
  if (s.kind === "daily") return `${describeDays(s.days)} às ${s.time}`;
  const parts =
    s.kind === "minutes"
      ? [`A cada ${s.every} minutos`]
      : [s.every === 1 ? "A cada hora" : `A cada ${s.every} horas`, ...(s.minute ? [`no minuto ${s.minute}`] : [])];
  if (s.days.length < 7) parts.push(describeDays(s.days).toLowerCase());
  return parts.join(", ");
}
