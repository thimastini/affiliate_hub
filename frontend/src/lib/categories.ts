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
    keywords: r.kw.split(",").map((k) => k.trim()).filter(Boolean),
    mood: r.mood,
  }));
