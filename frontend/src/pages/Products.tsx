import { Ban, Pin, PinOff, Search, Star } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { usePatchProduct, useProducts, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Tooltip } from "../components/ui/controls";
import { Input, Select } from "../components/ui/field";
import { formatBRL, formatPercent } from "../lib/format";
import { cn } from "../lib/utils";
import { Empty, ErrorNote, Loading, PageHeader, Panel, tableHead, td, th } from "../ui";

const sorts = [
  { value: "score", label: "Melhor pontuação" },
  { value: "sales", label: "Mais vendidos" },
  { value: "price", label: "Menor preço" },
  { value: "updated", label: "Atualizados recentemente" },
];

export default function Products() {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("score");
  const [nicheId, setNicheId] = useState<string | null>(null);
  // Each search scans up to 300 products on the server, so wait until typing pauses.
  const [searched, setSearched] = useState(q);
  useEffect(() => {
    const t = setTimeout(() => setSearched(q.trim()), 400);
    return () => clearTimeout(t);
  }, [q]);
  const { data, isLoading, error } = useProducts({ q: searched, sort, nicheId });
  const settings = useSettings();
  const patch = usePatchProduct();
  const toggle = (id: string, title: string, change: { pinned?: boolean; excluded?: boolean }) =>
    patch.mutate(
      { id, ...change },
      {
        onSuccess: () =>
          toast.success(
            change.pinned !== undefined
              ? change.pinned
                ? "Fixado: vira rascunho primeiro"
                : "Não está mais fixado"
              : change.excluded
                ? "Excluído: nunca vira rascunho"
                : "Voltou a poder virar rascunho",
            { description: title.slice(0, 70) },
          ),
        onError: (e) => toast.error(e.message),
      },
    );

  return (
    <>
      <PageHeader
        title="Produtos"
        intro="Ofertas encontradas pela rotina de busca. Fixe um produto para ele virar rascunho primeiro, ou exclua para nunca usá-lo."
      />
      <div className="mb-5 flex flex-wrap gap-3">
        <label className="relative min-w-60 flex-1">
          <span className="sr-only">Buscar produto</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar pelo nome" className="pl-9" />
        </label>
        <label>
          <span className="sr-only">Nicho</span>
          <Select value={nicheId ?? ""} onChange={(e) => setNicheId(e.target.value || null)}>
            <option value="">Todos os nichos</option>
            {settings.data?.niches.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
          </Select>
        </label>
        <label>
          <span className="sr-only">Ordenar</span>
          <Select value={sort} onChange={(e) => setSort(e.target.value)}>
            {sorts.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </label>
      </div>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading rows={6} />
      ) : data.items.length === 0 ? (
        <Empty title="Nenhum produto encontrado">
          {q ? "Tente outro termo de busca." : 'Rode "Buscar ofertas" em Rotinas para trazer produtos dos seus nichos.'}
        </Empty>
      ) : (
        <Panel className="overflow-hidden">
          <div className="max-h-[70vh] overflow-auto">
            <table className="nums w-full text-sm">
              <thead className={tableHead}>
                <tr>
                  <th className={th}>Produto ({data.total})</th>
                  <th className={`${th} text-right`}>Preço</th>
                  <th className={`${th} text-right`}>Nota</th>
                  <th className={`${th} text-right`}>Vendidos</th>
                  <th className={`${th} text-right`}>Comissão</th>
                  <th className={`${th} text-right`}>Pontos</th>
                  <th className={`${th} text-right`}>
                    <span className="sr-only">Uso</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((p) => (
                  <tr key={p.id} className={cn("transition-colors hover:bg-raised/60", p.excluded && "opacity-45", p.pinned && "bg-primary/5")}>
                    <td className={td}>
                      <div className="flex items-center gap-3">
                        {p.image_url ? (
                          <img src={p.image_url} alt="" loading="lazy" className="size-11 shrink-0 rounded-md object-cover ring-1 ring-line" />
                        ) : (
                          <span className="size-11 shrink-0 rounded-md bg-raised" />
                        )}
                        <a href={p.url} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-md hover:text-primary-text">
                          {p.title}
                        </a>
                      </div>
                    </td>
                    <td className={`${td} whitespace-nowrap text-right font-semibold`}>{p.price === null ? "—" : formatBRL(p.price)}</td>
                    <td className={`${td} whitespace-nowrap text-right`}>
                      {p.rating ? (
                        <span className="inline-flex items-center gap-1">
                          <Star className="size-3.5 fill-tag text-tag" />
                          {p.rating.toLocaleString("pt-BR")}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className={`${td} text-right`}>{p.sales?.toLocaleString("pt-BR") ?? "—"}</td>
                    <td className={`${td} whitespace-nowrap text-right`}>
                      {formatPercent(p.commission_rate)}
                      {Number(p.extra_commission_rate) > 0 && (
                        <span className="block text-xs font-semibold text-earned">+{formatPercent(p.extra_commission_rate)} extra</span>
                      )}
                    </td>
                    <td className={`${td} text-right`}>{p.score === null ? "—" : (p.score % 10).toFixed(2)}</td>
                    <td className={`${td} text-right`}>
                      <div className="flex justify-end gap-1">
                        <Tooltip content={p.pinned ? "Desafixar" : "Fixar: vira rascunho primeiro"}>
                          <Button
                            size="icon"
                            variant={p.pinned ? "primary" : "ghost"}
                            aria-pressed={p.pinned}
                            aria-label={p.pinned ? "Desafixar" : "Fixar"}
                            onClick={() => toggle(p.id, p.title, { pinned: !p.pinned })}
                          >
                            {p.pinned ? <PinOff /> : <Pin />}
                          </Button>
                        </Tooltip>
                        <Tooltip content={p.excluded ? "Voltar a usar" : "Excluir: nunca vira rascunho"}>
                          <Button
                            size="icon"
                            variant="ghost"
                            aria-pressed={p.excluded}
                            aria-label={p.excluded ? "Voltar a usar" : "Excluir"}
                            className={cn(p.excluded && "bg-fail/15 text-fail")}
                            onClick={() => toggle(p.id, p.title, { excluded: !p.excluded })}
                          >
                            <Ban />
                          </Button>
                        </Tooltip>
                      </div>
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
