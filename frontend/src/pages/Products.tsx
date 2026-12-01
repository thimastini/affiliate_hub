import { useDeferredValue, useState } from "react";
import { useProducts, usePatchProduct, useSettings } from "../api/hooks";
import { formatBRL, formatPercent } from "../lib/format";
import { Empty, ErrorNote, Loading, PageHeader, td, th } from "../ui";

const sorts = [
  { value: "score", label: "Melhor pontuação" },
  { value: "sales", label: "Mais vendidos" },
  { value: "price", label: "Menor preço" },
  { value: "updated", label: "Atualizados recentemente" },
];

export default function Products() {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("score");
  const [nicheId, setNicheId] = useState<number | null>(null);
  const deferredQ = useDeferredValue(q);
  const { data, isLoading, error } = useProducts({ q: deferredQ, sort, nicheId });
  const settings = useSettings();
  const patch = usePatchProduct();

  return (
    <>
      <PageHeader
        title="Produtos"
        intro="Ofertas encontradas pela rotina de busca. Fixe um produto para ele virar rascunho primeiro, ou exclua para nunca usá-lo."
      />
      <div className="mb-5 flex flex-wrap gap-3">
        <label className="min-w-60 flex-1">
          <span className="sr-only">Buscar produto</span>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Buscar pelo nome"
            className="w-full rounded-md bg-surface px-3 py-2 ring-1 ring-line"
          />
        </label>
        <label>
          <span className="sr-only">Nicho</span>
          <select
            value={nicheId ?? ""}
            onChange={(e) => setNicheId(e.target.value ? Number(e.target.value) : null)}
            className="rounded-md bg-surface px-3 py-2 ring-1 ring-line"
          >
            <option value="">Todos os nichos</option>
            {settings.data?.niches.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Ordenar</span>
          <select value={sort} onChange={(e) => setSort(e.target.value)} className="rounded-md bg-surface px-3 py-2 ring-1 ring-line">
            {sorts.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <ErrorNote error={error ?? patch.error} />
      {isLoading || !data ? (
        <Loading />
      ) : data.items.length === 0 ? (
        <Empty title="Nenhum produto encontrado">
          {q ? "Tente outro termo de busca." : 'Rode "Buscar ofertas" em Rotinas para trazer produtos dos seus nichos.'}
        </Empty>
      ) : (
        <div className="overflow-x-auto">
          <p className="mb-2 text-sm text-muted">{data.total} produtos</p>
          <table className="w-full nums">
            <thead className="border-b border-line">
              <tr>
                <th className={th}>Produto</th>
                <th className={`${th} text-right`}>Preço</th>
                <th className={`${th} text-right`}>Nota</th>
                <th className={`${th} text-right`}>Vendidos</th>
                <th className={`${th} text-right`}>Comissão</th>
                <th className={`${th} text-right`}>Pontos</th>
                <th className={th}>Uso</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((p) => (
                <tr key={p.id} className={p.excluded ? "opacity-50" : undefined}>
                  <td className={td}>
                    <div className="flex items-center gap-3">
                      {p.image_url && (
                        <img src={p.image_url} alt="" loading="lazy" className="size-11 shrink-0 rounded object-cover" />
                      )}
                      <a href={p.url} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-md hover:underline">
                        {p.title}
                      </a>
                    </div>
                  </td>
                  <td className={`${td} whitespace-nowrap text-right`}>{p.price === null ? "—" : formatBRL(p.price)}</td>
                  <td className={`${td} text-right`}>{p.rating?.toLocaleString("pt-BR") ?? "—"}</td>
                  <td className={`${td} text-right`}>{p.sales?.toLocaleString("pt-BR") ?? "—"}</td>
                  <td className={`${td} whitespace-nowrap text-right`}>
                    {formatPercent(p.commission_rate)}
                    {Number(p.extra_commission_rate) > 0 && (
                      <span className="block text-sm text-earned">+{formatPercent(p.extra_commission_rate)} extra</span>
                    )}
                  </td>
                  <td className={`${td} text-right`}>{p.score === null ? "—" : (p.score % 10).toFixed(2)}</td>
                  <td className={td}>
                    <div className="flex flex-col gap-1 text-sm">
                      <label className="flex items-center gap-2 whitespace-nowrap">
                        <input
                          type="checkbox"
                          className="accent-ink"
                          checked={p.pinned}
                          onChange={(e) => patch.mutate({ id: p.id, pinned: e.target.checked })}
                        />
                        Fixado
                      </label>
                      <label className="flex items-center gap-2 whitespace-nowrap">
                        <input
                          type="checkbox"
                          className="accent-fail"
                          checked={p.excluded}
                          onChange={(e) => patch.mutate({ id: p.id, excluded: e.target.checked })}
                        />
                        Excluído
                      </label>
                    </div>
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
