import type { ReactNode } from "react";

export function Page({ title, actions, wide, children }: { title: string; actions?: ReactNode; wide?: boolean; children: ReactNode }) {
  return (
    <div className={`grid grid-cols-[minmax(0,1fr)] gap-5 px-4 py-4 md:px-6 md:py-6 ${wide ? "" : "max-w-3xl"}`}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-title font-semibold">{title}</h1>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </header>
      {children}
    </div>
  );
}

export function Section({ title, text, children }: { title: string; text?: string; children: ReactNode }) {
  return (
    <section className="grid gap-3 border-t border-line pt-5">
      <div>
        <h2 className="text-heading font-semibold">{title}</h2>
        {text && <p className="max-w-prose text-small text-muted">{text}</p>}
      </div>
      {children}
    </section>
  );
}
