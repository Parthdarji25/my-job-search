"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { type ReactNode, useEffect, useState } from "react";

import { Toaster } from "@/components/ui/toaster";
import { ApiError, retryDelay, shouldRetry } from "@/lib/api";
import { reportCrash } from "@/lib/crash-report";

/** A session that ended goes to sign-in and comes back to the same page. Drafts stay in the browser. */
function onError(error: unknown) {
  reportCrash(error);
  if (error instanceof ApiError && error.code === "not_signed_in" && !location.pathname.startsWith("/sign-in")) {
    location.assign(`/sign-in?next=${encodeURIComponent(location.pathname + location.search)}`);
  }
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        queryCache: new QueryCache({ onError }),
        mutationCache: new MutationCache({ onError }),
        defaultOptions: { queries: { retry: shouldRetry, retryDelay, staleTime: 30_000, networkMode: "always" }, mutations: { networkMode: "always" } },
      }),
  );
  useEffect(() => {
    if (process.env.NODE_ENV === "production" && "serviceWorker" in navigator) {
      // The app works without it, for example in private windows that block it.
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
  }, []);
  return (
    <QueryClientProvider client={client}>
      {children}
      <Toaster />
    </QueryClientProvider>
  );
}
