import { Plus, Save } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { toast } from "sonner";
import type { Niche, PostingWindow, SettingsData } from "../api/client";
import { useSaveDraftsPerDay, useSaveNiches, useSaveSchedules, useSaveWindow, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Switch } from "../components/ui/controls";
import { Field, Input, Select } from "../components/ui/field";
import { ALL_DAYS, DAY_NAMES, EVERY_HOURS, EVERY_MINUTES, type Schedule, describeSchedule, fromCron, toCron } from "../lib/schedule";
import { cn } from "../lib/utils";
import { ErrorNote, Loading, Page, PageHeader, Panel } from "../ui";
import { AccountSettings } from "./AccountSettings";
import { AiModels } from "./AiModels";
import { BioSettings } from "./BioSettings";
import { Integrations } from "./Integrations";
import { PublishingSettings } from "./PublishingSettings";
import { jobNames } from "./Jobs";

const sections = [
  { id: "publicacao", label: "Publicação" },
  { id: "integracoes", label: "Integrações" },
  { id: "ia", label: "Modelos de IA" },
  { id: "bio", label: "Página de links" },
  { id: "rascunhos", label: "Rascunhos por dia" },
  { id: "nichos", label: "Nichos" },
  { id: "horarios", label: "Horários de publicação" },
  { id: "agenda", label: "Agenda das rotinas" },
  { id: "conta", label: "Sua conta" },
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

function NichesEditor({ initial, moods }: { initial: Niche[]; moods: SettingsData["moods"] }) {
  const [niches, setNiches] = useState(initial.map((n) => ({ ...n, kw: n.keywords.join(", ") })));
  const save = useSaveNiches();
  const update = (i: number, patch: Partial<(typeof niches)[number]>) =>
    setNiches(niches.map((n, j) => (j === i ? { ...n, ...patch } : n)));

  return (
    <>
      <div className="space-y-3">
        <div aria-hidden="true" className="hidden gap-2 text-xs font-semibold text-muted md:grid md:grid-cols-[12rem_1fr_9rem_5.5rem]">
          <span>Nome</span>
          <span>Palavras-chave</span>
          <span>Música dos vídeos</span>
        </div>
        {niches.map((n, i) => (
          <div key={n.id ?? `new-${i}`} className="grid gap-2 md:grid-cols-[12rem_1fr_9rem_5.5rem] md:items-center">
            <label>
              <span className="sr-only">Nome do nicho</span>
              <Input value={n.name} placeholder="Nome" onChange={(e) => update(i, { name: e.target.value })} />
            </label>
            <label>
              <span className="sr-only">Palavras-chave de {n.name}</span>
              <Input value={n.kw} placeholder="organizador cozinha, porta temperos" onChange={(e) => update(i, { kw: e.target.value })} />
            </label>
            <label>
              <span className="sr-only">Música dos vídeos de {n.name}</span>
              <Select
                value={n.mood ?? ""}
                className="w-full"
                onChange={(e) => update(i, { mood: e.target.value || undefined })}
              >
                {!n.mood && <option value="">Pelo nome</option>}
                {moods.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </Select>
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

const kindLabels: Record<Schedule["kind"], string> = {
  daily: "Uma vez por dia",
  minutes: "Várias vezes por hora",
  hours: "De hora em hora",
  custom: "Cron (avançado)",
};

/** A new kind keeps the days already chosen; Cron starts from what the other fields say. */
function switchKind(s: Schedule, kind: Schedule["kind"]): Schedule {
  const days = s.kind === "custom" ? ALL_DAYS : s.days;
  if (kind === "daily") return { kind, time: s.kind === "daily" ? s.time : "06:00", days };
  if (kind === "minutes") return { kind, every: 5, days };
  if (kind === "hours") return { kind, every: 1, minute: 0, days };
  return { kind, cron: toCron(s) };
}

function DayToggles({ days, onChange }: { days: number[]; onChange: (days: number[]) => void }) {
  return (
    <div role="group" aria-label="Dias da semana" className="flex gap-1">
      {DAY_NAMES.map((name, d) => {
        const on = days.includes(d);
        return (
          <button
            key={d}
            type="button"
            aria-label={name}
            aria-pressed={on}
            title={on && days.length === 1 ? "Pelo menos um dia" : name}
            disabled={on && days.length === 1}
            onClick={() => onChange(on ? days.filter((x) => x !== d) : [...days, d].sort((a, b) => a - b))}
            className={cn(
              "size-8 rounded-full text-xs font-bold transition-colors",
              on ? "bg-selected text-ink ring-1 ring-line" : "text-muted/60 ring-1 ring-line/60 hover:text-ink",
            )}
          >
            {name.charAt(0).toUpperCase()}
          </button>
        );
      })}
    </div>
  );
}

function ScheduleRow({ name, value, onChange }: { name: string; value: Schedule; onChange: (s: Schedule) => void }) {
  const job = jobNames[name];
  const label = job?.label ?? name;
  return (
    <li className="flex flex-wrap items-start justify-between gap-x-8 gap-y-3 py-4 first:pt-0 last:pb-0">
      <div className="min-w-48 flex-1">
        <p className="font-semibold">{label}</p>
        <p className="nums text-sm text-primary-text">{describeSchedule(value)}</p>
      </div>
      <div className="flex flex-col items-start gap-2 sm:items-end">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Select
            aria-label={`Frequência: ${label}`}
            value={value.kind}
            onChange={(e) => onChange(switchKind(value, e.target.value as Schedule["kind"]))}
          >
            {Object.entries(kindLabels).map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </Select>
          {value.kind === "daily" && (
            <>
              <span className="text-muted">às</span>
              <Input
                type="time"
                aria-label={`Horário: ${label}`}
                className="nums h-10 w-36"
                value={value.time}
                onChange={(e) => e.target.value && onChange({ ...value, time: e.target.value })}
              />
            </>
          )}
          {(value.kind === "minutes" || value.kind === "hours") && (
            <>
              <span className="text-muted">a cada</span>
              <Select
                aria-label={`Intervalo: ${label}`}
                value={value.every}
                onChange={(e) => onChange({ ...value, every: Number(e.target.value) })}
              >
                {(value.kind === "minutes" ? EVERY_MINUTES : EVERY_HOURS).map((n) => (
                  <option key={n} value={n}>
                    {value.kind === "minutes" ? `${n} minutos` : n === 1 ? "1 hora" : `${n} horas`}
                  </option>
                ))}
              </Select>
            </>
          )}
          {value.kind === "custom" && (
            <Input
              aria-label={`Cron: ${label}`}
              className="nums h-10 w-44 font-mono text-sm"
              value={value.cron}
              onChange={(e) => onChange({ ...value, cron: e.target.value })}
            />
          )}
        </div>
        {value.kind === "custom" ? (
          <p className="text-xs text-muted">minuto, hora, dia, mês, dia da semana (0 = domingo)</p>
        ) : (
          <DayToggles days={value.days} onChange={(days) => onChange({ ...value, days })} />
        )}
      </div>
    </li>
  );
}

const toSchedules = (crons: Record<string, string>) =>
  Object.fromEntries(Object.entries(crons).map(([name, cron]) => [name, fromCron(cron)]));

function SchedulesEditor({ initial }: { initial: Record<string, string> }) {
  const [schedules, setSchedules] = useState(() => toSchedules(initial));
  const save = useSaveSchedules();
  useEffect(() => setSchedules(toSchedules(initial)), [initial]);
  const crons = Object.fromEntries(Object.entries(schedules).map(([name, s]) => [name, toCron(s)]));
  return (
    <>
      <ul className="divide-y divide-line">
        {Object.entries(schedules).map(([name, s]) => (
          <ScheduleRow key={name} name={name} value={s} onChange={(next) => setSchedules({ ...schedules, [name]: next })} />
        ))}
      </ul>
      <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(crons, saved("Horários das rotinas"))}>
        <Save /> Salvar agenda
      </Button>
      <ErrorNote error={save.error} />
    </>
  );
}

function DraftsPerDayEditor({ initial }: { initial: number }) {
  const [n, setN] = useState(initial);
  const save = useSaveDraftsPerDay();
  const valid = Number.isInteger(n) && n >= 1 && n <= 30;
  return (
    <>
      <Field label="Rascunhos por dia (1 a 30)">
        <Input type="number" min={1} max={30} className="nums w-32" value={n} onChange={(e) => setN(Number(e.target.value))} />
      </Field>
      <Button variant="primary" disabled={!valid || save.isPending} onClick={() => save.mutate(n, saved("Rascunhos por dia"))}>
        <Save /> Salvar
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
        Um post a cada {w.interval_minutes} min, das {String(w.start_hour).padStart(2, "0")}:00 às {String(w.end_hour).padStart(2, "0")}:00.
      </p>
      <Button variant="primary" disabled={save.isPending} onClick={() => save.mutate(w, saved("Horários"))}>
        <Save /> Salvar horários
      </Button>
      <ErrorNote error={save.error} />
    </>
  );
}


export default function Settings() {
  const { data, isLoading, error } = useSettings();
  if (error || isLoading || !data)
    return (
      <Page width="medium">
        <PageHeader title="Ajustes" />
        {error ? <ErrorNote error={error} /> : <Loading rows={5} />}
      </Page>
    );
  return (
    <Page width="medium">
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
          <Section id="publicacao" title="Publicação" intro="Teste à vontade; quando estiver pronto, ligue a publicação real.">
            <PublishingSettings />
          </Section>
          <Section id="integracoes" title="Integrações" intro="Conecte suas contas e escolha o que cada uma publica.">
            <Integrations />
          </Section>
          <Section id="ia" title="Modelos de IA" intro="Quem escreve os textos dos rascunhos.">
            <AiModels />
          </Section>
          <Section id="bio" title="Página de links" intro="Sua página pública de achados, para o link na bio.">
            <BioSettings />
          </Section>
          <Section id="rascunhos" title="Rascunhos por dia" intro="Total por dia; os nichos ativos se revezam.">
            <DraftsPerDayEditor initial={data.drafts_per_day} />
          </Section>
          <Section id="nichos" title="Nichos" intro="Palavras-chave separadas por vírgula.">
            <NichesEditor initial={data.niches} moods={data.moods} />
          </Section>
          <Section id="horarios" title="Horários de publicação" intro="Aprovados ocupam o próximo horário livre desta janela.">
            <WindowEditor initial={data.posting_window} />
          </Section>
          <Section id="agenda" title="Agenda das rotinas" intro="Horário de Brasília.">
            <SchedulesEditor initial={data.schedules} />
          </Section>
          <Section id="conta" title="Sua conta">
            <AccountSettings />
          </Section>
        </div>
      </div>
    </Page>
  );
}
