import { describe, expect, it } from "vitest";
import { formatUSD, fillDays, formatBRL, formatDateSP, formatElapsed, spLocalToISO, splitBRL } from "./format";

describe("spLocalToISO", () => {
  it("reads a datetime-local value as São Paulo time, whatever the browser timezone", () => {
    expect(spLocalToISO("2026-12-01T10:00")).toBe("2026-12-01T13:00:00.000Z");
  });
});

describe("fillDays", () => {
  it("fills every São Paulo day in the range, zero where there were no sales", () => {
    expect(fillDays("2026-11-29", "2026-12-01", [{ day: "2026-11-30", commission: 5 }])).toEqual([
      { day: "2026-11-29", commission: 0 },
      { day: "2026-11-30", commission: 5 },
      { day: "2026-12-01", commission: 0 },
    ]);
  });
});

describe("formatBRL", () => {
  it("formats reais with thousands and comma decimals", () => {
    expect(formatBRL(1234.5)).toBe("R$ 1.234,50");
  });
  it("treats null as zero", () => {
    expect(formatBRL(null)).toBe("R$ 0,00");
  });
});

describe("splitBRL", () => {
  it("splits whole reais and cents for the price tag", () => {
    expect(splitBRL(1234.5)).toEqual({ whole: "1.234", cents: "50" });
  });
});

describe("formatDateSP", () => {
  it("shows São Paulo local time", () => {
    expect(formatDateSP("2026-12-01T15:00:00Z")).toContain("01/12 12:00");
  });
  it("treats offset-less timestamps from the API as UTC", () => {
    expect(formatDateSP("2026-12-01T15:00:00")).toContain("01/12 12:00");
  });
  it("shows a dash for missing dates", () => {
    expect(formatDateSP(null)).toBe("—");
  });
});

describe("formatUSD", () => {
  it("keeps tiny AI costs readable", () => {
    expect(formatUSD(0.000123)).toBe("US$ 0,00012");
    expect(formatUSD(0.0021)).toBe("US$ 0,0021");
    expect(formatUSD(0.000001)).toBe("menos de US$ 0,00001");
  });
});

describe("formatElapsed", () => {
  it("reads like a stopwatch", () => {
    expect(formatElapsed(0)).toBe("0:00");
    expect(formatElapsed(7.4)).toBe("0:07");
    expect(formatElapsed(65)).toBe("1:05");
    expect(formatElapsed(3723)).toBe("1:02:03");
  });
});
