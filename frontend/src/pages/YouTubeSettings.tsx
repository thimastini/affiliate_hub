import { ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { YouTubeStatus } from "../api/client";
import { useDisconnectYouTube } from "../api/hooks";
import { Button } from "../components/ui/button";
import { HelpLink } from "./SetupSteps";
import { Check } from "./TikTokSettings";

/** YouTube's setup and login. The on/off switch lives in the tab header. */
export function YouTubeSettings({ status }: { status: YouTubeStatus }) {
  const disconnect = useDisconnectYouTube();

  // Back from Google's login page: say how it went, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("youtube");
    if (!result) return;
    if (result === "connected") toast.success("YouTube conectado");
    else if (result === "failed") toast.error("Não foi possível conectar o YouTube. Tente de novo.");
    else toast("Conexão com o YouTube cancelada");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, []);

  return (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted">
        Sai público como Short, com título e descrição da aba Vídeo, marcado como promoção paga. Só vídeos verticais de até 3 minutos.
      </p>
      <Check ok={status.configured}>
        {status.configured ? "Projeto do Google configurado no servidor." : "Falta YOUTUBE_CLIENT_ID ou YOUTUBE_CLIENT_SECRET no servidor."}
      </Check>
      <Check ok={status.connected}>
        {status.connected ? `Conectado ao canal ${status.channel}.` : "Canal não conectado."}
      </Check>
      {!status.connected && (
        <div className="pl-6">
          <HelpLink href="https://support.google.com/youtube/answer/1646861?hl=pt-BR">Como criar um canal no YouTube</HelpLink>
        </div>
      )}
      <p className="text-xs text-muted">
        URI de redirecionamento no cliente OAuth do Google: <code>{status.redirect_uri}</code>.
      </p>
      <div className="flex flex-wrap gap-2">
        {status.configured && (
          <Button variant="primary" size="sm" asChild>
            <a href="/api/youtube/connect">
              <ExternalLink /> {status.connected ? "Conectar de novo" : "Conectar YouTube"}
            </a>
          </Button>
        )}
        {status.connected && (
          <Button size="sm" variant="ghost" onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("YouTube desconectado") })}>
            <LogOut /> Desconectar
          </Button>
        )}
      </div>
    </div>
  );
}
