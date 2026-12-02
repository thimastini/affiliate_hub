import { CalendarClock, ChartArea, FlaskConical, LogOut, Moon, Package, PenLine, Send, Settings as SettingsIcon, Sparkles, Sun } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { NavLink, Route, Routes } from "react-router";
import { Toaster } from "sonner";
import { prefetchRoute, useAckLlm, useDrafts, useLlmStatus, useSettings } from "./api/hooks";
import { Button } from "./components/ui/button";
import { useSession } from "./components/AuthGate";
import { Tooltip, TooltipProvider } from "./components/ui/controls";
import { formatDateSP } from "./lib/format";
import { useTheme } from "./lib/theme";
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

function TestModeChip() {
  const { data } = useSettings();
  if (!data) return null;
  const fixture = data.connectors.shopee === "fixture";
  const dryRun = !data.connectors.publish_enabled;
  if (!fixture && !dryRun) return null;
  const why = [fixture && "dados de exemplo (sem chaves da Shopee)", dryRun && "publicação desativada"].filter(Boolean).join(" e ");
  return (
    <Tooltip content={`Modo de teste: ${why}.`}>
      <span className="inline-flex items-center gap-1.5 rounded-full bg-warn/15 px-2.5 py-1 text-xs font-semibold text-warn">
        <FlaskConical className="size-3.5" />
        <span className="hidden md:inline">Modo de teste</span>
      </span>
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
      <NavLink to="/ajustes" className="font-semibold text-primary-text underline-offset-4 hover:underline">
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
    <Button variant="ghost" size="sm" onClick={toggle} aria-label={dark ? "Usar tema claro" : "Usar tema escuro"}>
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

function Sidebar() {
  const pending = useDrafts("pending").data?.length ?? 0;
  const qc = useQueryClient();
  // Once the first page is up, quietly load the others so opening them doesn't flash a loading state.
  useEffect(() => {
    const t = setTimeout(() => nav.forEach(({ to }) => prefetchRoute(qc, to)), 1500);
    return () => clearTimeout(t);
  }, [qc]);
  return (
    <aside className="flex items-center gap-2 border-b border-line bg-surface px-3 py-2 md:sticky md:top-0 md:h-screen md:flex-col md:items-stretch md:gap-0 md:border-r md:border-b-0 md:px-3 md:py-5">
      <NavLink to="/" className="flex shrink-0 items-center gap-2.5 px-2 md:mb-7">
        <img src="/favicon.svg" alt="" className="size-7" />
        <span className="hidden font-display text-lg font-bold leading-tight sm:inline">Affiliate Hub</span>
      </NavLink>
      <nav aria-label="Principal" className="min-w-0 flex-1">
        <ul className="no-scrollbar flex gap-0.5 overflow-x-auto md:flex-col">
          {nav.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === "/"}
                onPointerEnter={() => prefetchRoute(qc, to)}
                onFocus={() => prefetchRoute(qc, to)}
                className={({ isActive }) =>
                  cn(
                    "relative flex items-center gap-3 whitespace-nowrap rounded-lg px-3 py-2 text-[0.95rem] font-medium transition-colors",
                    isActive
                      ? "bg-selected text-ink before:absolute before:inset-y-2 before:-left-3 before:hidden before:w-1 before:rounded-r before:bg-primary md:before:block"
                      : "text-muted hover:bg-raised hover:text-ink",
                  )
                }
              >
                <Icon className="size-[18px] shrink-0" />
                <span className="hidden sm:inline">{label}</span>
                {to === "/rascunhos" && pending > 0 && (
                  <span className="nums ml-auto rounded-full bg-primary px-1.5 text-xs font-bold leading-5 text-on-primary">
                    {pending}
                  </span>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex shrink-0 items-center gap-2 md:flex-col md:items-start md:gap-3 md:px-1">
        <TestModeChip />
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
          <main className="mx-auto max-w-6xl px-5 py-8 md:px-10 md:py-10">
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/rascunhos" element={<Drafts />} />
              <Route path="/produtos" element={<Products />} />
              <Route path="/publicados" element={<Posts />} />
              <Route path="/rotinas" element={<Jobs />} />
              <Route path="/ajustes" element={<Settings />} />
            </Routes>
          </main>
        </div>
      </div>
      <Toaster theme={theme} position="bottom-right" richColors closeButton />
    </TooltipProvider>
  );
}
