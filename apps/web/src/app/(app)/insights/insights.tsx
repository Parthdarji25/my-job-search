"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import Link from "next/link";
import type { ReactNode } from "react";

import { useAddJob } from "@/components/add-context";
import { Groups, resumeGroups, sourceGroups } from "@/components/insights/groups";
import { Split, Swatch } from "@/components/insights/split";
import { MostAsked, Weakest } from "@/components/insights/topics";
import { Page, Section } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { EmptyState, ErrorState, ListSkeleton, Skeleton } from "@/components/ui/states";
import { api } from "@/lib/api";
import { barsText, daysText, funnelBars, type Insights, outcomeText, plural, share, timeBars } from "@/lib/insights";
import { stageLabel } from "@/lib/stages";

const SIX_BARS = "h-[204px]";
// The chart code is large, so only this page loads it, after the words are there.
const StageBars = dynamic(() => import("@/components/insights/stage-bars"), { ssr: false, loading: () => <Skeleton className={SIX_BARS} /> });

const COLUMNS = "grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-8 xl:grid-cols-2";

export function InsightsPage() {
  const addJob = useAddJob();
  const insights = useQuery({
    // Under "applications", so every saved change to one asks for new numbers.
    queryKey: ["applications", "insights"],
    queryFn: async () => (await api.GET("/api/insights")).data!,
    refetchOnMount: "always",
  });
  if (insights.isPending) {
    return (
      <Page title="Insights" size="wide">
        <Skeleton className="h-28" />
        <div className={COLUMNS}>
          <Skeleton className={SIX_BARS} />
          <Skeleton className={SIX_BARS} />
          <ListSkeleton />
          <ListSkeleton />
        </div>
      </Page>
    );
  }
  if (insights.isError) {
    return (
      <Page title="Insights">
        <ErrorState error={insights.error} onRetry={() => void insights.refetch()} />
      </Page>
    );
  }
  const found = insights.data;
  if (!found.tracked) {
    return (
      <Page title="Insights">
        <EmptyState
          title="No numbers yet"
          text="Add the jobs you apply to. Then you see here how far they get, who answers and how long it takes."
          action={
            <Button look="main" onClick={addJob}>
              Add a job
            </Button>
          }
        />
      </Page>
    );
  }
  return (
    <Page title="Insights" size="wide">
      <Summary found={found} />
      <div className={COLUMNS}>
        <Funnel found={found} />
        <Times found={found} />
        {found.total.applied > 0 && (
          <>
            <Section title="Where you found the job" text="The line is the share that got an answer. With few applications it is mostly luck.">
              <Groups first="Found on" groups={sourceGroups(found.sources)} />
            </Section>
            <Section title="Which resume you used" text="Tailored versions count together, under the resume they were made from.">
              <Groups first="Resume" groups={resumeGroups(found.resumes)} />
            </Section>
          </>
        )}
        <Questions found={found} />
      </div>
    </Page>
  );
}

/** The answer to "does anybody reply?" in words first, then as one line. */
function Summary({ found: { tracked, total, unanswered, withdrawn_early } }: { found: Insights }) {
  if (!total.applied) {
    return (
      <div className="grid gap-1">
        <p className="text-heading font-semibold">You track {plural(tracked, "job")} and have not applied yet</p>
        <p className="text-muted">Answers, days and results show up here after your first application.</p>
      </div>
    );
  }
  const parts = [
    { label: "Answered", value: total.answered, color: "var(--chart)" },
    { label: "Still waiting", value: unanswered, color: "var(--field-line)", href: "/applied?stage=applied" },
    { label: "Withdrawn before an answer", value: withdrawn_early, color: "var(--line)" },
  ].filter((part) => part.value);
  return (
    <section aria-label="Answers" className="grid max-w-3xl gap-3">
      <div>
        {total.answered ? (
          <>
            <p>
              <span className="text-title font-semibold">
                {total.answered.toLocaleString()} of {total.applied.toLocaleString()}
              </span>{" "}
              {total.applied === 1 ? "application" : "applications"} got an answer
            </p>
            <p className="text-muted">{outcomeText(total)}</p>
          </>
        ) : (
          <p>
            <span className="text-title font-semibold">{plural(total.applied, "application")}</span>, no answer yet
          </p>
        )}
      </div>
      <Split parts={parts} />
      <ul className="flex flex-wrap gap-x-6 gap-y-2 text-small">
        {parts.map(({ label, value, color, href }) => {
          const text = (
            <>
              <Swatch color={color} />
              {label} <span className="tabular-nums">{value.toLocaleString()}</span>
              <span className="text-muted tabular-nums">({share(value, total.applied)})</span>
            </>
          );
          const style = "inline-flex items-center gap-1.5";
          return (
            <li key={label}>
              {href ? (
                <Link href={href} className={`${style} -my-3 py-3 underline underline-offset-2`}>
                  {text}
                </Link>
              ) : (
                <span className={style}>{text}</span>
              )}
            </li>
          );
        })}
      </ul>
      <p className="text-small text-muted">An answer is a step forward or a rejection.</p>
    </section>
  );
}

function Funnel({ found }: { found: Insights }) {
  const bars = funnelBars(found);
  return (
    <Section title="How far your applications get" text="Each bar counts the applications that got at least this far, also if they ended later.">
      <StageBars bars={bars} label={`Applications that reached each stage. ${barsText(bars)}`} />
      <Numbers head={["Stage", "Applications", "Share"]}>
        {found.funnel.map(({ stage, count }) => (
          <tr key={stage} className="border-b border-line">
            <th scope="row" className={NAME}>
              {stageLabel(stage)}
            </th>
            <td className={NUMBER}>{count.toLocaleString()}</td>
            <td className={NUMBER}>{stage === "saved" ? "" : share(count, found.total.applied)}</td>
          </tr>
        ))}
      </Numbers>
    </Section>
  );
}

function Times({ found }: { found: Insights }) {
  const bars = timeBars(found);
  const known = found.times.some((time) => time.measured);
  return (
    <Section title="How long each step takes" text="Days until an application moved on. Half were faster, half were slower.">
      {known ? (
        <StageBars bars={bars} label={`Days until an application moved on. ${barsText(bars)}`} />
      ) : (
        <p className="text-small text-muted">No application has moved on yet. Move a card on the board when something changes, and the days show up here.</p>
      )}
      <Numbers head={["Stage", "Moved on after", "Still there"]}>
        {found.times.map((time) => (
          <tr key={time.stage} className="border-b border-line">
            <th scope="row" className={NAME}>
              {stageLabel(time.stage)}
            </th>
            <td className={NUMBER}>
              {time.median_days === null ? (
                <span className="text-muted">Not known yet</span>
              ) : (
                <>
                  {daysText(time.median_days)} <span className="text-muted">({plural(time.measured, "case")})</span>
                </>
              )}
            </td>
            <td className={NUMBER}>
              {time.waiting.toLocaleString()} {time.waiting_median_days !== null && <span className="text-muted">for {daysText(time.waiting_median_days)}</span>}
            </td>
          </tr>
        ))}
      </Numbers>
    </Section>
  );
}

const NAME = "py-2 pr-3 text-left font-normal whitespace-nowrap";
const NUMBER = "py-2 pl-3 text-right wrap-normal";

/** The same facts as the chart above it, as a table. */
function Numbers({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <Disclosure label="Show the numbers" className="text-small">
      <table className="w-full">
        <thead>
          <tr className="border-b border-line text-muted">
            {head.map((name, index) => (
              <th key={name} scope="col" className={`py-2 font-medium ${index ? "pl-3 text-right" : "pr-3 text-left"}`}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </Disclosure>
  );
}

function Questions({ found: { questions, without_topic, most_asked, weakest } }: { found: Insights }) {
  const missing = without_topic > 0 && (
    <p className="text-small text-muted">
      {plural(without_topic, "question has", "questions have")} no topic yet.{" "}
      <Link href="/questions" className="underline underline-offset-2">
        Add topics in the question bank
      </Link>
    </p>
  );
  if (!most_asked.length) {
    return (
      <Section title="What interviewers ask you" text={questions ? undefined : "Write down the questions after each interview. Then you see which topics come up most, and where you are weakest."}>
        {missing || (
          <div>
            <Link href="/questions" className={buttonStyles()}>
              Open the question bank
            </Link>
          </div>
        )}
      </Section>
    );
  }
  return (
    <>
      <Section title="What interviewers ask you most" text="Questions by topic, and how your latest answers went.">
        <MostAsked topics={most_asked} />
        {missing}
      </Section>
      <Section title="Your weakest topics" text="Topics with the largest share of poor and okay answers.">
        <Weakest topics={weakest} />
      </Section>
    </>
  );
}
