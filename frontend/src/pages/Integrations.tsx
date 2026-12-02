import { AtSign, Camera, Clapperboard, Film, MonitorPlay, Pin, Send, Store } from "lucide-react";
import { Tabs as TabsPrimitive } from "radix-ui";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import type { IntegrationName, IntegrationsStatus, PostFormat, PublishingChannel } from "../api/client";
import { useIntegrations, useSaveFormats, useToggleIntegration } from "../api/hooks";
import { Switch, Tabs, TabsContent } from "../components/ui/controls";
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

type Tone = "ok" | "todo" | "off";

/** One short line saying where this channel's posts go, or what's still missing. */
function status(name: IntegrationName, s: IntegrationsStatus): { tone: Tone; text: string } {
  const ok = (text: string | null | undefined, fallback: string) => ({ tone: "ok" as const, text: text || fallback });
  const todo = (text: string) => ({ tone: "todo" as const, text });
  if (!s[name].enabled) return { tone: "off", text: "Desligado" };
  switch (name) {
    case "shopee":
      return s.shopee.configured ? ok(s.shopee.keys.source === "own" ? "Suas chaves" : "Chaves do hub", "") : todo("Sem chaves");
    case "telegram":
      if (!s.telegram.bot_configured) return todo("Servidor sem bot");
      return s.telegram.channel ? ok(s.telegram.channel.title, "Canal conectado") : todo("Escolha um canal");
    case "pinterest":
      if (!s.pinterest.configured) return todo("Servidor sem chaves");
      if (!s.pinterest.connected) return todo("Falta conectar");
      return s.pinterest.board_id ? ok(s.pinterest.board_name, "Pasta escolhida") : todo("Escolha uma pasta");
    case "instagram":
    case "facebook": {
      const m = s[name];
      if (!m.configured) return todo("Servidor sem chaves");
      if (m.state === "ready") return ok(m.name && name === "instagram" ? `@${m.name}` : m.name, "Conectado");
      return todo({ not_connected: "Falta conectar", expired: "O login expirou", missing: "Não escolhido no login",
        no_permission: "Sem permissão para publicar" }[m.state]);
    }
    case "threads":
      if (!s.threads.configured) return todo("Servidor sem chaves");
      if (s.threads.state === "ready") return ok(s.threads.name && `@${s.threads.name}`, "Conectado");
      return todo(s.threads.state === "expired" ? "O login expirou" : "Falta conectar");
    case "tiktok":
      if (!s.tiktok.inbox.configured) return todo("Servidor sem chaves");
      return s.tiktok.inbox.connected ? ok("Conectado", "") : todo("Falta conectar");
    case "youtube":
      if (!s.youtube.configured) return todo("Servidor sem chaves");
      return s.youtube.connected ? ok(s.youtube.channel, "Conectado") : todo("Falta conectar");
  }
}

const toneText: Record<Tone, string> = { ok: "text-earned", todo: "text-warn", off: "text-muted" };

/** A row in the channel list: the platform, and in words where its posts go or what's missing. */
function Row({ t, st }: { t: (typeof tabs)[number]; st: { tone: Tone; text: string } }) {
  return (
    <TabsPrimitive.Trigger
      value={t.name}
      className={cn(
        "group relative flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-raised",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary",
        "data-[state=active]:bg-selected",
        "before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-primary before:opacity-0 data-[state=active]:before:opacity-100",
      )}
    >
      <span className="text-muted group-data-[state=active]:text-ink [&_svg]:size-4">{t.icon}</span>
      <span className="min-w-0">
        <span className="block text-sm font-semibold">{t.label}</span>{" "}
        <span className={cn("block text-xs", toneText[st.tone])}>{st.text}</span>
      </span>
    </TabsPrimitive.Trigger>
  );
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

const groups: { title: string; names: IntegrationName[] }[] = [
  { title: "De onde vêm os produtos", names: ["shopee"] },
  { title: "Onde os posts saem", names: ["telegram", "pinterest", "instagram", "facebook", "threads", "tiktok", "youtube"] },
];

/** Every integration in one list, each saying in words how it stands; the chosen one's settings open beside it. */
export function Integrations() {
  const { data, isLoading, error } = useIntegrations();
  const toggle = useToggleIntegration();
  const fromHash = () => tabs.find((t) => `#${t.name}` === window.location.hash)?.name;
  const [open, setOpen] = useState<IntegrationName>(() => fromHash() ?? "shopee");
  const detail = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // A link to #threads (say) while Ajustes is already open picks that channel too.
    const follow = () => {
      const name = fromHash();
      if (name) setOpen(name);
    };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  if (error) return <ErrorNote error={error} />;
  if (isLoading || !data) return <Loading rows={2} />;

  const channels = groups[1].names;
  const live = channels.filter((n) => status(n, data).tone === "ok").length;
  const choose = (value: string) => {
    setOpen(value as IntegrationName);
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#${value}`);
    // Below xl the settings sit under the list: bring them into view.
    if (window.matchMedia("(max-width: 1279px)").matches) detail.current?.scrollIntoView({ block: "start" });
  };

  return (
    <>
      {!data.publish_enabled && (
        <p className="mb-4 rounded-lg bg-warn/10 px-3 py-2 text-sm text-warn">
          Publicação desativada no servidor (PUBLISH_ENABLED): os posts são só simulados e não saem de verdade.
        </p>
      )}
      <Tabs value={open} onValueChange={choose} orientation="vertical" className="grid gap-6 xl:grid-cols-[14rem_1fr]">
        <div className="border-b border-line pb-5 xl:border-r xl:border-b-0 xl:pb-0 xl:pr-4">
          <p className="mb-4 max-w-md text-sm">
            {live === 0
              ? "Nenhuma rede pronta: os posts aprovados ainda não saem do hub."
              : `Os posts aprovados saem em ${live} de ${channels.length} redes.`}
          </p>
          <TabsPrimitive.List aria-label="Integrações" className="space-y-5">
            {groups.map((g) => (
              <div key={g.title} role="presentation">
                <h3 className="mb-1 px-3 text-xs font-semibold text-muted">{g.title}</h3>
                <div role="presentation" className="grid gap-0.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-1">
                  {g.names.map((n) => {
                    const t = tabs.find((x) => x.name === n)!;
                    return <Row key={n} t={t} st={status(n, data)} />;
                  })}
                </div>
              </div>
            ))}
          </TabsPrimitive.List>
        </div>
        <div ref={detail} className="min-w-0 scroll-mt-16">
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
        </div>
      </Tabs>
    </>
  );
}
