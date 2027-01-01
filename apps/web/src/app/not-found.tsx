import type { Metadata } from "next";
import Link from "next/link";

import { buttonStyles } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <EmptyState
        title="This page does not exist"
        text="The link may be old, or the record may have been deleted."
        action={
          <Link href="/board" className={buttonStyles({ look: "main" })}>
            Go to your board
          </Link>
        }
      />
    </main>
  );
}
