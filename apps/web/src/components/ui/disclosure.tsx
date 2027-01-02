import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

/** Text that opens on demand. The arrow says so, the same way everywhere. */
export function Disclosure({ label, open, className = "", children }: { label: ReactNode; open?: boolean; className?: string; children: ReactNode }) {
  return (
    <details open={open} className={`group ${className}`}>
      <summary className="flex cursor-pointer list-none gap-1.5 py-3 font-medium lg:py-1.5 [&::-webkit-details-marker]:hidden">
        <ChevronRight aria-hidden className="mt-[calc((1lh-1rem)/2)] size-4 shrink-0 text-muted group-open:rotate-90" />
        <span className="min-w-0">{label}</span>
      </summary>
      {children}
    </details>
  );
}
