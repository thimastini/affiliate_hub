import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Category, ShopeeCategory } from "../api/client";
import { addableCategories, categoriesPayload, newRow, rowSummary, toRows } from "../lib/categories";
import { CategoriesEditor } from "./CategoriesEditor";

const all: ShopeeCategory[] = [
  { id: "100630", name: "Beleza", gone: false, children: [], top: [] },
  { id: "100636", name: "Casa e Decoração", gone: false,
    children: [{ id: "100709", name: "Banheiro" }, { id: "100711", name: "Decoração" }, { id: "100712", name: "Cozinha" }], top: ["100712", "100709"] },
  { id: "100631", name: "Pets", gone: false, children: [], top: [] },
  { id: "100999", name: "Antiga", gone: true, children: [], top: [] },
];
const casa: Category = {
  id: "100636", name: "Casa e Decoração", gone: false, enabled: true, subcategories: [], keywords: [], mood: "lofi",
};

describe("CategoriesEditor", () => {
  it("adds only categories not yet chosen", () => {
    expect(addableCategories([casa], all).map((c) => c.id)).toEqual(["100630", "100631"]); // gone ones can't be added
  });

  it("saves subcategories, keywords, music and on/off", () => {
    const [row] = toRows([casa]);
    const edited = { ...row, enabled: false, subs: ["100709"], kw: " organizador, , porta temperos ", mood: "pop" };
    expect(categoriesPayload([edited])).toEqual([
      { id: "100636", enabled: false, subcategories: ["100709"], keywords: ["organizador", "porta temperos"], mood: "pop" },
    ]);
  });

  it("starts a new category with its top subcategories ticked", () => {
    const row = newRow(all[1]);
    expect(row.subs).toEqual(["100712", "100709"]);
    expect(row.subNames).toMatchObject({ "100712": "Cozinha", "100709": "Banheiro" });
    expect(newRow(all[0]).subs).toEqual([]); // no top list: the whole category
  });

  it("sums up a closed category in plain words", () => {
    const moods = [{ value: "lofi", label: "Lo-fi" }];
    const [row] = toRows([casa]);
    expect(rowSummary(row, moods)).toBe("Todas as subcategorias, sem palavras-chave, música Lo-fi");
    const narrowed = { ...newRow(all[1]), subs: ["100712", "100709", "100711"], kw: "pote, toalha", mood: undefined };
    expect(rowSummary(narrowed, moods)).toBe("Cozinha, Banheiro e mais 1, 2 palavras-chave, música padrão");
    const unnamed = { ...row, subs: ["100712", "999"], subNames: { "100712": "Cozinha" } };
    expect(rowSummary(unnamed, moods)).toBe("2 subcategorias, sem palavras-chave, música Lo-fi"); // never a bare id
  });

  it('shows "não existe mais na Shopee" for a gone category', () => {
    const gone: Category = { ...casa, id: "100999", name: "Antiga", gone: true };
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <CategoriesEditor initial={[casa, gone]} all={all} moods={[{ value: "lofi", label: "Lo-fi" }]} />
      </QueryClientProvider>,
    );
    expect(html).toContain("não existe mais na Shopee");
    expect(html.match(/não existe mais na Shopee/g)).toHaveLength(1);
  });
});
