import type { ReactNode } from "react";

export function TextPage({ title, intro, draft, children }: { title: string; intro: string; draft?: boolean; children: ReactNode }) {
  return (
    <article className="mx-auto grid max-w-2xl gap-6 px-4 py-8 md:px-6 md:py-12">
      <header className="grid gap-2">
        <h1 className="text-title font-semibold">{title}</h1>
        {draft && (
          <p role="note" className="border-l-2 border-field-line pl-3 text-small text-muted">
            Draft. The owner of this site has not reviewed it yet.
          </p>
        )}
        <p>{intro}</p>
      </header>
      {children}
    </article>
  );
}

export function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-2">
      <h2 className="text-heading font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export const Points = ({ items }: { items: string[] }) => (
  <ul className="grid list-disc gap-1 pl-5">
    {items.map((item) => (
      <li key={item}>{item}</li>
    ))}
  </ul>
);
