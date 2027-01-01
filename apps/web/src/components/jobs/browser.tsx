"use client";

import { SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useSearchParams, useSelectedLayoutSegment } from "next/navigation";
import { type ReactNode, useState } from "react";

import { activeFilters, clearFilter, filterName, type JobMode, NO_FILTERS, readJobFilters, useJobs, writeJobFilters } from "@/lib/jobs";
import { useAddressState } from "@/lib/use-address-state";
import { useDelayed } from "@/lib/use-delayed";

import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { TextField } from "../ui/field";
import { MoreButton } from "../ui/more-button";
import { ErrorState, ListSkeleton, WakingNotice } from "../ui/states";
import { FilterFields } from "./filter-fields";
import { JobRow } from "./job-row";
import { SavedSearches } from "./saved-searches";

const TITLES = { public: "Jobs", feed: "Jobs for you" };
const pane = "lg:sticky lg:top-(--top) lg:h-[calc(100dvh-var(--top))] lg:overflow-y-auto lg:border-r lg:border-line";

/** Filters, list and one job. Wide screens show them side by side; phones show the list, then the job. */
export function JobBrowser({ mode, base, children }: { mode: JobMode; base: string; children: ReactNode }) {
  const search = useSearchParams().get("search");
  const openSearch = mode === "feed" ? search : null;
  const chosen = useSelectedLayoutSegment();
  const [filters, change] = useAddressState(base, readJobFilters, (next) => writeJobFilters(next, openSearch));
  const list = useJobs(mode, filters);
  const [filtering, setFiltering] = useState(false);

  const words = useDelayed(filters.q, (q) => change({ q }));
  const place = useDelayed(filters.location, (location) => change({ location }));

  const first = list.data?.pages[0];
  const items = list.data?.pages.flatMap((page) => page.items) ?? [];
  const sheet = activeFilters(filters).filter((name) => name !== "q" && name !== "location").length;
  const address = writeJobFilters(filters, openSearch);
  const total = first?.total ?? 0;
  const count = mode === "feed" && total >= 400 ? "Your 400 best matches" : `${total.toLocaleString()} ${total === 1 ? "job" : "jobs"}`;
  const Title = chosen ? "p" : "h1";
  const nothing = list.isSuccess && !items.length && (
    <div className="grid max-w-3xl justify-items-start gap-3 px-4 py-6 md:px-6 lg:px-8">
      <h2 className="text-heading font-semibold">No job fits all of this</h2>
      {first!.suggestions.length > 0 ? (
        <>
          <p className="text-muted">Remove one filter to see more:</p>
          {first!.suggestions.map((s) => (
            <Button key={s.filter} onClick={() => change(clearFilter(s.filter))}>
              Remove {filterName(s.filter)}: {s.jobs.toLocaleString()} {s.jobs === 1 ? "job" : "jobs"}
            </Button>
          ))}
        </>
      ) : (
        <p className="text-muted">{address ? "Try fewer or different words." : "New jobs are collected every six hours. Please look again later."}</p>
      )}
      {address && (
        <Button look="quiet" className="-ml-4" onClick={() => change(NO_FILTERS)}>
          Clear everything
        </Button>
      )}
    </div>
  );

  let content;
  if (list.isPending) {
    content = (
      <div className="px-4 md:px-6 lg:px-5">
        <ListSkeleton rows={8} heading={false} />
      </div>
    );
  } else if (list.isError) {
    content = (
      <div className="px-4 md:px-6 lg:px-5">
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      </div>
    );
  } else if (nothing) {
    // An open job keeps the wide space, so the message goes under the search then.
    content = chosen ? nothing : null;
  } else {
    content = (
      <>
        <ul aria-label="Jobs" className={list.isPlaceholderData ? "opacity-60" : ""}>
          {items.map((job, n) => (
            <JobRow
              key={job.id}
              job={job}
              href={`${base}/${job.id}${address ? `?${address}` : ""}`}
              current={chosen === job.id}
              preview={!chosen && n === 0}
              showMatch={first!.profile_ready ?? false}
            />
          ))}
        </ul>
        <div className="grid px-4 py-4 md:px-6 lg:px-5">
          <MoreButton list={list} />
        </div>
      </>
    );
  }

  return (
    <div className="lg:grid lg:grid-cols-[23rem_minmax(0,1fr)] xl:grid-cols-[14.5rem_23rem_minmax(0,1fr)]">
      <section aria-label="Filters" className={`${pane} hidden px-5 py-6 xl:block`}>
        <FilterFields mode={mode} filters={filters} onChange={change} />
      </section>
      <section aria-label="Results" className={`${pane} ${chosen ? "max-lg:hidden" : ""}`}>
        <WakingNotice failures={list.failureCount} error={list.failureReason} />
        <div className="grid gap-3 border-b border-line px-4 py-4 md:px-6 lg:px-5 lg:pt-6">
          <div className="flex items-baseline justify-between gap-3">
            <Title className="text-title font-semibold">{TITLES[mode]}</Title>
            <p role="status" className="text-small text-muted tabular-nums">
              {list.isSuccess ? count : ""}
            </p>
          </div>
          <form role="search" className="grid grid-cols-2 gap-2 lg:grid-cols-1" onSubmit={(event) => event.preventDefault()}>
            <TextField label="Job, skill or company" type="search" maxLength={200} enterKeyHint="search" className="max-lg:col-span-2" {...words} />
            <TextField label="Place" type="search" maxLength={120} placeholder="City or country" enterKeyHint="search" {...place} />
            <Button className="self-end xl:hidden" onClick={() => setFiltering(true)}>
              <SlidersHorizontal aria-hidden />
              Filters{sheet ? ` (${sheet})` : ""}
            </Button>
          </form>
          {mode === "feed" && <SavedSearches base={base} filters={filters} openId={openSearch} />}
          {first?.profile_ready === false && (
            <p className="text-small">
              <Link href="/settings" className="font-medium text-accent underline">
                Add your skills and target role
              </Link>{" "}
              to see how well each job fits.
            </p>
          )}
        </div>
        {content}
      </section>
      <div className={`min-w-0 ${chosen || nothing ? "" : "max-lg:hidden"}`}>{(!chosen && nothing) || children}</div>
      <Dialog open={filtering} onOpenChange={setFiltering} title="Filters" size="sheet">
        <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4 md:px-6">
          <FilterFields mode={mode} filters={filters} onChange={change} />
        </div>
        <div className="border-t border-line p-4 md:px-6">
          <Button look="main" className="w-full" onClick={() => setFiltering(false)}>
            {list.isFetching ? "Show jobs" : `Show ${count.replace("Your", "your")}`}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
