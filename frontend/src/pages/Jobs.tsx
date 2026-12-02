import { ChevronDown, Download, Eraser, Play, Search, Send, WandSparkles } from "lucide-react";
import { type ReactNode, useState } from "react";
import { toast } from "sonner";
import { useJobRuns, useJobs, useRunJob } from "../api/hooks";
import { Button } from "../components/ui/button";
import { formatDateSP } from "../lib/format";
import { cn } from "../lib/utils";
import { ErrorNote, Loading, PageHeader, Panel, Status } from "../ui";

export const jobNames: Record<string, { label: string; does: string; icon?: ReactNode }> = {
  ingest_offers: { label: "Buscar ofertas", does: "Busca produtos nos nichos ativos e recalcula a pontuação.", icon: <Search /> },
  build_drafts: { label: "Criar rascunhos", does: "Cria rascunhos de post para os produtos mais bem pontuados.", icon: <WandSparkles /> },
  publish_due: { label: "Publicar aprovados", does: "Publica o próximo rascunho aprovado cujo horário chegou.", icon: <Send /> },
  import_conversions: { label: "Importar comissões", does: "Traz os pedidos e comissões dos últimos 30 dias.", icon: <Download /> },
  cleanup: { label: "Limpar antigos", does: "Apaga rascunhos recusados ou vencidos há mais de 90 dias e registros com mais de 30.", icon: <Eraser /> },
};

function Runs({ name, lastRunAt }: { name: string; lastRunAt: string | null | undefined }) {
  const { data, isLoading } = useJobRuns(name, true, lastRunAt);
  if (isLoading) return <Loading rows={2} />;
  if (!data?.length) return <p className="text-sm text-muted">Esta rotina ainda não rodou.</p>;
  return (
    <ol className="relative space-y-3 border-l border-line pl-5">
      {data.map((r) => (
        <li key={r.id} className="relative text-sm">
          <span
            className={cn(
              "absolute -left-[1.4rem] top-1.5 size-2.5 rounded-full ring-4 ring-bg",
              r.status === "success" ? "bg-earned" : r.status === "failed" ? "bg-fail" : "bg-muted",
            )}
            aria-hidden
          />
          <div className="flex flex-wrap items-center gap-2">
            <span className="nums text-muted">{formatDateSP(r.started_at)}</span>
            <Status value={r.status} />
          </div>
          {r.message && <p className={cn("mt-0.5", r.status === "failed" ? "text-fail" : "text-muted")}>{r.message}</p>}
        </li>
      ))}
    </ol>
  );
}

export default function Jobs() {
  const { data, isLoading, error } = useJobs();
  const run = useRunJob();
  const [open, setOpen] = useState<string | null>(null);

  return (
    <>
      <PageHeader title="Rotinas" intro="Tarefas que rodam sozinhas no horário de São Paulo. Você pode rodar qualquer uma agora." />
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
                    <code className="mt-0.5 block text-xs text-muted">{job.cron}</code>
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
                  <div className="bg-bg/50 px-5 py-4 md:pl-[4.75rem]">
                    <Runs name={job.name} lastRunAt={job.last_run?.finished_at} />
                  </div>
                )}
              </div>
            );
          })}
        </Panel>
      )}
    </>
  );
}
