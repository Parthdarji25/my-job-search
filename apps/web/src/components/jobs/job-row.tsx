import Link from "next/link";

import { agoText, daysSince } from "@/lib/dates";
import type { Job } from "@/lib/jobs";
import { shortSalary } from "@/lib/salary";

/** The same five short steps as the stage rail, here for how well a job fits. */
export function MatchRail({ score }: { score: number }) {
  const steps = Math.round(score / 20);
  return (
    <span className="inline-flex items-center gap-2 text-tiny font-medium whitespace-nowrap text-ink">
      <span aria-hidden className="flex gap-0.5 text-muted">
        {[1, 2, 3, 4, 5].map((n) => (
          <span key={n} className={`h-1 w-3 rounded-full ${n <= steps ? "bg-current" : "bg-line"}`} />
        ))}
      </span>
      <span className="tabular-nums">{score}% match</span>
    </span>
  );
}

export const postedText = (job: Job) => (job.posted_at ? `Posted ${agoText(daysSince(job.posted_at))}` : "Posting date not stated");

interface Props {
  job: Job;
  href: string;
  current: boolean;
  /** The first job is open beside the list on wide screens before anything was chosen. */
  preview: boolean;
  showMatch: boolean;
}

export function JobRow({ job, href, current, preview, showMatch }: Props) {
  const remote = job.remote && !/remote/i.test(job.location ?? "");
  const facts = [remote && "Remote", shortSalary(job)].filter(Boolean);
  return (
    <li className="border-b border-line">
      <Link
        href={href}
        aria-current={current ? "true" : undefined}
        className={`relative grid gap-1 px-4 py-3 hover:bg-surface md:px-6 lg:px-5 ${current || preview ? "lg:bg-surface lg:before:absolute lg:before:inset-y-0 lg:before:left-0 lg:before:w-0.5 lg:before:bg-accent" : ""}`}
      >
        <span className="line-clamp-2 font-medium" dir="auto">
          {job.title}
        </span>
        <span className="truncate text-small text-muted" dir="auto">
          {job.company}, {job.location ?? "place not stated"}
        </span>
        {facts.length > 0 && <span className="text-small">{facts.join(" · ")}</span>}
        <span className="flex flex-wrap items-center justify-between gap-x-4 text-tiny text-muted">
          {showMatch && job.match && <MatchRail score={job.match.score} />}
          <span>{job.application_id ? "In your tracker" : postedText(job)}</span>
        </span>
      </Link>
    </li>
  );
}
