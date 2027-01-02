import Link from "next/link";
import type { ReactNode } from "react";

import type { Result, Run } from "@/lib/agents";
import type { components } from "@/lib/api-types";

import { MatchRail } from "../jobs/job-row";
import { Disclosure } from "../ui/disclosure";
import { StageRail } from "../ui/stage-rail";
import { FromAi } from "./ask";

type Schemas = components["schemas"];

/** What a finished run says. A run that suggests a change shows its suggestion instead. */
export function Outcome({ run }: { run: Run }) {
  const result = run.result;
  if (!result) return null;
  if (result.kind === "decided") {
    return <p className="text-small text-muted">{result.status === "applied" ? "You approved this suggestion." : "You turned this suggestion down. Nothing was changed."}</p>;
  }
  return (
    <FromAi run={run} byRules={"by_rules" in result && result.by_rules}>
      <Body result={result} />
    </FromAi>
  );
}

function Body({ result }: { result: Exclude<Result, { kind: "decided" }> }) {
  if (result.kind === "match") return <MatchNotes result={result} />;
  if (result.kind === "pack") return <Pack result={result} />;
  if (result.kind === "follow_ups") {
    return (
      <ul className="grid list-disc gap-1 pl-5">
        {result.questions.map((question) => (
          <li key={question}>{question}</li>
        ))}
      </ul>
    );
  }
  return (
    <>
      <p className="max-w-prose whitespace-pre-wrap" dir="auto">
        {result.text}
      </p>
      {result.kind === "assistant" ? <Records result={result} /> : <LeftOut removed={result.removed} />}
    </>
  );
}

const Heading = ({ children }: { children: ReactNode }) => <h3 className="text-small font-semibold">{children}</h3>;

/** Things to know before using it, such as a date in the past. */
export function Notices({ notices }: { notices: string[] }) {
  if (!notices.length) return null;
  return (
    <ul className="grid gap-1 text-small">
      {notices.map((notice) => (
        <li key={notice} className="flex gap-2">
          <strong className="font-semibold">Note</strong>
          <span className="min-w-0">{notice}</span>
        </li>
      ))}
    </ul>
  );
}

/** Words that code cannot prove. They may be another name for the same work, or untrue, and only the person knows. */
export function IsItTrue({ words }: { words: string[] }) {
  if (!words.length) return null;
  return (
    <p className="text-small text-ink">
      <strong className="font-semibold">Is this true?</strong> Nothing you wrote proves {[...new Set(words)].map((word) => `“${word}”`).join(", ")}.
    </p>
  );
}

/** What AI wrote and nothing proves. It is shown, so a person can add what is true in their own words. */
export function LeftOut({ removed }: { removed: Schemas["Removed"][] }) {
  if (!removed.length) return null;
  const label = removed.length === 1 ? "1 sentence was left out, because nothing you wrote proves it" : `${removed.length} sentences were left out, because nothing you wrote proves them`;
  return (
    <Disclosure label={label} className="text-small">
      <ul className="grid gap-3 pt-1 pl-5.5">
        {removed.map(({ text, reasons }) => (
          <li key={text}>
            <p dir="auto">{text}</p>
            {reasons.length > 0 && <p className="text-muted">Because of: {reasons.join(", ")}</p>}
          </li>
        ))}
      </ul>
    </Disclosure>
  );
}

function MatchNotes({ result }: { result: Schemas["MatchResult"] }) {
  const lists: [string, Schemas["MatchPoint"][]][] = [
    ["What speaks for you", result.strengths],
    ["What is missing", result.gaps],
  ];
  return (
    <>
      <p className="max-w-prose">{result.summary}</p>
      <div className="grid gap-4 sm:grid-cols-2 sm:gap-8">
        {lists
          .filter(([, points]) => points.length)
          .map(([title, points]) => (
            <div key={title} className="grid content-start gap-1">
              <Heading>{title}</Heading>
              <ul className="grid gap-2 text-small">
                {points.map((point) => (
                  <li key={point.text}>
                    {point.skill && <strong className="font-semibold">{point.skill}: </strong>}
                    {point.text}
                  </li>
                ))}
              </ul>
            </div>
          ))}
      </div>
      {result.advice && (
        <div className="grid gap-1">
          <Heading>Next step</Heading>
          <p className="max-w-prose text-small">{result.advice}</p>
        </div>
      )}
      {result.left_out > 0 && (
        <p className="text-small text-muted">{result.left_out === 1 ? "1 point was" : `${result.left_out} points were`} left out, because your profile does not show it.</p>
      )}
      <Notices notices={result.notices} />
    </>
  );
}

const PARTS = { situation: "Situation", task: "Task", action: "Action", result: "Result" };

function Pack({ result }: { result: Schemas["PackResult"] }) {
  return (
    <>
      <ol className="grid">
        {result.items.map((item, n) => (
          <li key={item.question} className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-x-2 border-b border-line py-3 first:pt-0 last:border-0">
            <span className="text-muted tabular-nums">{n + 1}</span>
            <div className="grid gap-1">
              <p className={`text-tiny ${item.asked ? "font-semibold" : "text-muted"}`}>{item.asked ? "You were asked this" : "AI suggestion"}</p>
              <p className="font-medium" dir="auto">
                {item.question}
              </p>
              <p className="text-small text-muted">{item.why}</p>
              {item.outline.length > 0 && (
                <Disclosure label="Outline from your resume" className="text-small">
                  <dl className="grid gap-3 pt-1 pl-5.5">
                    {item.outline.map((part) => (
                      <div key={part.part}>
                        <dt className="font-semibold">{PARTS[part.part]}</dt>
                        <dd>{part.text}</dd>
                        <dd className="text-muted">Your resume: {part.proof.join(" / ")}</dd>
                        {part.to_confirm.length > 0 && (
                          <dd>
                            <IsItTrue words={part.to_confirm} />
                          </dd>
                        )}
                      </div>
                    ))}
                  </dl>
                </Disclosure>
              )}
            </div>
          </li>
        ))}
      </ol>
      <Notices notices={result.notices} />
    </>
  );
}

const row = "flex min-h-11 flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-line py-2 hover:underline";

/** The records an answer is about, so a person can check it with one click. */
function Records({ result }: { result: Schemas["AssistantResult"] }) {
  if (!result.applications.length && !result.jobs.length) return null;
  return (
    <ul className="grid text-small">
      {result.applications.map((a) => (
        <li key={a.id}>
          <Link href={`/applications/${a.id}`} className={row}>
            <span className="min-w-0" dir="auto">
              <span className="font-medium">{a.title}</span>, {a.company}
            </span>
            <StageRail stage={a.stage} />
          </Link>
        </li>
      ))}
      {result.jobs.map((job) => (
        <li key={job.id}>
          <Link href={`/matches/${job.id}`} className={row}>
            <span className="min-w-0" dir="auto">
              <span className="font-medium">{job.title}</span>, {job.company}, {job.location ?? "place not stated"}
            </span>
            {job.score !== null && <MatchRail score={job.score} />}
          </Link>
        </li>
      ))}
    </ul>
  );
}
