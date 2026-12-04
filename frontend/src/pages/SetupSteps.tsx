import { BookOpen } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "../lib/utils";

/** Setup that has to happen in order: numbered, each step marked done once it is. */
export function SetupSteps({ steps }: { steps: { done?: boolean; children: ReactNode }[] }) {
  return (
    <ol className="space-y-4">
      {steps.map((step, i) => (
        <li key={i} className="flex gap-3">
          <span
            aria-hidden
            className={cn(
              "nums grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold",
              step.done ? "bg-earned/15 text-earned" : "bg-raised text-muted ring-1 ring-line",
            )}
          >
            {step.done ? "✓" : i + 1}
          </span>
          <div className="min-w-0 flex-1 space-y-2 pt-0.5 text-sm">{step.children}</div>
        </li>
      ))}
    </ol>
  );
}

/** A platform's own help page for a step the person does on that platform. */
export function HelpLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary-text underline-offset-4 hover:underline"
    >
      <BookOpen aria-hidden className="size-3.5 shrink-0" />
      {children}
    </a>
  );
}
