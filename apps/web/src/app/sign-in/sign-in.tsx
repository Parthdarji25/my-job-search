"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Button, buttonStyles } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorState, Skeleton, WakingNotice } from "@/components/ui/states";
import { api } from "@/lib/api";

const ERRORS: Record<string, string> = {
  invalid_state: "That sign-in took too long or was interrupted. Please try again.",
  account_link_required:
    "This email already has an account with another sign-in method. Use that method, then connect this one in Settings.",
  conflict: "That sign-in method belongs to a different account.",
  unavailable: "The sign-in provider did not answer. Please try again.",
};
const NAMES: Record<string, string> = { google: "Google", github: "GitHub" };

export function SignIn({ next, error }: { next: string; error: string }) {
  const [email, setEmail] = useState("");
  const options = useQuery({
    queryKey: ["sign-in-options"],
    queryFn: async () => (await api.GET("/api/auth/options")).data!,
  });
  const test = useMutation({
    mutationFn: () => api.POST("/api/auth/test", { body: { email, name: "Test User" } }),
    onSuccess: () => location.assign(next),
  });
  const providers = options.data?.providers ?? [];
  const reason = next.startsWith("/jobs/")
    ? "Sign in to save this job. You come back to it right after."
    : "Sign in to continue where you were. Anything you were typing is kept on this device.";

  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-title font-semibold">Sign in</h1>
        <p className="text-muted">Your job search, in one place.</p>
      </div>
      {next !== "/home" && !error && <p className="text-small text-muted">{reason}</p>}
      {error && (
        <p role="alert" className="text-small text-danger">
          {ERRORS[error] ?? "Sign-in did not work. Please try again."}
        </p>
      )}
      <WakingNotice failures={options.failureCount} error={options.failureReason} />
      {options.isPending && <Skeleton className="h-11" />}
      {options.isError && <ErrorState error={options.error} onRetry={() => void options.refetch()} />}
      {providers
        .filter((p) => p in NAMES)
        .map((p) => (
          <a key={p} href={`/api/auth/${p}/start${next === "/home" ? "" : `?next=${encodeURIComponent(next)}`}`} className={buttonStyles({ look: "plain" })}>
            Continue with {NAMES[p]}
          </a>
        ))}
      {providers.includes("test") && (
        <form
          className="grid gap-3 border-t border-line pt-4"
          onSubmit={(event) => {
            event.preventDefault();
            test.mutate();
          }}
        >
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            hint="Local testing only. This form does not exist in production."
            error={test.error?.message}
          />
          <Button type="submit" look="main" disabled={test.isPending}>
            Sign in for testing
          </Button>
        </form>
      )}
      {options.isSuccess && providers.length === 0 && (
        <p className="text-muted">No sign-in method is set up on this server yet.</p>
      )}
    </div>
  );
}
