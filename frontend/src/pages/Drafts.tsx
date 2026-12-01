import { useEffect, useRef, useState } from "react";
import type { Draft, DraftStatus } from "../api/client";
import {
  type DraftPatch,
  useApproveDraft,
  useDraftPreview,
  useLlmStatus,
  useDraftTexts,
  useDrafts,
  usePatchDraft,
  useRegenerate,
  useRejectDraft,
} from "../api/hooks";
import { isHttpsUrl, parsePrice } from "../lib/copy";
import { type Pool, regenPool } from "../lib/pool";
import { formatBRL, formatDateSP, spLocalToISO } from "../lib/format";
import { Button, Empty, ErrorNote, FolderTabs, Loading, PageHeader, PriceTag } from "../ui";

const tabs: { status: DraftStatus; label: string }[] = [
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

/** The Telegram message exactly as it will go out (HTML is built and escaped by the server). */
function TelegramPreview({ draft }: { draft: Draft }) {
  const version = [draft.headline, draft.text, draft.price_override, draft.link_override].join("|");
  const { data } = useDraftPreview(draft.id, version);
  return (
    <div
      className="whitespace-pre-wrap break-words rounded-2xl rounded-bl-sm bg-telegram px-3 py-2.5 text-[0.93rem] leading-snug shadow-[0_1px_0_#c9d6e3] [&_b]:font-bold"
      dangerouslySetInnerHTML={{ __html: data?.html ?? "" }}
    />
  );
}

const inputClass = "w-full rounded-md bg-surface px-3 py-2 ring-1 ring-line focus:ring-ink";

/** A field that saves itself when you leave it; validation happens before anything is sent. */
function AutoField(props: {
  label: string;
  hint?: string;
  initial: string;
  multiline?: boolean;
  maxLength?: number;
  placeholder?: string;
  prefix?: string;
  toPatch: (value: string) => DraftPatch | string; // a string is a validation message
  draftId: number;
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
    patch.mutate({ id: props.draftId, patch: result });
  };
  const shared = {
    ref,
    value,
    maxLength: props.maxLength,
    placeholder: props.placeholder,
    onChange: (e: { target: { value: string } }) => setValue(e.target.value),
    onBlur: commit,
    "aria-invalid": Boolean(error),
    className: `${inputClass} ${props.prefix ? "pl-9" : ""}`,
  };
  return (
    <label className="block">
      <span className="mb-1 flex items-baseline gap-2 text-sm font-semibold">
        {props.label}
        {patch.isPending && <span className="font-normal text-muted">Salvando…</span>}
        {patch.isSuccess && value === props.initial && <span className="font-normal text-earned">Salvo</span>}
      </span>
      <span className="relative block">
        {props.prefix && <span className="pointer-events-none absolute left-3 top-2 text-muted">{props.prefix}</span>}
        {props.multiline ? <textarea rows={3} {...shared} /> : <input {...shared} />}
      </span>
      {(error || patch.error) && (
        <span role="alert" className="mt-1 block text-sm text-fail">
          {error ?? (patch.error as Error).message}
        </span>
      )}
      {props.hint && !error && <span className="mt-1 block text-sm text-muted">{props.hint}</span>}
    </label>
  );
}

function Regenerate({ draft }: { draft: Draft }) {
  const [selected, setSelected] = useState<Pool>("free");
  const regen = useRegenerate();
  const { data: status } = useLlmStatus();
  // Free models are off by default: then there is nothing to choose and paid writes the copy.
  const freeEnabled = status?.free.enabled ?? false;
  const freeAvailable = status?.free.available ?? true;
  const pool = freeEnabled ? regenPool(selected, freeAvailable) : "paid";
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        {freeEnabled && (
          <div role="radiogroup" aria-label="Modelo" className="inline-flex rounded-md bg-surface p-0.5 ring-1 ring-line">
            {(["free", "paid"] as const).map((p) => {
              const disabled = p === "free" && !freeAvailable;
              return (
                <button
                  key={p}
                  type="button"
                  role="radio"
                  aria-checked={pool === p}
                  disabled={disabled}
                  title={disabled ? "Nenhum modelo grátis disponível agora" : undefined}
                  onClick={() => setSelected(p)}
                  className={`rounded px-3 py-1 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-40 ${
                    pool === p ? "bg-ink text-white" : "text-muted hover:text-ink"
                  }`}
                >
                  {p === "free" ? "Grátis" : "Pago"}
                </button>
              );
            })}
          </div>
        )}
        <Button onClick={() => regen.mutate({ id: draft.id, pool })} disabled={regen.isPending}>
          {regen.isPending ? "Escrevendo…" : draft.has_content ? "Gerar de novo" : "Gerar texto"}
        </Button>
      </div>
      {freeEnabled && !freeAvailable && (
        <p className="text-sm font-semibold text-ink">
          Modelos grátis indisponíveis
          {status?.free.available_at ? ` até ${formatDateSP(status.free.available_at).split(" ")[1]}` : ""}. Usando Pago por
          enquanto; volta ao Grátis sozinho.
        </p>
      )}
      <p className="text-sm text-muted">
        {draft.meta
          ? draft.meta.pool === "template"
            ? "Texto padrão: nenhum modelo de IA respondeu."
            : `Escrito por ${draft.meta.model} (${poolNames[draft.meta.pool]}).`
          : "Ainda sem texto de IA."}{" "}
        Gerar de novo substitui o título e o texto.
      </p>
      <ErrorNote error={regen.error} />
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
    >
      {copied ? "Copiado" : "Copiar"}
    </Button>
  );
}

/** One piece of copy for a platform: name, copy button, the text, and that platform's own label reminder. */
function CopyBlock({ name, text, reminder }: { name: string; text: string; reminder?: string }) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold">{name}</h3>
        <CopyButton text={text} />
      </div>
      <p className="whitespace-pre-wrap rounded-md bg-paper px-3 py-2 text-sm">{text}</p>
      {reminder && <p className="text-sm text-muted">{reminder}</p>}
    </div>
  );
}

type MediaTab = "images" | "videos";
type CopyTab = "message" | "pinterest" | "social" | "video";

function MediaPanel({ draft }: { draft: Draft }) {
  const [tab, setTab] = useState<MediaTab>("images");
  return (
    <FolderTabs
      label="Mídia do produto"
      idPrefix={`media-${draft.id}`}
      tabs={[
        { id: "images", label: "Imagens" },
        { id: "videos", label: "Vídeos" },
      ]}
      value={tab}
      onChange={setTab}
    >
      {tab === "images" ? (
        draft.image_url ? (
          <img src={draft.image_url} alt={draft.product_title} loading="lazy" className="aspect-square w-full rounded-md object-cover" />
        ) : (
          <p className="text-sm text-muted">Este produto não tem imagem.</p>
        )
      ) : (
        <div className="flex aspect-square items-center justify-center rounded-md bg-paper p-6 text-center text-sm text-muted">
          Ainda não temos vídeo deste produto. Os vídeos que você gravar vão aparecer aqui.
        </div>
      )}
    </FolderTabs>
  );
}

function MessageTab({ draft, editable }: { draft: Draft; editable: boolean }) {
  const { data } = useDraftTexts(draft.id, true);
  const priceText = draft.price_override === null ? "" : formatBRL(draft.price_override).replace("R$ ", "");
  return (
    <div className="space-y-4">
      <TelegramPreview draft={draft} />
      {editable && (
        <div className="grid gap-4">
          <AutoField
            label="Título"
            draftId={draft.id}
            initial={draft.headline ?? ""}
            maxLength={120}
            toPatch={(v) => (v.trim() ? { headline: v } : "O título não pode ficar vazio.")}
          />
          <AutoField
            label="Texto"
            draftId={draft.id}
            initial={draft.text}
            multiline
            maxLength={600}
            toPatch={(v) => (v.trim() ? { text: v } : "O texto não pode ficar vazio.")}
            hint="O preço, o link e o #publi entram sempre, automaticamente."
          />
          <div className="grid gap-4 sm:grid-cols-[10rem_1fr]">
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
              hint="Vazio usa o preço da loja."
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
                  ? "Link seu: as vendas deste post não aparecem em Resultados."
                  : "Vazio cria um link rastreado na hora de publicar."
              }
            />
          </div>
        </div>
      )}
      {data && <CopyBlock name="WhatsApp" text={data.whatsapp} />}
    </div>
  );
}

function CopyPanel({ draft, editable }: { draft: Draft; editable: boolean }) {
  const [tab, setTab] = useState<CopyTab>("message");
  const { data } = useDraftTexts(draft.id, tab !== "message");
  const loading = tab !== "message" && !data;
  return (
    <FolderTabs
      label="Textos por plataforma"
      idPrefix={`copy-${draft.id}`}
      tabs={[
        { id: "message", label: "Mensagem" },
        { id: "pinterest", label: "Pinterest" },
        { id: "social", label: "Social" },
        { id: "video", label: "Vídeo" },
      ]}
      value={tab}
      onChange={setTab}
    >
      {tab === "message" && <MessageTab draft={draft} editable={editable} />}
      {loading && <Loading />}
      {data && tab === "pinterest" && (
        <div className="space-y-5">
          <CopyBlock name="Título" text={data.pinterest_title} />
          <CopyBlock name="Descrição" text={data.pinterest_description} />
        </div>
      )}
      {data && tab === "social" && (
        <CopyBlock name="Legenda (Instagram e Facebook)" text={data.instagram} reminder={data.labels.instagram} />
      )}
      {data && tab === "video" && (
        <div className="space-y-5">
          <CopyBlock name="Texto na tela" text={data.video_hook} />
          <CopyBlock name="Legenda (TikTok, Reels, Shorts, Kwai)" text={data.video_caption} reminder={data.labels.video} />
          <CopyBlock name="Título do YouTube Shorts" text={data.shorts_title} />
        </div>
      )}
    </FolderTabs>
  );
}

function DraftRow({ draft }: { draft: Draft }) {
  const [when, setWhen] = useState("");
  const approve = useApproveDraft();
  const reject = useRejectDraft();
  const editable = draft.status === "pending" || draft.status === "approved" || draft.status === "failed";

  return (
    <article className="space-y-4 border-b border-line py-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-display text-xl font-semibold leading-snug">
            <a href={draft.product_url} target="_blank" rel="noreferrer" className="hover:underline">
              {draft.product_title}
            </a>
          </h2>
          <p className="text-sm text-muted">
            Criado em {formatDateSP(draft.created_at)}
            {draft.scheduled_for && <>. Publicação em {formatDateSP(draft.scheduled_for)}</>}.
          </p>
        </div>
        <PriceTag value={draft.effective_price} size="text-3xl" />
      </div>

      <div className="grid gap-5 md:grid-cols-[minmax(0,18rem)_1fr]">
        <MediaPanel draft={draft} />
        <CopyPanel draft={draft} editable={editable} />
      </div>

      {editable && (
        <div className="flex flex-wrap items-end justify-between gap-4">
          <Regenerate draft={draft} />
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-sm">
              <span className="mb-1 block font-semibold">Horário de Brasília (opcional)</span>
              <input
                type="datetime-local"
                value={when}
                onChange={(e) => setWhen(e.target.value)}
                className="rounded-md bg-surface px-2 py-1.5 ring-1 ring-line"
              />
            </label>
            <Button
              variant="primary"
              disabled={approve.isPending}
              onClick={() => approve.mutate({ id: draft.id, scheduledFor: when ? spLocalToISO(when) : undefined })}
            >
              {draft.status === "approved" ? "Reagendar" : draft.status === "failed" ? "Aprovar de novo" : "Aprovar"}
            </Button>
            <Button variant="danger" onClick={() => reject.mutate(draft.id)} disabled={reject.isPending}>
              Rejeitar
            </Button>
          </div>
        </div>
      )}
      {editable && !when && draft.status === "pending" && (
        <p className="text-right text-sm text-muted">Sem horário, o post vai para o próximo horário livre.</p>
      )}
      <ErrorNote error={approve.error ?? reject.error} />
    </article>
  );
}

export default function Drafts() {
  const [status, setStatus] = useState<DraftStatus>("pending");
  const { data, isLoading, error } = useDrafts(status);
  const empty = emptyText[status];

  return (
    <>
      <PageHeader
        title="Rascunhos"
        intro="Nada é publicado sem sua aprovação. Revise o texto, aprove e o post entra na fila."
      />
      <div role="tablist" aria-label="Situação" className="mb-2 flex flex-wrap gap-1 border-b border-line">
        {tabs.map((t) => (
          <button
            key={t.status}
            role="tab"
            type="button"
            aria-selected={status === t.status}
            onClick={() => setStatus(t.status)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-semibold ${
              status === t.status ? "border-ink text-ink" : "border-transparent text-muted hover:text-ink"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <ErrorNote error={error} />
      {isLoading || !data ? (
        <Loading />
      ) : data.length === 0 ? (
        <div className="mt-6">
          <Empty title={empty.title}>{empty.body}</Empty>
        </div>
      ) : (
        data.map((d) => (
          <DraftRow key={d.id} draft={d} />
        ))
      )}
    </>
  );
}
