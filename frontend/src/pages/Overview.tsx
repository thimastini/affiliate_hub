import { useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useOverview } from "../api/hooks";
import { formatBRL, formatDay } from "../lib/format";
import { Empty, ErrorNote, Loading, PageHeader, PriceTag, td, th } from "../ui";

const ranges = [7, 30, 90];
const channelNames: Record<string, string> = { telegram: "Telegram" };
const programNames: Record<string, string> = { shopee: "Shopee", fixture: "Dados de exemplo" };

/** Days without sales are zero, not missing: otherwise the chart draws lines across them. */
function fillDays(start: string, end: string, byDay: { day: string; commission: number }[]) {
  const known = new Map(byDay.map((d) => [d.day, Number(d.commission)]));
  const out = [];
  for (let t = Date.parse(`${start}T00:00:00Z`); t <= Date.parse(`${end}T00:00:00Z`); t += 86_400_000) {
    const day = new Date(t).toISOString().slice(0, 10);
    out.push({ day, commission: known.get(day) ?? 0 });
  }
  return out;
}

function RangePicker({ days, onChange }: { days: number; onChange: (d: number) => void }) {
  return (
    <div role="radiogroup" aria-label="Período" className="inline-flex rounded-md bg-surface p-0.5 ring-1 ring-line">
      {ranges.map((d) => (
        <button
          key={d}
          type="button"
          role="radio"
          aria-checked={days === d}
          onClick={() => onChange(d)}
          className={`rounded px-3 py-1 text-sm font-semibold ${days === d ? "bg-ink text-white" : "text-muted hover:text-ink"}`}
        >
          {d} dias
        </button>
      ))}
    </div>
  );
}

function SmallTable({
  title,
  rows,
  empty,
}: {
  title: string;
  rows: { key: string | number; label: string; commission: number; orders: number }[];
  empty: string;
}) {
  return (
    <section>
      <h2 className="mb-2 font-display text-lg font-semibold">{title}</h2>
      {rows.length === 0 ? (
        <p className="text-muted">{empty}</p>
      ) : (
        <table className="w-full nums">
          <thead className="border-b border-line">
            <tr>
              <th className={th}>Item</th>
              <th className={`${th} text-right`}>Pedidos</th>
              <th className={`${th} text-right`}>Comissão</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((r) => (
              <tr key={r.key}>
                <td className={`${td} max-w-xs truncate`} title={r.label}>
                  {r.label}
                </td>
                <td className={`${td} text-right`}>{r.orders}</td>
                <td className={`${td} text-right font-semibold`}>{formatBRL(r.commission)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

export default function Overview() {
  const [days, setDays] = useState(30);
  const [fixture, setFixture] = useState(false);
  const { data, isLoading, error } = useOverview(days, fixture);

  return (
    <>
      <PageHeader title="Resultados">
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={fixture} onChange={(e) => setFixture(e.target.checked)} className="accent-ink" />
          Incluir dados de exemplo
        </label>
        <RangePicker days={days} onChange={setDays} />
      </PageHeader>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading />
      ) : (
        <div className="space-y-12">
          <section aria-label="Comissão no período" className="flex flex-wrap items-end gap-x-8 gap-y-3">
            <PriceTag value={data.total} size="text-7xl md:text-8xl" />
            <p className="max-w-sm pb-2 text-lg text-muted">
              em comissão nos últimos {days} dias, de{" "}
              <strong className="text-ink">{data.orders} pedidos</strong>.
              {Number(data.unattributed) > 0 && (
                <> {formatBRL(data.unattributed)} vieram de links sem post identificado.</>
              )}
            </p>
          </section>

          <section>
            <h2 className="mb-3 font-display text-lg font-semibold">Comissão por dia</h2>
            {data.by_day.length === 0 ? (
              <Empty title="Nenhuma venda no período">
                As comissões aparecem aqui depois que a rotina "Importar comissões" encontra pedidos dos seus links.
              </Empty>
            ) : (
              <div className="h-64 rounded-lg bg-surface p-4 ring-1 ring-line">
                <ResponsiveContainer>
                  <AreaChart data={fillDays(data.start, data.end, data.by_day)}>
                    <CartesianGrid stroke="#d7dde6" vertical={false} />
                    <XAxis dataKey="day" tickFormatter={formatDay} stroke="#5b6478" fontSize={12} />
                    <YAxis tickFormatter={(v) => formatBRL(v).replace(",00", "")} stroke="#5b6478" fontSize={12} width={72} />
                    <Tooltip formatter={(v) => formatBRL(Number(v))} labelFormatter={(l) => formatDay(String(l))} />
                    <Area type="linear" dataKey="commission" name="Comissão" stroke="#14213d" strokeWidth={2} fill="#ffd23f" fillOpacity={0.55} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <div className="grid gap-10 md:grid-cols-2">
            <SmallTable
              title="Por canal"
              empty="Nenhuma venda atribuída a um canal ainda."
              rows={data.by_channel.map((r) => ({ key: r.channel, label: channelNames[r.channel] ?? r.channel, ...r }))}
            />
            <SmallTable
              title="Por programa"
              empty="Nenhum programa com vendas no período."
              rows={data.by_program.map((r) => ({ key: r.program, label: programNames[r.program] ?? r.program, ...r }))}
            />
            <SmallTable
              title="Posts que mais renderam"
              empty="Nenhum post com vendas ainda."
              rows={data.top_posts.map((r) => ({ key: r.post_id, label: `${channelNames[r.channel] ?? r.channel} ${r.sub_id}`, ...r }))}
            />
            <SmallTable
              title="Produtos que mais renderam"
              empty="Nenhum produto com vendas ainda."
              rows={data.top_products.map((r) => ({ key: r.product_id, label: r.title, ...r }))}
            />
          </div>
        </div>
      )}
    </>
  );
}
