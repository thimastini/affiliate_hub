import type { Category, CategoryIn, ShopeeCategory } from "../api/client";

export type CategoryRow = {
  id: string;
  name: string;
  gone: boolean;
  enabled: boolean;
  subs: string[];
  subNames: Record<string, string>;
  kw: string;
  mood?: string;
};

export const toRows = (cats: Category[]): CategoryRow[] =>
  cats.map((c) => ({
    id: c.id,
    name: c.name,
    gone: c.gone,
    enabled: c.enabled,
    subs: c.subcategories.map((s) => s.id),
    subNames: Object.fromEntries(c.subcategories.map((s) => [s.id, s.name])),
    kw: c.keywords.join(", "),
    mood: c.mood,
  }));

/** Shopee's live top-level categories the person hasn't chosen yet. */
export const addableCategories = (chosen: { id: string }[], all: ShopeeCategory[]) =>
  all.filter((c) => !c.gone && !chosen.some((r) => r.id === c.id));

export const categoriesPayload = (rows: CategoryRow[]): CategoryIn[] =>
  rows.map((r) => ({
    id: r.id,
    enabled: r.enabled,
    subcategories: r.subs,
    keywords: keywords(r.kw),
    mood: r.mood,
  }));

/** A category just added: its top subcategories ticked (none known: the whole category). */
export const newRow = (c: ShopeeCategory): CategoryRow => {
  const top = c.top.filter((id) => c.children.some((s) => s.id === id));
  return {
    id: c.id,
    name: c.name,
    gone: false,
    enabled: true,
    subs: top,
    subNames: Object.fromEntries(c.children.map((s) => [s.id, s.name])),
    kw: "",
  };
};

const keywords = (kw: string) => kw.split(",").map((k) => k.trim()).filter(Boolean);

/** A closed category in one line: subcategories, keywords, music. */
export function rowSummary(row: CategoryRow, moods: { value: string; label: string }[]): string {
  const names = row.subs.map((id) => row.subNames[id]);
  const subs =
    names.length === 0
      ? "Todas as subcategorias"
      : names.some((n) => !n) // not named yet (the weekly refresh names them): a count, never a bare id
        ? `${names.length} subcategorias`
        : names.length <= 2
        ? names.join(" e ")
        : `${names.slice(0, 2).join(", ")} e mais ${names.length - 2}`;
  const n = keywords(row.kw).length;
  const kw = n === 0 ? "sem palavras-chave" : n === 1 ? "1 palavra-chave" : `${n} palavras-chave`;
  const mood = moods.find((m) => m.value === row.mood)?.label;
  return `${subs}, ${kw}, música ${mood ?? "padrão"}`;
}
