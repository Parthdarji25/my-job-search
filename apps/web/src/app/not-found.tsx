import type { Metadata } from "next";
import Link from "next/link";

import { buttonStyles } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <EmptyState
        heading="h1"
        title="This page does not exist"
        text="The link may be old, or the record may have been deleted."
        action={
          <div className="flex flex-wrap gap-2">
            <Link href="/home" className={buttonStyles({ look: "main" })}>
              Go home
            </Link>
            <Link href="/jobs" className={buttonStyles()}>
              See open jobs
            </Link>
          </div>
        }
      />
    </main>
  );
}
