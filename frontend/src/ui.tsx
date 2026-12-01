import type { ButtonHTMLAttributes, ReactNode } from "react";
import { splitBRL } from "./lib/format";

export function PriceTag({ value, size = "text-5xl" }: { value: number | string | null; size?: string }) {
  const { whole, cents } = splitBRL(value);
  return (
    <span className={`price-tag nums ${size}`} aria-label={`R$ ${whole},${cents}`}>
      <span className="currency" aria-hidden>
        R$
      </span>
      <span aria-hidden>{whole}</span>
      <span className="cents" aria-hidden>
        ,{cents}
      </span>
    </span>
  );
}

export function PageHeader({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="font-display text-3xl font-bold tracking-tight text-ink">{title}</h1>
        {intro && <p className="mt-1 text-muted">{intro}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  );
}

type Variant = "primary" | "quiet" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-ink text-white hover:bg-ink-soft",
  quiet: "bg-surface text-ink ring-1 ring-line hover:ring-ink/40",
  danger: "bg-surface text-fail ring-1 ring-line hover:ring-fail/50",
};

export function Button({
  variant = "quiet",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    />
  );
}

const statusStyles: Record<string, string> = {
  success: "text-earned",
  published: "text-earned",
  approved: "text-ink",
  running: "text-ink",
  pending: "text-muted",
  failed: "text-fail",
  skipped: "text-muted",
  rejected: "text-muted line-through",
  expired: "text-muted",
};
const statusLabels: Record<string, string> = {
  success: "Concluído",
  failed: "Falhou",
  skipped: "Ignorado (já rodando)",
  running: "Rodando",
  pending: "Aguardando",
  approved: "Aprovado",
  published: "Publicado",
  rejected: "Rejeitado",
  expired: "Expirado",
};

export function Status({ value }: { value: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm font-semibold ${statusStyles[value] ?? ""}`}>
      <span className="size-2 rounded-full bg-current" aria-hidden />
      {statusLabels[value] ?? value}
    </span>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line px-6 py-10 text-center">
      <p className="font-display text-lg font-semibold">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-muted">{children}</div>}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md bg-fail/10 px-3 py-2 text-sm text-fail">
      {error instanceof Error ? error.message : String(error)}
    </p>
  );
}

export function Loading() {
  return <p className="text-muted">Carregando…</p>;
}

export const th = "px-3 py-2 text-left text-sm font-semibold text-muted";
export const td = "px-3 py-2.5 align-top";
