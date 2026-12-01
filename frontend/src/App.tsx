import { NavLink, Route, Routes } from "react-router";
import { useAckLlm, useLlmStatus, useSettings } from "./api/hooks";
import { formatDateSP } from "./lib/format";
import Drafts from "./pages/Drafts";
import Jobs from "./pages/Jobs";
import Overview from "./pages/Overview";
import Posts from "./pages/Posts";
import Products from "./pages/Products";
import Settings from "./pages/Settings";

const nav = [
  { to: "/", label: "Resultados" },
  { to: "/rascunhos", label: "Rascunhos" },
  { to: "/produtos", label: "Produtos" },
  { to: "/publicados", label: "Publicados" },
  { to: "/rotinas", label: "Rotinas" },
  { to: "/ajustes", label: "Ajustes" },
];

function TestModeBanner() {
  const { data } = useSettings();
  if (!data) return null;
  const fixture = data.connectors.shopee === "fixture";
  const dryRun = !data.connectors.publish_enabled;
  if (!fixture && !dryRun) return null;
  return (
    <div className="border-b border-tag-deep/40 bg-tag/40 px-6 py-2 text-sm text-ink">
      <strong>Modo de teste:</strong>{" "}
      {[fixture && "usando dados de exemplo (sem chaves da Shopee)", dryRun && "publicação desativada"]
        .filter(Boolean)
        .join(" e ")}
      .
    </div>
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
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2 bg-ink px-6 py-2.5 text-sm text-white">
      <p className="min-w-0 flex-1">
        <strong className="text-tag">A IA {parts.join(" e ")}</strong>
        {alert.since ? ` desde ${formatDateSP(alert.since)}` : ""}.
        {alert.last_error && <span className="text-white/75"> Último erro: {alert.last_error.slice(0, 120)}</span>}
      </p>
      <a href="/ajustes" className="font-semibold underline underline-offset-4">
        Ver em Ajustes
      </a>
      <button
        type="button"
        onClick={() => ack.mutate(undefined)}
        disabled={ack.isPending}
        className="rounded-md bg-tag px-3 py-1 font-semibold text-ink"
      >
        Entendi
      </button>
    </div>
  );
}

export default function App() {
  return (
    <div className="min-h-screen md:grid md:grid-cols-[13rem_1fr]">
      <aside className="bg-ink px-4 py-5 text-white md:min-h-screen">
        <a href="/" className="mb-6 flex items-center gap-2.5 px-2">
          <img src="/favicon.svg" alt="" className="size-7" />
          <span className="font-display text-lg font-bold leading-tight">Affiliate Hub</span>
        </a>
        <nav aria-label="Principal">
          <ul className="flex gap-1 overflow-x-auto md:flex-col">
            {nav.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `block whitespace-nowrap rounded-md px-3 py-2 text-[0.95rem] font-medium transition-colors ${
                      isActive ? "bg-tag text-ink" : "text-white/75 hover:bg-white/10 hover:text-white"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </aside>
      <div className="min-w-0">
        <AiAlertBanner />
        <TestModeBanner />
        <main className="mx-auto max-w-6xl px-5 py-8 md:px-10">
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
  );
}
