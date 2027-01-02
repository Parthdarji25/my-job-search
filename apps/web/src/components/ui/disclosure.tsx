import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

/** Text that opens on demand. The arrow says so, the same way everywhere. */
export function Disclosure({ label, open, className = "", children }: { label: ReactNode; open?: boolean; className?: string; children: ReactNode }) {
  return (
    <details open={open} className={`group ${className}`}>
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 font-medium lg:min-h-8 [&::-webkit-details-marker]:hidden">
        <ChevronRight aria-hidden className="size-4 shrink-0 text-muted group-open:rotate-90" />
        <span className="min-w-0">{label}</span>
      </summary>
      {children}
    </details>
  );
}
