import { useState } from "react";
import { usePosts } from "../api/hooks";
import { formatBRL, formatDateSP } from "../lib/format";
import { Empty, ErrorNote, Loading, PageHeader, td, th } from "../ui";

export default function Posts() {
  const [fixture, setFixture] = useState(false);
  const { data, isLoading, error } = usePosts(fixture);
  return (
    <>
      <PageHeader
        title="Publicados"
        intro="Cada post tem um código de rastreio próprio, então a comissão de cada venda volta para o post que a gerou."
      >
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={fixture} onChange={(e) => setFixture(e.target.checked)} className="accent-ink" />
          Incluir comissões de exemplo
        </label>
      </PageHeader>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading />
      ) : data.length === 0 ? (
        <Empty title="Nada publicado ainda">Aprove rascunhos e eles serão publicados no horário agendado.</Empty>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full nums">
            <thead className="border-b border-line">
              <tr>
                <th className={th}>Publicado em</th>
                <th className={th}>Produto</th>
                <th className={th}>Canal</th>
                <th className={th}>Rastreio</th>
                <th className={`${th} text-right`}>Comissão</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.map((p) => (
                <tr key={p.id}>
                  <td className={`${td} whitespace-nowrap`}>{formatDateSP(p.published_at)}</td>
                  <td className={td}>
                    {p.link ? (
                      <a href={p.link} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-md hover:underline">
                        {p.product_title}
                      </a>
                    ) : (
                      p.product_title
                    )}
                  </td>
                  <td className={td}>
                    {p.channel === "telegram" ? "Telegram" : p.channel}
                    {p.external_post_id?.startsWith("dry-run") && (
                      <span className="block text-sm text-muted">teste, não enviado</span>
                    )}
                  </td>
                  <td className={`${td} text-sm`}>
                    <code>{p.sub_id}</code>
                  </td>
                  <td className={`${td} text-right font-semibold ${Number(p.commission) > 0 ? "text-earned" : "text-muted"}`}>
                    {formatBRL(p.commission)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
