import { CircleCheck, CircleDashed, ExternalLink, RefreshCw, Save } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { z } from "zod";
import type { BioSettings as Bio } from "../api/client";
import { useBioSettings, usePublishBio, useSaveBioSettings } from "../api/hooks";
import { Button } from "../components/ui/button";
import { Field, Input } from "../components/ui/field";
import { CopyButton, ErrorNote, Loading } from "../ui";

const https = z.union([z.literal(""), z.string().trim().startsWith("https://", "O link precisa começar com https://")]);
const schema = z.object({
  title: z.string().trim().min(1, "Dê um nome à página.").max(60),
  subtitle: z.string().trim().max(160),
  whatsapp_url: https,
  telegram_url: https,
  public_url: z.string().trim().startsWith("https://", "O endereço precisa começar com https://"),
  contact_email: z.union([z.literal(""), z.string().trim().email("Use um e-mail válido.")]),
  owner: z.string().trim().max(120),
});

const published = (p?: Record<string, number> | null) =>
  p ? `Página atualizada: ${p.instagram ?? 0} achados no Instagram e ${p.video ?? 0} nos vídeos.` : "";

/** Settings for the public link-in-bio page (written as static files; see docs/10-bio-page-security.md). */
export function BioSettings() {
  const { data, isLoading, error } = useBioSettings();
  const save = useSaveBioSettings();
  const publish = usePublishBio();
  const [form, setForm] = useState<Bio | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  useEffect(() => {
    if (data) setForm(data);
  }, [data]);
  if (error) return <ErrorNote error={error} />;
  if (isLoading || !form || !data) return <Loading rows={2} />;
  const set = (patch: Partial<Bio>) => setForm({ ...form, ...patch });
  const field = (key: keyof Bio) => ({
    value: String(form[key] ?? ""),
    "aria-invalid": Boolean(errors[key]),
    onChange: (e: { target: { value: string } }) => set({ [key]: e.target.value }),
  });
  const onSave = () => {
    const r = schema.safeParse(form);
    if (!r.success) {
      setErrors(Object.fromEntries(r.error.issues.map((i) => [String(i.path[0]), i.message])));
      return;
    }
    setErrors({});
    save.mutate(r.data, {
      onSuccess: (d) => toast.success("Página de links salva", { description: published(d.published) || undefined }),
      onError: (e) => toast.error(e.message),
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-bg px-4 py-3 ring-1 ring-line">
        <p className="flex items-center gap-2 text-sm">
          {data.enabled ? <CircleCheck className="size-4 text-earned" /> : <CircleDashed className="size-4 text-muted" />}
          {data.enabled ? (
            <span>
              Publicada em <strong>{data.public_url}</strong>
            </span>
          ) : (
            <span className="text-muted">Desligada neste servidor (falta a pasta BIO_DIR).</span>
          )}
        </p>
        <div className="flex items-center gap-1">
          <CopyButton text={data.public_url} label="Copiar endereço" />
          <Button size="sm" variant="ghost" asChild>
            <a href={data.public_url} target="_blank" rel="noreferrer">
              <ExternalLink /> Abrir
            </a>
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={!data.enabled || publish.isPending}
            onClick={() =>
              publish.mutate(undefined, {
                onSuccess: (d) => toast.success(published(d.published) || "Página atualizada"),
                onError: (e) => toast.error(e.message),
              })
            }
          >
            <RefreshCw className={publish.isPending ? "animate-spin" : undefined} /> Atualizar agora
          </Button>
        </div>
      </div>
      <p className="text-sm text-muted">
        Cole o endereço na bio do Instagram e do TikTok (a página dos vídeos fica em <code>/video/</code>). Cada achado entra lá
        quando você copia a legenda ou o link dele, com o nome do produto e os mais novos no topo.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Nome na página" error={errors.title}>
          <Input maxLength={60} {...field("title")} />
        </Field>
        <Field label="Endereço público" error={errors.public_url} hint="Mude quando tiver um domínio próprio.">
          <Input {...field("public_url")} />
        </Field>
        <Field label="Frase de apresentação" error={errors.subtitle} className="sm:col-span-2">
          <Input maxLength={160} {...field("subtitle")} />
        </Field>
        <Field label="Grupo no WhatsApp (opcional)" error={errors.whatsapp_url}>
          <Input placeholder="https://chat.whatsapp.com/…" {...field("whatsapp_url")} />
        </Field>
        <Field label="Canal no Telegram (opcional)" error={errors.telegram_url}>
          <Input placeholder="https://t.me/…" {...field("telegram_url")} />
        </Field>
        <Field
          label="Responsável pela página"
          error={errors.owner}
          hint="Quem mantém a página (pessoa ou empresa), citado na política de privacidade. Vazio: usa o nome da página."
        >
          <Input maxLength={120} placeholder="ex.: FID Game Studio" {...field("owner")} />
        </Field>
        <Field
          label="E-mail de contato (opcional)"
          error={errors.contact_email}
          hint="Aparece na política de privacidade (/privacidade/). Vazio: indica as suas redes."
        >
          <Input type="email" placeholder="contato@…" {...field("contact_email")} />
        </Field>
      </div>
      <Button variant="primary" onClick={onSave} disabled={save.isPending}>
        <Save /> Salvar página de links
      </Button>
      <ErrorNote error={save.error} />
    </div>
  );
}
