import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { suggestionAbout, suggestionTitle, useProposals } from "@/lib/agents";

/** Suggestions that nobody decided about yet, for everything or for one application. */
export function WaitingSuggestions({ applicationId, title }: { applicationId?: string; title: string }) {
  const waiting = useProposals(applicationId).data ?? [];
  if (!waiting.length) return null;
  return (
    <section aria-label={title}>
      <h2 className={applicationId ? "text-small font-semibold" : "text-heading font-semibold"}>{title}</h2>
      <ul>
        {waiting.map((proposal) => (
          <li key={proposal.id} className="border-b border-line">
            <Link href={`/suggestions/${proposal.run_id}`} className="flex min-h-11 items-center gap-3 py-2 hover:underline">
              <span className="grid min-w-0 flex-1">
                <span className="font-medium">{suggestionTitle(proposal.suggestion)}</span>
                {!applicationId && (
                  <span className="truncate text-small text-muted" dir="auto">
                    {suggestionAbout(proposal)}
                  </span>
                )}
              </span>
              <span className="text-small font-medium">Review</span>
              <ChevronRight aria-hidden className="size-4 shrink-0 text-muted" />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
