import { describe, expect, it } from "vitest";
import { nextStatusPoll, regenPool } from "./pool";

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
  it("never polls faster than every 5 s or slower than every 60 s", () => {
    expect(nextStatusPoll(false, "2026-12-01T15:00:00Z", now)).toBe(5_000);
    expect(nextStatusPoll(false, "2026-12-01T18:00:00Z", now)).toBe(60_000);
  });
  it("polls every minute when free models are fine or have no known return time", () => {
    expect(nextStatusPoll(true, null, now)).toBe(60_000);
    expect(nextStatusPoll(false, null, now)).toBe(60_000);
  });
});
