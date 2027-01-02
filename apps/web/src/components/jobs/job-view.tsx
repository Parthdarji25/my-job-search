"use client";

import { ArrowLeft, Check, ExternalLink } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type ReactNode, useState } from "react";

import { useAgent } from "@/lib/agents";
import { ApiError } from "@/lib/api";
import { type JobDetail, type JobMatch, type JobMode, LEVELS, readJobFilters, useJob, useJobs } from "@/lib/jobs";
import { shortSalary } from "@/lib/salary";
import { useSaveJob } from "@/lib/use-save-job";
import { useWide } from "@/lib/use-wide";
import { useSignedIn } from "@/lib/user";

import { AskAi } from "../ai/ask";
import { Outcome } from "../ai/outcome";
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
    ["Salary", shortSalary(data)],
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
  const search = useSearchParams().toString();
  const [saved, setSaved] = useState<string | null>(null);
  const tracked = job.application_id ?? saved;
  const save = useSaveJob(setSaved);
  const listing = job.sources.find((s) => !s.closed) ?? job.sources[0];

  return (
    <div className="flex gap-2 max-lg:fixed max-lg:inset-x-0 max-lg:bottom-0 max-lg:z-30 max-lg:border-t max-lg:border-line max-lg:bg-surface max-lg:px-4 max-lg:pt-3 max-lg:pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:max-lg:left-(--side) [&>*]:max-lg:flex-auto [&>*]:max-lg:px-2">
      {tracked ? (
        <Link href={`/applications/${tracked}`} className={buttonStyles({ look: "plain" })}>
          <Check aria-hidden />
          On your board
        </Link>
      ) : signedIn || mode === "feed" ? (
        <Button look="main" disabled={save.isPending} onClick={() => save.mutate({ job })}>
          {save.isPending ? "Saving" : "Save job"}
        </Button>
      ) : (
        <Link href={`/sign-in?next=${encodeURIComponent(`/jobs/${job.id}${search ? `?${search}` : ""}`)}`} className={buttonStyles({ look: "main" })}>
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

/** How many of the named skills were found, and why that is not always found divided by named. */
function skillCount({ matched_skills, missing_skills, skills_for_full }: JobMatch): string {
  const named = matched_skills.length + missing_skills.length;
  const found = `${matched_skills.length} of ${named}`;
  if (named > skills_for_full) return `${found}, where ${skills_for_full} already count as 100%`;
  return named < skills_for_full ? `${found}, and so few skills count for less` : found;
}

function Fit({ job }: { job: JobDetail }) {
  const match = job.match!;
  const { score, matched_skills, missing_skills, parts, shares } = match;
  const rows = [
    { name: "Skills", note: skillCount(match), value: parts.skills, share: shares.skills },
    { name: "Title, level and place", value: parts.fit, share: shares.fit },
    { name: "Meaning of the text", value: parts.meaning, share: shares.meaning },
  ].filter((row) => row.value !== null);
  if (!rows.length) return null;
  return (
    <section className="grid gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <h3 className="text-heading font-semibold">How it fits you</h3>
        <MatchRail score={score} />
      </div>
      {job.skills.length > 0 && (
        <dl className="grid gap-2 text-small">
          <div>
            <dt className="text-muted">You have</dt>
            <dd>{matched_skills.join(", ") || "None of the skills it names"}</dd>
          </div>
          {missing_skills.length > 0 && (
            <div>
              <dt className="text-muted">Not in your profile</dt>
              <dd>{missing_skills.join(", ")}</dd>
              <dd>
                <Link href="/settings" className="inline-flex min-h-11 items-center font-medium text-accent underline lg:min-h-7">
                  Have one of these? Add it
                </Link>
              </dd>
            </div>
          )}
        </dl>
      )}
      <table className="w-full max-w-xl text-small">
        <thead className="text-left text-tiny text-muted">
          <tr>
            <th scope="col" className="pb-1 font-normal">
              What is compared
            </th>
            <th scope="col" className="w-16 pb-1 text-right font-normal">
              Fits
            </th>
            <th scope="col" className="w-24 pb-1 text-right font-normal">
              Counts for
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name} className="border-t border-line align-top">
              <th scope="row" className="py-1.5 text-left font-normal">
                {row.name}
                {row.note && <span className="text-muted">: {row.note}</span>}
              </th>
              <td className="py-1.5 text-right">{row.value}%</td>
              <td className="py-1.5 text-right">{row.share}%</td>
            </tr>
          ))}
        </tbody>
      </table>
      {match.held_back && <p className="text-small text-muted">It names no skill we know, so the match stops at 50%.</p>}
      <Explain id={job.id} />
    </section>
  );
}

/** The score in words. Code has worked it out already, and AI cannot change it. */
function Explain({ id }: { id: string }) {
  const agent = useAgent({ agent: "match", job_id: id });
  return (
    <>
      {agent.run && !agent.working && <Outcome run={agent.run} />}
      <AskAi agent={agent} ask={{ agent: "match", job_id: id }} label={agent.run?.result ? "Explain it again" : "Explain this match"} manual="The table above shows how the score is made." />
    </>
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
