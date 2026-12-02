import { parseUTC } from "./format";
import type { Job } from "../api/client";

export type Pool = "free" | "paid";

/** While no free model can answer, regenerate uses paid; the person's own choice comes back after. */
export function regenPool(selected: Pool, freeAvailable: boolean): Pool {
  return freeAvailable ? selected : "paid";
}

/** When to ask the server again: just after free models return, within 5 s..60 s. */
export function nextStatusPoll(freeAvailable: boolean, availableAt: string | null, now = Date.now()): number {
  if (freeAvailable || !availableAt) return 60_000;
  const wait = parseUTC(availableAt).getTime() - now + 1_000;
  return Math.min(60_000, Math.max(5_000, wait));
}

/** The jobs list is read from the server's memory; ask again only while something runs. */
export function jobsPoll(jobs: Job[] | undefined): number | false {
  return jobs?.some((j) => j.last_run?.status === "running") ? 10_000 : false;
}
