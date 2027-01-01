import type { Metadata } from "next";
import { type ReactNode, Suspense } from "react";

import { JobBrowser } from "@/components/jobs/browser";

export const metadata: Metadata = {
  title: "Jobs",
  description: "Search open jobs from company career pages and job boards. No account needed.",
  alternates: { canonical: "/jobs" },
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <main id="content" tabIndex={-1} className="flex-1 outline-none [--side:0px] [--top:3.5rem]">
      <Suspense>
        <JobBrowser mode="public" base="/jobs">
          {children}
        </JobBrowser>
      </Suspense>
    </main>
  );
}
