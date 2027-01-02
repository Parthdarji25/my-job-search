"use client";

import { type ReactNode, useEffect, useState } from "react";

import { ApiError } from "@/lib/api";

import { Button } from "./button";

interface StateProps {
  /** "h1" when nothing else is on the page. */
  heading?: "h1" | "h2";
}

export function EmptyState({ title, text, action, heading: Heading = "h2" }: StateProps & { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="grid max-w-prose justify-items-start gap-3 py-8">
      <Heading className="text-heading font-semibold">{title}</Heading>
      <p className="text-muted">{text}</p>
      {action}
    </div>
  );
}

const TITLES: Record<string, string> = { offline: "You are offline", waking: "The server did not wake up" };

export function ErrorState({ error, onRetry, heading }: StateProps & { error: unknown; onRetry: () => void }) {
  const known = error instanceof ApiError ? error : null;
  return (
    <div role="alert">
      <EmptyState
        heading={heading}
        title={TITLES[known?.code ?? ""] ?? "This did not load"}
        text={known?.message ?? "Something went wrong. Please try again."}
        action={<Button onClick={onRetry}>Try again</Button>}
      />
    </div>
  );
}

/** An answer takes this long only when the server sleeps or is very busy. */
const SLOW_SECONDS = 5;

/**
 * Says why nothing happens: the free server was asleep. Its host either refuses requests until it is awake, or holds
 * them back. One message is enough, so the one above the page hides the others.
 */
export function WakingNotice({ query }: { query: { isError: boolean; isFetching: boolean; failureReason: unknown } }) {
  const refused = query.failureReason instanceof ApiError && query.failureReason.code === "waking";
  const waiting = !query.isError && (refused || query.isFetching);
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => {
      clearInterval(timer);
      setSeconds(0);
    };
  }, [waiting]);
  if (!waiting || (!refused && seconds < SLOW_SECONDS)) return null;
  return (
    <div role="status" data-waking className="border-b border-line bg-surface px-4 py-3 text-small [[data-waking]+main_&]:hidden">
      <strong className="font-semibold">Waking the server.</strong> It sleeps when nobody uses it and needs one or two
      minutes. We keep trying. <span aria-hidden>{seconds} s</span>
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden className={`animate-pulse rounded-control bg-line ${className}`} />;
}

/** One block in place of something that loads, which also says so to screen readers. */
export function Loading({ className }: { className: string }) {
  return (
    <div role="status" className="relative">
      <span className="sr-only">Loading</span>
      <Skeleton className={className} />
    </div>
  );
}

/** Stands in for a heading with two-line rows, the shape of most lists here. */
export function ListSkeleton({ rows = 3, heading = true }: { rows?: number; heading?: boolean }) {
  return (
    <div role="status" className="relative">
      <span className="sr-only">Loading</span>
      {heading && <Skeleton className="mb-2 h-5 w-36" />}
      {Array.from({ length: rows }, (_, n) => (
        <div key={n} className="grid gap-2 border-b border-line py-3.5">
          <Skeleton className="h-4 w-3/5" />
          <Skeleton className="h-3 w-2/5" />
        </div>
      ))}
    </div>
  );
}
