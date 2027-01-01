import type { Metadata } from "next";
import { type ReactNode, Suspense } from "react";

import { JobBrowser } from "@/components/jobs/browser";

export const metadata: Metadata = { title: "Jobs for you" };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="[--side:4rem] [--top:0px]">
      <Suspense>
        <JobBrowser mode="feed" base="/matches">
          {children}
        </JobBrowser>
      </Suspense>
    </div>
  );
}
