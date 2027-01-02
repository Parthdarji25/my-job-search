import Link from "next/link";
import { useRouter } from "next/navigation";
import { Fragment, type ReactNode, useState } from "react";

import { type Proposal, type Run, useDecision } from "@/lib/agents";
import type { components } from "@/lib/api-types";
import { diffWords } from "@/lib/diff";
import { SECTIONS } from "@/lib/resumes";
import { toast } from "@/lib/toast";
import { useWide } from "@/lib/use-wide";

import { useDetail } from "../application/data";
import { Button } from "../ui/button";
import { TextArea, TextField } from "../ui/field";
import { FromAi, ProblemNote } from "./ask";
import { LeftOut, Notices } from "./outcome";
import { Proofs } from "./suggestion";

type Schemas = components["schemas"];
type Tailored = Schemas["TailoredResume"];
type Change = Schemas["SuggestedLine"];
interface Choice {
  use: boolean;
  text: string;
}

/** The two wordings of one line. Words that change are marked in both, without relying on color. */
export function Wording({ before, after, side }: { before: string; after: string; side: "before" | "after" }) {
  return (
    <p dir="auto">
      {diffWords(before, after).map(({ kind, text }, n) => {
        if (kind === "same") return <span key={n}>{text}</span>;
        if (kind !== (side === "before" ? "removed" : "added")) return null;
        // The space after the last word stays outside, so the line under the words ends with them.
        const words = text.trimEnd();
        return (
          <Fragment key={n}>
            {kind === "removed" ? <del className="text-muted">{words}</del> : <ins className="font-semibold decoration-2 underline-offset-4">{words}</ins>}
            {text.slice(words.length)}
          </Fragment>
        );
      })}
    </p>
  );
}

/** Why the change helps, what proves it, and the words that only the person can confirm. */
function Reasons({ change }: { change: Change }) {
  return (
    <div className="grid gap-1 text-small text-muted">
      {change.from_job.length > 0 && (
        <p className="text-ink">
          <strong className="font-semibold">Is this true?</strong> Your resume never says {change.from_job.map((word) => `“${word}”`).join(", ")}. Only the job does.
        </p>
      )}
      {change.why && <p>{change.why}</p>}
      {change.proof.length > 0 && <p>Your resume: {change.proof.join(" / ")}</p>}
    </div>
  );
}

function Suggested({ change, choice, onChange }: { change: Change; choice: Choice; onChange: (choice: Choice) => void }) {
  const [editing, setEditing] = useState(false);
  return (
    <div className="grid content-start gap-2">
      {editing ? (
        <TextArea label="Your wording" rows={4} maxLength={1000} autoFocus value={choice.text} onChange={(e) => onChange({ use: true, text: e.target.value })} />
      ) : (
        <Wording before={change.before} after={choice.text} side="after" />
      )}
      <Reasons change={change} />
      <Button look="quiet" className="-ml-4 justify-self-start" onClick={() => setEditing(!editing)}>
        {editing ? "Done" : "Change the wording"}
      </Button>
    </div>
  );
}

/** Resume changes and a letter, next to what the person has now. Nothing is saved before the last button. */
export function TailoredReview({ run, proposal, tailored }: { run: Run; proposal: Proposal; tailored: Tailored }) {
  const router = useRouter();
  const beside = useWide("(width >= 48rem)");
  const application = proposal.application!;
  const earlier = useDetail(application.id).data?.cover_letter;
  // A change that needs a fact from the person starts switched off.
  const [choices, setChoices] = useState<Record<string, Choice>>(() => Object.fromEntries(tailored.changes.map((c) => [c.line_id, { use: !c.from_job.length, text: c.after }])));
  const [letter, setLetter] = useState<Choice>({ use: Boolean(tailored.letter), text: tailored.letter ?? "" });
  const [name, setName] = useState(tailored.name);
  const { approve, reject, busy, problem } = useDecision(proposal, () => router.push(`/applications/${application.id}?tab=documents`));
  const choose = (id: string) => (choice: Choice) => setChoices({ ...choices, [id]: choice });
  const used = tailored.changes.filter((c) => choices[c.line_id]!.use);
  const parts = [used.length && `${used.length} ${used.length === 1 ? "change" : "changes"}`, letter.use && letter.text.trim() && "the letter"].filter(Boolean);

  const save = () =>
    approve(
      {
        kind: "tailored_resume",
        version: application.version,
        name: name.trim() || tailored.name,
        changes: used.map((c) => ({ line_id: c.line_id, text: choices[c.line_id]!.text.trim() })),
        letter: letter.use ? letter.text.trim() || null : null,
      },
      () => toast(used.length ? `Saved as “${name.trim() || tailored.name}”. This application now uses it.` : "The letter was saved with this application."),
    );

  const letterField = (
    <div className="grid max-w-prose gap-2">
      {earlier && letter.use && <p className="text-small">This replaces the letter that you saved with this application.</p>}
      <TextArea label="Cover letter" rows={14} maxLength={20_000} value={letter.text} onChange={(e) => setLetter({ use: true, text: e.target.value })} />
      {tailored.sentences.some((s) => s.from_job.length) && (
        <p className="text-small">
          <strong className="font-semibold">Is this true?</strong> Only the job says {[...new Set(tailored.sentences.flatMap((s) => s.from_job))].map((word) => `“${word}”`).join(", ")}. Your resume does not.
        </p>
      )}
      <Proofs sentences={tailored.sentences} />
    </div>
  );
  const finish = (
    <section className="grid max-w-prose gap-4 border-t border-line pt-5">
      {used.length > 0 && (
        <TextField label="Name of the new version" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} hint={`“${tailored.resume_name}” stays as it is.`} />
      )}
      {problem && <ProblemNote problem={problem} />}
      <div className="flex flex-wrap items-center gap-2">
        <Button look="main" disabled={busy || !parts.length} onClick={save}>
          {parts.length ? `Save ${parts.join(" and ")}` : "Nothing chosen"}
        </Button>
        <Button look="quiet" disabled={busy} onClick={reject}>
          Keep everything as it is
        </Button>
      </div>
    </section>
  );
  const shared: LayoutProps = { tailored, choices, choose, letter, setLetter, letterField, finish };
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6">
      <p className="text-small text-muted">
        For{" "}
        <Link href={`/applications/${application.id}`} className="font-medium text-ink underline underline-offset-2">
          {application.title}
        </Link>
        , {application.company}. Nothing is saved until you choose to.
      </p>
      <FromAi run={run}>
        {proposal.changed_since && <p className="text-small">You changed this application after AI read it. Check that this still fits.</p>}
        <Notices notices={tailored.notices} />
        <LeftOut removed={tailored.removed} />
      </FromAi>
      {beside ? <Beside {...shared} /> : <OneByOne {...shared} />}
    </div>
  );
}

interface LayoutProps {
  tailored: Tailored;
  choices: Record<string, Choice>;
  choose: (id: string) => (choice: Choice) => void;
  letter: Choice;
  setLetter: (choice: Choice) => void;
  letterField: ReactNode;
  /** The name of the new version and the last button. */
  finish: ReactNode;
}

const box = "size-5 shrink-0 accent-accent";

/** Wide screens: the line as it is on the left, the suggestion on the right. */
function Beside({ tailored, choices, choose, letter, setLetter, letterField, finish }: LayoutProps) {
  return (
    <>
      {tailored.changes.length > 0 && (
        <section className="grid gap-2">
          <h2 className="text-heading font-semibold">Resume</h2>
          <table className="w-full table-fixed text-left">
            <thead className="text-small text-muted">
              <tr className="border-b border-line">
                <th scope="col" className="w-14 py-2 font-normal">
                  Use
                </th>
                <th scope="col" className="py-2 pr-8 font-normal">
                  Now, in “{tailored.resume_name}”
                </th>
                <th scope="col" className="py-2 font-normal">
                  Suggested
                </th>
              </tr>
            </thead>
            <tbody>
              {tailored.changes.map((change) => {
                const choice = choices[change.line_id]!;
                return (
                  <tr key={change.line_id} className="border-b border-line align-top">
                    <td className="py-4">
                      <label className="flex min-h-11 items-start lg:min-h-6">
                        <span className="sr-only">Use this change: {change.after}</span>
                        <input type="checkbox" className={box} checked={choice.use} onChange={(e) => choose(change.line_id)({ ...choice, use: e.target.checked })} />
                      </label>
                    </td>
                    <td className="py-4 pr-8">
                      <p className="pb-1 text-tiny text-muted">{SECTIONS[change.section as keyof typeof SECTIONS] ?? change.section}</p>
                      <Wording before={change.before} after={choice.text} side="before" />
                    </td>
                    <td className={`py-4 ${choice.use ? "" : "text-muted"}`}>
                      <Suggested change={change} choice={choice} onChange={choose(change.line_id)} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      )}
      {tailored.letter && (
        <section className="grid gap-3">
          <label className="flex min-h-11 cursor-pointer items-center gap-3 text-heading font-semibold lg:min-h-9">
            <input type="checkbox" className={box} checked={letter.use} onChange={(e) => setLetter({ ...letter, use: e.target.checked })} />
            Save a cover letter
          </label>
          {letterField}
        </section>
      )}
      {finish}
    </>
  );
}

/** Phones: one decision at a time. The steps use the same mark as the stage rail. */
function OneByOne({ tailored, choices, choose, letter, setLetter, letterField, finish }: LayoutProps) {
  const [step, setStep] = useState(0);
  const total = tailored.changes.length + (tailored.letter ? 1 : 0);
  const change = tailored.changes[step];
  const decide = (use: boolean) => {
    if (change) choose(change.line_id)({ ...choices[change.line_id]!, use });
    else setLetter({ ...letter, use });
    setStep(step + 1);
  };
  if (step >= total) {
    return (
      <>
        <h2 className="text-heading font-semibold">Your choices</h2>
        <ul className="grid border-t border-line">
          {tailored.changes.map((c, n) => (
            <li key={c.line_id}>
              <button type="button" className="grid min-h-11 w-full gap-0.5 border-b border-line py-2 text-left" onClick={() => setStep(n)}>
                <span className="text-tiny text-muted">{choices[c.line_id]!.use ? "Use" : "Skip"}</span>
                <span className={`line-clamp-2 text-small ${choices[c.line_id]!.use ? "" : "text-muted"}`}>{choices[c.line_id]!.text}</span>
              </button>
            </li>
          ))}
          {tailored.letter && (
            <li>
              <button type="button" className="grid min-h-11 w-full gap-0.5 border-b border-line py-2 text-left" onClick={() => setStep(total - 1)}>
                <span className="text-tiny text-muted">{letter.use ? "Use" : "Skip"}</span>
                <span className="text-small">Cover letter</span>
              </button>
            </li>
          )}
        </ul>
        {finish}
      </>
    );
  }
  return (
    <section className="grid gap-4 pb-20">
      <div className="grid gap-2">
        <h2 className="text-heading font-semibold">{change ? `Change ${step + 1} of ${total}` : "Cover letter"}</h2>
        <span aria-hidden className="flex gap-0.5">
          {Array.from({ length: total }, (_, n) => (
            <span key={n} className={`h-1 flex-1 rounded-full ${n <= step ? "bg-ink" : "bg-line"}`} />
          ))}
        </span>
      </div>
      {change ? (
        <>
          <div className="grid gap-1">
            <p className="text-tiny text-muted">Now, in {SECTIONS[change.section as keyof typeof SECTIONS] ?? change.section}</p>
            <Wording before={change.before} after={choices[change.line_id]!.text} side="before" />
          </div>
          <div className="grid gap-1 border-t border-line pt-3">
            <p className="text-tiny text-muted">Suggested</p>
            <Suggested key={change.line_id} change={change} choice={choices[change.line_id]!} onChange={choose(change.line_id)} />
          </div>
        </>
      ) : (
        letterField
      )}
      <div className="fixed inset-x-0 bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-10 flex gap-2 border-t border-line bg-surface px-4 py-3">
        {step > 0 && (
          <Button look="quiet" onClick={() => setStep(step - 1)}>
            Back
          </Button>
        )}
        <Button className="flex-1" onClick={() => decide(false)}>
          Skip
        </Button>
        <Button look="main" className="flex-1" onClick={() => decide(true)}>
          Use it
        </Button>
      </div>
    </section>
  );
}
