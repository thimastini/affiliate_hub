import { Check, Copy, Inbox, TriangleAlert } from "lucide-react";
import { type ReactNode, useState } from "react";
import { toast } from "sonner";
import { Button } from "./components/ui/button";
import { splitBRL } from "./lib/format";
import { cn } from "./lib/utils";

export { Button } from "./components/ui/button";

/** `hole` is the color behind the tag, so its punched hole looks see-through. */
export function PriceTag({ value, size = "text-5xl", hole }: { value: number | string | null; size?: string; hole?: string }) {
  const { whole, cents } = splitBRL(value);
  return (
    <span
      className={`price-tag nums ${size}`}
      aria-label={`R$ ${whole},${cents}`}
      style={hole ? ({ "--hole-bg": hole } as React.CSSProperties) : undefined}
    >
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

/** The app's mark: the Grabby claw on its berry tile, the same file as the favicon (docs/brand). */
export function BrandMark({ className }: { className?: string }) {
  return <img src="/favicon.svg" alt="" className={cn("size-[1.6em] shrink-0", className)} />;
}

/** "grabby para afiliados", the hub's face of the brand, in the current text colour. Custom lettering: drawn from the file, never typed. */
export function Wordmark({ className }: { className?: string }) {
  return <span role="img" aria-label="Grabby para afiliados" className={cn("wordmark", className)} />;
}

const widths = { wide: "max-w-[140rem]", medium: "max-w-[100rem]", narrow: "max-w-6xl" };

/** A page's width: wide for lists and the review desk, medium for settings panels, narrow for a single column. */
export function Page({ width = "wide", children }: { width?: keyof typeof widths; children: ReactNode }) {
  return <div className={cn("mx-auto w-full", widths[width])}>{children}</div>;
}

export function PageHeader({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
        {intro && <p className="mt-1 text-muted">{intro}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-3">{children}</div>}
    </header>
  );
}

/** A job is filling this page right now. */
export function RunningNote({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="mb-5 flex items-center gap-2.5 rounded-lg border border-line bg-raised px-4 py-2.5 text-sm text-muted">
      <span className="size-2 shrink-0 animate-pulse rounded-full bg-primary motion-reduce:animate-none" aria-hidden />
      {children}
    </p>
  );
}

const statusStyles: Record<string, string> = {
  success: "bg-earned/15 text-earned",
  published: "bg-earned/15 text-earned",
  approved: "bg-primary/15 text-primary-text",
  running: "bg-primary/15 text-primary-text",
  pending: "bg-raised text-muted",
  failed: "bg-fail/15 text-fail",
  skipped: "bg-raised text-muted",
  rejected: "bg-raised text-muted line-through",
  expired: "bg-raised text-muted",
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
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold",
        statusStyles[value] ?? "bg-raised text-muted",
      )}
    >
      <span className={cn("size-1.5 rounded-full bg-current", value === "running" && "animate-pulse")} aria-hidden />
      {statusLabels[value] ?? value}
    </span>
  );
}

export function Empty({ title, children, icon }: { title: string; children?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-line px-6 py-12 text-center">
      <span className="mb-3 grid size-11 place-items-center rounded-full bg-raised text-muted [&_svg]:size-5">
        {icon ?? <Inbox />}
      </span>
      <p className="font-display text-lg font-semibold">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-muted">{children}</div>}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="flex items-start gap-2 rounded-lg bg-fail/10 px-3 py-2 text-sm text-fail">
      <TriangleAlert className="mt-0.5 size-4 shrink-0" />
      {error instanceof Error ? error.message : String(error)}
    </p>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton", className)} aria-hidden />;
}

export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="delayed-show space-y-3" role="status" aria-label="Carregando">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-14" />
      ))}
    </div>
  );
}

/** Starts the clipboard write inside the click, so browsers that need a fresh click (Safari) still allow it
 * while the text is being fetched. */
async function writeClipboard(get: () => Promise<{ text: string; note?: string }>) {
  const pending = get();
  if (typeof ClipboardItem !== "undefined" && navigator.clipboard.write) {
    const blob = pending.then((o) => new Blob([o.text], { type: "text/plain" }));
    await navigator.clipboard.write([new ClipboardItem({ "text/plain": blob })]);
    return pending;
  }
  const out = await pending;
  await navigator.clipboard.writeText(out.text);
  return out;
}

/** Copies `text`, or what `resolve` returns (e.g. the text with its real link swapped in). */
export function CopyButton({
  text,
  resolve,
  label = "Copiar",
}: {
  text: string;
  resolve?: () => Promise<{ text: string; note?: string }>;
  label?: string;
}) {
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  return (
    <Button
      size="sm"
      variant="ghost"
      disabled={state === "busy"}
      onClick={async () => {
        setState("busy");
        try {
          const out = await writeClipboard(resolve ?? (async () => ({ text })));
          toast.success("Copiado", out.note ? { description: out.note } : undefined);
          setState("done");
          setTimeout(() => setState("idle"), 1500);
        } catch (e) {
          toast.error(`Não copiou: ${e instanceof Error ? e.message : String(e)}`);
          setState("idle");
        }
      }}
    >
      {state === "done" ? <Check /> : <Copy />}
      {state === "done" ? "Copiado" : state === "busy" ? "Gerando link…" : label}
    </Button>
  );
}

/** A quiet panel: the one container style for grouped content. */
export function Panel({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn("rounded-xl bg-surface ring-1 ring-line", className)}>{children}</div>;
}

export const th = "px-3 py-2.5 text-left text-xs font-semibold text-muted";
export const td = "px-3 py-3 align-middle";
export const tableHead = "sticky top-0 z-10 border-b border-line bg-surface";
