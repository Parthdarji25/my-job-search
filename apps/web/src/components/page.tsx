import type { ReactNode } from "react";

const SIZES = { form: "max-w-lg", page: "max-w-3xl", wide: "" };

// The height left above the phone's bar. The content takes the free space, so the last part is at the bottom.
const FILL = "min-h-[calc(100dvh-5rem-env(safe-area-inset-bottom))] grid-rows-[auto_1fr_auto] md:min-h-dvh";

interface Props {
  title: string;
  actions?: ReactNode;
  size?: keyof typeof SIZES;
  /** For two children: content, and a part that stays at the bottom of the screen, such as the field of a chat. */
  fill?: boolean;
  children: ReactNode;
}

/** One width per screen, so the title, controls and content share the same edges. */
export function Page({ title, actions, size = "page", fill, children }: Props) {
  return (
    <div className={`grid grid-cols-[minmax(0,1fr)] gap-5 px-4 py-4 md:px-6 md:py-6 ${SIZES[size]} ${fill ? FILL : ""}`}>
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
    <section className="grid content-start gap-3 border-t border-line pt-5">
      <div>
        <h2 className="text-heading font-semibold">{title}</h2>
        {text && <p className="max-w-prose text-small text-muted">{text}</p>}
      </div>
      {children}
    </section>
  );
}
