"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Closed, SuggestionView } from "@/components/ai/suggestion";
import { TailoredReview } from "@/components/ai/tailored";
import { Page } from "@/components/page";
import { buttonStyles } from "@/components/ui/button";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/ui/states";
import { suggestionTitle, useRun } from "@/lib/agents";
import { ApiError } from "@/lib/api";

/** One suggestion with all its details. It stays open for 7 days, so it has its own address. */
export function SuggestionPage({ id }: { id: string }) {
  const router = useRouter();
  const run = useRun(id);
  if (run.isPending) {
    return (
      <Page title="Suggestion">
        <ListSkeleton rows={4} />
      </Page>
    );
  }
  const gone = run.isError && run.error instanceof ApiError && ["not_found", "invalid_input"].includes(run.error.code);
  if (run.isError && !gone) {
    return (
      <Page title="Suggestion">
        <ErrorState error={run.error} onRetry={() => void run.refetch()} />
      </Page>
    );
  }
  const proposal = run.data?.proposal;
  const home = (
    <Link href="/home" className={buttonStyles()}>
      Go to Home
    </Link>
  );
  if (!run.data || !proposal) {
    return (
      <Page title="Suggestion">
        <EmptyState title="There is nothing to decide here" text="The suggestion was deleted, or the link is wrong." action={home} />
      </Page>
    );
  }
  const tailored = proposal.suggestion.kind === "tailored_resume" ? proposal.suggestion : null;
  const open = proposal.status === "pending";
  return (
    <Page title={tailored ? "Resume and letter for this job" : suggestionTitle(proposal.suggestion)} size={tailored && open ? "wide" : "page"}>
      {!open && (
        <div className="grid justify-items-start gap-4">
          <Closed proposal={proposal} />
          {proposal.application ? (
            <Link href={`/applications/${proposal.application.id}`} className={buttonStyles()}>
              Open {proposal.application.title}
            </Link>
          ) : (
            home
          )}
        </div>
      )}
      {open && tailored && proposal.application && <TailoredReview key={proposal.id} run={run.data} proposal={proposal} tailored={tailored} />}
      {open && proposal.suggestion.kind === "better_answer" && (
        <div className="grid gap-1">
          <p className="font-medium" dir="auto">
            {proposal.suggestion.question}
          </p>
          <p className="text-small text-muted" dir="auto">
            {proposal.suggestion.my_answer ? `You answered: ${proposal.suggestion.my_answer}` : "You have not written down an answer yet."}
          </p>
        </div>
      )}
      {open && !tailored && <SuggestionView run={run.data} onDone={() => router.push("/home")} titled />}
    </Page>
  );
}
