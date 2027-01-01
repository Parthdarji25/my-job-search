"use client";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto max-w-lg px-4 py-16" role="alert">
      <EmptyState
        title="This page stopped working"
        text="Your saved data is safe. Try again, and reload the page if it keeps happening."
        action={
          <Button look="main" onClick={reset}>
            Try again
          </Button>
        }
      />
    </main>
  );
}
