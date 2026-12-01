import { describe, expect, it } from "vitest";
import { isHttpsUrl, parsePrice } from "./copy";

describe("parsePrice", () => {
  it("reads Brazilian money input", () => {
    expect(parsePrice("29,90")).toBe(29.9);
    expect(parsePrice("1.234,50")).toBe(1234.5);
    expect(parsePrice("R$ 15")).toBe(15);
  });
  it("rejects garbage, zero and negatives", () => {
    expect(parsePrice("abc")).toBeNull();
    expect(parsePrice("0")).toBeNull();
    expect(parsePrice("-3")).toBeNull();
  });
  it("treats empty as clearing the override", () => {
    expect(parsePrice("")).toBeUndefined();
    expect(parsePrice("   ")).toBeUndefined();
  });
});

describe("isHttpsUrl", () => {
  it("accepts only https links", () => {
    expect(isHttpsUrl("https://s.shopee.com.br/abc")).toBe(true);
    expect(isHttpsUrl("http://x.com")).toBe(false);
    expect(isHttpsUrl("shopee.com.br")).toBe(false);
  });
});
