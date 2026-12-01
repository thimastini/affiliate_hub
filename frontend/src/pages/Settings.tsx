import { useEffect, useState } from "react";
import type { Niche, PostingWindow } from "../api/client";
import { useSaveNiches, useSaveSchedules, useSaveWindow, useSettings } from "../api/hooks";
import { Button, ErrorNote, Loading, PageHeader } from "../ui";
import { AiModels } from "./AiModels";
import { jobNames } from "./Jobs";

const input = "rounded-md bg-surface px-3 py-2 ring-1 ring-line";

function Section({ title, intro, children }: { title: string; intro?: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-4 border-b border-line py-8 md:grid-cols-[16rem_1fr]">
      <div>
        <h2 className="font-display text-lg font-semibold">{title}</h2>
        {intro && <p className="mt-1 text-sm text-muted">{intro}</p>}
      </div>
      <div className="min-w-0 space-y-4">{children}</div>
    </section>
  );
}

function Saved({ show }: { show: boolean }) {
  return show ? <span className="text-sm font-semibold text-earned">Salvo</span> : null;
}

function NichesEditor({ initial }: { initial: Niche[] }) {
  const [niches, setNiches] = useState(initial.map((n) => ({ ...n, kw: n.keywords.join(", ") })));
  const save = useSaveNiches();
  const update = (i: number, patch: Partial<(typeof niches)[number]>) =>
    setNiches(niches.map((n, j) => (j === i ? { ...n, ...patch } : n)));

  return (
    <>
      {niches.map((n, i) => (
        <div key={n.id ?? `new-${i}`} className="grid gap-2 md:grid-cols-[12rem_1fr_auto] md:items-center">
          <label>
            <span className="sr-only">Nome do nicho</span>
            <input className={`${input} w-full`} value={n.name} onChange={(e) => update(i, { name: e.target.value })} />
          </label>
          <label>
            <span className="sr-only">Palavras-chave de {n.name}</span>
            <input
              className={`${input} w-full`}
              value={n.kw}
              placeholder="organizador cozinha, porta temperos"
              onChange={(e) => update(i, { kw: e.target.value })}
            />
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="accent-ink" checked={n.enabled} onChange={(e) => update(i, { enabled: e.target.checked })} />
            Ativo
          </label>
        </div>
      ))}
      <div className="flex items-center gap-2">
        <Button onClick={() => setNiches([...niches, { name: "", keywords: [], kw: "", enabled: true }])}>Adicionar nicho</Button>
        <Button
          variant="primary"
          disabled={save.isPending}
          onClick={() =>
            save.mutate(
              niches
                .filter((n) => n.name.trim())
                .map(({ kw, ...n }) => ({ ...n, keywords: kw.split(",").map((k) => k.trim()).filter(Boolean) })),
            )
          }
        >
          Salvar nichos
        </Button>
        <Saved show={save.isSuccess} />
      </div>
      <ErrorNote error={save.error} />
    </>
  );
}

function SchedulesEditor({ initial }: { initial: Record<string, string> }) {
  const [crons, setCrons] = useState(initial);
  const save = useSaveSchedules();
  useEffect(() => setCrons(initial), [initial]);
  return (
    <>
      {Object.entries(crons).map(([name, cron]) => (
        <label key={name} className="grid gap-1 md:grid-cols-[12rem_14rem] md:items-center">
          <span className="font-medium">{jobNames[name]?.label ?? name}</span>
          <input className={`${input} nums`} value={cron} onChange={(e) => setCrons({ ...crons, [name]: e.target.value })} />
        </label>
      ))}
      <p className="text-sm text-muted">
        Formato cron: minuto, hora, dia, mês, dia da semana (0 ou 7 = domingo). "0 7 * * *" é todo dia às 07:00; "0 9 * * 1-5", dias úteis às 09:00.
      </p>
      <div className="flex items-center gap-2">
        <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(crons)}>
          Salvar agenda
        </Button>
        <Saved show={save.isSuccess} />
      </div>
      <ErrorNote error={save.error} />
    </>
  );
}

function WindowEditor({ initial }: { initial: PostingWindow }) {
  const [w, setW] = useState(initial);
  const save = useSaveWindow();
  const field = (key: keyof PostingWindow, label: string, max: number, min = 0) => (
    <label className="text-sm">
      <span className="mb-1 block font-semibold">{label}</span>
      <input
        type="number"
        min={min}
        max={max}
        className={`${input} nums w-28`}
        value={w[key]}
        onChange={(e) => setW({ ...w, [key]: Number(e.target.value) })}
      />
    </label>
  );
  return (
    <>
      <div className="flex flex-wrap gap-4">
        {field("start_hour", "Primeiro post (hora)", 23)}
        {field("end_hour", "Último post (hora)", 23)}
        {field("interval_minutes", "Intervalo (minutos)", 1440, 5)}
      </div>
      <div className="flex items-center gap-2">
        <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(w)}>
          Salvar horários
        </Button>
        <Saved show={save.isSuccess} />
      </div>
      <ErrorNote error={save.error} />
    </>
  );
}

export default function Settings() {
  const { data, isLoading, error } = useSettings();
  if (isLoading || !data) return <Loading />;
  const c = data.connectors;
  return (
    <>
      <PageHeader title="Ajustes" />
      <ErrorNote error={error} />
      <Section
        title="Conexões"
        intro="Chaves ficam no arquivo .env do servidor e nunca aparecem aqui."
      >
        <ul className="space-y-2">
          <li>
            <strong>Shopee:</strong>{" "}
            {c.shopee === "configured" ? "conectada à API de afiliados." : "sem chaves, usando dados de exemplo."}
          </li>
          <li>
            <strong>Telegram:</strong>{" "}
            {c.telegram === "configured" ? "bot e canal configurados." : "bot ou canal não configurado."}
          </li>
          <li>
            <strong>Publicação:</strong>{" "}
            {c.publish_enabled ? "ativa, posts são enviados de verdade." : "desativada, posts só são simulados."}
          </li>
        </ul>
      </Section>
      <Section title="Modelos de IA" intro="Quem escreve os textos dos rascunhos. A lista grátis vem primeiro; a paga é o reserva.">
        <AiModels />
      </Section>
      <Section title="Nichos" intro="A busca de ofertas usa as palavras-chave dos nichos ativos, separadas por vírgula.">
        <NichesEditor initial={data.niches} />
      </Section>
      <Section title="Horários de publicação" intro="Os posts aprovados ocupam o próximo horário livre dentro desta janela.">
        <WindowEditor initial={data.posting_window} />
      </Section>
      <Section title="Agenda das rotinas" intro="Horário de São Paulo.">
        <SchedulesEditor initial={data.schedules} />
      </Section>
    </>
  );
}
