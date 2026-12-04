import type { DraftStatus } from "../api/client";

/** The item open in a review queue. The chosen item stays open while the list reorders; once it leaves
 * (approved, rejected), whatever now sits in its place opens, so reviewing moves straight to the next one. */
export function queueIndex(ids: string[], chosen: { id: string; index: number } | null): number {
  if (ids.length === 0) return -1;
  const found = chosen ? ids.indexOf(chosen.id) : -1;
  return found >= 0 ? found : Math.min(chosen?.index ?? 0, ids.length - 1);
}

const LINKABLE: DraftStatus[] = ["pending", "approved", "published", "rejected", "expired", "failed"];

/** The Rascunhos page opened on this draft, in its tab. */
export function draftHref(draft: { id: string; status: DraftStatus }): string {
  return `/rascunhos?${new URLSearchParams({ status: draft.status, draft: draft.id })}`;
}

/** The draft a Rascunhos address points at, or null. */
export function linkedDraft(params: URLSearchParams): { id: string; status: DraftStatus } | null {
  const id = params.get("draft");
  const status = params.get("status") as DraftStatus | null;
  return id && status && LINKABLE.includes(status) ? { id, status } : null;
}
