import {
  CalendarClock,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  Film,
  Hash,
  Image as ImageIcon,
  LoaderCircle,
  MessageCircle,
  Pin,
  RefreshCw,
  Send,
  Sparkles,
  TriangleAlert,
  Undo2,
  X,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { z } from "zod";
import type { Draft, DraftStatus, DraftTexts } from "../api/client";
import {
  type DraftPatch,
  type LinkChannel,
  draftsQuery,
  useApproveDraft,
  useCopyLink,
  useDraftTexts,
  useDraftCounts,
  useDrafts,
  useLlmStatus,
  usePatchDraft,
  useRegenerate,
  useRejectDraft,
} from "../api/hooks";
import { Button } from "../components/ui/button";
import { Input, Textarea, fieldClass } from "../components/ui/field";
import {
  LineTabsList,
  LineTabsTrigger,
  Segmented,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  Tooltip,
} from "../components/ui/controls";
import { isHttpsUrl, parsePrice } from "../lib/copy";
import { formatBRL, formatDateSP, formatUSD, spLocalToISO } from "../lib/format";
import { type Pool, regenPool, writingCopy } from "../lib/pool";
import { queueIndex } from "../lib/queue";
import { cn } from "../lib/utils";
import { DraftMediaPanel } from "./DraftMedia";
import { CopyButton, Empty, ErrorNote, Loading, PageHeader, PriceTag } from "../ui";

const statuses: { status: DraftStatus; label: string }[] = [
  { status: "pending", label: "Para revisar" },
  { status: "approved", label: "Agendados" },
  { status: "published", label: "Publicados" },
  { status: "failed", label: "Falharam" },
  { status: "rejected", label: "Rejeitados" },
  { status: "expired", label: "Expirados" },
];

const emptyText: Record<DraftStatus, { title: string; body: string }> = {
  pending: { title: "Nada para revisar", body: 'Rode "Criar rascunhos" em Rotinas, ou espere a rotina das 07:00.' },
  approved: { title: "Nenhum post agendado", body: "Aprove um rascunho para ele entrar na fila de publicação." },
  published: { title: "Nada publicado ainda", body: "Rascunhos aprovados são publicados no horário agendado." },
  rejected: { title: "Nenhum rascunho rejeitado", body: "" },
  failed: {
    title: "Nenhuma publicação falhou",
    body: "Se o canal recusar um post, ele aparece aqui para você corrigir e aprovar de novo.",
  },
  expired: {
    title: "Nenhum rascunho expirado",
    body: "Aprovados expiram quando o preço fica mais de 48 horas sem atualização. Os não revisados expiram após 7 dias.",
  },
};

const poolNames = { free: "grátis", paid: "pago", template: "texto padrão" } as const;
const LINK_PLACEHOLDER = "[cole o link]"; // compose.LINK_PLACEHOLDER on the server

const required = (max: number) =>
  z.string().trim().min(1, "Não pode ficar vazio.").max(max, `No máximo ${max} caracteres.`);

/** "#casa, cozinha #organização" → ["#casa", "#cozinha", "#organização"] */
const toTags = (v: string) =>
  v
    .split(/[\s,]+/)
    .map((t) => t.trim())
    .filter(Boolean)
    .map((t) => (t.startsWith("#") ? t : `#${t}`));

/** A field that saves itself when you leave it; validation happens before anything is sent. */
function AutoField(props: {
  label: string;
  hint?: string;
  initial: string;
  multiline?: boolean;
  rows?: number;
  maxLength?: number;
  placeholder?: string;
  prefix?: ReactNode;
  toPatch: (value: string) => DraftPatch | string; // a string is a validation message
  draftId: string;
}) {
  const [value, setValue] = useState(props.initial);
  const [error, setError] = useState<string | null>(null);
  const patch = usePatchDraft();
  const ref = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  // Follow server changes (e.g. "Gerar de novo") unless the person is typing in this field.
  useEffect(() => {
    if (document.activeElement !== ref.current) setValue(props.initial);
  }, [props.initial]);
  const commit = () => {
    if (value === props.initial) return;
    const result = props.toPatch(value);
    if (typeof result === "string") return setError(result);
    setError(null);
    patch.mutate({ id: props.draftId, patch: result }, { onError: (e) => toast.error(`Não salvou: ${e.message}`) });
  };
  const shared = {
    ref,
    value,
    maxLength: props.maxLength,
    placeholder: props.placeholder,
    onChange: (e: { target: { value: string } }) => setValue(e.target.value),
    onBlur: commit,
    "aria-invalid": Boolean(error),
    className: props.prefix ? "pl-10" : undefined,
  };
  const saved = patch.isSuccess && value === props.initial;
  return (
    <label className="block">
      <span className="mb-1.5 flex items-center justify-between gap-2 text-sm font-semibold">
        <span className="flex items-center gap-2">
          {props.label}
          {patch.isPending && <LoaderCircle className="size-3.5 animate-spin text-muted" aria-label="Salvando" />}
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-earned">
              <Check className="size-3.5" /> Salvo
            </span>
          )}
        </span>
        {props.maxLength && (
          <span className={cn("nums text-xs font-normal", value.length > props.maxLength * 0.9 ? "text-fail" : "text-muted")}>
            {value.length}/{props.maxLength}
          </span>
        )}
      </span>
      <span className="relative block">
        {props.prefix && (
          <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-sm text-muted">{props.prefix}</span>
        )}
        {props.multiline ? <Textarea rows={props.rows ?? 3} {...shared} /> : <Input {...shared} />}
      </span>
      {error || patch.error ? (
        <span role="alert" className="mt-1 block text-sm text-fail">
          {error ?? (patch.error as Error).message}
        </span>
      ) : (
        props.hint && <span className="mt-1 block text-sm text-muted">{props.hint}</span>
      )}
    </label>
  );
}

/** A text field for one piece of a platform's copy. */
function ContentField(props: {
  draft: Draft;
  section: string;
  name: string;
  label: string;
  initial: string;
  max: number;
  multiline?: boolean;
  rows?: number;
  hint?: string;
}) {
  return (
    <AutoField
      label={props.label}
      draftId={props.draft.id}
      initial={props.initial}
      maxLength={props.max}
      multiline={props.multiline}
      rows={props.rows}
      hint={props.hint}
      toPatch={(v) => {
        const r = required(props.max).safeParse(v);
        return r.success ? { content: { [props.section]: { [props.name]: r.data } } } : r.error.issues[0].message;
      }}
    />
  );
}

function TagsField({ draft, section, initial, max }: { draft: Draft; section: string; initial: string[]; max: number }) {
  return (
    <AutoField
      label="Hashtags"
      draftId={draft.id}
      initial={initial.join(" ")}
      prefix={<Hash className="size-4" />}
      hint={`Separe por espaço. O ideal aqui é até ${max}.`}
      toPatch={(v) => {
        const tags = toTags(v);
        return tags.length ? { content: { [section]: { hashtags: tags } } } : "Coloque pelo menos uma hashtag.";
      }}
    />
  );
}

const BIO_CHANNELS: LinkChannel[] = ["instagram", "video"]; // platforms whose bio points to the link page

/** Copying a platform's text makes its tracked link (or uses the draft's own) and swaps it in for
 * "[cole o link]". For Instagram and video it also puts the item on the link-in-bio page. */
function useLinkedCopy(draft: Draft, channel?: LinkChannel) {
  const copyLink = useCopyLink();
  return (text: string) =>
    channel
      ? async () => {
          const { link, sub_id } = await copyLink.mutateAsync({ id: draft.id, channel });
          return {
            text: text.replaceAll(LINK_PLACEHOLDER, link),
            note: [
              sub_id ? `Link rastreado ${sub_id}: as vendas aparecem em Resultados.` : "Com o seu link.",
              BIO_CHANNELS.includes(channel) && "O achado já está na página de links.",
            ]
              .filter(Boolean)
              .join(" "),
          };
        }
      : undefined;
}

/** One finished text for a platform: what you paste, with a copy button. */
function Final(props: { draft: Draft; channel?: LinkChannel; name: string; text?: string; reminder?: string }) {
  const resolver = useLinkedCopy(props.draft, props.channel);
  const { name, text, reminder } = props;
  return (
    <div className="rounded-lg bg-bg ring-1 ring-line">
      <div className="flex items-center justify-between gap-3 border-b border-line py-1 pl-3 pr-1">
        <h4 className="text-sm font-semibold">{name}</h4>
        {text && <CopyButton text={text} resolve={resolver(text)} />}
      </div>
      <p className="whitespace-pre-wrap break-words px-3 py-2.5 text-sm leading-relaxed">{text ?? "…"}</p>
      {reminder && <p className="border-t border-line px-3 py-2 text-xs text-muted">{reminder}</p>}
    </div>
  );
}

function PreviewHeading({ children }: { children: ReactNode }) {
  return <h3 className="mb-3 mt-6 border-t border-line pt-5 font-display text-base font-semibold">{children}</h3>;
}

type CopyTab = "message" | "pinterest" | "social" | "video";

function Regenerate({ draft }: { draft: Draft }) {
  const [selected, setSelected] = useState<Pool>("free");
  const regen = useRegenerate();
  const { data: status } = useLlmStatus();
  // Free models are off by default: then there is nothing to choose and paid writes the copy.
  const freeEnabled = status?.free.enabled ?? false;
  const freeAvailable = status?.free.available ?? true;
  const pool = freeEnabled ? regenPool(selected, freeAvailable) : "paid";
  const run = () =>
    regen.mutate(
      { id: draft.id, pool },
      {
        onSuccess: (d) => toast.success(d.meta?.model ? `Texto novo escrito por ${d.meta.model}` : "Texto novo pronto"),
        onError: (e) => toast.error(e.message),
      },
    );
  return (
    <div className="flex items-center gap-2">
      {freeEnabled && (
        <Segmented
          size="sm"
          label="Modelo"
          value={pool}
          onChange={setSelected}
          options={[
            {
              value: "free",
              label: "Grátis",
              disabled: !freeAvailable,
              title: !freeAvailable
                ? `Nenhum modelo grátis disponível${status?.free.available_at ? ` até ${formatDateSP(status.free.available_at).split(" ")[1]}` : ""}`
                : undefined,
            },
            { value: "paid", label: "Pago" },
          ]}
        />
      )}
      <Tooltip content="Substitui o texto de todas as abas, inclusive suas edições.">
        <Button size="sm" variant="quiet" onClick={run} disabled={regen.isPending}>
          <RefreshCw className={cn(regen.isPending && "animate-spin")} />
          {regen.isPending ? "Escrevendo…" : draft.has_content ? "Gerar de novo" : "Gerar texto"}
        </Button>
      </Tooltip>
    </div>
  );
}

function CopyPanel({ draft, editable }: { draft: Draft; editable: boolean }) {
  const [tab, setTab] = useState<CopyTab>("message");
  const { data: texts } = useDraftTexts(draft.id, true);
  const c = draft.content;
  const t: Partial<DraftTexts> = texts ?? {};
  return (
    <Tabs value={tab} onValueChange={(v) => setTab(v as CopyTab)} className="min-w-0">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <TabsList aria-label="Textos por plataforma" className="no-scrollbar overflow-x-auto">
          <TabsTrigger value="message">
            <MessageCircle /> Mensagem
          </TabsTrigger>
          <TabsTrigger value="pinterest">
            <Pin /> Pinterest
          </TabsTrigger>
          <TabsTrigger value="social">
            <ImageIcon /> Social
          </TabsTrigger>
          <TabsTrigger value="video">
            <Film /> Vídeo
          </TabsTrigger>
        </TabsList>
        {editable && <Regenerate draft={draft} />}
      </div>

      <TabsContent value="message">
        {editable && (
          <div className="grid gap-4">
            <ContentField draft={draft} section="message" name="kicker" label="Chamada" initial={c.message.kicker ?? ""} max={40} hint="Primeira linha, em maiúsculas: ACHADO PRA COZINHA!" />
            <AutoField
              label="Título"
              draftId={draft.id}
              initial={draft.headline ?? ""}
              maxLength={120}
              toPatch={(v) => {
                const r = required(120).safeParse(v);
                return r.success ? { headline: r.data } : r.error.issues[0].message;
              }}
            />
            <AutoField
              label="Texto"
              draftId={draft.id}
              initial={draft.text}
              multiline
              maxLength={600}
              toPatch={(v) => {
                const r = required(600).safeParse(v);
                return r.success ? { text: r.data } : r.error.issues[0].message;
              }}
              hint="O preço, o link e o #publi entram sempre, automaticamente."
            />
          </div>
        )}
        <PreviewHeading>Como fica</PreviewHeading>
        <div className="grid gap-4 lg:grid-cols-2">
          <Final draft={draft} channel="telegram" name="Telegram" text={t.telegram_text} />
          <Final draft={draft} channel="whatsapp" name="WhatsApp" text={t.whatsapp} />
        </div>
      </TabsContent>

      <TabsContent value="pinterest">
        {editable && (
          <div className="grid gap-4">
            <ContentField draft={draft} section="pinterest" name="title" label="Título do pin" initial={c.pinterest.title} max={100} hint="Comece pelo que a pessoa buscaria." />
            <ContentField draft={draft} section="pinterest" name="description" label="Descrição" initial={c.pinterest.description} max={400} multiline rows={4} />
            <TagsField draft={draft} section="pinterest" initial={c.pinterest.hashtags} max={5} />
          </div>
        )}
        <PreviewHeading>Como fica</PreviewHeading>
        <div className="grid gap-4">
          <Final draft={draft} name="Título" text={t.pinterest_title} />
          <Final draft={draft} name="Descrição" text={t.pinterest_description} />
          <Final draft={draft} channel="pinterest" name="Link do pin" text={t.link} />
        </div>
      </TabsContent>

      <TabsContent value="social">
        {editable && (
          <div className="grid gap-4">
            <ContentField
              draft={draft}
              section="social"
              name="caption"
              label="Legenda"
              initial={c.social.caption}
              max={500}
              multiline
              rows={5}
              hint="A primeira frase aparece antes do “mais”; o #publi entra logo depois dela."
            />
            <TagsField draft={draft} section="social" initial={c.social.hashtags} max={8} />
          </div>
        )}
        <PreviewHeading>Como fica</PreviewHeading>
        <div className="grid gap-4 lg:grid-cols-2">
          <Final draft={draft} channel="instagram" name="Instagram" text={t.instagram} reminder={t.labels?.instagram} />
          <Final draft={draft} channel="facebook" name="Facebook" text={t.facebook} reminder={t.labels?.facebook} />
          <Final draft={draft} channel="instagram" name="Link do Instagram (bio ou story)" text={t.link} />
        </div>
      </TabsContent>

      <TabsContent value="video">
        {editable && (
          <div className="grid gap-4">
            <ContentField draft={draft} section="video" name="on_screen_hook" label="Texto na tela" initial={c.video.on_screen_hook} max={50} hint="Os 2 primeiros segundos do vídeo." />
            <ContentField draft={draft} section="video" name="caption" label="Legenda" initial={c.video.caption} max={220} multiline />
            <ContentField draft={draft} section="video" name="shorts_title" label="Título do YouTube Shorts" initial={c.video.shorts_title} max={80} />
            <TagsField draft={draft} section="video" initial={c.video.hashtags} max={5} />
          </div>
        )}
        <PreviewHeading>Como fica</PreviewHeading>
        <div className="grid gap-4">
          <Final draft={draft} name="Texto na tela" text={t.video_hook} />
          <Final draft={draft} channel="video" name="Legenda (TikTok, Reels, Shorts, Kwai)" text={t.video_caption} reminder={t.labels?.video} />
          <Final draft={draft} name="Título do Shorts" text={t.shorts_title} />
          <Final draft={draft} channel="video" name="Link do vídeo (perfil ou comentário fixado)" text={t.link} />
        </div>
      </TabsContent>
    </Tabs>
  );
}

function MediaPanel({ draft, editable }: { draft: Draft; editable: boolean }) {
  const priceText = draft.price_override === null ? "" : formatBRL(draft.price_override).replace("R$ ", "");
  return (
    <div className="space-y-5">
      <DraftMediaPanel draft={draft} editable={editable} />
      {editable && (
        <div className="grid gap-4">
          <AutoField
            label="Preço"
            draftId={draft.id}
            prefix="R$"
            initial={priceText}
            placeholder={formatBRL(draft.price).replace("R$ ", "")}
            toPatch={(v) => {
              const price = parsePrice(v);
              if (price === null) return "Use um valor como 29,90.";
              return { price_override: price ?? null };
            }}
            hint="Vazio usa o preço da loja. Vale para todas as plataformas."
          />
          <AutoField
            label="Link"
            draftId={draft.id}
            initial={draft.link_override ?? ""}
            placeholder="Link rastreado automático"
            toPatch={(v) => {
              if (!v.trim()) return { link_override: null };
              return isHttpsUrl(v.trim()) ? { link_override: v.trim() } : "O link precisa começar com https://";
            }}
            hint={
              draft.link_override
                ? "Este link vai em todas as plataformas. Ele não é rastreado: as vendas por ele não aparecem em Resultados."
                : "Vazio: cada plataforma ganha seu próprio link de afiliado rastreado quando o post sai (o bot publica ou você copia o texto), e as vendas aparecem em Resultados."
            }
          />
        </div>
      )}
    </div>
  );
}

/** What happened to the draft, in its own words for each status tab. */
function StatusLine({ draft }: { draft: Draft }) {
  const line = "inline-flex items-center gap-1 font-semibold [&_svg]:size-3.5";
  switch (draft.status) {
    case "approved":
      return draft.scheduled_for ? (
        <span className={cn(line, "text-primary-text")}>
          <CalendarClock /> Sai em {formatDateSP(draft.scheduled_for)}
        </span>
      ) : null;
    case "published":
      return (
        <span className={cn(line, "text-earned")}>
          <Send /> {draft.published_at ? `Publicado em ${formatDateSP(draft.published_at)}` : "Publicado"}
        </span>
      );
    case "failed":
      return (
        <span className={cn(line, "text-fail")}>
          <TriangleAlert />
          Não publicou{draft.scheduled_for ? ` (era para sair em ${formatDateSP(draft.scheduled_for)})` : ""}. Corrija e aprove de novo.
        </span>
      );
    case "rejected":
      return (
        <span className={cn(line, "text-muted")}>
          <X /> Rejeitado
        </span>
      );
    case "expired":
      return (
        <span className={cn(line, "text-muted")}>
          <Clock /> Expirou sem ser publicado
        </span>
      );
    default:
      return null;
  }
}

function DraftCard({ draft }: { draft: Draft }) {
  const [when, setWhen] = useState("");
  const approve = useApproveDraft();
  const reject = useRejectDraft();
  const editable = draft.status === "pending" || draft.status === "approved" || draft.status === "failed";
  const writing = writingCopy(draft); // the list polls while this is true, so it clears itself
  const approveLabel = draft.status === "approved" ? "Reagendar" : draft.status === "failed" ? "Aprovar de novo" : "Aprovar";

  const doApprove = (scheduledFor?: string) =>
    approve.mutate(
      { id: draft.id, scheduledFor },
      {
        onSuccess: (d) =>
          toast.success(d.scheduled_for ? `Agendado para ${formatDateSP(d.scheduled_for)}` : "Aprovado", {
            description: draft.product_title.slice(0, 70),
          }),
        onError: (e) => toast.error(e.message),
      },
    );
  const doReject = () =>
    reject.mutate(draft.id, {
      onSuccess: () => toast("Rascunho rejeitado", { description: draft.product_title.slice(0, 70), icon: <Undo2 className="size-4" /> }),
      onError: (e) => toast.error(e.message),
    });

  return (
    <article className="overflow-hidden rounded-2xl bg-surface ring-1 ring-line">
      <header className="flex flex-wrap items-start justify-between gap-4 px-5 pt-5 md:px-6">
        <div className="min-w-0 basis-full sm:basis-0 sm:flex-1">
          <h2 className="font-display text-xl font-semibold leading-snug">
            <a href={draft.product_url} target="_blank" rel="noreferrer" className="group inline-flex items-start gap-1.5 hover:text-primary-text">
              <span className="line-clamp-2">{draft.product_title}</span>
              <ExternalLink className="mt-1.5 size-4 shrink-0 opacity-0 transition-opacity group-hover:opacity-100" />
            </a>
          </h2>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span>Criado em {formatDateSP(draft.created_at)}</span>
            <StatusLine draft={draft} />
            {writing && (
              <span className="inline-flex items-center gap-1 font-semibold text-primary-text">
                <LoaderCircle className="size-3.5 animate-spin" /> Escrevendo o texto com IA…
              </span>
            )}
            {!writing && !draft.has_content && (
              <span className="inline-flex items-center gap-1">
                <Sparkles className="size-3.5" /> Texto padrão: a IA ainda não escreveu. Use Gerar texto.
              </span>
            )}
            {draft.meta && (
              <span className="inline-flex items-center gap-1">
                <Sparkles className="size-3.5" />
                {draft.meta.pool === "template"
                  ? "Texto padrão (nenhuma IA respondeu)"
                  : `${draft.meta.model} (${draft.meta.pool === "paid" && draft.ai_cost ? formatUSD(draft.ai_cost) : poolNames[draft.meta.pool]})`}
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-3">
          {editable && draft.status !== "approved" && (
            <Tooltip content="Aprova agora; vai para o próximo horário livre.">
              <Button variant="approve" onClick={() => doApprove()} disabled={approve.isPending || writing}>
                {approve.isPending ? <LoaderCircle className="animate-spin" /> : <Check />}
                {approveLabel}
              </Button>
            </Tooltip>
          )}
          <PriceTag value={draft.effective_price} size="text-3xl" hole="var(--surface)" />
        </div>
      </header>

      <div className="grid gap-6 px-5 py-5 md:grid-cols-[minmax(0,17rem)_1fr] md:gap-8 md:px-6">
        <MediaPanel draft={draft} editable={editable} />
        {writing ? (
          <div className="grid min-h-48 place-items-center rounded-xl bg-raised/50 p-6 text-center text-sm text-muted">
            <p>
              <LoaderCircle className="mx-auto mb-2 size-5 animate-spin text-primary-text" />
              A IA está escrevendo os textos deste post. Eles aparecem aqui sozinhos em instantes.
            </p>
          </div>
        ) : (
          <CopyPanel draft={draft} editable={editable} />
        )}
      </div>

      {editable && (
        <footer className="flex flex-wrap items-end justify-between gap-4 border-t border-line bg-raised/50 px-5 py-4 md:px-6">
          <p className="max-w-sm text-sm text-muted">
            {when ? "O post sai no horário escolhido (Brasília)." : "Sem horário, o post vai para o próximo horário livre."}
          </p>
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-sm">
              <span className="mb-1 block font-semibold">Horário de Brasília (opcional)</span>
              <input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} className={cn(fieldClass, "h-9 w-auto py-1")} />
            </label>
            <Button variant="primary" disabled={approve.isPending || writing} onClick={() => doApprove(when ? spLocalToISO(when) : undefined)}>
              <CalendarClock /> {when ? "Agendar" : approveLabel}
            </Button>
            <Button variant="danger" onClick={doReject} disabled={reject.isPending}>
              <X /> Rejeitar
            </Button>
          </div>
        </footer>
      )}
      <div className="px-5 pb-4 empty:hidden md:px-6">
        <ErrorNote error={approve.error ?? reject.error} />
      </div>
    </article>
  );
}

/** One tile on the queue shelf: enough to recognize the product and spot one still being written. */
function QueueTile({ draft, current, onSelect }: { draft: Draft; current: boolean; onSelect: () => void }) {
  const ref = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (current) ref.current?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [current]);
  return (
    <li className="shrink-0">
      <button
        ref={ref}
        type="button"
        onClick={onSelect}
        aria-current={current || undefined}
        className={cn(
          "flex w-60 items-center gap-3 rounded-xl p-2 pr-3 text-left ring-1 transition-colors",
          current ? "bg-selected ring-2 ring-primary" : "bg-surface ring-line hover:bg-raised",
        )}
      >
        {draft.image_url ? (
          <img src={draft.image_url} alt="" loading="lazy" draggable={false} className="size-12 shrink-0 rounded-lg object-cover" />
        ) : (
          <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-raised text-muted">
            <ImageIcon className="size-5" />
          </span>
        )}
        <span className="min-w-0">
          <span className="line-clamp-2 text-sm font-medium leading-snug">{draft.product_title}</span>
          <span className="nums mt-0.5 flex items-center gap-1.5 text-sm font-semibold text-muted">
            {formatBRL(draft.effective_price)}
            {writingCopy(draft) && <LoaderCircle className="size-3.5 animate-spin text-primary-text" aria-label="IA escrevendo" />}
          </span>
        </span>
      </button>
    </li>
  );
}

/** Lets a mouse drag the shelf sideways (touch already swipes). A drag past a few pixels isn't a click on a tile. */
function useDragScroll<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const start = useRef<{ x: number; left: number } | null>(null);
  const dragged = useRef(false);
  const stop = () => {
    start.current = null;
  };
  return {
    ref,
    onPointerDown: (e: React.PointerEvent<T>) => {
      if (e.pointerType !== "mouse" || e.button !== 0 || !ref.current) return;
      start.current = { x: e.clientX, left: ref.current.scrollLeft };
      dragged.current = false;
    },
    onPointerMove: (e: React.PointerEvent<T>) => {
      const s = start.current;
      if (!s || !ref.current) return;
      const dx = e.clientX - s.x;
      if (!dragged.current && Math.abs(dx) < 5) return;
      if (!dragged.current) ref.current.setPointerCapture(e.pointerId);
      dragged.current = true;
      ref.current.scrollLeft = s.left - dx;
    },
    onPointerUp: stop,
    onPointerCancel: stop,
    onClickCapture: (e: React.MouseEvent<T>) => {
      if (!dragged.current) return;
      dragged.current = false;
      e.preventDefault();
      e.stopPropagation();
    },
  };
}

/** The drafts of a tab as a shelf of tiles, one open below at full width. */
function DraftQueue({ drafts }: { drafts: Draft[] }) {
  const [chosen, setChosen] = useState<{ id: string; index: number } | null>(null);
  const index = queueIndex(drafts.map((d) => d.id), chosen);
  const open = (i: number) => setChosen({ id: drafts[i].id, index: i });
  const draft = drafts[index];
  const shelf = useDragScroll<HTMLOListElement>();
  return (
    <div className="space-y-5">
      {drafts.length > 1 && (
        <nav aria-label="Rascunhos desta lista" className="space-y-2">
          <div className="flex items-center justify-between gap-3">
            <p className="nums text-sm text-muted">
              Rascunho <strong className="text-ink">{index + 1}</strong> de {drafts.length}
            </p>
            <div className="flex gap-1">
              <Button size="sm" variant="ghost" onClick={() => open(index - 1)} disabled={index === 0} aria-label="Rascunho anterior">
                <ChevronLeft />
              </Button>
              <Button size="sm" variant="ghost" onClick={() => open(index + 1)} disabled={index === drafts.length - 1} aria-label="Próximo rascunho">
                <ChevronRight />
              </Button>
            </div>
          </div>
          <ol {...shelf} className="no-scrollbar -mx-1 flex cursor-grab gap-2 overflow-x-auto px-1 py-1 select-none active:cursor-grabbing">
            {drafts.map((d, i) => (
              <QueueTile key={d.id} draft={d} current={i === index} onSelect={() => open(i)} />
            ))}
          </ol>
        </nav>
      )}
      <DraftCard key={draft.id} draft={draft} />
    </div>
  );
}

export default function Drafts() {
  const [status, setStatus] = useState<DraftStatus>("pending");
  const { data, isLoading, error } = useDrafts(status);
  const { data: counts } = useDraftCounts();
  const qc = useQueryClient();
  const empty = emptyText[status];

  return (
    <>
      <PageHeader title="Rascunhos" intro="Nada é publicado sem sua aprovação. Revise o texto de cada plataforma, aprove e o post entra na fila." />
      <Tabs value={status} onValueChange={(v) => setStatus(v as DraftStatus)}>
        <LineTabsList aria-label="Situação" className="mb-6">
          {statuses.map((t) => (
            <LineTabsTrigger
              key={t.status}
              value={t.status}
              onPointerEnter={() => qc.prefetchQuery({ ...draftsQuery(t.status), staleTime: 10_000 })}
            >
              {t.label}
              {/* Every tab shows its count, in a badge sized for two digits, so switching tabs never
                  changes their widths. */}
              <span
                className={cn(
                  "nums min-w-[1.6rem] rounded-full px-1.5 text-center text-xs leading-5",
                  status === t.status ? "bg-primary/15 text-primary-text" : "bg-raised text-muted",
                  !counts && "invisible",
                )}
              >
                {counts?.[t.status] ?? 0}
              </span>
            </LineTabsTrigger>
          ))}
        </LineTabsList>
      </Tabs>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading rows={2} />
      ) : data.length === 0 ? (
        <Empty title={empty.title}>{empty.body}</Empty>
      ) : (
        <DraftQueue key={status} drafts={data} />
      )}
    </>
  );
}
