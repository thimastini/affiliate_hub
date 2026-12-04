import { CircleCheck, CircleDashed, ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { TikTokStatus } from "../api/client";
import { useDisconnectTikTok, useSetTikTokMode } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Segmented } from "../components/ui/controls";
import { HelpLink } from "./SetupSteps";

const explain = {
  direct:
    "Sai no seu perfil como “Só eu” (exigência do TikTok para apps em revisão). Depois, no app, deixe público e ligue “Divulgação de conteúdo”. A conta precisa estar privada.",
  inbox:
    "Vai como rascunho para a caixa de entrada do TikTok. Abra a notificação, cole a legenda da aba Vídeo, ligue “Divulgação de conteúdo” e publique.",
};

export function Check({ ok, children }: { ok: boolean; children: React.ReactNode }) {
  return (
    <p className="flex items-start gap-2 text-sm">
      {ok ? <CircleCheck className="mt-0.5 size-4 shrink-0 text-earned" /> : <CircleDashed className="mt-0.5 size-4 shrink-0 text-muted" />}
      <span>{children}</span>
    </p>
  );
}

/** TikTok's mode (private direct post or inbox draft) and its setup. The on/off switch lives in the tab header. */
export function TikTokSettings({ status }: { status: TikTokStatus }) {
  const setMode = useSetTikTokMode();
  const disconnect = useDisconnectTikTok();

  // Back from TikTok's login page: say how it went, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("tiktok");
    if (!result) return;
    if (result === "connected") toast.success("TikTok conectado");
    else if (result === "failed") toast.error("Não foi possível conectar o TikTok. Tente de novo.");
    else toast("Conexão com o TikTok cancelada");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, []);

  return (
    <div className="space-y-4">
      <Segmented
        label="Como postar no TikTok"
        value={status.mode}
        onChange={(mode) =>
          setMode.mutate(mode, { onSuccess: () => toast.success("Modo do TikTok salvo"), onError: (e) => toast.error(e.message) })
        }
        options={[
          { value: "direct", label: "Postagem direta (privada)" },
          { value: "inbox", label: "Rascunho no app" },
        ]}
      />
      <div className="space-y-1.5">
        <p className="max-w-2xl text-sm text-muted">{explain[status.mode]}</p>
        <HelpLink href="https://www.tiktok.com/support/faq_detail?id=7636670088170904085">Como ligar a divulgação de conteúdo (em inglês)</HelpLink>
      </div>

      <div className="space-y-3">
        <Check ok={status.inbox.configured}>
          {status.inbox.configured ? "App do TikTok configurado no servidor." : "Falta TIKTOK_CLIENT_KEY e TIKTOK_CLIENT_SECRET no servidor."}
        </Check>
        <Check ok={status.inbox.connected}>
          {status.inbox.connected ? "Conta conectada." : "Conta não conectada."}
        </Check>
        <p className="text-xs text-muted">
          Redirect URI no app do TikTok: <code>{status.inbox.redirect_uri}</code>. Para fotos, verifique achados.fiders.com.br no mesmo app.
        </p>
        <div className="flex flex-wrap gap-2">
          {status.inbox.configured && (
            <Button variant="primary" size="sm" asChild>
              <a href="/api/tiktok/connect">
                <ExternalLink /> {status.inbox.connected ? "Conectar de novo" : "Conectar TikTok"}
              </a>
            </Button>
          )}
          {status.inbox.connected && (
            <Button size="sm" variant="ghost" onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("TikTok desconectado") })}>
              <LogOut /> Desconectar
            </Button>
          )}
        </div>
      </div>
      <p className="text-xs text-muted">Sem vídeo: carrossel de fotos. Sem vídeo nem fotos: o post não vai para o TikTok.</p>
    </div>
  );
}
