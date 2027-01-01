import type { ReactNode } from "react";

import { Footer } from "@/components/footer";

/** Text pages, with a footer. The job search has none, because its columns fill the screen. */
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <>
      <main id="content" tabIndex={-1} className="flex-1 outline-none">
        {children}
      </main>
      <Footer />
    </>
  );
}
