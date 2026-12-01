import { useState } from "react";
import type { Draft, DraftStatus } from "../api/client";
import { useApproveDraft, useDraftPreview, useDrafts, useRejectDraft, useSaveDraftText } from "../api/hooks";
import { formatDateSP, spLocalToISO } from "../lib/format";
import { Button, Empty, ErrorNote, Loading, PageHeader, PriceTag } from "../ui";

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

/** The message exactly as the channel will show it (HTML is escaped by the server). */
function TelegramPreview({ draft }: { draft: Draft }) {
  const { data } = useDraftPreview(draft.id, draft.text);
  return (
    <figure className="w-full max-w-sm rounded-2xl rounded-bl-sm bg-telegram p-2 shadow-[0_1px_0_#c9d6e3]">
      {draft.image_url && (
        <img src={draft.image_url} alt="" loading="lazy" className="aspect-square w-full rounded-xl object-cover" />
      )}
      <figcaption
        className="whitespace-pre-wrap break-words px-2 pb-1 pt-2 text-[0.93rem] leading-snug [&_b]:font-bold"
        dangerouslySetInnerHTML={{ __html: data?.html ?? "" }}
      />
    </figure>
  );
}

function DraftRow({ draft }: { draft: Draft }) {
  const [text, setText] = useState(draft.text);
  const [when, setWhen] = useState("");
  const save = useSaveDraftText();
  const approve = useApproveDraft();
  const reject = useRejectDraft();
  const editable = draft.status === "pending" || draft.status === "approved" || draft.status === "failed";
  const dirty = text !== draft.text;

  return (
    <article className="grid gap-6 border-b border-line py-8 md:grid-cols-[minmax(0,22rem)_1fr]">
      <TelegramPreview draft={draft} />
      <div className="min-w-0 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h2 className="font-display text-xl font-semibold leading-snug">{draft.product_title}</h2>
          <PriceTag value={draft.price} size="text-3xl" />
        </div>
        <p className="text-sm text-muted">
          Criado em {formatDateSP(draft.created_at)}
          {draft.scheduled_for && <>. Publicação em {formatDateSP(draft.scheduled_for)}</>}.
        </p>
        {editable && (
          <>
            <label className="block">
              <span className="mb-1 block text-sm font-semibold">Texto do post</span>
              <textarea
                maxLength={600}
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={3}
                className="w-full rounded-md bg-surface px-3 py-2 ring-1 ring-line focus:ring-ink"
              />
              <span className="mt-1 block text-sm text-muted">
                O aviso de publicidade e o preço com data entram sempre, automaticamente.
              </span>
            </label>
            <div className="flex flex-wrap items-end gap-2">
              {dirty && (
                <Button onClick={() => save.mutate({ id: draft.id, text })} disabled={save.isPending}>
                  Salvar texto
                </Button>
              )}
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
                disabled={dirty || approve.isPending}
                title={dirty ? "Salve o texto antes de aprovar" : undefined}
                onClick={() =>
                  approve.mutate({ id: draft.id, scheduledFor: when ? spLocalToISO(when) : undefined })
                }
              >
                {draft.status === "approved" ? "Reagendar" : draft.status === "failed" ? "Aprovar de novo" : "Aprovar"}
              </Button>
              <Button variant="danger" onClick={() => reject.mutate(draft.id)} disabled={reject.isPending}>
                Rejeitar
              </Button>
            </div>
            {!when && draft.status === "pending" && (
              <p className="text-sm text-muted">Sem horário, o post vai para o próximo horário livre.</p>
            )}
            <ErrorNote error={save.error ?? approve.error ?? reject.error} />
          </>
        )}
      </div>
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
        data.map((d) => <DraftRow key={`${d.id}-${d.text}`} draft={d} />)
      )}
    </>
  );
}
