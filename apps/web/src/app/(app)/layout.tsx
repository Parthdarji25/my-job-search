import type { ReactNode } from "react";

import { Shell } from "@/components/shell";

/** `panel` shows an application beside the page it was opened from. Loading its address directly shows a full page. */
export default function AppLayout({ children, panel }: { children: ReactNode; panel: ReactNode }) {
  return (
    <Shell>
      {children}
      {panel}
    </Shell>
  );
}
