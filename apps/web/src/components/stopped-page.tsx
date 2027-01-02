"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";
import { reportCrash } from "@/lib/crash-report";

export interface Stopped {
  error: unknown;
  retry: () => void;
}

/** What a person sees when a page breaks, inside of the part that holds the page. We learn where it broke. */
export function StoppedPage({ error, retry }: Stopped) {
  useEffect(() => reportCrash(error), [error]);
  return (
    <div className="mx-auto max-w-lg px-4 py-16" role="alert">
      <EmptyState
        heading="h1"
        title="This page stopped working"
        text="Your saved data is safe. Try again, and reload the page if it keeps happening."
        action={
          <Button look="main" onClick={retry}>
            Try again
          </Button>
        }
      />
    </div>
  );
}
