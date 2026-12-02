import { Camera, Film, MonitorPlay, Pin, Send, Store } from "lucide-react";
import type { ReactNode } from "react";
import { toast } from "sonner";
import type { IntegrationName, IntegrationsStatus } from "../api/client";
import { useIntegrations, useToggleIntegration } from "../api/hooks";
import { Switch, Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/controls";
import { cn } from "../lib/utils";
import { ErrorNote, Loading } from "../ui";
import { InstagramSettings } from "./InstagramSettings";
import { Check, TikTokSettings } from "./TikTokSettings";
import { YouTubeSettings } from "./YouTubeSettings";

const tabs: { name: IntegrationName; label: string; icon: ReactNode; does: string }[] = [
  { name: "shopee", label: "Shopee", icon: <Store />, does: "De onde vêm os produtos, os links de afiliado e as comissões." },
  { name: "telegram", label: "Telegram", icon: <Send />, does: "O bot publica cada post aprovado no seu canal." },
  { name: "pinterest", label: "Pinterest", icon: <Pin />, does: "Cada post aprovado vira um pin, com foto e link rastreado." },
  { name: "instagram", label: "Instagram", icon: <Camera />, does: "Cada post aprovado vai para o seu Instagram: o vídeo vira Reel; as fotos, post ou carrossel." },
  { name: "tiktok", label: "TikTok", icon: <Film />, does: "O vídeo (ou as fotos) de cada post vai para o seu TikTok." },
  { name: "youtube", label: "YouTube", icon: <MonitorPlay />, does: "O vídeo de cada post vira um Short público no seu canal." },
];

const offMeans: Record<IntegrationName, string> = {
  shopee: "Desligada, a busca de ofertas e a importação de comissões ficam pausadas.",
  telegram: "Desligado, os posts não vão para o Telegram.",
  pinterest: "Desligado, os posts não viram pins.",
  instagram: "Desligado, nada vai para o Instagram. A legenda continua na aba Social para postar à mão.",
  tiktok: "Desligado, nada vai para o TikTok. A legenda continua na aba Vídeo para postar à mão.",
  youtube: "Desligado, nada vai para o YouTube. Título e descrição continuam na aba Vídeo para postar à mão.",
};

function ready(name: IntegrationName, s: IntegrationsStatus): boolean {
  if (name === "shopee") return s.shopee.configured;
  if (name === "telegram") return s.telegram.configured;
  if (name === "pinterest") return s.pinterest.token && s.pinterest.board;
  if (name === "instagram") return s.instagram.connected;
  if (name === "youtube") return s.youtube.connected;
  return s.tiktok.inbox.connected;
}

function Body({ name, s }: { name: IntegrationName; s: IntegrationsStatus }) {
  switch (name) {
    case "shopee":
      return (
        <Check ok={s.shopee.configured}>
          {s.shopee.configured ? "Conectada à API de afiliados." : "Sem chaves (SHOPEE_APP_ID e SHOPEE_APP_SECRET): usando dados de exemplo."}
        </Check>
      );
    case "telegram":
      return (
        <>
          <Check ok={s.telegram.configured}>{s.telegram.configured ? "Bot e canal configurados." : "Falta TELEGRAM_BOT_TOKEN ou TELEGRAM_CHANNEL_ID no servidor."}</Check>
          <Check ok={s.publish_enabled}>
            {s.publish_enabled ? "Publicação ativa: os posts saem de verdade." : "Publicação desativada no servidor (PUBLISH_ENABLED): os posts só são simulados."}
          </Check>
        </>
      );
    case "pinterest":
      return (
        <>
          <Check ok={s.pinterest.token}>{s.pinterest.token ? "Token salvo no servidor." : "Falta PINTEREST_ACCESS_TOKEN no servidor."}</Check>
          <Check ok={s.pinterest.board}>{s.pinterest.board ? "Pasta (board) definida." : "Falta a pasta (board): criada depois da aprovação do app."}</Check>
          <Check ok={!s.pinterest.sandbox}>
            {s.pinterest.sandbox ? "Sandbox: os pins só aparecem para você, para testar." : "Produção: os pins saem no seu perfil."}
          </Check>
          <p className="text-xs text-muted">Passo a passo em docs/11-pinterest-setup.md.</p>
        </>
      );
    case "instagram":
      return <InstagramSettings status={s.instagram} />;
    case "tiktok":
      return <TikTokSettings status={s.tiktok} />;
    case "youtube":
      return <YouTubeSettings status={s.youtube} />;
  }
}

/** One tab per integration: what it does, a switch to turn it on or off, its setup state and settings. */
export function Integrations() {
  const { data, isLoading, error } = useIntegrations();
  const toggle = useToggleIntegration();
  if (error) return <ErrorNote error={error} />;
  if (isLoading || !data) return <Loading rows={2} />;
  return (
    <Tabs defaultValue={tabs.find((t) => `#${t.name}` === window.location.hash)?.name ?? "shopee"}>
      <TabsList aria-label="Integrações" className="no-scrollbar mb-5 max-w-full overflow-x-auto">
        {tabs.map((t) => (
          <TabsTrigger key={t.name} value={t.name}>
            {t.icon} {t.label}
            {/* Green: on and set up. Yellow: on but missing setup. Grey: off. */}
            <span
              aria-hidden
              className={cn(
                "size-1.5 rounded-full",
                !data[t.name].enabled ? "bg-muted/50" : ready(t.name, data) ? "bg-earned" : "bg-warn",
              )}
            />
          </TabsTrigger>
        ))}
      </TabsList>
      {tabs.map((t) => {
        const on = data[t.name].enabled;
        return (
          <TabsContent key={t.name} value={t.name} className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
              <div className="max-w-xl">
                <h3 className="font-display text-lg font-semibold">{t.label}</h3>
                <p className="text-sm text-muted">{t.does}</p>
              </div>
              <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold">
                {on ? "Ligado" : "Desligado"}
                <Switch
                  checked={on}
                  aria-label={`${on ? "Desligar" : "Ligar"} ${t.label}`}
                  onCheckedChange={(enabled) =>
                    toggle.mutate(
                      { name: t.name, enabled },
                      {
                        onSuccess: () => toast.success(`${t.label} ${enabled ? "ligado" : "desligado"}`),
                        onError: (e) => toast.error(e.message),
                      },
                    )
                  }
                />
              </label>
            </div>
            {on ? <Body name={t.name} s={data} /> : <p className="text-sm text-muted">{offMeans[t.name]}</p>}
          </TabsContent>
        );
      })}
    </Tabs>
  );
}
