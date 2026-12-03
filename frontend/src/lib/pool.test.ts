import { describe, expect, it } from "vitest";
import { draftsPoll, jobsPoll, nextStatusPoll, regenPool, writingCopy } from "./pool";

describe("regenPool", () => {
  it("keeps the person's choice while free models are available", () => {
    expect(regenPool("free", true)).toBe("free");
    expect(regenPool("paid", true)).toBe("paid");
  });
  it("is fixed on paid while no free model is available", () => {
    expect(regenPool("free", false)).toBe("paid");
  });
});

describe("nextStatusPoll", () => {
  const now = Date.parse("2026-12-01T15:00:00Z");
  it("checks again just after the free models come back", () => {
    expect(nextStatusPoll(false, "2026-12-01T15:00:20Z", now)).toBe(21_000);
  });
  it("never polls faster than every 5 s or slower than every 15 min", () => {
    expect(nextStatusPoll(false, "2026-12-01T15:00:00Z", now)).toBe(5_000);
    expect(nextStatusPoll(false, "2026-12-01T18:00:00Z", now)).toBe(900_000);
  });
  it("doesn't poll when free models are fine or have no known return time", () => {
    expect(nextStatusPoll(true, null, now)).toBe(false);
    expect(nextStatusPoll(false, null, now)).toBe(false);
  });
});

describe("jobsPoll", () => {
  const job = (status: "running" | "success" | null) => ({
    name: "ingest_offers", cron: "0 8 * * *", next_run: null,
    last_run: status && { id: "r1", job_name: "ingest_offers", status, message: null, started_at: "2026-12-01T15:00:00Z", finished_at: null, changes: 0 },
  });
  it("polls every 10 s while a job is running", () => {
    expect(jobsPoll([job("success"), job("running")])).toBe(10_000);
  });
  it("polling stops when no job is running", () => {
    expect(jobsPoll([job("success"), job(null)])).toBe(false);
    expect(jobsPoll(undefined)).toBe(false);
  });
});

describe("copy being written", () => {
  const now = Date.parse("2026-12-02T15:00:00Z");
  const draft = (has_content: boolean, minutesAgo: number, status = "pending") => ({
    has_content,
    status,
    created_at: new Date(now - minutesAgo * 60_000).toISOString().replace("Z", ""),
  });

  it("counts a new draft with no AI text yet as being written", () => {
    expect(writingCopy(draft(false, 1), now)).toBe(true);
  });
  it("stops counting it after 15 minutes: the job gave up or died", () => {
    expect(writingCopy(draft(false, 16), now)).toBe(false);
  });
  it("never counts a draft that has its text", () => {
    expect(writingCopy(draft(true, 1), now)).toBe(false);
  });
  it("polls the list only while some draft is being written", () => {
    expect(draftsPoll([draft(true, 1), draft(false, 2)], now)).toBe(5_000);
    expect(draftsPoll([draft(true, 1), draft(false, 20)], now)).toBe(false);
    expect(draftsPoll(undefined, now)).toBe(false);
  });
});
