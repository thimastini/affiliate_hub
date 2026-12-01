import { ArrowDown, ArrowUp, CircleCheck, CircleDashed, Plus, Save, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { z } from "zod";
import type { LlmSettings } from "../api/client";
import { useLlmSettings, useLlmStatus, useSaveLlmSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { SwitchRow } from "../components/ui/controls";
import { Field, Input } from "../components/ui/field";
import { formatDateSP } from "../lib/format";
import { cn } from "../lib/utils";
import { ErrorNote, Loading, Status, tableHead, td, th } from "../ui";

/** Same rule as the server: free ids end in ":free", paid ids never do. */
const modelId = (pool: "free" | "paid") =>
  z
    .string()
    .trim()
    .regex(/^[\w.-]+\/[\w.:-]+$/, "Use o id do OpenRouter, como google/gemma-4-31b-it.")
    .refine((id) => (pool === "free" ? id.endsWith(":free") : !id.endsWith(":free")), {
      message: pool === "free" ? 'Modelos grátis terminam em ":free".' : 'Modelos pagos não terminam em ":free".',
    });

function PoolEditor(props: {
  title: string;
  hint: string;
  pool: "free" | "paid";
  models: string[];
  onChange: (m: string[]) => void;
  dimmed?: boolean;
}) {
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const move = (i: number, d: number) => {
    const next = [...props.models];
    [next[i], next[i + d]] = [next[i + d], next[i]];
    props.onChange(next);
  };
  const add = () => {
    const r = modelId(props.pool).safeParse(draft);
    if (!r.success) return setError(r.error.issues[0].message);
    if (props.models.includes(r.data)) return setError("Esse modelo já está na lista.");
    props.onChange([...props.models, r.data]);
    setDraft("");
    setError(null);
  };
  return (
    <div className={cn("transition-opacity", props.dimmed && "opacity-55")}>
      <h3 className="font-semibold">{props.title}</h3>
      <p className="mb-3 text-sm text-muted">{props.hint}</p>
      {props.models.length === 0 && <p className="mb-2 text-sm text-fail">Nenhum modelo nesta lista.</p>}
      <ol className="mb-3 divide-y divide-line overflow-hidden rounded-lg ring-1 ring-line">
        {props.models.map((m, i) => (
          <li key={m} className="flex items-center gap-2 bg-bg px-3 py-1.5">
            <span className="nums w-5 text-sm text-muted">{i + 1}</span>
            <code className="min-w-0 flex-1 truncate text-sm">{m}</code>
            <Button size="icon" variant="ghost" aria-label={`Subir ${m}`} disabled={i === 0} onClick={() => move(i, -1)}>
              <ArrowUp />
            </Button>
            <Button size="icon" variant="ghost" aria-label={`Descer ${m}`} disabled={i === props.models.length - 1} onClick={() => move(i, 1)}>
              <ArrowDown />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label={`Remover ${m}`}
              className="hover:text-fail"
              onClick={() => props.onChange(props.models.filter((x) => x !== m))}
            >
              <Trash2 />
            </Button>
          </li>
        ))}
      </ol>
      <div className="flex gap-2">
        <label className="min-w-0 flex-1">
          <span className="sr-only">Adicionar modelo em {props.title}</span>
          <Input
            className="text-sm"
            value={draft}
            aria-invalid={Boolean(error)}
            placeholder={props.pool === "free" ? "ex.: google/gemma-4-31b-it:free" : "ex.: qwen/qwen3.7-flash"}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && add()}
          />
        </label>
        <Button onClick={add}>
          <Plus /> Adicionar
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-1 text-sm text-fail">
          {error}
        </p>
      )}
    </div>
  );
}

function RecentCalls() {
  const { data } = useLlmStatus();
  if (!data) return <Loading rows={2} />;
  if (!data.recent.length) return <p className="text-sm text-muted">A IA ainda não escreveu nenhum texto.</p>;
  return (
    <div className="max-h-96 overflow-auto rounded-lg ring-1 ring-line">
      <table className="nums w-full text-sm">
        <thead className={tableHead}>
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
              <td className={`${td} whitespace-nowrap text-muted`}>{formatDateSP(c.created_at)}</td>
              <td className={`${td} max-w-56 truncate`} title={c.model ?? ""}>
                {c.model ?? "—"}
              </td>
              <td className={td}>{c.pool === "free" ? "Grátis" : c.pool === "paid" ? "Pago" : "Texto padrão"}</td>
              <td className={td}>
                {c.ok ? (
                  <Status value="success" />
                ) : (
                  <span className="text-fail" title={c.error ?? ""}>
                    {(c.error ?? "Falhou").slice(0, 70)}
                  </span>
                )}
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
  if (isLoading || !cfg) return <Loading rows={2} />;
  const update = (patch: Partial<LlmSettings>) => setCfg({ ...cfg, ...patch });
  return (
    <div className="space-y-7">
      <p className="flex items-center gap-2 text-sm">
        {cfg.api_key === "configured" ? <CircleCheck className="size-4 text-earned" /> : <CircleDashed className="size-4 text-muted" />}
        <strong>Chave do OpenRouter</strong>
        <span className="text-muted">
          {cfg.api_key === "configured" ? "configurada." : "não configurada; os rascunhos usam o texto padrão."}
        </span>
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <SwitchRow
          checked={cfg.paid_enabled}
          onCheckedChange={(paid_enabled) => update({ paid_enabled })}
          label={cfg.free_enabled ? "Usar modelos pagos quando os grátis falharem" : "Usar modelos pagos"}
          hint="Se desligar, os rascunhos usam o texto padrão."
        />
        <SwitchRow
          checked={cfg.free_enabled}
          onCheckedChange={(free_enabled) => update({ free_enabled })}
          label="Usar modelos grátis"
          hint="Tentados antes dos pagos. Têm limite de uso e às vezes ficam fora do ar."
        />
      </div>
      <div className="grid gap-8 lg:grid-cols-2">
        <PoolEditor
          title="Modelos pagos"
          pool="paid"
          hint={cfg.free_enabled ? "Só quando nenhum grátis responder, nesta ordem." : "Escrevem todos os textos, nesta ordem."}
          models={cfg.paid}
          onChange={(paid) => update({ paid })}
          dimmed={!cfg.paid_enabled}
        />
        <PoolEditor
          title="Modelos grátis"
          pool="free"
          hint={cfg.free_enabled ? "Tentados primeiro, nesta ordem." : "Desligados. Ligue acima para tentá-los antes dos pagos."}
          models={cfg.free}
          onChange={(free) => update({ free })}
          dimmed={!cfg.free_enabled}
        />
      </div>
      <Field label="Limite de chamadas pagas por dia" hint="Uma chamada por rascunho escrito.">
        <Input
          type="number"
          min={0}
          className="nums w-32"
          value={cfg.paid_daily_cap}
          onChange={(e) => update({ paid_daily_cap: Math.max(0, Number(e.target.value)) })}
        />
      </Field>
      <Button
        variant="primary"
        disabled={save.isPending}
        onClick={() =>
          save.mutate(
            {
              free: cfg.free,
              paid: cfg.paid,
              free_enabled: cfg.free_enabled,
              paid_enabled: cfg.paid_enabled,
              paid_daily_cap: cfg.paid_daily_cap,
            },
            { onSuccess: () => toast.success("Modelos salvos"), onError: (e) => toast.error(e.message) },
          )
        }
      >
        <Save /> Salvar modelos
      </Button>
      <ErrorNote error={save.error} />
      <div>
        <h3 className="mb-2 font-semibold">Últimas chamadas</h3>
        <RecentCalls />
      </div>
    </div>
  );
}
