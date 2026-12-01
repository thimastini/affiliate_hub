import { Fragment, useState } from "react";
import { useJobRuns, useJobs, useRunJob } from "../api/hooks";
import { formatDateSP } from "../lib/format";
import { Button, ErrorNote, Loading, PageHeader, Status, td, th } from "../ui";

export const jobNames: Record<string, { label: string; does: string }> = {
  ingest_offers: { label: "Buscar ofertas", does: "Busca produtos nos nichos ativos e recalcula a pontuação." },
  build_drafts: { label: "Criar rascunhos", does: "Cria rascunhos de post para os produtos mais bem pontuados." },
  publish_due: { label: "Publicar aprovados", does: "Publica o próximo rascunho aprovado cujo horário chegou." },
  import_conversions: { label: "Importar comissões", does: "Traz os pedidos e comissões dos últimos 30 dias." },
};

function Runs({ name }: { name: string }) {
  const { data, isLoading } = useJobRuns(name, true);
  if (isLoading) return <Loading />;
  if (!data?.length) return <p className="text-muted">Esta rotina ainda não rodou.</p>;
  return (
    <ol className="space-y-1.5">
      {data.map((r) => (
        <li key={r.id} className="grid grid-cols-[7rem_8rem_1fr] gap-3 text-sm">
          <span className="nums text-muted">{formatDateSP(r.started_at)}</span>
          <Status value={r.status} />
          <span className={r.status === "failed" ? "text-fail" : "text-muted"}>{r.message}</span>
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
      <PageHeader
        title="Rotinas"
        intro="Tarefas que rodam sozinhas no horário de São Paulo. Você pode rodar qualquer uma agora."
      />
      <ErrorNote error={error ?? run.error} />
      {isLoading || !data ? (
        <Loading />
      ) : (
        <table className="w-full">
          <thead className="border-b border-line">
            <tr>
              <th className={th}>Rotina</th>
              <th className={th}>Agenda</th>
              <th className={th}>Próxima</th>
              <th className={th}>Última execução</th>
              <th className={th}>
                <span className="sr-only">Ações</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.map((job) => (
              <Fragment key={job.name}>
                <tr>
                  <td className={td}>
                    <button
                      type="button"
                      onClick={() => setOpen(open === job.name ? null : job.name)}
                      aria-expanded={open === job.name}
                      className="text-left"
                    >
                      <span className="font-semibold underline decoration-line underline-offset-4 hover:decoration-ink">
                        {jobNames[job.name]?.label ?? job.name}
                      </span>
                      <span className="block text-sm text-muted">{jobNames[job.name]?.does}</span>
                    </button>
                  </td>
                  <td className={`${td} nums text-sm`}>
                    <code>{job.cron}</code>
                  </td>
                  <td className={`${td} nums text-sm`}>{formatDateSP(job.next_run)}</td>
                  <td className={td}>
                    {job.last_run ? (
                      <>
                        <Status value={job.last_run.status} />
                        <span className="nums block text-sm text-muted">{formatDateSP(job.last_run.started_at)}</span>
                      </>
                    ) : (
                      <span className="text-sm text-muted">Nunca rodou</span>
                    )}
                  </td>
                  <td className={`${td} text-right`}>
                    <Button
                      onClick={() => run.mutate(job.name)}
                      disabled={run.isPending && run.variables === job.name}
                    >
                      Rodar agora
                    </Button>
                  </td>
                </tr>
                {open === job.name && (
                  <tr>
                    <td colSpan={5} className="bg-surface px-3 py-4">
                      <Runs name={job.name} />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
