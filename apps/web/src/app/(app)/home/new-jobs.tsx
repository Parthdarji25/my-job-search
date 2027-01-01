"use client";

import Link from "next/link";

import { MatchRail } from "@/components/jobs/job-row";
import { newText } from "@/components/jobs/saved-searches";
import { Button } from "@/components/ui/button";
import { ListSkeleton } from "@/components/ui/states";
import { fromSaved, NO_FILTERS, useJobs, useSavedSearches, writeJobFilters } from "@/lib/jobs";
import { useSaveJob } from "@/lib/use-save-job";

const WEEK = { ...NO_FILTERS, posted_days: 7 };
const MORE = `/matches?${writeJobFilters(WEEK)}`;
const SHOWN = 4;
const row = "grid min-h-11 min-w-0 flex-1 content-center py-2.5 hover:underline";

/** The best jobs of the past week that are not in the tracker yet. Shows nothing until there is a profile to compare with. */
export function NewMatches() {
  const list = useJobs("feed", WEEK);
  const save = useSaveJob();
  const first = list.data?.pages[0];
  const jobs = first?.items.filter((job) => !job.application_id).slice(0, SHOWN) ?? [];
  if (list.isPending) return <ListSkeleton rows={SHOWN} />;
  if (list.isSuccess && (!first?.profile_ready || !jobs.length)) return null;
  return (
    <section className="grid" aria-label="New matches">
      <h2 className="text-heading font-semibold">New matches</h2>
      {list.isError ? (
        <p role="alert" className="flex flex-wrap items-center gap-x-2 text-small text-muted">
          New jobs did not load.
          <Button look="quiet" onClick={() => void list.refetch()}>
            Try again
          </Button>
        </p>
      ) : (
        <>
          <ul>
            {jobs.map((job) => (
              <li key={job.id} className="flex items-center gap-3 border-b border-line">
                <Link href={`/matches/${job.id}?${writeJobFilters(WEEK)}`} className={row}>
                  <span className="font-medium" dir="auto">
                    {job.title}
                  </span>
                  <span className="flex flex-wrap items-center gap-x-3 text-small text-muted">
                    <span dir="auto">
                      {job.company}, {job.location ?? "place not stated"}
                    </span>
                    {job.match && <MatchRail score={job.match.score} />}
                  </span>
                </Link>
                <Button disabled={save.isPending} onClick={() => save.mutate({ job })} aria-label={`Save ${job.title} at ${job.company}`}>
                  Save
                </Button>
              </li>
            ))}
          </ul>
          <Link href={MORE} className="inline-flex min-h-11 items-center justify-self-start text-small font-medium hover:underline">
            See all new jobs for you
          </Link>
        </>
      )}
    </section>
  );
}

/** Saved searches that found something since they were last opened. */
export function SearchAlerts() {
  const searches = useSavedSearches().data?.filter((search) => search.new_jobs > 0) ?? [];
  if (!searches.length) return null;
  return (
    <section aria-label="New in your saved searches">
      <h2 className="text-heading font-semibold">New in your saved searches</h2>
      <ul>
        {searches.map((search) => (
          <li key={search.id} className="border-b border-line">
            <Link href={`/matches?${writeJobFilters(fromSaved(search.filters), search.id)}`} className="flex min-h-11 items-center justify-between gap-3 py-2.5 hover:underline">
              <span className="font-medium" dir="auto">
                {search.name}
              </span>
              <span className="text-small font-medium whitespace-nowrap text-accent">{newText(search.new_jobs)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
