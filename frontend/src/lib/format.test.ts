import { describe, expect, it } from "vitest";
import { formatBRL, formatDateSP, splitBRL } from "./format";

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
