import { ChevronDown, Download, Eraser, Play, Search, Send, WandSparkles } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import type { JobRun } from "../api/client";
import { useJobRunLog, useJobRuns, useJobs, useRunJob } from "../api/hooks";
import { Button } from "../components/ui/button";
import { formatDateSP, formatElapsed, parseUTC } from "../lib/format";
import { cn } from "../lib/utils";
import { ErrorNote, Loading, Page, PageHeader, Panel, Status } from "../ui";

export const jobNames: Record<string, { label: string; does: string; icon?: ReactNode }> = {
  ingest_offers: { label: "Buscar ofertas", does: "Busca produtos nas categorias ativas e recalcula a pontuação.", icon: <Search /> },
  build_drafts: { label: "Criar rascunhos", does: "Cria rascunhos de post para os produtos mais bem pontuados.", icon: <WandSparkles /> },
  publish_due: { label: "Publicar aprovados", does: "Publica o próximo rascunho aprovado cujo horário chegou.", icon: <Send /> },
  import_conversions: { label: "Importar comissões", does: "Traz os pedidos e comissões dos últimos 30 dias.", icon: <Download /> },
  cleanup: { label: "Limpar antigos", does: "Apaga rascunhos recusados ou vencidos (90 dias) e registros antigos (30 dias).", icon: <Eraser /> },
};

/** One run's log, following new lines while it runs (unless the person scrolled up to read). */
function RunLog({ name, run }: { name: string; run: JobRun }) {
  const { data } = useJobRunLog(name, run.id, run.status === "running");
  const status = data?.status ?? run.status;
  const message = data ? data.message : run.message;
  const lines = data?.lines ?? [];
  const box = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const qc = useQueryClient();
  const wasRunning = useRef(status === "running");

  useEffect(() => {
    if (follow.current && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [lines.length, status]);
  useEffect(() => {
    if (wasRunning.current && status !== "running") void qc.invalidateQueries({ queryKey: ["jobs"] }); // it just ended
    wasRunning.current = status === "running";
  }, [status, qc]);

  const took = run.finished_at ? (parseUTC(run.finished_at).getTime() - parseUTC(run.started_at).getTime()) / 1000 : null;
  return (
    <section aria-label="Registro da execução" className="flex min-w-0 flex-col overflow-hidden rounded-xl border border-line bg-bg">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line px-4 py-2.5 text-xs text-muted">
        <Status value={status} />
        <span className="nums">{formatDateSP(run.started_at)}</span>
        {took !== null && <span className="nums">levou {formatElapsed(took)}</span>}
      </header>
      <div
        ref={box}
        role="log"
        onScroll={(e) => {
          const el = e.currentTarget;
          follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 32;
        }}
        className="h-[26rem] overflow-y-auto px-4 py-3 font-mono text-xs leading-relaxed"
      >
        {lines.length === 0 && (
          <p className="font-sans text-sm text-muted">
            {status === "running" ? "Esperando a primeira linha…" : "Esta execução não guardou registro."}
          </p>
        )}
        <ol>
          {lines.map((l, i) => (
            <li key={i} className="grid grid-cols-[2.75rem_minmax(0,1fr)] gap-3">
              <span className="nums select-none text-right text-muted">{formatElapsed(l.t)}</span>
              <span className={cn("break-words", l.level === "warning" && "text-warn", l.level === "error" && "text-fail")}>
                {l.msg}
              </span>
            </li>
          ))}
        </ol>
        {status !== "running" && message && (
          <p className={cn("mt-3 border-t border-line pt-3 break-words", status === "failed" ? "text-fail" : "text-earned")}>
            {message}
          </p>
        )}
      </div>
    </section>
  );
}

function Runs({ name, lastRun }: { name: string; lastRun: string | undefined }) {
  const { data, isLoading } = useJobRuns(name, true, lastRun);
  const [picked, setPicked] = useState<string | null>(null);
  if (isLoading) return <Loading rows={2} />;
  if (!data?.length) return <p className="text-sm text-muted">Esta rotina ainda não rodou.</p>;
  const selected = data.find((r) => r.id === picked) ?? data[0];
  return (
    <div className="grid gap-4 @2xl:grid-cols-[minmax(0,18rem)_minmax(0,1fr)]">
      <ol aria-label="Execuções" className="relative space-y-1 border-l border-line @2xl:max-h-[29rem] @2xl:overflow-y-auto">
        {data.map((r) => (
          <li key={r.id}>
            <button
              type="button"
              aria-pressed={r.id === selected.id}
              onClick={() => setPicked(r.id)}
              className={cn(
                "relative w-full rounded-r-lg py-2 pr-3 pl-5 text-left text-sm hover:bg-raised focus-visible:outline-2 focus-visible:outline-primary",
                r.id === selected.id && "bg-raised shadow-[inset_2px_0_0_var(--primary)]",
              )}
            >
              <span
                className={cn(
                  "absolute top-3.5 -left-[0.3rem] size-2.5 rounded-full ring-4 ring-bg",
                  r.status === "success" ? "bg-earned" : r.status === "failed" ? "bg-fail" : r.status === "running" ? "animate-pulse bg-primary" : "bg-muted",
                )}
                aria-hidden
              />
              <span className="flex flex-wrap items-center gap-2">
                <span className="nums text-muted">{formatDateSP(r.started_at)}</span>
                <Status value={r.status} />
              </span>
              {r.message && (
                <span className={cn("mt-0.5 line-clamp-2", r.status === "failed" ? "text-fail" : "text-muted")}>{r.message}</span>
              )}
            </button>
          </li>
        ))}
      </ol>
      <RunLog key={selected.id} name={name} run={selected} />
    </div>
  );
}

export default function Jobs() {
  const { data, isLoading, error } = useJobs();
  const run = useRunJob();
  const [open, setOpen] = useState<string | null>(null);

  return (
    <Page width="narrow">
      <PageHeader title="Rotinas" intro="Rodam sozinhas no horário de Brasília." />
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading rows={4} />
      ) : (
        <Panel className="divide-y divide-line">
          {data.map((job) => {
            const info = jobNames[job.name];
            const expanded = open === job.name;
            const running = (run.isPending && run.variables === job.name) || job.last_run?.status === "running";
            return (
              <div key={job.name}>
                <div className="flex flex-wrap items-center gap-4 px-5 py-4">
                  <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-raised text-primary-text [&_svg]:size-5">
                    {info?.icon}
                  </span>
                  <button
                    type="button"
                    onClick={() => setOpen(expanded ? null : job.name)}
                    aria-expanded={expanded}
                    className="group min-w-48 flex-1 text-left"
                  >
                    <span className="flex items-center gap-1.5 font-semibold">
                      {info?.label ?? job.name}
                      <ChevronDown className={cn("size-4 text-muted transition-transform", expanded && "rotate-180")} />
                    </span>
                    <span className="block text-sm text-muted">{info?.does}</span>
                  </button>
                  <div className="nums w-40 text-sm">
                    <span className="block text-muted">Próxima</span>
                    {formatDateSP(job.next_run)}
                  </div>
                  <div className="w-40 text-sm">
                    <span className="block text-muted">Última</span>
                    {job.last_run ? (
                      <span className="flex flex-col items-start gap-0.5">
                        <Status value={job.last_run.status} />
                        <span className="nums text-xs text-muted">{formatDateSP(job.last_run.started_at)}</span>
                      </span>
                    ) : (
                      "Nunca rodou"
                    )}
                  </div>
                  <Button
                    onClick={() =>
                      run.mutate(job.name, {
                        onSuccess: () => toast.success(`${info?.label ?? job.name}: rodando agora`),
                        onError: (e) => toast.error(e.message),
                      })
                    }
                    disabled={running}
                  >
                    <Play className={cn(running && "animate-pulse")} />
                    Rodar agora
                  </Button>
                </div>
                {expanded && (
                  <div className="@container bg-bg/50 px-5 py-4 md:pl-[4.75rem]">
                    <Runs name={job.name} lastRun={job.last_run ? `${job.last_run.id}:${job.last_run.status}` : undefined} />
                  </div>
                )}
              </div>
            );
          })}
        </Panel>
      )}
    </Page>
  );
}
