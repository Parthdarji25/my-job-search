"use client";

import { type ReactNode, useEffect, useState } from "react";

import { ApiError } from "@/lib/api";

import { Button } from "./button";

export function EmptyState({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="grid max-w-prose justify-items-start gap-3 py-8">
      <h2 className="text-heading font-semibold">{title}</h2>
      <p className="text-muted">{text}</p>
      {action}
    </div>
  );
}

const TITLES: Record<string, string> = { offline: "You are offline", waking: "The server did not wake up" };

export function ErrorState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const known = error instanceof ApiError ? error : null;
  return (
    <div role="alert">
      <EmptyState
        title={TITLES[known?.code ?? ""] ?? "This did not load"}
        text={known?.message ?? "Something went wrong. Please try again."}
        action={<Button onClick={onRetry}>Try again</Button>}
      />
    </div>
  );
}

/** Shown while a first load is being retried because the free server was asleep. */
export function WakingNotice({ failures, error }: { failures: number; error: unknown }) {
  const waking = failures > 0 && error instanceof ApiError && error.code === "waking";
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!waking) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [waking]);
  if (!waking) return null;
  return (
    <div role="status" className="border-b border-line bg-surface px-4 py-3 text-small">
      <strong className="font-semibold">Waking the server.</strong> It sleeps when nobody uses it and needs about a
      minute. We keep trying. <span aria-hidden>{seconds} s</span>
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden className={`animate-pulse rounded-control bg-line ${className}`} />;
}
