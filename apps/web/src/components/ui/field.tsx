import { type ComponentProps, type ReactNode, useId } from "react";

import { cn } from "@/lib/cn";

const control =
  "w-full min-h-11 rounded-control border border-field-line bg-surface px-3 text-body text-ink placeholder:text-muted aria-invalid:border-danger lg:min-h-9 lg:text-small";

interface Shared {
  label: string;
  error?: string;
  hint?: string;
  className?: string;
}

function Frame({ label, error, hint, className, children }: Shared & { children: (ids: ControlIds) => ReactNode }) {
  // region: tied
  const id = useId();
  const described = [error && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cn("grid grid-cols-[minmax(0,1fr)] content-start gap-1", className)}>
      <label htmlFor={id} className="text-small font-medium">
        {label}
      </label>
      {children({ id, "aria-describedby": described, "aria-invalid": error ? true : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="text-small text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="text-small text-danger">
          {error}
        </p>
      )}
    </div>
  );
  // endregion: tied
}

interface ControlIds {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": true | undefined;
}

export function TextField({ label, error, hint, className, ...props }: Shared & ComponentProps<"input">) {
  return (
    <Frame {...{ label, error, hint, className }}>{(ids) => <input className={control} {...ids} {...props} />}</Frame>
  );
}

export function TextArea({ label, error, hint, className, ...props }: Shared & ComponentProps<"textarea">) {
  return (
    <Frame {...{ label, error, hint, className }}>
      {(ids) => <textarea className={cn(control, "min-h-24 py-2")} {...ids} {...props} />}
    </Frame>
  );
}

export function SelectField({ label, error, hint, className, children, ...props }: Shared & ComponentProps<"select">) {
  return (
    <Frame {...{ label, error, hint, className }}>
      {(ids) => (
        <select className={control} {...ids} {...props}>
          {children}
        </select>
      )}
    </Frame>
  );
}
