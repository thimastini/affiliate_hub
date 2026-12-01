import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

export const fieldClass =
  "w-full rounded-lg bg-surface px-3 py-2 text-ink ring-1 ring-line placeholder:text-muted/70 transition-shadow hover:ring-muted/60 focus:outline-none focus:ring-2 focus:ring-primary aria-invalid:ring-fail disabled:opacity-60";

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(fieldClass, "h-10", className)} {...props} />;
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(fieldClass, "min-h-20 resize-y leading-relaxed", className)} {...props} />;
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(fieldClass, "h-10 w-auto pr-8", className)} {...props} />;
}

/** Label above, then the control, then a hint or an error. */
export function Field(props: {
  label: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block", props.className)}>
      <span className="mb-1.5 flex items-baseline justify-between gap-2 text-sm font-semibold">
        <span>{props.label}</span>
        {props.aside && <span className="text-xs font-normal text-muted">{props.aside}</span>}
      </span>
      {props.children}
      {props.error ? (
        <span role="alert" className="mt-1 block text-sm text-fail">
          {props.error}
        </span>
      ) : (
        props.hint && <span className="mt-1 block text-sm text-muted">{props.hint}</span>
      )}
    </label>
  );
}
