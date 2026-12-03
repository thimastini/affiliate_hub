import { Save } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { toast } from "sonner";
import { NavLink, Navigate, Route, Routes } from "react-router";
import type { PostingWindow, SettingsData } from "../api/client";
import { useSaveDraftsPerDay, useCategories, useSaveSchedules, useSaveWindow, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Field, Input, Select } from "../components/ui/field";
import { ALL_DAYS, DAY_NAMES, EVERY_HOURS, EVERY_MINUTES, type Schedule, describeSchedule, fromCron, toCron } from "../lib/schedule";
import { cn } from "../lib/utils";
import { ErrorNote, Loading, Page, PageHeader, Panel } from "../ui";
import { AccountSettings } from "./AccountSettings";
import { AiModels } from "./AiModels";
import { CategoriesEditor } from "./CategoriesEditor";
import { BioSettings } from "./BioSettings";
import { Integrations } from "./Integrations";
import { PublishingSettings } from "./PublishingSettings";
import { jobNames } from "./Jobs";

/** Ajustes' pages, each at /ajustes/<path>. */
const pages = [
  { path: "publicacao", label: "Publicação" },
  { path: "categorias", label: "Categorias" },
  { path: "integracoes", label: "Integrações" },
  { path: "ia", label: "Modelos de IA" },
  { path: "pagina-de-links", label: "Página de links" },
  { path: "rotinas", label: "Rotinas" },
  { path: "conta", label: "Sua conta" },
];

/** A page's state at a glance, shown under its name in the menu: only where there's something to know. */
function pageStatus(path: string, d: SettingsData | undefined): { text: string; tone: string } | null {
  if (!d) return null;
  if (path === "publicacao") {
    const live = d.connectors.shopee !== "fixture" && d.connectors.publish_live;
    return live ? { text: "Produção", tone: "text-earned" } : { text: "Modo de teste", tone: "text-warn" };
  }
  if (path === "categorias") {
    const on = d.categories.filter((c) => c.enabled).length;
    return { text: on === 0 ? "Nenhuma ativa" : on === 1 ? "1 ativa" : `${on} ativas`, tone: on === 0 ? "text-warn" : "text-muted" };
  }
  return null;
}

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


/** Waits for the settings the page needs. */
function WithSettings({ children }: { children: (data: SettingsData) => ReactNode }) {
  const { data, error } = useSettings();
  if (error) return <ErrorNote error={error} />;
  return data ? children(data) : <Loading rows={4} />;
}

function CategoriesPage() {
  const shopee = useCategories();
  return (
    <Section id="categorias" title="Categorias" intro="Sobre o que você posta. Abra uma categoria para escolher subcategorias, palavras-chave e a música dos vídeos.">
      <WithSettings>
        {(data) =>
          shopee.data ? (
            <CategoriesEditor initial={data.categories} all={shopee.data} moods={data.moods} />
          ) : shopee.error ? (
            <ErrorNote error={shopee.error} />
          ) : (
            <Loading rows={4} />
          )
        }
      </WithSettings>
    </Section>
  );
}

export default function Settings() {
  const { data } = useSettings();
  return (
    <Page width="medium">
      <PageHeader title="Ajustes" />
      <div className="grid gap-8 lg:grid-cols-[12rem_1fr] lg:gap-10">
        {/* Phones: a row to swipe. Desktop: a list that stays in view. */}
        <nav aria-label="Seções de Ajustes" className="-mx-5 overflow-x-auto px-5 md:-mx-10 md:px-10 lg:mx-0 lg:overflow-visible lg:px-0">
          <ul className="flex gap-1 lg:sticky lg:top-10 lg:flex-col lg:gap-0.5">
            {pages.map((p) => {
              const status = pageStatus(p.path, data);
              return (
                <li key={p.path} className="shrink-0">
                  <NavLink
                    to={`/ajustes/${p.path}`}
                    className={({ isActive }) =>
                      cn(
                        "block whitespace-nowrap rounded-lg px-3 py-2 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-primary",
                        isActive ? "bg-selected font-semibold text-ink" : "text-muted hover:bg-raised hover:text-ink",
                      )
                    }
                  >
                    {p.label}
                    {status && <span className={cn("hidden text-xs font-normal lg:block", status.tone)}>{status.text}</span>}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="min-w-0 space-y-12">
          <Routes>
            <Route
              path="publicacao"
              element={
                <WithSettings>
                  {(d) => (
                    <>
                      <Section id="publicacao" title="Publicação" intro="Teste à vontade; quando estiver pronto, ligue a publicação real.">
                        <PublishingSettings />
                      </Section>
                      <Section id="rascunhos" title="Rascunhos por dia" intro="Total por dia; as categorias ativas se revezam.">
                        <DraftsPerDayEditor initial={d.drafts_per_day} />
                      </Section>
                      <Section id="horarios" title="Horários de publicação" intro="Aprovados ocupam o próximo horário livre desta janela.">
                        <WindowEditor initial={d.posting_window} />
                      </Section>
                    </>
                  )}
                </WithSettings>
              }
            />
            <Route path="categorias" element={<CategoriesPage />} />
            <Route
              path="integracoes"
              element={
                <Section id="integracoes" title="Integrações" intro="Conecte suas contas e escolha o que cada uma publica.">
                  <Integrations />
                </Section>
              }
            />
            <Route
              path="ia"
              element={
                <Section id="ia" title="Modelos de IA" intro="Quem escreve os textos dos rascunhos.">
                  <AiModels />
                </Section>
              }
            />
            <Route
              path="pagina-de-links"
              element={
                <Section id="bio" title="Página de links" intro="Sua página pública de achados, para o link na bio.">
                  <BioSettings />
                </Section>
              }
            />
            <Route
              path="rotinas"
              element={
                <Section id="agenda" title="Agenda das rotinas" intro="Quando cada rotina roda, no horário de Brasília.">
                  <WithSettings>{(d) => <SchedulesEditor initial={d.schedules} />}</WithSettings>
                </Section>
              }
            />
            <Route
              path="conta"
              element={
                <Section id="conta" title="Sua conta">
                  <AccountSettings />
                </Section>
              }
            />
            <Route path="*" element={<Navigate to="/ajustes/publicacao" replace />} />
          </Routes>
        </div>
      </div>
    </Page>
  );
}
