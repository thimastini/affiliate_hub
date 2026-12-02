import { ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { InstagramStatus } from "../api/client";
import { useDisconnectInstagram } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Check } from "./TikTokSettings";

/** Instagram's setup and login. The on/off switch lives in the tab header. */
export function InstagramSettings({ status }: { status: InstagramStatus }) {
  const disconnect = useDisconnectInstagram();

  // Back from Instagram's login page: say how it went, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("instagram");
    if (!result) return;
    if (result === "connected") toast.success("Instagram conectado");
    else if (result === "failed") toast.error("Não foi possível conectar o Instagram. Tente de novo.");
    else toast("Conexão com o Instagram cancelada");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, []);

  return (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted">
        No horário do post, ele sai público no seu perfil com a legenda da aba Social, terminando em “Link na bio”. Com vídeo seu, vira Reel; com
        fotos suas (JPEG), post ou carrossel; sem nenhum dos dois, vai a foto do produto.
      </p>
      <Check ok={status.configured}>
        {status.configured ? "App da Meta configurado no servidor." : "Falta INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET ou INSTAGRAM_CONFIG_ID no servidor."}
      </Check>
      <Check ok={status.connected}>
        {status.connected ? `Conectado como @${status.username}.` : "Conta do Instagram ainda não conectada."}
      </Check>
      <p className="text-xs text-muted">
        Redirect URL na configuração de login da Meta: <code>{status.redirect_uri}</code>. A conta precisa ser profissional (Empresa ou Criador de conteúdo).
      </p>
      <div className="flex flex-wrap gap-2">
        {status.configured && (
          <Button variant="primary" size="sm" asChild>
            <a href="/api/instagram/connect">
              <ExternalLink /> {status.connected ? "Conectar de novo" : "Conectar Instagram"}
            </a>
          </Button>
        )}
        {status.connected && (
          <Button size="sm" variant="ghost" onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("Instagram desconectado") })}>
            <LogOut /> Desconectar
          </Button>
        )}
      </div>
    </div>
  );
}
