import { CircleCheck, CircleDashed, Plus, Save } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { toast } from "sonner";
import type { Niche, PostingWindow } from "../api/client";
import { useSaveNiches, useSaveSchedules, useSaveWindow, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Switch } from "../components/ui/controls";
import { Field, Input } from "../components/ui/field";
import { ErrorNote, Loading, PageHeader, Panel } from "../ui";
import { AiModels } from "./AiModels";
import { BioSettings } from "./BioSettings";
import { TikTokSettings } from "./TikTokSettings";
import { jobNames } from "./Jobs";

const sections = [
  { id: "conexoes", label: "Conexões" },
  { id: "ia", label: "Modelos de IA" },
  { id: "bio", label: "Página de links" },
  { id: "tiktok", label: "TikTok" },
  { id: "nichos", label: "Nichos" },
  { id: "horarios", label: "Horários de publicação" },
  { id: "agenda", label: "Agenda das rotinas" },
];

function Section({ id, title, intro, children }: { id: string; title: string; intro?: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-8">
      <h2 className="font-display text-xl font-semibold">{title}</h2>
      {intro && <p className="mt-1 max-w-2xl text-sm text-muted">{intro}</p>}
      <Panel className="mt-4 space-y-5 p-5">{children}</Panel>
    </section>
  );
}

/** Shows a toast for a save mutation and returns its options. */
const saved = (what: string) => ({
  onSuccess: () => toast.success(`${what} salvos`),
  onError: (e: Error) => toast.error(e.message),
});

function NichesEditor({ initial }: { initial: Niche[] }) {
  const [niches, setNiches] = useState(initial.map((n) => ({ ...n, kw: n.keywords.join(", ") })));
  const save = useSaveNiches();
  const update = (i: number, patch: Partial<(typeof niches)[number]>) =>
    setNiches(niches.map((n, j) => (j === i ? { ...n, ...patch } : n)));

  return (
    <>
      <div className="space-y-3">
        {niches.map((n, i) => (
          <div key={n.id ?? `new-${i}`} className="grid gap-2 md:grid-cols-[12rem_1fr_auto] md:items-center">
            <label>
              <span className="sr-only">Nome do nicho</span>
              <Input value={n.name} placeholder="Nome" onChange={(e) => update(i, { name: e.target.value })} />
            </label>
            <label>
              <span className="sr-only">Palavras-chave de {n.name}</span>
              <Input value={n.kw} placeholder="organizador cozinha, porta temperos" onChange={(e) => update(i, { kw: e.target.value })} />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <Switch checked={n.enabled} onCheckedChange={(enabled) => update(i, { enabled })} />
              Ativo
            </label>
          </div>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <Button onClick={() => setNiches([...niches, { name: "", keywords: [], kw: "", enabled: true }])}>
          <Plus /> Adicionar nicho
        </Button>
        <Button
          variant="primary"
          disabled={save.isPending}
          onClick={() =>
            save.mutate(
              niches
                .filter((n) => n.name.trim())
                .map(({ kw, ...n }) => ({ ...n, keywords: kw.split(",").map((k) => k.trim()).filter(Boolean) })),
              saved("Nichos"),
            )
          }
        >
          <Save /> Salvar nichos
        </Button>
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
      <div className="grid gap-3 sm:grid-cols-2">
        {Object.entries(crons).map(([name, cron]) => (
          <Field key={name} label={jobNames[name]?.label ?? name}>
            <Input className="nums font-mono text-sm" value={cron} onChange={(e) => setCrons({ ...crons, [name]: e.target.value })} />
          </Field>
        ))}
      </div>
      <p className="text-sm text-muted">
        Formato cron: minuto, hora, dia, mês, dia da semana (0 ou 7 = domingo). "0 7 * * *" é todo dia às 07:00; "0 9 * * 1-5", dias úteis às 09:00.
      </p>
      <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(crons, saved("Horários das rotinas"))}>
        <Save /> Salvar agenda
      </Button>
      <ErrorNote error={save.error} />
    </>
  );
}

function WindowEditor({ initial }: { initial: PostingWindow }) {
  const [w, setW] = useState(initial);
  const save = useSaveWindow();
  const field = (key: keyof PostingWindow, label: string, max: number, min = 0) => (
    <Field label={label}>
      <Input type="number" min={min} max={max} className="nums w-32" value={w[key]} onChange={(e) => setW({ ...w, [key]: Number(e.target.value) })} />
    </Field>
  );
  return (
    <>
      <div className="flex flex-wrap gap-5">
        {field("start_hour", "Primeiro post (hora)", 23)}
        {field("end_hour", "Último post (hora)", 23)}
        {field("interval_minutes", "Intervalo (minutos)", 1440, 5)}
      </div>
      <p className="text-sm text-muted">
        Hoje: um post a cada {w.interval_minutes} min, das {String(w.start_hour).padStart(2, "0")}:00 às {String(w.end_hour).padStart(2, "0")}:00.
      </p>
      <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(w, saved("Horários"))}>
        <Save /> Salvar horários
      </Button>
      <ErrorNote error={save.error} />
    </>
  );
}

function Connection({ ok, name, children }: { ok: boolean; name: string; children: ReactNode }) {
  return (
    <li className="flex items-start gap-3">
      {ok ? <CircleCheck className="mt-0.5 size-5 shrink-0 text-earned" /> : <CircleDashed className="mt-0.5 size-5 shrink-0 text-muted" />}
      <span>
        <strong className="block">{name}</strong>
        <span className="text-sm text-muted">{children}</span>
      </span>
    </li>
  );
}

export default function Settings() {
  const { data, isLoading, error } = useSettings();
  if (error || isLoading || !data)
    return (
      <>
        <PageHeader title="Ajustes" />
        {error ? <ErrorNote error={error} /> : <Loading rows={5} />}
      </>
    );
  const c = data.connectors;
  return (
    <>
      <PageHeader title="Ajustes" />
      <div className="grid gap-10 lg:grid-cols-[11rem_1fr]">
        <nav aria-label="Seções" className="hidden lg:block">
          <ul className="sticky top-10 space-y-1 text-sm">
            {sections.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`} className="block rounded-md px-2 py-1.5 text-muted hover:bg-raised hover:text-ink">
                  {s.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0 space-y-12">
          <Section id="conexoes" title="Conexões" intro="Chaves ficam no arquivo .env do servidor e nunca aparecem aqui.">
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Connection ok={c.shopee === "configured"} name="Shopee">
                {c.shopee === "configured" ? "Conectada à API de afiliados." : "Sem chaves, usando dados de exemplo."}
              </Connection>
              <Connection ok={c.telegram === "configured"} name="Telegram">
                {c.telegram === "configured" ? "Bot e canal configurados." : "Bot ou canal não configurado."}
              </Connection>
              <Connection ok={c.pinterest !== "missing"} name="Pinterest">
                {c.pinterest === "configured"
                  ? "Conectado: os pins saem no seu perfil."
                  : c.pinterest === "sandbox"
                    ? "Sandbox: os pins só aparecem para você, para testar."
                    : "Sem token ou pasta (board). Veja docs/11-pinterest-setup.md."}
              </Connection>
              <Connection ok={c.publish_enabled} name="Publicação">
                {c.publish_enabled ? "Ativa: posts são enviados de verdade." : "Desativada: posts só são simulados."}
              </Connection>
            </ul>
          </Section>
          <Section id="ia" title="Modelos de IA" intro="Quem escreve os textos dos rascunhos.">
            <AiModels />
          </Section>
          <Section id="bio" title="Página de links" intro="A página pública do link na bio, com cada achado, seu número e seu link.">
            <BioSettings />
          </Section>
          <Section id="tiktok" title="TikTok" intro="Como os posts chegam ao TikTok. Dá para testar os dois modos e trocar quando quiser.">
            <TikTokSettings />
          </Section>
          <Section id="nichos" title="Nichos" intro="A busca de ofertas usa as palavras-chave dos nichos ativos, separadas por vírgula.">
            <NichesEditor initial={data.niches} />
          </Section>
          <Section id="horarios" title="Horários de publicação" intro="Os posts aprovados ocupam o próximo horário livre dentro desta janela.">
            <WindowEditor initial={data.posting_window} />
          </Section>
          <Section id="agenda" title="Agenda das rotinas" intro="Horário de São Paulo.">
            <SchedulesEditor initial={data.schedules} />
          </Section>
        </div>
      </div>
    </>
  );
}
