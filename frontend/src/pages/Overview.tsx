import { ChartArea, Package, Send, Store } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOverview } from "../api/hooks";
import { Segmented, SwitchRow } from "../components/ui/controls";
import { channelNames } from "../lib/channels";
import { fillDays, formatBRL, formatDay } from "../lib/format";
import { Empty, ErrorNote, Loading, Page, PageHeader, Panel, PriceTag, Skeleton } from "../ui";

const programNames: Record<string, string> = { shopee: "Shopee", fixture: "Dados de exemplo" };

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="border-l border-line pl-4">
      <p className="nums font-display text-2xl font-semibold leading-tight">{value}</p>
      <p className="text-sm text-muted">{label}</p>
    </div>
  );
}

function Ranking(props: {
  title: string;
  icon: ReactNode;
  rows: { key: string | number; label: string; commission: number; orders: number }[];
  empty: string;
}) {
  const max = Math.max(...props.rows.map((r) => Number(r.commission)), 0);
  return (
    <Panel className="p-5">
      <h2 className="mb-4 flex items-center gap-2 font-display text-base font-semibold [&_svg]:size-4 [&_svg]:text-muted">
        {props.icon}
        {props.title}
      </h2>
      {props.rows.length === 0 ? (
        <p className="text-sm text-muted">{props.empty}</p>
      ) : (
        <ol className="space-y-3">
          {props.rows.map((r) => (
            <li key={r.key} className="nums">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="min-w-0 truncate" title={r.label}>
                  {r.label}
                </span>
                <span className="shrink-0 font-semibold">{formatBRL(r.commission)}</span>
              </div>
              {/* Bar length is this row's share of the best row, so the ranking reads at a glance. */}
              <div className="mt-1.5 flex items-center gap-2">
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-raised">
                  <div className="h-full rounded-full bg-earned" style={{ width: `${max ? (Number(r.commission) / max) * 100 : 0}%` }} />
                </div>
                <span className="w-20 text-right text-xs text-muted">{r.orders} pedidos</span>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg bg-raised px-3 py-2 text-sm shadow-lg ring-1 ring-line">
      <p className="text-muted">{formatDay(String(label))}</p>
      <p className="nums font-semibold">{formatBRL(payload[0].value)}</p>
    </div>
  );
}

export default function Overview() {
  const [days, setDays] = useState("30");
  const [fixture, setFixture] = useState(false);
  const { data, isLoading, error } = useOverview(Number(days), fixture);

  return (
    <Page>
      <PageHeader title="Resultados">
        <SwitchRow checked={fixture} onCheckedChange={setFixture} label="Dados de exemplo" />
        <Segmented
          label="Período"
          value={days}
          onChange={setDays}
          options={["7", "30", "90"].map((d) => ({ value: d, label: `${d} dias` }))}
        />
      </PageHeader>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <div className="delayed-show space-y-6">
          <Skeleton className="h-28 w-80" />
          <Loading rows={2} />
        </div>
      ) : (
        <div className="space-y-8">
          <section aria-label="Comissão no período" className="flex flex-wrap items-end gap-x-12 gap-y-6">
            <div>
              <p className="mb-3 text-muted">Comissão nos últimos {days} dias</p>
              <PriceTag value={data.total} size="text-7xl md:text-8xl" />
            </div>
            <div className="flex flex-wrap gap-x-8 gap-y-4 pb-2">
              <Stat label="pedidos" value={data.orders} />
              <Stat label="por pedido, em média" value={data.orders ? formatBRL(Number(data.total) / data.orders) : "—"} />
              {Number(data.unattributed) > 0 && (
                <Stat label="sem post identificado" value={formatBRL(data.unattributed)} />
              )}
            </div>
          </section>

          {data.orders === 0 && data.by_day.length === 0 ? (
            <Empty title={`Nenhuma venda nos últimos ${days} dias`} icon={<ChartArea />}>
              {fixture
                ? "Esta conta ainda não tem dados de exemplo: eles vêm dos posts publicados em modo de teste."
                : 'Aparecem quando "Importar comissões" encontrar pedidos dos seus links. Ligue "Dados de exemplo" para ver um exemplo.'}
            </Empty>
          ) : (
            <>
              <Panel className="p-5">
                <h2 className="mb-4 flex items-center gap-2 font-display text-base font-semibold">
                  <ChartArea className="size-4 text-muted" /> Comissão por dia
                </h2>
                {data.by_day.length === 0 ? (
                  <Empty title="Nenhuma venda no período">
                    Aparecem quando "Importar comissões" encontrar pedidos dos seus links.
                  </Empty>
                ) : (
                  <div className="h-64 2xl:h-80">
                    <ResponsiveContainer>
                      <AreaChart data={fillDays(data.start, data.end, data.by_day)} margin={{ left: 0, right: 8, top: 8 }}>
                        <defs>
                          <linearGradient id="commissionFill" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" style={{ stopColor: "var(--success)", stopOpacity: 0.35 }} />
                            <stop offset="100%" style={{ stopColor: "var(--success)", stopOpacity: 0 }} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
                        <XAxis dataKey="day" tickFormatter={formatDay} stroke="var(--muted)" fontSize={12} tickLine={false} axisLine={false} />
                        <YAxis
                          tickFormatter={(v) => formatBRL(v).replace(",00", "")}
                          stroke="var(--muted)"
                          fontSize={12}
                          width={72}
                          tickLine={false}
                          axisLine={false}
                        />
                        <Tooltip content={<ChartTooltip />} cursor={{ stroke: "var(--border)" }} />
                        <Area type="monotone" dataKey="commission" name="Comissão" stroke="var(--success)" strokeWidth={2} fill="url(#commissionFill)" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Panel>

              <div className="grid gap-5 md:grid-cols-2 3xl:grid-cols-4">
                <Ranking
                  title="Posts que mais renderam"
                  icon={<Send />}
                  empty="Nenhum post com vendas ainda."
                  rows={data.top_posts.map((r) => ({ key: r.post_id, label: `${channelNames[r.channel] ?? r.channel} ${r.sub_id}`, ...r }))}
                />
                <Ranking
                  title="Produtos que mais renderam"
                  icon={<Package />}
                  empty="Nenhum produto com vendas ainda."
                  rows={data.top_products.map((r) => ({ key: r.product_id, label: r.title, ...r }))}
                />
                <Ranking
                  title="Por canal"
                  icon={<Send />}
                  empty="Nenhuma venda atribuída a um canal ainda."
                  rows={data.by_channel.map((r) => ({ key: r.channel, label: channelNames[r.channel] ?? r.channel, ...r }))}
                />
                <Ranking
                  title="Por programa"
                  icon={<Store />}
                  empty="Nenhum programa com vendas no período."
                  rows={data.by_program.map((r) => ({ key: r.program, label: programNames[r.program] ?? r.program, ...r }))}
                />
              </div>
            </>
          )}
        </div>
      )}
    </Page>
  );
}
