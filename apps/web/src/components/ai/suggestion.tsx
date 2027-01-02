import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, type ReactNode, useState } from "react";

import { type Problem, type Proposal, type Run, suggestionTitle, useDecision } from "@/lib/agents";
import type { components } from "@/lib/api-types";
import { formatDay, fromLocalInput, myTimezone, today, toLocalInput } from "@/lib/dates";
import { type Stage, stageLabel, STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";

import { type Detail, ROUND_MODES, ROUND_TYPES, useDetail } from "../application/data";
import { Button, buttonStyles } from "../ui/button";
import { Disclosure } from "../ui/disclosure";
import { SelectField, TextArea, TextField } from "../ui/field";
import { ErrorState, Skeleton } from "../ui/states";
import { FromAi, ProblemNote } from "./ask";
import { IsItTrue, LeftOut, Notices } from "./outcome";

type Schemas = components["schemas"];

interface Props {
  run: Run;
  /** Called after the person decided. */
  onDone?: () => void;
  /** The page already says what is suggested. */
  titled?: boolean;
}

/** What a run suggests, ready to change, approve or turn down. Nothing is saved before that. */
export function SuggestionView({ run, onDone, titled }: Props) {
  const proposal = run.proposal;
  if (!proposal) return null;
  if (proposal.status !== "pending") return <Closed proposal={proposal} />;
  const s = proposal.suggestion;
  return (
    <FromAi run={run} byRules={"by_rules" in s && s.by_rules}>
      {s.kind === "update_application" && <TrackerChange proposal={proposal} change={s} onDone={onDone} titled={titled} />}
      {s.kind === "question_topic" && <Topic proposal={proposal} topic={s} onDone={onDone} />}
      {s.kind === "better_answer" && <Answer proposal={proposal} answer={s} onDone={onDone} />}
      {s.kind === "tailored_resume" && (
        <div className="grid justify-items-start gap-3">
          <p>{suggestionTitle(s)}, ready for you to check.</p>
          <Link href={`/suggestions/${run.id}`} className={buttonStyles({ look: "main" })}>
            Review and save
          </Link>
        </div>
      )}
    </FromAi>
  );
}

export function Closed({ proposal }: { proposal: Proposal }) {
  const on = proposal.decided_at ? ` on ${formatDay(proposal.decided_at.slice(0, 10))}` : "";
  const texts = {
    applied: `You approved this suggestion${on}.`,
    rejected: `You turned this suggestion down${on}. Nothing was changed.`,
    expired: "This suggestion can no longer be used. Ask AI again if you still need it.",
    pending: "",
  };
  return <p className="text-small text-muted">{texts[proposal.status]}</p>;
}

/** The two buttons of every suggestion, and why the last try did not work. */
function Decide({ label, busy, problem, disabled, onReject, rejectLabel = "No thanks" }: { label: string; busy: boolean; problem: Problem | null; disabled?: boolean; onReject: () => void; rejectLabel?: string }) {
  return (
    <div className="grid gap-3">
      {problem && <ProblemNote problem={problem} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" look="main" disabled={busy || disabled}>
          {label}
        </Button>
        <Button look="quiet" disabled={busy} onClick={onReject}>
          {rejectLabel}
        </Button>
      </div>
    </div>
  );
}

const values = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  const data = new FormData(event.currentTarget);
  return (name: string) => String(data.get(name) ?? "").trim();
};

function Topic({ proposal, topic, onDone }: { proposal: Proposal; topic: Schemas["QuestionTopic"]; onDone?: () => void }) {
  const { approve, reject, busy, problem } = useDecision(proposal, onDone);
  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => {
        const name = values(event)("topic");
        approve({ kind: "question_topic", topic: name }, () => toast(`The topic is now ${name}.`));
      }}
    >
      <TextField label="Suggested topic" name="topic" required maxLength={100} defaultValue={topic.topic} className="max-w-xs" />
      <Decide label="Save topic" busy={busy} problem={problem} onReject={reject} />
    </form>
  );
}

function Answer({ proposal, answer, onDone }: { proposal: Proposal; answer: Schemas["BetterAnswer"]; onDone?: () => void }) {
  const { approve, reject, busy, problem } = useDecision(proposal, onDone);
  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => approve({ kind: "better_answer", text: values(event)("text") }, () => toast("Saved as your better answer."))}
    >
      <TextArea label="Suggested answer" name="text" required rows={8} maxLength={10_000} defaultValue={answer.text} hint="Change it until it sounds like you." />
      <IsItTrue words={answer.sentences.flatMap((s) => s.to_confirm)} />
      <Proofs sentences={answer.sentences} />
      <LeftOut removed={answer.removed} />
      <Decide label="Save this answer" busy={busy} problem={problem} onReject={reject} />
    </form>
  );
}

/** Each sentence with the line of the resume it rests on. */
export function Proofs({ sentences }: { sentences: Schemas["Sentence"][] }) {
  const proven = sentences.filter((s) => s.proof.length);
  if (!proven.length) return null;
  return (
    <Disclosure label="What it rests on" className="text-small">
      <ul className="grid gap-3 pt-1 pl-5.5">
        {proven.map((s) => (
          <li key={s.text}>
            <p>{s.text}</p>
            <p className="text-muted">Your resume: {s.proof.join(" / ")}</p>
          </li>
        ))}
      </ul>
    </Disclosure>
  );
}

function TrackerChange({ proposal, change, onDone, titled }: { proposal: Proposal; change: Schemas["TrackerChange"]; onDone?: () => void; titled?: boolean }) {
  const several = change.matches.length > 1;
  const [chosen, setChosen] = useState(several ? "" : change.matches[0]!.id);
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
      <div className="grid gap-1">
        {!titled && <p className="font-semibold">{change.meaning}</p>}
        {change.proof && (
          <blockquote className="text-small text-muted" dir="auto">
            “{change.proof}”
          </blockquote>
        )}
      </div>
      <Notices notices={change.notices} />
      {several ? (
        <fieldset>
          <legend className="text-small font-medium">Which application is it about?</legend>
          {change.matches.map((match) => (
            <label key={match.id} className="flex min-h-11 cursor-pointer items-center gap-3 border-b border-line text-small">
              <input type="radio" name="match" className="size-5 shrink-0 accent-accent" checked={chosen === match.id} onChange={() => setChosen(match.id)} />
              <span className="min-w-0" dir="auto">
                <span className="font-medium">{match.title}</span>, {match.company}, {stageLabel(match.stage)}
              </span>
            </label>
          ))}
        </fieldset>
      ) : (
        <p className="text-small" dir="auto">
          For{" "}
          <Link href={`/applications/${chosen}`} className="font-medium underline underline-offset-2">
            {change.matches[0]!.title}
          </Link>
          , {change.matches[0]!.company}
        </p>
      )}
      {chosen && <ChangeFor key={chosen} id={chosen} proposal={proposal} change={change} onDone={onDone} />}
    </div>
  );
}

/** The application as it is now. Its version goes with the approval, so a newer change is never overwritten. */
function ChangeFor({ id, ...props }: { id: string; proposal: Proposal; change: Schemas["TrackerChange"]; onDone?: () => void }) {
  const detail = useDetail(id);
  if (detail.isPending) return <Skeleton className="h-40" />;
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />;
  return <ChangeForm application={detail.data} {...props} />;
}

function Part({ title, on, onChange, children }: { title: string; on: boolean; onChange: (on: boolean) => void; children: ReactNode }) {
  return (
    <fieldset className="grid gap-3 border-t border-line pt-2">
      <label className="flex min-h-11 cursor-pointer items-center gap-3 font-medium lg:min-h-9">
        <input type="checkbox" className="size-5 shrink-0 accent-accent" checked={on} onChange={(e) => onChange(e.target.checked)} />
        {title}
      </label>
      {on && <div className="grid gap-3 sm:grid-cols-2 sm:pl-8">{children}</div>}
    </fieldset>
  );
}

function ChangeForm({ application, proposal, change, onDone }: { application: Detail; proposal: Proposal; change: Schemas["TrackerChange"]; onDone?: () => void }) {
  const router = useRouter();
  const { interview, task } = change;
  const [stage, setStage] = useState<Stage>(change.stage ?? application.stage);
  const [use, setUse] = useState({ stage: Boolean(change.stage) && change.stage !== application.stage, interview: Boolean(interview), task: Boolean(task) });
  const { approve, reject, busy, problem } = useDecision(proposal, onDone);
  const askDate = stage !== "saved" && !application.applied_at;
  const count = Object.values(use).filter(Boolean).length;
  const part = (name: keyof typeof use) => ({ on: use[name], onChange: (on: boolean) => setUse({ ...use, [name]: on }) });
  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => {
        const text = values(event);
        const starts = fromLocalInput(text("starts_at"));
        approve(
          {
            kind: "update_application",
            application_id: application.id,
            version: application.version,
            stage: use.stage ? stage : null,
            applied_at: use.stage && askDate ? text("applied_at") : null,
            interview: use.interview
              ? {
                  kind: text("kind") as Schemas["InterviewFields"]["kind"],
                  mode: (text("mode") || null) as Schemas["InterviewFields"]["mode"],
                  starts_at: starts,
                  ends_at: fromLocalInput(text("ends_at")),
                  // An unchanged time keeps the timezone that the email names.
                  timezone: interview && interview.starts_at && toLocalInput(interview.starts_at) === text("starts_at") ? interview.timezone : myTimezone(),
                }
              : null,
            task: use.task ? { title: text("task"), due_at: fromLocalInput(text("due_at")) } : null,
          },
          () => toast(`${application.title} was updated.`, { action: { label: "Open", run: () => router.push(`/applications/${application.id}`) } }),
        );
      }}
    >
      {proposal.changed_since && <p className="text-small">You changed this application after AI read it. Check that this still fits.</p>}
      <Part title="Change the stage" {...part("stage")}>
        <SelectField label="Move to" hint={`Now in ${stageLabel(application.stage)}`} value={stage} onChange={(e) => setStage(e.target.value as Stage)}>
          {STAGES.map((s) => (
            <option key={s.id} value={s.id}>
              {s.label}
            </option>
          ))}
        </SelectField>
        {askDate && <TextField label="Applied on" name="applied_at" type="date" required max={today()} defaultValue={today()} />}
      </Part>
      <Part title="Add an interview" {...part("interview")}>
        <SelectField label="Type" name="kind" defaultValue={interview?.kind ?? "other"}>
          {Object.entries(ROUND_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="How" name="mode" defaultValue={interview?.mode ?? ""}>
          <option value="">Not stated</option>
          {Object.entries(ROUND_MODES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField label="Starts" name="starts_at" type="datetime-local" defaultValue={toLocalInput(interview?.starts_at)} hint="In your own timezone" />
        <TextField label="Ends" name="ends_at" type="datetime-local" defaultValue={toLocalInput(interview?.ends_at)} />
      </Part>
      <Part title="Add a reminder" {...part("task")}>
        <TextField label="Remind me to" name="task" required maxLength={300} defaultValue={task?.title ?? ""} />
        <TextField label="When" name="due_at" type="datetime-local" defaultValue={toLocalInput(task?.due_at)} hint={task && !task.due_at ? "The email names no day" : undefined} />
      </Part>
      <Decide label={count === 1 ? "Save this change" : `Save ${count} changes`} disabled={!count} busy={busy} problem={problem} onReject={reject} rejectLabel="Change nothing" />
    </form>
  );
}
