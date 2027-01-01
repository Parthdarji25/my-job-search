"use client";

import { ArrowLeft, Check, ExternalLink } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type ReactNode, useState } from "react";

import { ApiError } from "@/lib/api";
import { type JobDetail, type JobMode, LEVELS, readJobFilters, useJob, useJobs } from "@/lib/jobs";
import { salaryText } from "@/lib/salary";
import { useSaveJob } from "@/lib/use-save-job";
import { useWide } from "@/lib/use-wide";
import { useSignedIn } from "@/lib/user";

import { Button, buttonStyles } from "../ui/button";
import { EmptyState, ErrorState, Skeleton, WakingNotice } from "../ui/states";
import { MatchRail, postedText } from "./job-row";

/** Shown beside the list before a job is chosen: the first result, on wide screens only. */
export function FirstJob({ mode, base }: { mode: JobMode; base: string }) {
  const wide = useWide();
  const list = useJobs(mode, readJobFilters(useSearchParams()));
  const first = list.data?.pages[0]?.items[0];
  if (wide && list.isPending) return <JobSkeleton base={base} />;
  if (!wide || !first) return null;
  return <JobView key={first.id} mode={mode} base={base} id={first.id} title="h2" />;
}

const frame = "grid max-w-3xl grid-cols-[minmax(0,1fr)] gap-5 px-4 pt-2 pb-28 md:px-6 lg:px-8 lg:py-6";

/** Phones show the list or the job, so they need a way back to the same filters. */
function BackToList({ base }: { base: string }) {
  const params = useSearchParams().toString();
  return (
    <Link href={`${base}${params ? `?${params}` : ""}`} className="inline-flex min-h-11 items-center gap-2 justify-self-start text-small font-medium lg:hidden">
      <ArrowLeft aria-hidden className="size-4" />
      All jobs
    </Link>
  );
}

/** The shape of a job while it loads. */
export function JobSkeleton({ base, notice }: { base: string; notice?: ReactNode }) {
  return (
    <div className={frame} role="status">
      <BackToList base={base} />
      <span className="sr-only">Loading</span>
      {notice}
      <Skeleton className="h-8 w-3/4" />
      <Skeleton className="h-5 w-1/2" />
      <Skeleton className="h-10 w-56" />
      <Skeleton className="h-28" />
      <Skeleton className="h-72" />
    </div>
  );
}

export function JobView({ mode, base, id, initial, title: Title = "h1" }: { mode: JobMode; base: string; id: string; initial?: JobDetail; title?: "h1" | "h2" }) {
  const job = useJob(mode, id, initial);
  const back = <BackToList base={base} />;
  if (job.isPending) {
    // Wide screens already show this message above the list.
    const notice = job.failureCount > 0 && (
      <div className="lg:hidden">
        <WakingNotice failures={job.failureCount} error={job.failureReason} />
      </div>
    );
    return <JobSkeleton base={base} notice={notice} />;
  }
  if (job.isError) {
    const gone = job.error instanceof ApiError && job.error.code === "not_found";
    return (
      <div className={frame}>
        {back}
        {gone ? (
          <EmptyState title="This job is gone" text="The company removed it, or the link is wrong." action={<Link href={base} className={buttonStyles()}>See open jobs</Link>} />
        ) : (
          <ErrorState error={job.error} onRetry={() => void job.refetch()} />
        )}
      </div>
    );
  }

  const data = job.data;
  const facts: [string, string | null][] = [
    ["Place", data.location],
    ["Remote", data.remote === null ? null : data.remote ? "Yes" : "No"],
    ["Salary", salaryText(data)],
    ["Level", LEVELS.find((l) => l.id === data.seniority)?.label ?? null],
    ["Job type", data.employment_type],
  ];
  return (
    <article className={frame}>
      {back}
      <header className="grid gap-1">
        <Title className="text-title font-semibold" dir="auto">
          {data.title}
        </Title>
        <p dir="auto">{data.company}</p>
        <p className="text-small text-muted">{postedText(data)}</p>
      </header>
      {data.closed_at && (
        <p role="note" className="border-l-2 border-danger pl-3 text-small">
          <strong className="font-semibold">This job is closed.</strong> The source no longer lists it.
        </p>
      )}
      <Actions job={data} mode={mode} />
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 border-y border-line py-4 sm:grid-cols-3">
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt className="text-tiny text-muted">{name}</dt>
            <dd className={value ? "" : "text-muted"} dir="auto">
              {value ?? "Not stated"}
            </dd>
          </div>
        ))}
      </dl>
      {data.match && <Fit job={data} />}
      {!data.match && data.skills.length > 0 && (
        <section className="grid gap-1">
          <h3 className="text-heading font-semibold">Skills it names</h3>
          <p>{data.skills.join(", ")}</p>
        </section>
      )}
      <section className="grid gap-2">
        <h3 className="text-heading font-semibold">Description</h3>
        {data.html ? (
          // The server keeps simple formatting only and removes everything that could run.
          <div className="job-text" dir="auto" dangerouslySetInnerHTML={{ __html: data.html }} />
        ) : (
          <p className="text-muted">This source gives only a short listing. Open it to read everything.</p>
        )}
      </section>
      <Sources job={data} />
    </article>
  );
}

function Actions({ job, mode }: { job: JobDetail; mode: JobMode }) {
  const signedIn = useSignedIn();
  const [saved, setSaved] = useState<string | null>(null);
  const tracked = job.application_id ?? saved;
  const save = useSaveJob(setSaved);
  const listing = job.sources.find((s) => !s.closed) ?? job.sources[0];

  return (
    <div className="flex gap-2 max-lg:fixed max-lg:inset-x-0 max-lg:bottom-0 max-lg:z-30 max-lg:border-t max-lg:border-line max-lg:bg-surface max-lg:px-4 max-lg:pt-3 max-lg:pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:max-lg:left-(--side) [&>*]:max-lg:flex-1">
      {tracked ? (
        <Link href={`/applications/${tracked}`} className={buttonStyles({ look: "plain" })}>
          <Check aria-hidden />
          In your tracker
        </Link>
      ) : signedIn || mode === "feed" ? (
        <Button look="main" disabled={save.isPending} onClick={() => save.mutate({ job })}>
          {save.isPending ? "Saving" : "Save job"}
        </Button>
      ) : (
        <Link href={`/sign-in?next=${encodeURIComponent(`/jobs/${job.id}`)}`} className={buttonStyles({ look: "main" })}>
          Sign in to save
        </Link>
      )}
      {listing && !job.closed_at && (
        <a href={listing.url} target="_blank" rel="noopener noreferrer" className={buttonStyles({ look: "plain" })}>
          Apply on {listing.label}
          <ExternalLink aria-hidden />
          <span className="sr-only">(opens a new tab)</span>
        </a>
      )}
    </div>
  );
}

function Fit({ job }: { job: JobDetail }) {
  const { score, matched_skills, missing_skills, parts } = job.match!;
  if (parts.skills === null && parts.fit === null && parts.meaning === null) return null;
  const rows: [string, number | null][] = [
    ["Skills", parts.skills],
    ["Title, level and place", parts.fit],
    ["Meaning of the text", parts.meaning],
  ];
  return (
    <section className="grid gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <h3 className="text-heading font-semibold">How it fits you</h3>
        <MatchRail score={score} />
      </div>
      <dl className="grid gap-2 text-small">
        <div>
          <dt className="text-muted">You have</dt>
          <dd>{matched_skills.join(", ") || "None of the skills it names"}</dd>
        </div>
        {missing_skills.length > 0 && (
          <div>
            <dt className="text-muted">Not in your profile</dt>
            <dd>{missing_skills.join(", ")}</dd>
          </div>
        )}
      </dl>
      <p className="text-tiny text-muted">
        {rows.filter(([, value]) => value !== null).map(([name, value]) => `${name}: ${value}%`).join(" · ")}
      </p>
    </section>
  );
}

function Sources({ job }: { job: JobDetail }) {
  return (
    <section className="grid gap-1 border-t border-line pt-4">
      <h3 className="text-small font-medium">{job.sources.length > 1 ? "Listed on" : "Source"}</h3>
      <ul className="flex flex-wrap gap-x-5">
        {job.sources.map((source) => (
          <li key={source.source}>
            <a href={source.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 min-w-[116px] items-center gap-1.5 font-medium underline lg:min-h-9">
              {source.attribution ? `Jobs by ${source.label}` : source.label}
              <ExternalLink aria-hidden className="size-3.5" />
            </a>
            {source.closed && <span className="text-small text-muted"> closed</span>}
          </li>
        ))}
      </ul>
    </section>
  );
}
