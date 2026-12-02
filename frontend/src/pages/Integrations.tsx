import { AtSign, Camera, Clapperboard, Film, MonitorPlay, Pin, Send, Store } from "lucide-react";
import type { ReactNode } from "react";
import { toast } from "sonner";
import type { IntegrationName, IntegrationsStatus, PostFormat, PublishingChannel } from "../api/client";
import { useIntegrations, useSaveFormats, useToggleIntegration } from "../api/hooks";
import { Switch, Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/controls";
import { cn } from "../lib/utils";
import { ErrorNote, Loading } from "../ui";
import { MetaSettings } from "./MetaSettings";
import { PinterestSettings } from "./PinterestSettings";
import { ShopeeSettings } from "./ShopeeSettings";
import { TelegramSettings } from "./TelegramSettings";
import { ThreadsSettings } from "./ThreadsSettings";
import { TikTokSettings } from "./TikTokSettings";
import { YouTubeSettings } from "./YouTubeSettings";

const tabs: { name: IntegrationName; label: string; icon: ReactNode; does: string }[] = [
  { name: "shopee", label: "Shopee", icon: <Store />, does: "De onde vêm os produtos, os links de afiliado e as comissões." },
  { name: "telegram", label: "Telegram", icon: <Send />, does: "Cada post aprovado sai no seu canal, com o nome do canal." },
  { name: "pinterest", label: "Pinterest", icon: <Pin />, does: "Cada post aprovado vira um pin, com foto e link rastreado." },
  { name: "instagram", label: "Instagram", icon: <Camera />, does: "Cada post aprovado vai para o seu Instagram como Reels, carrossel ou foto." },
  { name: "facebook", label: "Facebook", icon: <Clapperboard />, does: "Cada post aprovado vai para a sua Página do Facebook como Reel, foto ou texto com link." },
  { name: "threads", label: "Threads", icon: <AtSign />, does: "Cada post aprovado vai para o seu Threads com o link do produto." },
  { name: "tiktok", label: "TikTok", icon: <Film />, does: "O vídeo (ou as fotos) de cada post vai para o seu TikTok." },
  { name: "youtube", label: "YouTube", icon: <MonitorPlay />, does: "O vídeo de cada post vira um Short público no seu canal." },
];

const offMeans: Record<IntegrationName, string> = {
  shopee: "Desligada, a busca de ofertas e a importação de comissões ficam pausadas.",
  telegram: "Desligado, os posts não vão para o Telegram.",
  pinterest: "Desligado, os posts não viram pins.",
  instagram: "Desligado, nada vai para o Instagram. A legenda continua na aba Social para postar à mão.",
  facebook: "Desligado, nada vai para o Facebook. O Instagram continua conectado.",
  threads: "Desligado, nada vai para o Threads.",
  tiktok: "Desligado, nada vai para o TikTok. A legenda continua na aba Vídeo para postar à mão.",
  youtube: "Desligado, nada vai para o YouTube. Título e descrição continuam na aba Vídeo para postar à mão.",
};

function ready(name: IntegrationName, s: IntegrationsStatus): boolean {
  if (name === "shopee") return s.shopee.configured;
  if (name === "telegram") return s.telegram.configured;
  if (name === "pinterest") return s.pinterest.connected && !!s.pinterest.board_id;
  if (name === "instagram" || name === "facebook") return s[name].state === "ready";
  if (name === "threads") return s.threads.state === "ready";
  if (name === "youtube") return s.youtube.connected;
  return s.tiktok.inbox.connected;
}

function Body({ name, s }: { name: IntegrationName; s: IntegrationsStatus }) {
  switch (name) {
    case "shopee":
      return <ShopeeSettings status={s.shopee} />;
    case "telegram":
      return <TelegramSettings status={s.telegram} />;
    case "pinterest":
      return <PinterestSettings status={s.pinterest} />;
    case "instagram":
    case "facebook":
      return <MetaSettings channel={name} s={s} />;
    case "threads":
      return <ThreadsSettings status={s.threads} />;
    case "tiktok":
      return <TikTokSettings status={s.tiktok} />;
    case "youtube":
      return <YouTubeSettings status={s.youtube} />;
  }
}

// The same format reads differently on each platform.
const formatLabels: Record<PublishingChannel, Partial<Record<PostFormat, string>>> = {
  telegram: { video: "Vídeo", carousel: "Álbum de fotos", photo: "Foto", text: "Só texto" },
  instagram: { video: "Reels", carousel: "Carrossel", photo: "Foto" },
  facebook: { video: "Reels", photo: "Foto", text: "Só texto com link" },
  threads: { video: "Vídeo", carousel: "Carrossel", photo: "Foto", text: "Só texto com link" },
  tiktok: { video: "Vídeo", carousel: "Carrossel de fotos", photo: "Foto" },
  pinterest: { photo: "Pin com foto" },
  youtube: { video: "Shorts" },
};

/** Which formats this channel may post. The first one the draft has wins; with none, the channel sits it out. */
function FormatPicker({ channel, s }: { channel: PublishingChannel; s: IntegrationsStatus }) {
  const save = useSaveFormats();
  const { formats, supported } = s[channel];
  const labels = formatLabels[channel];
  const set = (next: PostFormat[]) =>
    save.mutate({ channel, formats: next }, { onSuccess: () => toast.success("Formatos salvos"), onError: (e) => toast.error(e.message) });
  return (
    <section aria-label="O que publicar" className="space-y-2 border-t border-line pt-4">
      <h4 className="font-semibold">O que publicar</h4>
      {supported.length === 1 ? (
        <p className="text-sm text-muted">Este canal só aceita {labels[supported[0]]?.toLowerCase()}.</p>
      ) : (
        <>
          <div role="group" aria-label="Formatos" className="flex flex-wrap gap-2">
            {supported.map((f) => {
              const on = formats.includes(f);
              const last = on && formats.length === 1;
              return (
                <button
                  key={f}
                  type="button"
                  aria-pressed={on}
                  disabled={last || save.isPending}
                  title={last ? "Deixe pelo menos um formato" : undefined}
                  onClick={() => set(on ? formats.filter((x) => x !== f) : [...formats, f])}
                  className={cn(
                    "rounded-full px-3 py-1.5 text-sm font-semibold transition-colors",
                    on ? "bg-selected text-ink ring-1 ring-primary/50" : "text-muted ring-1 ring-line hover:text-ink",
                  )}
                >
                  {labels[f]}
                </button>
              );
            })}
          </div>
          <p className="max-w-2xl text-sm text-muted">
            Cada post usa o primeiro formato ligado que o rascunho tiver, nesta ordem. Sem nenhum deles, o post não vai para este canal.
          </p>
        </>
      )}
    </section>
  );
}

/** One tab per integration: what it does, a switch to turn it on or off, its setup state and settings. */
export function Integrations() {
  const { data, isLoading, error } = useIntegrations();
  const toggle = useToggleIntegration();
  if (error) return <ErrorNote error={error} />;
  if (isLoading || !data) return <Loading rows={2} />;
  return (
    <>
      {!data.publish_enabled && (
        <p className="mb-4 rounded-lg bg-warn/10 px-3 py-2 text-sm text-warn">
          Publicação desativada no servidor (PUBLISH_ENABLED): os posts são só simulados e não saem de verdade.
        </p>
      )}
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
              {on && t.name !== "shopee" && <FormatPicker channel={t.name} s={data} />}
            </TabsContent>
          );
        })}
      </Tabs>
    </>
  );
}
