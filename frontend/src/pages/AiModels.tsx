import { useEffect, useState } from "react";
import type { LlmSettings } from "../api/client";
import { useLlmSettings, useLlmStatus, useSaveLlmSettings } from "../api/hooks";
import { formatDateSP } from "../lib/format";
import { Button, ErrorNote, Loading, Status, td, th } from "../ui";

const input = "rounded-md bg-surface px-3 py-2 ring-1 ring-line";

function PoolEditor(props: { title: string; hint: string; models: string[]; onChange: (m: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const move = (i: number, d: number) => {
    const next = [...props.models];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    props.onChange(next);
  };
  const add = () => {
    const id = draft.trim();
    if (id && !id.includes(" ") && !props.models.includes(id)) props.onChange([...props.models, id]);
    setDraft("");
  };
  return (
    <div>
      <h3 className="font-semibold">{props.title}</h3>
      <p className="mb-2 text-sm text-muted">{props.hint}</p>
      {props.models.length === 0 && <p className="mb-2 text-sm text-fail">Nenhum modelo nesta lista.</p>}
      <ol className="mb-2 space-y-1">
        {props.models.map((m, i) => (
          <li key={m} className="flex items-center gap-2 rounded-md bg-surface px-3 py-1.5 ring-1 ring-line">
            <span className="w-5 text-sm text-muted nums">{i + 1}</span>
            <code className="min-w-0 flex-1 truncate text-sm">{m}</code>
            <button type="button" aria-label={`Subir ${m}`} disabled={i === 0} onClick={() => move(i, -1)} className="px-1 text-muted hover:text-ink disabled:opacity-30">
              ↑
            </button>
            <button type="button" aria-label={`Descer ${m}`} disabled={i === props.models.length - 1} onClick={() => move(i, 1)} className="px-1 text-muted hover:text-ink disabled:opacity-30">
              ↓
            </button>
            <button type="button" aria-label={`Remover ${m}`} onClick={() => props.onChange(props.models.filter((x) => x !== m))} className="px-1 text-fail">
              ✕
            </button>
          </li>
        ))}
      </ol>
      <div className="flex gap-2">
        <label className="min-w-0 flex-1">
          <span className="sr-only">Adicionar modelo em {props.title}</span>
          <input
            className={`${input} w-full text-sm`}
            value={draft}
            placeholder="ex.: google/gemma-4-31b-it:free"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && add()}
          />
        </label>
        <Button onClick={add}>Adicionar</Button>
      </div>
    </div>
  );
}

function RecentCalls() {
  const { data } = useLlmStatus();
  if (!data) return <Loading />;
  if (!data.recent.length) return <p className="text-sm text-muted">A IA ainda não escreveu nenhum texto.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm nums">
        <thead className="border-b border-line">
          <tr>
            <th className={th}>Quando</th>
            <th className={th}>Modelo</th>
            <th className={th}>Lista</th>
            <th className={th}>Resultado</th>
            <th className={`${th} text-right`}>Tempo</th>
            <th className={`${th} text-right`}>Custo</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {data.recent.map((c) => (
            <tr key={c.id}>
              <td className={`${td} whitespace-nowrap`}>{formatDateSP(c.created_at)}</td>
              <td className={`${td} max-w-56 truncate`} title={c.model ?? ""}>
                {c.model ?? "—"}
              </td>
              <td className={td}>{c.pool === "free" ? "Grátis" : c.pool === "paid" ? "Pago" : "Texto padrão"}</td>
              <td className={td}>
                {c.ok ? <Status value="success" /> : <span className="text-fail" title={c.error ?? ""}>{(c.error ?? "Falhou").slice(0, 70)}</span>}
              </td>
              <td className={`${td} text-right`}>{c.latency_ms ? `${(c.latency_ms / 1000).toFixed(1)} s` : "—"}</td>
              <td className={`${td} text-right`}>{c.cost ? `US$ ${c.cost.toFixed(5)}` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AiModels() {
  const { data, isLoading, error } = useLlmSettings();
  const save = useSaveLlmSettings();
  const [cfg, setCfg] = useState<LlmSettings | null>(null);
  useEffect(() => {
    if (data) setCfg(data);
  }, [data]);
  if (error) return <ErrorNote error={error} />;
  if (isLoading || !cfg) return <Loading />;
  const update = (patch: Partial<LlmSettings>) => setCfg({ ...cfg, ...patch });
  return (
    <div className="space-y-6">
      <p className="text-sm">
        <strong>Chave do OpenRouter:</strong>{" "}
        {cfg.api_key === "configured" ? "configurada." : "não configurada; os rascunhos usam o texto padrão."}
      </p>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className="accent-ink" checked={cfg.free_enabled} onChange={(e) => update({ free_enabled: e.target.checked })} />
        Usar modelos grátis
      </label>
      <div className="grid gap-6">
        <PoolEditor
          title="Modelos grátis"
          hint={cfg.free_enabled ? "Tentados primeiro, nesta ordem." : "Desligados. Ligue acima para tentá-los antes dos pagos."}
          models={cfg.free}
          onChange={(free) => update({ free })}
        />
        <PoolEditor
          title="Modelos pagos"
          hint={
            cfg.free_enabled
              ? "Só quando nenhum grátis responder. Aparece um aviso quando são usados."
              : "Escrevem todos os textos, nesta ordem."
          }
          models={cfg.paid}
          onChange={(paid) => update({ paid })}
        />
      </div>
      <div className="flex flex-wrap items-end gap-6">
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="accent-ink" checked={cfg.paid_enabled} onChange={(e) => update({ paid_enabled: e.target.checked })} />
          {cfg.free_enabled ? "Usar modelos pagos quando os grátis falharem" : "Usar modelos pagos"}
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-semibold">Limite de chamadas pagas por dia</span>
          <input
            type="number"
            min={0}
            className={`${input} nums w-28`}
            value={cfg.paid_daily_cap}
            onChange={(e) => update({ paid_daily_cap: Math.max(0, Number(e.target.value)) })}
          />
        </label>
      </div>
      <div className="flex items-center gap-2">
        <Button
          variant="primary"
          disabled={save.isPending}
          onClick={() => save.mutate({
              free: cfg.free,
              paid: cfg.paid,
              free_enabled: cfg.free_enabled,
              paid_enabled: cfg.paid_enabled,
              paid_daily_cap: cfg.paid_daily_cap,
            })}
        >
          Salvar modelos
        </Button>
        {save.isSuccess && <span className="text-sm font-semibold text-earned">Salvo</span>}
      </div>
      <ErrorNote error={save.error} />
      <div>
        <h3 className="mb-2 font-semibold">Últimas chamadas</h3>
        <RecentCalls />
      </div>
    </div>
  );
}
