import { ExternalLink, LogOut } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";
import type { PinterestStatus } from "../api/client";
import { useChoosePinterestBoard, useDisconnectPinterest, usePinterestBoards } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Select } from "../components/ui/field";
import { Check } from "./TikTokSettings";

/** Pinterest's setup, login and board. The on/off switch lives in the tab header. */
export function PinterestSettings({ status }: { status: PinterestStatus }) {
  const disconnect = useDisconnectPinterest();
  const boards = usePinterestBoards(status.connected);
  const choose = useChoosePinterestBoard();

  // Back from Pinterest's login page: say how it went, then clean the address bar.
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("pinterest");
    if (!result) return;
    if (result === "connected") toast.success("Pinterest conectado. Agora escolha a pasta dos pins.");
    else if (result === "failed") toast.error("Não foi possível conectar o Pinterest. Tente de novo.");
    else toast("Conexão com o Pinterest cancelada");
    window.history.replaceState(null, "", window.location.pathname + window.location.hash);
  }, []);

  return (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted">
        No horário do post, ele vira um pin na pasta que você escolher, com o título e a descrição da aba Pinterest, a sua foto de capa e o seu
        link de afiliado.
      </p>
      <Check ok={status.configured}>
        {status.configured ? "App do Pinterest configurado no servidor." : "Falta PINTEREST_APP_ID ou PINTEREST_APP_SECRET no servidor."}
      </Check>
      <Check ok={status.connected}>
        {status.connected ? `Conectado como ${status.username ?? "sua conta"}.` : "Sua conta do Pinterest ainda não está conectada."}
      </Check>
      {status.connected && (
        <Check ok={!!status.board_id}>
          {status.board_id ? `Pins vão para a pasta ${status.board_name}.` : "Escolha a pasta (board) onde os pins vão ficar."}
        </Check>
      )}
      <Check ok={!status.sandbox}>
        {status.sandbox ? "Sandbox: os pins só aparecem para você, para testar." : "Produção: os pins saem no seu perfil."}
      </Check>
      {status.connected && (
        <label className="flex flex-wrap items-center gap-2 text-sm">
          Pasta dos pins
          <Select
            value={status.board_id ?? ""}
            disabled={boards.isLoading || choose.isPending}
            onChange={(e) =>
              choose.mutate(e.target.value, {
                onSuccess: (s) => toast.success(`Pins vão para ${s.board_name}`),
                onError: (err) => toast.error(err.message),
              })
            }
          >
            <option value="" disabled>
              {boards.isLoading ? "Carregando pastas…" : boards.data?.length ? "Escolha uma pasta" : "Nenhuma pasta: crie uma no Pinterest"}
            </option>
            {boards.data?.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </Select>
        </label>
      )}
      {boards.error && <p className="text-sm text-fail">{boards.error.message}</p>}
      <p className="max-w-2xl text-sm text-muted">
        Dica: o Pinterest também liga sua conta de afiliado da Shopee direto no app dele, e aí você pode marcar produtos da Shopee nos seus
        próprios pins.{" "}
        <a
          className="underline"
          href="https://create.pinterest.com/pt-br/blog/shopee-affiliate-linking/"
          target="_blank"
          rel="noopener noreferrer"
        >
          Como ligar a Shopee no Pinterest
        </a>
      </p>
      <p className="text-xs text-muted">
        URI de redirecionamento no app do Pinterest: <code>{status.redirect_uri}</code>.
      </p>
      <div className="flex flex-wrap gap-2">
        {status.configured && (
          <Button variant="primary" size="sm" asChild>
            <a href="/api/pinterest/connect">
              <ExternalLink /> {status.connected ? "Conectar de novo" : "Conectar Pinterest"}
            </a>
          </Button>
        )}
        {status.connected && (
          <Button size="sm" variant="ghost" onClick={() => disconnect.mutate(undefined, { onSuccess: () => toast("Pinterest desconectado") })}>
            <LogOut /> Desconectar
          </Button>
        )}
      </div>
    </div>
  );
}
