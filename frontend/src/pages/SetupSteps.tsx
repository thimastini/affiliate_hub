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
