import { Camera, CircleAlert, CircleCheck, CircleDashed, Clapperboard, ExternalLink, LogOut } from "lucide-react";
import { type ReactNode, useEffect } from "react";
import { toast } from "sonner";
import type { IntegrationsStatus, MetaChannelStatus } from "../api/client";
import { useDisconnectMeta } from "../api/hooks";
import { Button } from "../components/ui/button";
import { cn } from "../lib/utils";
import { HelpLink, SetupSteps } from "./SetupSteps";
import { Check } from "./TikTokSettings";

type MetaChannel = "instagram" | "facebook";

const CHANNELS: { channel: MetaChannel; label: string; icon: ReactNode }[] = [
  { channel: "instagram", label: "Instagram", icon: <Camera /> },
  { channel: "facebook", label: "Facebook", icon: <Clapperboard /> },
];

const what = { instagram: "a sua conta do Instagram", facebook: "a sua Página do Facebook" };

const intro = {
  instagram:
    "Sai público com a legenda da aba Social e “Link na bio”. Com vídeo: Reel. Com fotos (JPEG): post ou carrossel. Sem mídia: a foto do produto.",
  facebook:
    "Sai público na sua Página com a legenda da aba Social e o link. Com vídeo: Reel. Sem vídeo: post com foto, ou só texto com link se ligado.",
};

/** One line per channel: what the shared login got for it, in the person's words. */
function statusLine(channel: MetaChannel, s: MetaChannelStatus): { ok: boolean; warn: boolean; text: string } {
  switch (s.state) {
    case "ready":
      return { ok: true, warn: false, text: channel === "instagram" ? `Publicando em @${s.name}` : `Publicando na Página ${s.name}` };
    case "missing":
      return { ok: false, warn: true, text: `Faltou escolher ${what[channel]} no login` };
    case "no_permission":
      return { ok: false, warn: true, text: `${channel === "instagram" ? "A conta" : "A Página"} foi escolhida, mas sem permissão para publicar` };
    case "expired":
      return { ok: false, warn: true, text: "O login expirou" };
    default:
      return { ok: false, warn: false, text: "Ainda não conectado" };
  }
}

/** How to fix what's missing, or nothing when both channels are fine or nobody logged in yet. */
function fixHint(s: IntegrationsStatus): string | null {
  const states = CHANNELS.map(({ channel }) => s[channel].state);
  if (states.includes("no_permission") || states.includes("expired"))
    return "Clique em Conectar de novo e, na janela da Meta, deixe todas as permissões ligadas.";
  const missing = CHANNELS.filter(({ channel }) => s[channel].state === "missing").map(({ channel }) => what[channel]);
  return missing.length ? `Clique em Conectar de novo e, na janela da Meta, marque também ${missing.join(" e ")}.` : null;
}

/** "Conectado: Instagram @x. Faltou: Página do Facebook." right after Meta's login. */
function loginSummary(s: IntegrationsStatus): string {
  const got = CHANNELS.filter(({ channel }) => s[channel].state === "ready").map(({ channel, label }) =>
    channel === "instagram" ? `${label} @${s.instagram.name}` : `Página ${s.facebook.name}`,
  );
  const lacking = CHANNELS.filter(({ channel }) => s[channel].state !== "ready").map(({ channel }) =>
    channel === "instagram" ? "Instagram" : "Página do Facebook",
  );
  return [got.length && `Conectado: ${got.join(" e ")}.`, lacking.length && `Faltou: ${lacking.join(" e ")}.`].filter(Boolean).join(" ");
}

/** Instagram's or Facebook's tab. Both share one Meta login, so each shows the two channels side by side. */
export function MetaSettings({ channel, s }: { channel: MetaChannel; s: IntegrationsStatus }) {
  const disconnect = useDisconnectMeta();
  const status = s[channel];
  const connected = CHANNELS.some(({ channel: c }) => s[c].state !== "not_connected");

  // Back from Meta's login page: say what it got and what's missing, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("meta");
    if (!result) return;
    if (result === "connected") {
      const allReady = CHANNELS.every(({ channel: c }) => s[c].state === "ready");
      (allReady ? toast.success : toast.warning)(loginSummary(s));
    } else if (result === "failed") toast.error("Não foi possível conectar com a Meta. Tente de novo.");
    else toast("Login da Meta cancelado");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, [s]);

  if (!status.configured) {
    return (
      <div className="space-y-3">
        <p className="max-w-2xl text-sm text-muted">{intro[channel]}</p>
        <Check ok={false}>Falta META_APP_ID, META_APP_SECRET ou META_CONFIG_ID no servidor.</Check>
        <p className="text-xs text-muted">
          Redirect URL na configuração de login da Meta: <code>{status.redirect_uri}</code>
        </p>
      </div>
    );
  }

  const hint = fixHint(s);
  const connectButton = (
    <Button variant="primary" size="sm" asChild>
      <a href="/api/meta/connect">
        <ExternalLink /> {connected ? "Conectar de novo" : "Conectar Instagram e Facebook"}
      </a>
    </Button>
  );

  return (
    <div className="space-y-5">
      <p className="max-w-2xl text-sm text-muted">{intro[channel]}</p>
      {!connected && (
        <SetupSteps
          steps={[
            {
              children: (
                <>
                  <p>
                    Tenha uma conta <strong>profissional</strong> no Instagram (Empresa ou Criador de conteúdo) e uma <strong>Página</strong> no Facebook.
                    Reels do Facebook só saem em Páginas, não no perfil pessoal.
                  </p>
                  <div className="flex flex-col items-start gap-1.5">
                    <HelpLink href="https://help.instagram.com/502981923235522/?locale=pt_BR">Como mudar para conta profissional no Instagram</HelpLink>
                    <HelpLink href="https://www.facebook.com/help/1148909221857370">Como conectar o Instagram à sua Página do Facebook</HelpLink>
                  </div>
                </>
              ),
            },
            {
              children: (
                <>
                  <p>Na janela da Meta, escolha sua conta do Instagram e sua Página, com todas as permissões ligadas.</p>
                  {connectButton}
                </>
              ),
            },
          ]}
        />
      )}
      <section aria-label="Login da Meta" className="max-w-xl overflow-hidden rounded-xl bg-surface ring-1 ring-line">
        <div className="border-b border-line px-4 py-3">
          <h4 className="font-semibold">Login da Meta</h4>
          <p className="text-sm text-muted">Um login só para o Instagram e o Facebook.</p>
        </div>
        <ul className="divide-y divide-line">
          {CHANNELS.map(({ channel: c, label, icon }) => {
            const line = statusLine(c, s[c]);
            return (
              <li
                key={c}
                aria-current={c === channel || undefined}
                className={cn("flex items-start gap-3 px-4 py-3 text-sm [&_svg]:size-4", c === channel && "bg-raised")}
              >
                <span className="flex w-28 shrink-0 items-center gap-2 font-semibold">
                  {icon} {label}
                </span>
                <span className={cn("flex min-w-0 items-start gap-1.5", line.ok ? "text-ink" : line.warn ? "text-warn" : "text-muted")}>
                  {line.ok ? (
                    <CircleCheck className="mt-0.5 shrink-0 text-earned" />
                  ) : line.warn ? (
                    <CircleAlert className="mt-0.5 shrink-0" />
                  ) : (
                    <CircleDashed className="mt-0.5 shrink-0" />
                  )}
                  {line.text}
                </span>
              </li>
            );
          })}
        </ul>
        {connected && (
          <div className="space-y-3 border-t border-line px-4 py-3">
            {hint && <p className="text-sm">{hint}</p>}
            <div className="flex flex-wrap gap-2">
              {connectButton}
              <Button
                size="sm"
                variant="ghost"
                disabled={disconnect.isPending}
                onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("Instagram e Facebook desconectados") })}
              >
                <LogOut /> Desconectar os dois
              </Button>
            </div>
          </div>
        )}
      </section>
      <p className="text-xs text-muted">
        Para parar só {channel === "instagram" ? "o Instagram" : "o Facebook"}, use o botão Ligado no topo desta aba. Redirect URL na configuração de login da
        Meta: <code>{status.redirect_uri}</code>
      </p>
    </div>
  );
}
