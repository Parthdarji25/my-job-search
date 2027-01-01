"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";

import { ErrorState, ListSkeleton, WakingNotice } from "@/components/ui/states";
import { api } from "@/lib/api";

const ABOUT: Record<string, string> = {
  greenhouse: "Career pages of companies that use Greenhouse.",
  lever: "Career pages of companies that use Lever.",
  ashby: "Career pages of companies that use Ashby.",
  arbeitnow: "Jobs in Europe and remote jobs. Every listing links back to Arbeitnow.",
  adzuna: "A job search engine. Shown on the open job search only, with the Adzuna label.",
  remotive: "Remote jobs. Shown on the open job search only, with a link back to Remotive.",
};

export function Credits() {
  const sources = useQuery({ queryKey: ["job-sources"], queryFn: async () => (await api.GET("/api/jobs/sources")).data!, staleTime: Infinity });
  if (sources.isPending) {
    return (
      <>
        <WakingNotice failures={sources.failureCount} error={sources.failureReason} />
        <ListSkeleton rows={6} heading={false} />
      </>
    );
  }
  if (sources.isError) return <ErrorState error={sources.error} onRetry={() => void sources.refetch()} />;
  return (
    <ul className="border-t border-line">
      {sources.data.map((source) => (
        <li key={source.name} className="grid gap-0.5 border-b border-line py-3">
          <a href={source.homepage} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 justify-self-start font-medium underline lg:min-h-0">
            {source.label}
            <ExternalLink aria-hidden className="size-3.5" />
          </a>
          <p className="text-small text-muted">
            {ABOUT[source.name]}
            {!source.active && " Switched off at the moment."}
          </p>
        </li>
      ))}
    </ul>
  );
}
