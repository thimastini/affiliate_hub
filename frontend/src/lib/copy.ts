/** Brazilian money input ("1.234,50", "R$ 15") -> number. undefined = empty (clear), null = invalid. */
export function parsePrice(input: string): number | null | undefined {
  const raw = input.replace(/R\$/i, "").trim();
  if (!raw) return undefined;
  if (!/^\d{1,3}(\.\d{3})*(,\d{1,2})?$|^\d+(,\d{1,2})?$/.test(raw)) return null;
  const value = Number(raw.replace(/\./g, "").replace(",", "."));
  return value > 0 ? Math.round(value * 100) / 100 : null;
}

export function isHttpsUrl(value: string): boolean {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}
