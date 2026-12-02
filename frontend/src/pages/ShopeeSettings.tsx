import { KeyRound, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import type { ShopeeStatus } from "../api/client";
import { useRemoveShopeeKeys, useSaveShopeeKeys } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Field, Input } from "../components/ui/field";
import { ErrorNote } from "../ui";
import { SetupSteps } from "./SetupSteps";
import { Check } from "./TikTokSettings";

const sourceText = {
  own: (appId: string | null) => `Usando as suas chaves (App ID ${appId}). Os links e as comissões são da sua conta de afiliado.`,
  server: () => "Usando as chaves do servidor. Salve as suas para trocar.",
  none: () => "Sem chaves: os produtos são de exemplo e os links não rendem comissão.",
};

/** Each person's own Shopee affiliate keys: the commissions go to whoever's keys made the link. */
export function ShopeeSettings({ status }: { status: ShopeeStatus }) {
  const { source, app_id } = status.keys;
  const [appId, setAppId] = useState("");
  const [secret, setSecret] = useState("");
  const save = useSaveShopeeKeys();
  const remove = useRemoveShopeeKeys();

  return (
    <div className="space-y-5">
      <Check ok={source !== null}>{sourceText[source ?? "none"](app_id)}</Check>
      <SetupSteps
        steps={[
          {
            done: source === "own",
            children: (
              <p>
                No portal de afiliados da Shopee (
                <a href="https://affiliate.shopee.com.br/" target="_blank" rel="noreferrer" className="font-semibold text-primary-text underline-offset-4 hover:underline">
                  affiliate.shopee.com.br
                </a>
                ), abra <strong>Open API</strong> e copie o <strong>App ID</strong> e a <strong>chave secreta</strong> (Secret).
              </p>
            ),
          },
          {
            done: source === "own",
            children: (
              <form
                className="space-y-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  save.mutate(
                    { app_id: appId, secret },
                    {
                      onSuccess: () => {
                        toast.success("Chaves da Shopee salvas");
                        setSecret("");
                        setAppId("");
                      },
                    },
                  );
                }}
              >
                <p>Cole as duas aqui. O hub faz uma busca de teste antes de salvar, e a chave secreta nunca aparece de novo.</p>
                <div className="grid max-w-xl gap-3 sm:grid-cols-2">
                  <Field label="App ID">
                    <Input value={appId} onChange={(e) => setAppId(e.target.value)} placeholder={app_id ?? "Ex.: 18012345678"} autoComplete="off" />
                  </Field>
                  <Field label="Chave secreta">
                    <Input type="password" value={secret} onChange={(e) => setSecret(e.target.value)} autoComplete="new-password" />
                  </Field>
                </div>
                <ErrorNote error={save.error} />
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" variant="primary" size="sm" disabled={save.isPending || !appId.trim() || !secret.trim()}>
                    <KeyRound /> {save.isPending ? "Testando…" : source === "own" ? "Testar e trocar" : "Testar e salvar"}
                  </Button>
                  {source === "own" && (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(undefined, { onSuccess: () => toast("Chaves da Shopee removidas") })}
                    >
                      <Trash2 /> Remover minhas chaves
                    </Button>
                  )}
                </div>
              </form>
            ),
          },
        ]}
      />
    </div>
  );
}
