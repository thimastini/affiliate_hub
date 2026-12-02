import { Copy, FlaskConical, Send } from "lucide-react";
import { useState } from "react";
import { usePosts } from "../api/hooks";
import { SwitchRow } from "../components/ui/controls";
import { channelNames } from "../lib/channels";
import { formatBRL, formatDateSP } from "../lib/format";
import { cn } from "../lib/utils";
import { Empty, ErrorNote, Loading, PageHeader, Panel, tableHead, td, th } from "../ui";

export default function Posts() {
  const [fixture, setFixture] = useState(false);
  const { data, isLoading, error } = usePosts(fixture);
  return (
    <>
      <PageHeader
        title="Publicados"
        intro="Cada post tem um código de rastreio próprio, então a comissão de cada venda volta para o post que a gerou."
      >
        <SwitchRow checked={fixture} onCheckedChange={setFixture} label="Comissões de exemplo" />
      </PageHeader>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading rows={5} />
      ) : data.length === 0 ? (
        <Empty title="Nada publicado ainda" icon={<Send />}>
          Aprove rascunhos e eles serão publicados no horário agendado.
        </Empty>
      ) : (
        <Panel className="overflow-hidden">
          <div className="max-h-[75vh] overflow-auto">
            <table className="nums w-full text-sm">
              <thead className={tableHead}>
                <tr>
                  <th className={th}>Publicado ou copiado em</th>
                  <th className={th}>Produto</th>
                  <th className={th}>Canal</th>
                  <th className={th}>Rastreio</th>
                  <th className={`${th} text-right`}>Cliques na página</th>
                  <th className={`${th} text-right`}>Comissão</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.map((p) => (
                  <tr key={p.id} className="transition-colors hover:bg-raised/60">
                    <td className={`${td} whitespace-nowrap text-muted`}>{formatDateSP(p.published_at)}</td>
                    <td className={td}>
                      {p.link ? (
                        <a href={p.link} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-md hover:text-primary-text">
                          {p.product_title}
                        </a>
                      ) : (
                        <span className="line-clamp-2 max-w-md">{p.product_title}</span>
                      )}
                    </td>
                    <td className={td}>
                      <span className="flex flex-wrap items-center gap-2">
                        {channelNames[p.channel] ?? p.channel}
                        {p.external_post_id === "manual" && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-raised px-2 py-0.5 text-xs font-semibold text-muted">
                            <Copy className="size-3" /> copiado
                          </span>
                        )}
                        {p.external_post_id?.startsWith("dry-run") && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-warn/15 px-2 py-0.5 text-xs font-semibold text-warn">
                            <FlaskConical className="size-3" /> teste
                          </span>
                        )}
                      </span>
                    </td>
                    <td className={td}>
                      <code className="rounded bg-raised px-1.5 py-0.5 text-xs">{p.sub_id}</code>
                    </td>
                    <td className={cn(td, "text-right", !p.page_clicks && "text-muted")}>{p.page_clicks ?? "—"}</td>
                    <td className={cn(td, "text-right font-semibold", Number(p.commission) > 0 ? "text-earned" : "text-muted")}>
                      {formatBRL(p.commission)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </>
  );
}
