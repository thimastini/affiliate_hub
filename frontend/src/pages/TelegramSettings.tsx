import { Link2, LogOut, Send } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import type { TelegramStatus } from "../api/client";
import { useConnectTelegram, useDisconnectTelegram, useTestTelegram } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/field";
import { CopyButton, ErrorNote } from "../ui";
import { HelpLink, SetupSteps } from "./SetupSteps";
import { Check } from "./TikTokSettings";

/** The person's own channel, posted to by the hub's shared bot. In a channel, posts show the channel's name. */
export function TelegramSettings({ status }: { status: TelegramStatus }) {
  const [typed, setTyped] = useState("");
  const connect = useConnectTelegram();
  const disconnect = useDisconnectTelegram();
  const test = useTestTelegram();
  const ch = status.channel;
  const bot = status.bot ? `@${status.bot}` : "o bot do hub";

  if (!status.bot_configured) {
    return <Check ok={false}>Falta TELEGRAM_BOT_TOKEN no servidor.</Check>;
  }
  return (
    <div className="space-y-5">
      <Check ok={!!ch}>
        {ch
          ? `Publicando em ${ch.title}${ch.username ? ` (@${ch.username})` : ""}.`
          : "Nenhum canal conectado."}
      </Check>
      <SetupSteps
        steps={[
          {
            done: !!ch,
            children: (
              <>
                <p>
                  No Telegram, abra o seu canal, toque em <strong>Administradores → Adicionar administrador</strong>, procure{" "}
                  <strong>{bot}</strong> e deixe ligado <strong>Publicar mensagens</strong>.
                </p>
                {status.bot && <CopyButton text={`@${status.bot}`} label={`Copiar @${status.bot}`} />}
                <HelpLink href="https://telegram.org/faq_channels/br">Como criar um canal e adicionar administradores</HelpLink>
              </>
            ),
          },
          {
            done: !!ch,
            children: (
              <form
                className="space-y-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  connect.mutate(typed, {
                    onSuccess: () => {
                      toast.success("Canal conectado");
                      setTyped("");
                    },
                  });
                }}
              >
                <p>
                  Digite o @nome do canal ou cole o link t.me/…. Canal privado: abra-o em{" "}
                  <a href="https://web.telegram.org/a/" target="_blank" rel="noreferrer" className="font-semibold underline">
                    web.telegram.org
                  </a>{" "}
                  e cole o endereço da página.
                </p>
                <div className="flex max-w-md flex-wrap gap-2">
                  <Input
                    value={typed}
                    onChange={(e) => setTyped(e.target.value)}
                    placeholder={ch?.username ? `@${ch.username}` : "@seu_canal"}
                    aria-label="Canal do Telegram"
                    className="min-w-48 flex-1"
                  />
                  <Button type="submit" variant="primary" disabled={connect.isPending || !typed.trim()}>
                    <Link2 /> {connect.isPending ? "Conferindo…" : ch ? "Trocar canal" : "Conectar canal"}
                  </Button>
                </div>
                <ErrorNote error={connect.error} />
              </form>
            ),
          },
          {
            done: test.isSuccess,
            children: (
              <>
                <p>Envie uma mensagem de teste e confira se ela chegou no canal.</p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    disabled={!ch || test.isPending}
                    onClick={() => test.mutate(undefined, { onSuccess: () => toast.success("Teste enviado. Confira o canal.") })}
                  >
                    <Send /> {test.isPending ? "Enviando…" : "Enviar teste"}
                  </Button>
                  {ch && (
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={disconnect.isPending}
                      onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("Canal desconectado") })}
                    >
                      <LogOut /> Desconectar canal
                    </Button>
                  )}
                </div>
                <ErrorNote error={test.error} />
              </>
            ),
          },
        ]}
      />
    </div>
  );
}
