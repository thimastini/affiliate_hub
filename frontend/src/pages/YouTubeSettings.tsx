import { ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { YouTubeStatus } from "../api/client";
import { useDisconnectYouTube } from "../api/hooks";
import { Button } from "../components/ui/button";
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
        No horário do post, o vídeo sai público no seu canal, com o título e a descrição da aba Vídeo (terminando em “Link no perfil”) e marcado
        como promoção paga. Vídeo vertical de até 3 minutos vira Short. Posts sem vídeo não vão para o YouTube.
      </p>
      <Check ok={status.configured}>
        {status.configured ? "Projeto do Google configurado no servidor." : "Falta YOUTUBE_CLIENT_ID ou YOUTUBE_CLIENT_SECRET no servidor."}
      </Check>
      <Check ok={status.connected}>
        {status.connected ? `Conectado ao canal ${status.channel}.` : "Canal do YouTube ainda não conectado."}
      </Check>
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
