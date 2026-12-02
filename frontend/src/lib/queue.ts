/** The item open in a review queue. The chosen item stays open while the list reorders; once it leaves
 * (approved, rejected), whatever now sits in its place opens, so reviewing moves straight to the next one. */
export function queueIndex(ids: string[], chosen: { id: string; index: number } | null): number {
  if (ids.length === 0) return -1;
  const found = chosen ? ids.indexOf(chosen.id) : -1;
  return found >= 0 ? found : Math.min(chosen?.index ?? 0, ids.length - 1);
}
