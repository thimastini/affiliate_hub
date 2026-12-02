import { parseUTC } from "./format";
import type { Draft, Job } from "../api/client";

export type Pool = "free" | "paid";

/** While no free model can answer, regenerate uses paid; the person's own choice comes back after. */
export function regenPool(selected: Pool, freeAvailable: boolean): Pool {
  return freeAvailable ? selected : "paid";
}

/**
 * When to ask the server again: only while free models are cooling down, just after they return (5 s..15 min).
 * Otherwise the status reloads with the page and after AI actions; every poll costs database reads.
 */
export function nextStatusPoll(freeAvailable: boolean, availableAt: string | null, now = Date.now()): number | false {
  if (freeAvailable || !availableAt) return false;
  const wait = parseUTC(availableAt).getTime() - now + 1_000;
  return Math.min(900_000, Math.max(5_000, wait));
}

/** The jobs list is read from the server's memory; ask again only while something runs. */
export function jobsPoll(jobs: Job[] | undefined): number | false {
  return jobs?.some((j) => j.last_run?.status === "running") ? 10_000 : false;
}

// build_drafts saves drafts before asking the AI; their text arrives within minutes or the job gave up.
const WRITING_FOR_MS = 15 * 60_000;

/** A draft still waiting for its first AI text (not the default text shown meanwhile). */
export function writingCopy(d: Pick<Draft, "has_content" | "created_at">, now = Date.now()): boolean {
  return !d.has_content && now - parseUTC(d.created_at).getTime() < WRITING_FOR_MS;
}

/** The drafts list asks again only while some draft's text is being written. */
export function draftsPoll(drafts: Pick<Draft, "has_content" | "created_at">[] | undefined, now = Date.now()): number | false {
  return drafts?.some((d) => writingCopy(d, now)) ? 5_000 : false;
}
