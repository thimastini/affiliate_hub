import { CalendarClock, ChartArea, Clock, FileText, FlaskConical, Package, Send, Store, TriangleAlert } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link } from "react-router";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useJobs, useNavCounts, useOverview, useSettings } from "../api/hooks";
import { Segmented } from "../components/ui/controls";
import { channelNames } from "../lib/channels";
import { fillDays, formatBRL, formatDay } from "../lib/format";
import { useSampleData } from "../lib/sample";
import { type TodayItem, todayItems } from "../lib/today";
import { cn } from "../lib/utils";
import { Empty, ErrorNote, Loading, Page, PageHeader, Panel, PriceTag, Skeleton } from "../ui";
import { SetupSteps } from "./SetupSteps";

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
  rows: { key: string | number; label: string; commission: number; orders: number; note?: string }[];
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
                {r.note && <span className="text-xs text-muted">{r.note}</span>}
                <span className="w-20 text-right text-xs text-muted">
                  {r.orders} {r.orders === 1 ? "pedido" : "pedidos"}
                </span>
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

const itemIcons: Record<string, ReactNode> = {
  review: <FileText />,
  failed: <TriangleAlert />,
  jobs: <CalendarClock />,
  next: <Clock />,
  test: <FlaskConical />,
};
const itemTones: Record<TodayItem["tone"], string> = {
  todo: "text-ink [&_svg]:text-primary",
  fail: "text-fail",
  warn: "text-warn",
  quiet: "text-muted",
};
const setupSteps = {
  shopee: { text: "Ligue a Shopee e salve suas chaves", to: "/ajustes/integracoes#shopee" },
  telegram: { text: "Ligue o Telegram e conecte seu canal", to: "/ajustes/integracoes#telegram" },
  live: { text: "Ligue Publicar de verdade", to: "/ajustes/publicacao" },
};

/** What waits on the person today, or the setup steps while the account can't post yet. Hidden when there's nothing. */
function TodayStrip() {
  const failedJobs = useJobs().data?.filter((j) => j.last_run?.status === "failed").length ?? 0;
  const { setup, items } = todayItems(useNavCounts().data, failedJobs, useSettings().data?.connectors);
  if (!setup && items.length === 0) return null;
  return (
    <Panel className="mb-8 p-5">
      <h2 className="mb-3 font-display text-base font-semibold">{setup ? "Para começar" : "Hoje"}</h2>
      {setup && (
        <div className="mb-4">
          <SetupSteps
            steps={setup.map((step) => ({
              done: step.done,
              children: step.done ? (
                <span className="text-muted line-through">{setupSteps[step.key].text}</span>
              ) : (
                <Link to={setupSteps[step.key].to} className="font-semibold underline-offset-2 hover:underline">
                  {setupSteps[step.key].text}
                </Link>
              ),
            }))}
          />
        </div>
      )}
      {items.length > 0 && (
        <ul className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
          {items.map((item) => (
            <li key={item.key}>
              <Link
                to={item.to}
                className={cn(
                  "inline-flex items-center gap-2 font-semibold underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-primary [&_svg]:size-4",
                  itemTones[item.tone],
                )}
              >
                {itemIcons[item.key]}
                {item.text}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** "+18% vs 30 dias antes"; nothing when the previous period made nothing to compare with. */
function Change({ total, previous, days }: { total: number; previous: number; days: string }) {
  if (previous <= 0) return null;
  const pct = Math.round(((total - previous) / previous) * 100);
  return (
    <p className={cn("nums mt-2 text-sm font-semibold", pct >= 0 ? "text-earned" : "text-muted")}>
      {pct >= 0 ? "+" : "−"}
      {Math.abs(pct)}% vs {days} dias antes
    </p>
  );
}

export default function Overview() {
  const [days, setDays] = useState("30");
  const [fixture] = useSampleData();
  const { data, isLoading, error } = useOverview(Number(days), fixture);

  return (
    <Page>
      <PageHeader title="Resultados">
        <Segmented
          label="Período"
          value={days}
          onChange={setDays}
          options={["7", "30", "90"].map((d) => ({ value: d, label: `${d} dias` }))}
        />
      </PageHeader>
      <ErrorNote error={error} />
      <TodayStrip />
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
              <Change total={Number(data.total)} previous={Number(data.previous_total)} days={days} />
            </div>
            <div className="flex flex-wrap gap-x-8 gap-y-4 pb-2">
              <Stat label="confirmado" value={formatBRL(data.confirmed)} />
              <Stat label="a confirmar" value={formatBRL(data.pending)} />
              <Stat label={data.orders === 1 ? "pedido" : "pedidos"} value={data.orders} />
              <Stat label={data.posts === 1 ? "post" : "posts"} value={data.posts} />
              {data.posts > 0 && <Stat label="por post" value={formatBRL(Number(data.total) / data.posts)} />}
              {Number(data.unattributed) > 0 && (
                <Stat label="sem post identificado" value={formatBRL(data.unattributed)} />
              )}
            </div>
          </section>

          {data.orders === 0 && data.by_day.length === 0 ? (
            <Empty title={`Nenhuma venda nos últimos ${days} dias`} icon={<ChartArea />}>
              {fixture
                ? "Esta conta ainda não tem dados de exemplo: eles vêm dos posts publicados em modo de teste."
                : 'Aparecem quando "Importar comissões" encontrar pedidos dos seus links.'}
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
                  rows={data.top_posts.map((r) => ({
                    key: r.post_id,
                    label: `${channelNames[r.channel] ?? r.channel} ${r.sub_id}`,
                    note: r.clicks === undefined ? undefined : `${r.clicks} ${r.clicks === 1 ? "clique" : "cliques"}`,
                    ...r,
                  }))}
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
