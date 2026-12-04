import { Ban, Check, LoaderCircle, PenLine, Pin, PinOff, Repeat, Search, Send, Star, Store } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import type { Draft, Product } from "../api/client";
import { draftHref } from "../lib/queue";
import { useDraftProduct, useLiveWhileRunning, usePatchProduct, useProducts, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Tooltip } from "../components/ui/controls";
import { Input, Select } from "../components/ui/field";
import { formatBRL, formatPercent } from "../lib/format";
import { cn } from "../lib/utils";
import { Empty, ErrorNote, Loading, Page, PageHeader, Panel, PriceTag, RunningNote, tableHead, td, th } from "../ui";

const sorts = [
  { value: "score", label: "Melhor pontuação" },
  { value: "sales", label: "Mais vendidos" },
  { value: "price", label: "Menor preço" },
  { value: "updated", label: "Atualizados recentemente" },
];

/** What one sale pays: the price times Shopee's total rate (the shop's extra is already inside it). */
const earnPerSale = (p: Product) =>
  p.price === null || p.commission_rate === null ? null : Number(p.price) * Number(p.commission_rate);

/** Shopee's seal for the shop, as the posts say it. */
const seal = (p: Product) => (p.shop_type.includes(1) ? "Loja Oficial" : p.shop_type.some((t) => t === 2 || t === 4) ? "Indicado" : "");

/** dd/mm in São Paulo. */
const untilDay = (iso: string) =>
  new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", timeZone: "America/Sao_Paulo" });

export default function Products() {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("score");
  const [categoryId, setCategoryId] = useState<string | null>(null);
  // Each search scans up to 300 products on the server, so wait until typing pauses.
  const [searched, setSearched] = useState(q);
  useEffect(() => {
    const t = setTimeout(() => setSearched(q.trim()), 400);
    return () => clearTimeout(t);
  }, [q]);
  const { data, isLoading, error } = useProducts({ q: searched, sort, categoryId });
  const searching = useLiveWhileRunning("ingest_offers", ["products"]);
  const settings = useSettings();
  const patch = usePatchProduct();
  const draft = useDraftProduct();
  const navigate = useNavigate();
  // Several rows can be drafting at once (each waits on a model), so track them here, not on the mutation.
  const [writing, setWriting] = useState<Set<string>>(new Set());
  const [drafted, setDrafted] = useState<Record<string, Draft>>({});
  const mark = (set: typeof setWriting, id: string, on: boolean) =>
    set((s) => {
      const next = new Set(s);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });

  const createDraft = async (p: Product) => {
    mark(setWriting, p.id, true);
    try {
      const made = await draft.mutateAsync(p.id);
      setDrafted((prev) => ({ ...prev, [p.id]: made }));
      toast.success("Rascunho criado", {
        description: p.title.slice(0, 70),
        action: { label: "Abrir", onClick: () => navigate(draftHref(made)) },
      });
    } catch (e) {
      toast.error((e as Error).message, { description: p.title.slice(0, 70) });
    } finally {
      mark(setWriting, p.id, false);
    }
  };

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
    <Page>
      <PageHeader
        title="Produtos"
        intro="Ofertas das suas categorias. Crie um rascunho na hora, fixe para priorizar ou exclua para nunca usar."
      />
      {searching && <RunningNote>Buscando ofertas: a lista muda até a busca terminar.</RunningNote>}
      <div className="mb-5 flex flex-wrap gap-3">
        <label className="relative min-w-60 flex-1">
          <span className="sr-only">Buscar produto</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar pelo nome" className="pl-9" />
        </label>
        <label>
          <span className="sr-only">Categoria</span>
          <Select value={categoryId ?? ""} onChange={(e) => setCategoryId(e.target.value || null)}>
            <option value="">Todas as categorias</option>
            {settings.data?.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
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
          {q ? "Tente outro termo." : 'Rode "Buscar ofertas" em Rotinas.'}
        </Empty>
      ) : (
        <Panel className="overflow-hidden">
          <div className="max-h-[calc(100vh-15rem)] overflow-auto">
            <table className="nums w-full text-sm">
              <thead className={tableHead}>
                <tr>
                  <th className={th}>Produto ({data.total})</th>
                  <th className={`${th} hidden text-right sm:table-cell`}>Preço</th>
                  <th className={`${th} text-right`}>Você ganha por venda</th>
                  <th className={`${th} hidden text-right lg:table-cell`}>Pontos</th>
                  <th className={`${th} text-right`}>
                    <span className="sr-only">Ações</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((p) => {
                  const earn = earnPerSale(p);
                  const busy = writing.has(p.id);
                  const again = Boolean(p.published_at); // published: only a person drafts it again
                  return (
                    <tr key={p.id} className={cn("transition-colors hover:bg-raised/60", p.excluded && "opacity-45", p.pinned && "bg-primary/5")}>
                      <td className={td}>
                        <div className="flex items-center gap-3.5">
                          {p.image_url ? (
                            <img src={p.image_url} alt="" loading="lazy" className="size-14 shrink-0 rounded-lg object-cover ring-1 ring-line" />
                          ) : (
                            <span className="size-14 shrink-0 rounded-lg bg-raised" />
                          )}
                          <div className="min-w-0">
                            <a href={p.url} target="_blank" rel="noreferrer" className="line-clamp-2 max-w-xl font-medium hover:text-primary-text 2xl:max-w-3xl">
                              {p.title}
                            </a>
                            <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-0.5 text-xs text-muted">
                              {p.published_at && (
                                <Link
                                  to="/publicados"
                                  className="inline-flex items-center gap-1 whitespace-nowrap rounded bg-earned/10 px-1.5 py-0.5 font-semibold text-earned ring-1 ring-earned/30 hover:bg-earned/15"
                                >
                                  <Send className="size-3.5" aria-hidden />
                                  Publicado em {untilDay(p.published_at)}
                                </Link>
                              )}
                              {p.rating ? (
                                <span className="inline-flex items-center gap-1 text-ink">
                                  <Star className="size-3.5 fill-tag text-tag" aria-hidden />
                                  {p.rating.toLocaleString("pt-BR")}
                                </span>
                              ) : null}
                              {p.sales !== null && <span>{p.sales.toLocaleString("pt-BR")} vendidos</span>}
                              {p.discount_rate > 0 && <span className="font-semibold text-earned">{p.discount_rate}% OFF</span>}
                              {seal(p) && <span className="rounded bg-raised px-1.5 py-0.5 font-medium text-ink ring-1 ring-line">{seal(p)}</span>}
                              {p.shop_name && (
                                <span className="inline-flex min-w-0 items-center gap-1">
                                  <Store className="size-3.5 shrink-0" aria-hidden />
                                  <span className="truncate">{p.shop_name}</span>
                                </span>
                              )}
                              <span className="sm:hidden">{p.price === null ? "" : formatBRL(p.price)}</span>
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className={`${td} hidden whitespace-nowrap text-right font-semibold sm:table-cell`}>
                        {p.price === null ? "—" : formatBRL(p.price)}
                      </td>
                      <td className={`${td} whitespace-nowrap text-right`}>
                        {earn === null ? (
                          "—"
                        ) : (
                          <div className="flex flex-col items-end gap-1">
                            <PriceTag value={earn} size="text-2xl" hole="var(--surface)" />
                            <span className="text-xs text-muted">
                              {formatPercent(p.commission_rate)}
                              {Number(p.extra_commission_rate) > 0 && (
                                <span className="text-earned"> ({formatPercent(p.extra_commission_rate)} da loja)</span>
                              )}
                            </span>
                            {p.period_end && Number(p.extra_commission_rate) > 0 && (
                              <span className="text-xs text-muted">comissão extra até {untilDay(p.period_end)}</span>
                            )}
                          </div>
                        )}
                      </td>
                      <td className={`${td} hidden text-right text-muted lg:table-cell`}>
                        {p.score === null ? "—" : (p.score % 10).toFixed(2)}
                      </td>
                      <td className={`${td} text-right`}>
                        <div className="flex items-center justify-end gap-1">
                          {p.draft || drafted[p.id] ? (
                            <Button asChild size="sm" variant="ghost" className="text-earned">
                              <Link to={draftHref((p.draft ?? drafted[p.id])!)}>
                                <Check />
                                Em rascunhos
                              </Link>
                            </Button>
                          ) : (
                            <Button
                              size="sm"
                              variant="quiet"
                              disabled={busy || p.excluded}
                              aria-busy={busy}
                              aria-label={busy ? "Escrevendo rascunho" : again ? "Postar de novo" : "Criar rascunho"}
                              onClick={() => createDraft(p)}
                            >
                              {busy ? <LoaderCircle className="animate-spin" /> : again ? <Repeat /> : <PenLine />}
                              <span className="hidden md:inline">{busy ? "Escrevendo…" : again ? "Postar de novo" : "Criar rascunho"}</span>
                            </Button>
                          )}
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
                  );
                })}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </Page>
  );
}
