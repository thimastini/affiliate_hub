import { CalendarClock, ChartArea, CircleCheck, FlaskConical, LogOut, Moon, Package, PenLine, Send, Settings as SettingsIcon, Sparkles, Sun } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { NavLink, Route, Routes } from "react-router";
import { Toaster } from "sonner";
import { prefetchRoute, useAckLlm, useJobs, useLlmStatus, useNavCounts, useSettings } from "./api/hooks";
import { Button } from "./components/ui/button";
import { useSession } from "./components/AuthGate";
import { Tooltip, TooltipProvider } from "./components/ui/controls";
import { formatDateSP } from "./lib/format";
import { type NavBadge, navBadges } from "./lib/nav";
import { useTheme } from "./lib/theme";
import { BrandMark } from "./ui";
import { cn } from "./lib/utils";
import Drafts from "./pages/Drafts";
import Jobs from "./pages/Jobs";
import Overview from "./pages/Overview";
import Posts from "./pages/Posts";
import Products from "./pages/Products";
import Settings from "./pages/Settings";

const nav = [
  { to: "/", label: "Resultados", icon: ChartArea },
  { to: "/rascunhos", label: "Rascunhos", icon: PenLine },
  { to: "/produtos", label: "Produtos", icon: Package },
  { to: "/publicados", label: "Publicados", icon: Send },
  { to: "/rotinas", label: "Rotinas", icon: CalendarClock },
  { to: "/ajustes", label: "Ajustes", icon: SettingsIcon },
];

/** Test mode or live, at a glance; both open Ajustes → Publicação, where the switches are. */
function ModeChip() {
  const { data } = useSettings();
  if (!data) return null;
  const sample = data.connectors.shopee === "fixture";
  const simulated = !data.connectors.publish_live;
  const live = !sample && !simulated;
  const why = [sample && "produtos de exemplo (sem chaves da Shopee)", simulated && "posts só simulados"].filter(Boolean).join(" e ");
  return (
    <Tooltip content={live ? "Produção: produtos reais e posts saindo de verdade." : `Modo de teste: ${why}.`}>
      <NavLink
        to="/ajustes/publicacao"
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-primary",
          live ? "bg-earned/15 text-earned" : "bg-warn/15 text-warn",
        )}
      >
        {live ? <CircleCheck className="size-3.5" /> : <FlaskConical className="size-3.5" />}
        <span className="hidden md:inline">{live ? "Produção" : "Modo de teste"}</span>
      </NavLink>
    </Tooltip>
  );
}

function AiAlertBanner() {
  const { data } = useLlmStatus();
  const ack = useAckLlm();
  const alert = data?.alert;
  if (!alert || alert.count === 0) return null;
  const parts = [
    alert.paid > 0 && `usou modelos pagos ${alert.paid}×`,
    alert.template > 0 && `caiu no texto padrão ${alert.template}×`,
  ].filter(Boolean);
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-raised px-6 py-2.5 text-sm">
      <Sparkles className="size-4 text-primary-text" />
      <p className="min-w-0 flex-1">
        <strong>A IA {parts.join(" e ")}</strong>
        {alert.since ? ` desde ${formatDateSP(alert.since)}` : ""}.
        {alert.last_error && <span className="text-muted"> Último erro: {alert.last_error.slice(0, 120)}</span>}
      </p>
      <NavLink to="/ajustes/ia" className="font-semibold text-primary-text underline-offset-4 hover:underline">
        Ver em Ajustes
      </NavLink>
      <Button size="sm" variant="primary" onClick={() => ack.mutate(undefined)} disabled={ack.isPending}>
        Entendi
      </Button>
    </div>
  );
}

function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const dark = theme === "dark";
  return (
    <Button variant="ghost" size="sm" onClick={(e) => toggle(e.currentTarget)} aria-label={dark ? "Usar tema claro" : "Usar tema escuro"}>
      {dark ? <Sun /> : <Moon />}
      <span className="hidden md:inline">{dark ? "Tema claro" : "Tema escuro"}</span>
    </Button>
  );
}

function SignOutButton() {
  const session = useSession();
  if (!session) return null;
  return (
    <Tooltip content={session.who.email}>
      <Button variant="ghost" size="sm" onClick={session.signOut}>
        <LogOut />
        <span className="hidden md:inline">Sair</span>
      </Button>
    </Tooltip>
  );
}

function Badge({ badge }: { badge: NavBadge }) {
  if (badge.tone === "quiet") {
    return (
      <span title={badge.label} className="nums hidden text-xs text-muted md:ml-auto md:inline">
        <span aria-hidden>{badge.n}</span>
        <span className="sr-only">{badge.label}</span>
      </span>
    );
  }
  // A failure is tinted with a ring, not filled: in both themes the error red sits too close to the coral.
  return (
    <span
      title={badge.label}
      className={cn(
        "nums absolute top-1 left-[calc(50%+0.3rem)] rounded-full px-1.5 text-xs font-bold leading-5 md:static md:ml-auto",
        badge.tone === "todo" ? "bg-primary text-on-primary" : "bg-surface text-fail ring-1 ring-fail ring-inset md:bg-fail/10",
      )}
    >
      <span aria-hidden>{badge.n}</span>
      <span className="sr-only">{badge.label}</span>
    </span>
  );
}

function Sidebar() {
  const failedJobs = useJobs().data?.filter((j) => j.last_run?.status === "failed").length ?? 0;
  const badges = navBadges(useNavCounts().data, failedJobs);
  const qc = useQueryClient(); // pages load on hover or focus of their link: loading them all costs database reads
  return (
    <aside className="flex items-center gap-2 border-b border-line bg-surface px-3 py-2 md:sticky md:top-0 md:h-screen md:flex-col md:items-stretch md:gap-0 md:border-r md:border-b-0 md:px-3 md:py-5">
      <NavLink to="/" className="flex shrink-0 items-center gap-2.5 px-2 md:mb-7">
        <BrandMark className="text-xl" />
        <span className="font-display text-lg font-bold leading-tight">Achadinhos Hub</span>
      </NavLink>
      {/* Phones: a bottom tab bar with every section in reach of the thumb. Desktop: the sidebar list. */}
      <nav
        aria-label="Principal"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:static md:min-w-0 md:flex-1 md:border-0 md:bg-transparent md:pb-0"
      >
        <ul className="grid grid-cols-6 md:flex md:flex-col md:gap-0.5">
          {nav.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === "/"}
                onPointerEnter={() => prefetchRoute(qc, to)}
                onFocus={() => prefetchRoute(qc, to)}
                className={({ isActive }) =>
                  cn(
                    "relative flex flex-col items-center gap-0.5 whitespace-nowrap px-1 py-2 text-[0.7rem] font-medium transition-colors md:flex-row md:gap-3 md:rounded-lg md:px-3 md:text-[0.95rem]",
                    isActive
                      ? "text-primary-text md:bg-selected md:text-ink before:absolute before:inset-y-2 before:-left-3 before:hidden before:w-1 before:rounded-r before:bg-primary md:before:block"
                      : "text-muted hover:text-ink md:hover:bg-raised",
                  )
                }
              >
                <Icon className="size-5 shrink-0 md:size-[18px]" />
                <span>{label}</span>
                {badges[to] && <Badge badge={badges[to]} />}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="ml-auto flex shrink-0 items-center gap-2 md:ml-0 md:flex-col md:items-start md:gap-3 md:px-1">
        <ModeChip />
        <ThemeToggle />
        <SignOutButton />
      </div>
    </aside>
  );
}

export default function App() {
  const { theme } = useTheme();
  return (
    <TooltipProvider delayDuration={200}>
      <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
        <Sidebar />
        <div className="min-w-0">
          <AiAlertBanner />
          <main className="w-full px-5 pt-8 pb-28 md:px-10 md:py-10 2xl:px-12">
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/rascunhos" element={<Drafts />} />
              <Route path="/produtos" element={<Products />} />
              <Route path="/publicados" element={<Posts />} />
              <Route path="/rotinas" element={<Jobs />} />
              <Route path="/ajustes/*" element={<Settings />} />
            </Routes>
          </main>
        </div>
      </div>
      <Toaster theme={theme} position="bottom-right" mobileOffset={{ bottom: 88 }} richColors closeButton />
    </TooltipProvider>
  );
}
