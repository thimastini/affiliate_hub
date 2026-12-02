import { CircleCheck, CircleDashed, ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { TikTokMode } from "../api/client";
import { useDisconnectTikTok, useSetTikTokMode, useTikTokStatus } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Segmented } from "../components/ui/controls";
import { ErrorNote, Loading } from "../ui";

const modes: { value: TikTokMode; label: string }[] = [
  { value: "off", label: "Desligado" },
  { value: "inbox", label: "Rascunho no app" },
  { value: "upload_post", label: "Automático (Upload-Post)" },
];

const explain: Record<TikTokMode, string> = {
  off: "O TikTok não recebe nada. A legenda continua na aba Vídeo para você postar à mão.",
  inbox:
    "No horário do post, o vídeo (ou as fotos) vai como rascunho para a caixa de entrada do seu TikTok. Você abre a notificação, cola a legenda da aba Vídeo, liga “Divulgação de conteúdo” e publica. Grátis.",
  upload_post:
    "No horário do post, o Upload-Post publica no seu TikTok, público, com o selo de parceria paga. Precisa do plano pago deles (a partir de US$ 24/mês).",
};

function Line({ ok, children }: { ok: boolean; children: React.ReactNode }) {
  return (
    <p className="flex items-start gap-2 text-sm">
      {ok ? <CircleCheck className="mt-0.5 size-4 shrink-0 text-earned" /> : <CircleDashed className="mt-0.5 size-4 shrink-0 text-muted" />}
      <span>{children}</span>
    </p>
  );
}

/** How drafts reach TikTok: off, as a draft in the TikTok app, or published by Upload-Post. */
export function TikTokSettings() {
  const { data, isLoading, error } = useTikTokStatus();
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

  if (error) return <ErrorNote error={error} />;
  if (isLoading || !data) return <Loading rows={2} />;
  return (
    <div className="space-y-5">
      <Segmented
        label="Como postar no TikTok"
        value={data.mode}
        onChange={(mode) =>
          setMode.mutate(mode, {
            onSuccess: () => toast.success("Modo do TikTok salvo"),
            onError: (e) => toast.error(e.message),
          })
        }
        options={modes}
      />
      <p className="max-w-2xl text-sm text-muted">{explain[data.mode]}</p>

      {data.mode === "inbox" && (
        <div className="space-y-3 rounded-lg bg-bg p-4 ring-1 ring-line">
          <Line ok={data.inbox.configured}>
            {data.inbox.configured
              ? "App do TikTok configurado no servidor."
              : "Falta TIKTOK_CLIENT_KEY e TIKTOK_CLIENT_SECRET no servidor."}
          </Line>
          <Line ok={data.inbox.connected}>
            {data.inbox.connected ? "Sua conta do TikTok está conectada." : "Conta do TikTok ainda não conectada."}
          </Line>
          <p className="text-xs text-muted">
            No app do TikTok for Developers, o Redirect URI é <code>{data.inbox.redirect_uri}</code>. Para postar fotos, verifique o
            domínio da página de links (achados.fiders.com.br) no mesmo app.
          </p>
          <div className="flex flex-wrap gap-2">
            {data.inbox.configured && (
              <Button variant="primary" size="sm" asChild>
                <a href="/api/tiktok/connect">
                  <ExternalLink /> {data.inbox.connected ? "Conectar de novo" : "Conectar TikTok"}
                </a>
              </Button>
            )}
            {data.inbox.connected && (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("TikTok desconectado") })}
              >
                <LogOut /> Desconectar
              </Button>
            )}
          </div>
        </div>
      )}

      {data.mode === "upload_post" && (
        <div className="space-y-2 rounded-lg bg-bg p-4 ring-1 ring-line">
          <Line ok={data.upload_post.configured}>
            {data.upload_post.configured
              ? "Upload-Post configurado no servidor."
              : "Falta UPLOAD_POST_API_KEY e UPLOAD_POST_USER no servidor."}
          </Line>
          <p className="text-xs text-muted">
            Conecte o TikTok no painel do Upload-Post (Manage Users). UPLOAD_POST_USER é o nome do perfil que você criou lá.
          </p>
        </div>
      )}
      <p className="text-xs text-muted">
        Rascunhos sem vídeo vão como carrossel de fotos. Sem vídeo e sem fotos suas, o TikTok fica de fora daquele post.
      </p>
    </div>
  );
}
