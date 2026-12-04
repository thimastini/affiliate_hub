import { CircleAlert, CircleCheck, ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { ThreadsStatus } from "../api/client";
import { useDisconnectThreads } from "../api/hooks";
import { Button } from "../components/ui/button";
import { HelpLink, SetupSteps } from "./SetupSteps";
import { Check } from "./TikTokSettings";

const intro =
  "Sai público com a legenda da aba Social e o link, em até 500 caracteres. Com vídeo: vídeo. Com fotos: carrossel ou foto. Sem mídia: a foto do produto.";

/** Threads' own login (not the Meta one) and its state. The on/off switch lives in the tab header. */
export function ThreadsSettings({ status }: { status: ThreadsStatus }) {
  const disconnect = useDisconnectThreads();

  // Back from Threads' login page: say how it went, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("threads");
    if (!result) return;
    if (result === "connected") toast.success("Threads conectado");
    else if (result === "failed") toast.error("Não foi possível conectar o Threads. Tente de novo.");
    else toast("Login do Threads cancelado");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, []);

  if (!status.configured) {
    return (
      <div className="space-y-3">
        <p className="max-w-2xl text-sm text-muted">{intro}</p>
        <Check ok={false}>Falta THREADS_APP_ID ou THREADS_APP_SECRET no servidor.</Check>
        <p className="text-xs text-muted">
          URL de redirecionamento no caso de uso do Threads da Meta: <code>{status.redirect_uri}</code>
        </p>
      </div>
    );
  }

  const connectButton = (
    <Button variant="primary" size="sm" asChild>
      <a href="/api/threads/connect">
        <ExternalLink /> {status.state === "not_connected" ? "Conectar Threads" : "Conectar de novo"}
      </a>
    </Button>
  );

  if (status.state === "not_connected") {
    return (
      <div className="space-y-5">
        <p className="max-w-2xl text-sm text-muted">{intro}</p>
        <SetupSteps
          steps={[
            {
              children: (
                <>
                  <p>
                    Tenha um perfil no Threads. Enquanto o app está em teste, peça para adicionarem o seu perfil como testador e aceite o convite
                    no app do Threads (Configurações → Conta → Permissões do site).
                  </p>
                  <HelpLink href="https://help.instagram.com/1747515265645443/?locale=pt_BR">Como criar um perfil no Threads</HelpLink>
                </>
              ),
            },
            {
              children: (
                <>
                  <p>Entre com o seu perfil na janela do Threads e permita publicar.</p>
                  {connectButton}
                </>
              ),
            },
          ]}
        />
      </div>
    );
  }

  const ready = status.state === "ready";
  return (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted">{intro}</p>
      <p className={`flex items-start gap-1.5 text-sm [&_svg]:size-4 ${ready ? "text-ink" : "text-warn"}`}>
        {ready ? <CircleCheck className="mt-0.5 shrink-0 text-earned" /> : <CircleAlert className="mt-0.5 shrink-0" />}
        {ready ? `Publicando em @${status.name}` : "O login expirou. Conecte de novo para voltar a publicar."}
      </p>
      {ready && <p className="text-xs text-muted">O login dura 60 dias e o hub renova sozinho toda semana.</p>}
      <div className="flex flex-wrap gap-2">
        {connectButton}
        <Button
          size="sm"
          variant="ghost"
          disabled={disconnect.isPending}
          onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("Threads desconectado") })}
        >
          <LogOut /> Desconectar
        </Button>
      </div>
    </div>
  );
}
