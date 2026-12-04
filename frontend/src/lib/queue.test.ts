import { describe, expect, it } from "vitest";
import { draftHref, linkedDraft, queueIndex } from "./queue";

describe("queueIndex", () => {
  it("opens the first item when nothing was chosen", () => {
    expect(queueIndex(["a", "b"], null)).toBe(0);
  });
  it("follows the chosen item when the list reorders", () => {
    expect(queueIndex(["c", "a", "b"], { id: "b", index: 1 })).toBe(2);
  });
  it("moves to the next item when the chosen one leaves (approved or rejected)", () => {
    expect(queueIndex(["a", "c", "d"], { id: "b", index: 1 })).toBe(1);
  });
  it("falls back to the last item when the chosen one was last", () => {
    expect(queueIndex(["a", "b"], { id: "c", index: 2 })).toBe(1);
  });
  it("is -1 for an empty list", () => {
    expect(queueIndex([], { id: "a", index: 0 })).toBe(-1);
  });
});

describe("draft links", () => {
  it("point at the draft's own tab and come back out of the address", () => {
    const href = draftHref({ id: "d1", status: "approved" });
    expect(href.startsWith("/rascunhos?")).toBe(true);
    expect(linkedDraft(new URLSearchParams(href.split("?")[1]))).toEqual({ id: "d1", status: "approved" });
  });
  it("ignore an address without a draft or with an unknown tab", () => {
    expect(linkedDraft(new URLSearchParams(""))).toBeNull();
    expect(linkedDraft(new URLSearchParams("status=nope&draft=d1"))).toBeNull();
  });
});
