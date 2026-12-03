import { ChevronRight, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import type { Category, SettingsData, ShopeeCategory } from "../api/client";
import { useSaveCategories } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Switch } from "../components/ui/controls";
import { Field, Input, Select } from "../components/ui/field";
import { addableCategories, type CategoryRow, categoriesPayload, newRow, rowSummary, toRows } from "../lib/categories";
import { cn } from "../lib/utils";
import { ErrorNote } from "../ui";

type Moods = SettingsData["moods"];

/** What an open category edits: subcategories as ticks (no pop-up), then keywords and music at full width. */
function CategoryDetails({ row, options, moods, onChange, onRemove }: {
  row: CategoryRow;
  options: { id: string; name: string }[];
  moods: Moods;
  onChange: (patch: Partial<CategoryRow>) => void;
  onRemove: () => void;
}) {
  // Chosen ones Shopee no longer lists stay visible, so they can be unticked.
  const all = [...options, ...row.subs.filter((id) => !options.some((o) => o.id === id)).map((id) => ({ id, name: row.subNames[id] || id }))];
  return (
    <div className="space-y-5 pb-5 pl-9">
      <fieldset>
        <legend className="text-sm font-semibold">Subcategorias</legend>
        {all.length === 0 ? (
          <p className="mt-1 text-sm text-muted">A Shopee não lista subcategorias aqui: a busca usa a categoria toda.</p>
        ) : (
          <>
            <p className="mt-0.5 text-xs text-muted">Nenhuma marcada: a categoria toda.</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {all.map((o) => {
                const on = row.subs.includes(o.id);
                return (
                  <label
                    key={o.id}
                    className={cn(
                      "flex cursor-pointer items-center gap-2 rounded-full px-3 py-1.5 text-sm ring-1 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-primary",
                      on ? "bg-primary/10 text-ink ring-primary/50" : "text-muted ring-line hover:text-ink",
                    )}
                  >
                    <input
                      type="checkbox"
                      className="accent-[var(--primary)]"
                      checked={on}
                      onChange={(e) =>
                        onChange({ subs: e.target.checked ? [...row.subs, o.id] : row.subs.filter((id) => id !== o.id), subNames: { ...row.subNames, [o.id]: o.name } })
                      }
                    />
                    {o.name}
                  </label>
                );
              })}
            </div>
          </>
        )}
      </fieldset>
      <div className="grid gap-4 sm:grid-cols-[1fr_auto]">
        <Field label="Palavras-chave" hint="Opcional. Separadas por vírgula; buscamos por elas também.">
          <Input value={row.kw} placeholder="organizador cozinha, porta temperos" onChange={(e) => onChange({ kw: e.target.value })} />
        </Field>
        <Field label="Música dos vídeos">
          <Select value={row.mood ?? ""} className="w-full sm:w-52" onChange={(e) => onChange({ mood: e.target.value || undefined })}>
            {!row.mood && <option value="">Padrão da categoria</option>}
            {moods.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Button variant="danger" size="sm" onClick={onRemove}>
        <Trash2 /> Remover {row.name}
      </Button>
    </div>
  );
}

export function CategoriesEditor({ initial, all, moods }: { initial: Category[]; all: ShopeeCategory[]; moods: Moods }) {
  const [rows, setRows] = useState(() => toRows(initial));
  const [open, setOpen] = useState<string | null>(null);
  const [savedAs, setSavedAs] = useState(() => JSON.stringify(categoriesPayload(toRows(initial))));
  const save = useSaveCategories();
  const update = (id: string, patch: Partial<CategoryRow>) => setRows(rows.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  const addable = addableCategories(rows, all);
  const payload = categoriesPayload(rows);
  const dirty = JSON.stringify(payload) !== savedAs;

  return (
    <>
      {rows.length === 0 && <p className="text-sm text-muted">Nenhuma categoria ainda: adicione uma para o hub começar a buscar produtos.</p>}
      <ul className="-my-2 divide-y divide-line">
        {rows.map((r) => {
          const isOpen = open === r.id;
          return (
            <li key={r.id}>
              <div className="flex items-center gap-3 py-3">
                <button
                  type="button"
                  aria-expanded={isOpen}
                  onClick={() => setOpen(isOpen ? null : r.id)}
                  className="flex min-w-0 flex-1 items-center gap-3 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <ChevronRight className={cn("size-5 shrink-0 text-muted transition-transform motion-reduce:transition-none", isOpen && "rotate-90")} />
                  <span className="min-w-0">
                    <span className={cn("block font-medium", !r.enabled && "text-muted")}>{r.name}</span>
                    {r.gone ? (
                      <span className="block text-xs text-fail">não existe mais na Shopee</span>
                    ) : (
                      <span className="line-clamp-2 text-xs text-muted">{rowSummary(r, moods)}</span>
                    )}
                  </span>
                </button>
                <label className="flex shrink-0 items-center gap-2 text-sm">
                  <Switch checked={r.enabled} onCheckedChange={(enabled) => update(r.id, { enabled })} aria-label={`${r.name} ativa`} />
                  <span className="hidden sm:inline">Ativa</span>
                </label>
              </div>
              {isOpen && (
                <CategoryDetails
                  row={r}
                  options={all.find((c) => c.id === r.id)?.children ?? []}
                  moods={moods}
                  onChange={(patch) => update(r.id, patch)}
                  onRemove={() => {
                    setRows(rows.filter((x) => x.id !== r.id));
                    setOpen(null);
                  }}
                />
              )}
            </li>
          );
        })}
      </ul>
      {/* Stays in view while the list scrolls; above the phone's tab bar. */}
      <div className="sticky bottom-[calc(4.25rem+env(safe-area-inset-bottom))] -mx-5 -mb-5 flex flex-wrap items-center gap-3 rounded-b-xl border-t border-line bg-surface px-5 py-3 md:bottom-0">
        <label>
          <span className="sr-only">Adicionar categoria</span>
          <Select
            value=""
            disabled={addable.length === 0}
            onChange={(e) => {
              const c = all.find((x) => x.id === e.target.value);
              if (!c) return;
              setRows([...rows, newRow(c)]);
              setOpen(c.id);
            }}
          >
            <option value="">Adicionar categoria…</option>
            {addable.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
        </label>
        <span className="ml-auto text-sm text-muted" aria-live="polite">
          {dirty ? "Alterações não salvas" : ""}
        </span>
        <Button
          variant="primary"
          disabled={save.isPending || !dirty}
          onClick={() =>
            save.mutate(payload, {
              onSuccess: () => {
                setSavedAs(JSON.stringify(payload));
                toast.success("Categorias salvas");
              },
              onError: (e) => toast.error(e.message),
            })
          }
        >
          <Save /> Salvar categorias
        </Button>
      </div>
      <ErrorNote error={save.error} />
    </>
  );
}
