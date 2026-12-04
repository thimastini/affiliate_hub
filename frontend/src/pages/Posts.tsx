import { Copy, FlaskConical, Send } from "lucide-react";
import { useLiveWhileRunning, usePosts } from "../api/hooks";
import { channelNames } from "../lib/channels";
import { formatBRL, formatDateSP } from "../lib/format";
import { useSampleData } from "../lib/sample";
import { cn } from "../lib/utils";
import { Empty, ErrorNote, Loading, Page, PageHeader, Panel, RunningNote, tableHead, td, th } from "../ui";

export default function Posts() {
  const [sample] = useSampleData();
  const { data, isLoading, error } = usePosts(sample);
  const publishing = useLiveWhileRunning("publish_due", ["posts"]);
  return (
    <Page>
      <PageHeader title="Publicados" intro="Cada post tem rastreio próprio: a comissão volta para ele." />
      {publishing && <RunningNote>Publicando: cada rede aparece aqui assim que o post sai.</RunningNote>}
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading rows={5} />
      ) : data.length === 0 ? (
        <Empty title="Nada publicado ainda" icon={<Send />}>
          Rascunhos aprovados aparecem aqui quando saem.
        </Empty>
      ) : (
        <Panel className="overflow-hidden">
          <div className="max-h-[calc(100vh-14rem)] overflow-auto">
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
                        <a href={p.link} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-md hover:text-primary-text 2xl:max-w-3xl">
                          {p.product_title}
                        </a>
                      ) : (
                        <span className="line-clamp-2 max-w-md 2xl:max-w-3xl">{p.product_title}</span>
                      )}
                    </td>
                    <td className={td}>
                      <span className="flex flex-wrap items-center gap-2">
                        {channelNames[p.channel] ?? p.channel}
                        {/* The link page's own card is saved like a copy, but nobody copied it. */}
                        {p.external_post_id === "manual" && p.channel !== "page" && (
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
    </Page>
  );
}
