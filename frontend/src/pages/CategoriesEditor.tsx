import { Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import type { Category, SettingsData, ShopeeCategory } from "../api/client";
import { useSaveCategories } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Switch } from "../components/ui/controls";
import { Input, Select } from "../components/ui/field";
import { addableCategories, type CategoryRow, categoriesPayload, toRows } from "../lib/categories";
import { ErrorNote } from "../ui";

function SubcategoryPicker({ row, options, onChange }: { row: CategoryRow; options: { id: string; name: string }[]; onChange: (subs: string[]) => void }) {
  // Chosen ones Shopee no longer lists stay visible, so they can be unticked.
  const all = [...options, ...row.subs.filter((id) => !options.some((o) => o.id === id)).map((id) => ({ id, name: row.subNames[id] || id }))];
  const summary = row.subs.length === 0 ? "todas" : row.subs.length === 1 ? all.find((o) => o.id === row.subs[0])?.name : `${row.subs.length} escolhidas`;
  if (all.length === 0) return <span className="flex h-9 items-center px-1 text-sm text-muted">Subcategorias: todas</span>;
  return (
    <details className="relative">
      <summary className="flex h-9 cursor-pointer items-center rounded-lg px-3 text-sm ring-1 ring-line hover:bg-raised">
        <span className="truncate">
          <span className="text-muted">Subcategorias:</span> {summary}
        </span>
      </summary>
      <fieldset className="absolute z-10 mt-1 max-h-64 w-64 space-y-1 overflow-auto rounded-lg bg-surface p-2 shadow-lg ring-1 ring-line">
        <legend className="sr-only">Subcategorias de {row.name}</legend>
        <p className="px-1 pb-1 text-xs text-muted">Nenhuma marcada: a categoria toda.</p>
        {all.map((o) => (
          <label key={o.id} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-raised">
            <input
              type="checkbox"
              checked={row.subs.includes(o.id)}
              onChange={(e) => onChange(e.target.checked ? [...row.subs, o.id] : row.subs.filter((id) => id !== o.id))}
            />
            {o.name}
          </label>
        ))}
      </fieldset>
    </details>
  );
}

export function CategoriesEditor({ initial, all, moods }: { initial: Category[]; all: ShopeeCategory[]; moods: SettingsData["moods"] }) {
  const [rows, setRows] = useState(() => toRows(initial));
  const save = useSaveCategories();
  const update = (id: string, patch: Partial<CategoryRow>) => setRows(rows.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  const addable = addableCategories(rows, all);

  return (
    <>
      {/* Each category is two lines; the second splits into columns once the panel is wide enough. */}
      <ul className="@container divide-y divide-line">
        {rows.map((r) => (
          <li key={r.id} className="space-y-2 py-3 first:pt-0">
            <div className="flex items-center gap-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{r.name}</p>
                {r.gone && <p className="text-xs text-fail">não existe mais na Shopee</p>}
              </div>
              <label className="flex items-center gap-2 text-sm">
                <Switch checked={r.enabled} onCheckedChange={(enabled) => update(r.id, { enabled })} />
                Ativa
              </label>
              <Button variant="ghost" size="sm" onClick={() => setRows(rows.filter((x) => x.id !== r.id))}>
                <Trash2 /> Remover
              </Button>
            </div>
            <div className="grid gap-2 @xl:grid-cols-[11rem_1fr_10rem]">
              <SubcategoryPicker row={r} options={all.find((c) => c.id === r.id)?.children ?? []} onChange={(subs) => update(r.id, { subs })} />
              <label>
                <span className="sr-only">Palavras-chave de {r.name}</span>
                <Input value={r.kw} placeholder="Palavras-chave (opcional)" onChange={(e) => update(r.id, { kw: e.target.value })} />
              </label>
              <label>
                <span className="sr-only">Música dos vídeos de {r.name}</span>
                <Select value={r.mood ?? ""} className="w-full" onChange={(e) => update(r.id, { mood: e.target.value || undefined })}>
                  {!r.mood && <option value="">Música: padrão da categoria</option>}
                  {moods.map((m) => (
                    <option key={m.value} value={m.value}>
                      Música: {m.label}
                    </option>
                  ))}
                </Select>
              </label>
            </div>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-2">
        <label>
          <span className="sr-only">Adicionar categoria</span>
          <Select
            value=""
            disabled={addable.length === 0}
            onChange={(e) => {
              const c = all.find((x) => x.id === e.target.value);
              if (c) setRows([...rows, { id: c.id, name: c.name, gone: false, enabled: true, subs: [], subNames: {}, kw: "" }]);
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
        <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(categoriesPayload(rows), { onSuccess: () => toast.success("Categorias salvas"), onError: (e) => toast.error(e.message) })}>
          <Save /> Salvar categorias
        </Button>
      </div>
      <ErrorNote error={save.error} />
    </>
  );
}
