import { AlertDialog } from "radix-ui";
import { toast } from "sonner";
import { useClearDemoData, useSetPublishLive, useSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { SwitchRow } from "../components/ui/controls";
import { useSampleData } from "../lib/sample";

/** Ajustes → Publicação: where test mode ends. Real products come from the Shopee keys, real posts from the switch. */
export function PublishingSettings() {
  const { data } = useSettings();
  const setLive = useSetPublishLive();
  const [sample, setSample] = useSampleData();
  if (!data) return null;
  const keys = data.connectors.shopee === "configured";
  const live = data.connectors.publish_live;

  return (
    <>
      <p className={keys && live ? "text-sm font-semibold text-earned" : "text-sm font-semibold text-warn"}>
        {keys && live
          ? "Produção: produtos reais da Shopee e posts saindo de verdade."
          : keys
            ? "Modo de teste: os produtos já são reais, mas os posts aprovados só são simulados."
            : "Modo de teste: produtos de exemplo, até você salvar as chaves da Shopee em Integrações."}
      </p>
      <SwitchRow
        checked={live}
        disabled={setLive.isPending}
        onCheckedChange={(v) =>
          setLive.mutate(v, {
            onSuccess: () => toast.success(v ? "Publicação real ligada" : "Publicação real desligada"),
            onError: (e: Error) => toast.error(e.message),
          })
        }
        label="Publicar de verdade"
        hint="Desligado, os posts aprovados são só simulados e não saem nos seus canais. Produtos de exemplo nunca são publicados."
      />
      {keys ? <ClearDemoData /> : (
        <SwitchRow
          checked={sample}
          onCheckedChange={setSample}
          label="Mostrar comissões de exemplo"
          hint="Preenche Resultados e Publicados com números inventados, para ver como ficam. Some quando você salvar as chaves da Shopee."
        />
      )}
    </>
  );
}

function ClearDemoData() {
  const clear = useClearDemoData();
  const run = () =>
    clear.mutate(undefined, {
      onSuccess: (n) => {
        const parts = [
          n.products && `${n.products} produtos`,
          n.drafts && `${n.drafts} rascunhos`,
          n.posts && `${n.posts} posts`,
          n.conversions && `${n.conversions} comissões`,
        ].filter(Boolean);
        toast.success(parts.length ? `Dados de teste apagados: ${parts.join(", ")}` : "Nada a apagar: não há dados de teste");
      },
      onError: (e: Error) => toast.error(e.message),
    });
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
      <div className="max-w-md">
        <p className="text-sm font-semibold">Dados de teste</p>
        <p className="text-sm text-muted">
          Produtos de exemplo, posts simulados e tudo feito a partir deles. Os dados reais ficam.
        </p>
      </div>
      <AlertDialog.Root>
        <AlertDialog.Trigger asChild>
          <Button variant="danger" disabled={clear.isPending}>Apagar dados de teste</Button>
        </AlertDialog.Trigger>
        <AlertDialog.Portal>
          <AlertDialog.Overlay className="fixed inset-0 z-50 bg-black/50" />
          <AlertDialog.Content className="fixed left-1/2 top-1/2 z-50 w-[min(28rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 rounded-xl bg-surface p-5 ring-1 ring-line">
            <AlertDialog.Title className="font-display text-lg font-semibold">Apagar os dados de teste?</AlertDialog.Title>
            <AlertDialog.Description className="mt-2 text-sm text-muted">
              Some tudo o que foi criado no modo de teste: produtos de exemplo, rascunhos feitos com eles, posts
              simulados e comissões de exemplo. Não dá para desfazer. Os posts reais e seus rascunhos ficam.
            </AlertDialog.Description>
            <div className="mt-5 flex justify-end gap-2">
              <AlertDialog.Cancel asChild>
                <Button variant="ghost">Cancelar</Button>
              </AlertDialog.Cancel>
              <AlertDialog.Action asChild>
                <Button variant="danger" onClick={run}>Apagar dados de teste</Button>
              </AlertDialog.Action>
            </div>
          </AlertDialog.Content>
        </AlertDialog.Portal>
      </AlertDialog.Root>
    </div>
  );
}
