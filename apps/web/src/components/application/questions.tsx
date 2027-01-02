import { ChevronRight } from "lucide-react";
import { type ReactNode, useState } from "react";

import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { toast } from "@/lib/toast";
import { fieldErrors, useAction } from "@/lib/use-action";

import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { SelectField, TextArea, TextField } from "../ui/field";
import { ErrorState, ListSkeleton } from "../ui/states";
import { appKey, LISTS, OUTCOMES, type Question, type Round, ROUND_TYPES, useRounds } from "./data";
import { roundTime } from "./interviews";
import { QuestionHelp } from "./question-help";

export function QuestionsAsked({ id }: { id: string }) {
  const rounds = useRounds(id);
  const [chosen, setChosen] = useState<string | null>(null);
  if (rounds.isPending) return <ListSkeleton heading={false} />;
  if (rounds.isError) return <ErrorState error={rounds.error} onRetry={() => void rounds.refetch()} />;
  // The latest round that has happened is the one people want to fill in.
  const started = rounds.data.filter((r) => r.starts_at && new Date(r.starts_at) < new Date());
  const active = rounds.data.find((r) => r.id === chosen) ?? started.at(-1) ?? rounds.data[0];
  const list = (round: Round) =>
    round.questions.length ? (
      <ul>
        {round.questions.map((q) => (
          <QuestionRow key={q.id} question={q} />
        ))}
      </ul>
    ) : (
      <p className="py-3 text-small text-muted">No questions recorded for this round.</p>
    );
  return (
    <>
      <div className="hidden gap-6 md:grid md:grid-cols-[13rem_1fr]">
        {rounds.data.length > 0 && (
          <div role="group" aria-label="Rounds" className="grid content-start gap-1">
            {rounds.data.map((r) => (
              <button
                key={r.id}
                type="button"
                aria-pressed={r.id === active?.id}
                onClick={() => setChosen(r.id)}
                className="grid rounded-control px-3 py-2 text-left text-small hover:bg-line/60 aria-pressed:bg-line/70"
              >
                <span className="font-medium">
                  {ROUND_TYPES[r.kind]} <span className="font-normal text-muted">{r.questions.length}</span>
                </span>
                <span className="text-muted">{roundTime(r)}</span>
              </button>
            ))}
          </div>
        )}
        <div className={`grid content-start gap-4 ${rounds.data.length ? "" : "col-span-2"}`}>
          {active && list(active)}
          <QuickAdd id={id} round={active} />
        </div>
      </div>
      <div className="grid gap-1 pb-40 md:hidden">
        {rounds.data.map((r) => (
          <details key={r.id} open={r.id === active?.id} className="group border-b border-line">
            <summary
              className="flex min-h-11 cursor-pointer list-none items-center gap-2 font-medium [&::-webkit-details-marker]:hidden"
              onClick={() => setChosen(r.id)}
            >
              <ChevronRight aria-hidden className="size-4 shrink-0 text-muted group-open:rotate-90" />
              {ROUND_TYPES[r.kind]}
              <span className="text-small font-normal text-muted">
                {r.questions.length} {r.questions.length === 1 ? "question" : "questions"}, {roundTime(r)}
              </span>
            </summary>
            {list(r)}
          </details>
        ))}
        {rounds.data.length === 0 && <p className="text-muted">Add the questions you were asked. We create a round for them.</p>}
        <div className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))]">
          <QuickAdd id={id} round={active} />
        </div>
      </div>
    </>
  );
}

/** Type or paste several questions, check the cleaned list, then save them. */
function QuickAdd({ id, round }: { id: string; round: Round | undefined }) {
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<string[] | null>(null);
  const check = useAction(async () => (await api.POST("/api/questions/preview", { body: { text } })).data!.questions, {
    done: (questions) => {
      if (questions.length) setPreview(questions);
      else toast("No questions were found in that text. Put one on each line.", { tone: "error" });
    },
  });
  const save = useAction(
    async (questions: string[]) => {
      if (round) await api.POST("/api/interviews/{interview_id}/questions", { params: { path: { interview_id: round.id } }, body: { questions } });
      else await api.POST("/api/applications/{application_id}/questions", { params: { path: { application_id: id } }, body: { questions } });
    },
    {
      refresh: [appKey(id), ["questions"], ...LISTS],
      done: (_, questions) => {
        toast(`${questions.length} ${questions.length === 1 ? "question was" : "questions were"} saved.`);
        setText("");
        setPreview(null);
      },
    },
  );
  return (
    <form
      className="grid gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        check.mutate();
      }}
    >
      <TextArea
        label={round ? `Add questions from the ${ROUND_TYPES[round.kind]} round` : "Add the questions you were asked"}
        placeholder="One question on each line. Numbers and bullets are removed."
        required
        rows={2}
        maxLength={100_000}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <Button type="submit" look="main" className="justify-self-start" disabled={check.isPending}>
        Check questions
      </Button>
      <Dialog open={Boolean(preview)} onOpenChange={(open) => !open && setPreview(null)} title={`Save ${preview?.length ?? 0} questions?`} description="Edit or remove any before saving." size="form">
        {preview && (
          <>
            <ol className="min-h-0 flex-1 overflow-y-auto px-4 md:px-6">
              {preview.map((question, n) => (
                <li key={n} className="flex items-center gap-2 border-b border-line py-1">
                  <input
                    aria-label={`Question ${n + 1}`}
                    className="min-h-11 min-w-0 flex-1 bg-transparent px-1"
                    value={question}
                    maxLength={2000}
                    onChange={(e) => setPreview(preview.map((q, i) => (i === n ? e.target.value : q)))}
                  />
                  <Button look="quiet" aria-label={`Remove question ${n + 1}`} onClick={() => setPreview(preview.filter((_, i) => i !== n))}>
                    Remove
                  </Button>
                </li>
              ))}
            </ol>
            <div className="flex justify-end border-t border-line px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:px-6">
              <Button
                look="main"
                disabled={save.isPending || !preview.some((q) => q.trim())}
                onClick={() => save.mutate(preview.map((q) => q.trim()).filter(Boolean))}
              >
                Save questions
              </Button>
            </div>
          </>
        )}
      </Dialog>
    </form>
  );
}

interface RowProps {
  question: Question;
  /** Where it was asked. */
  context?: ReactNode;
  /** More buttons beside the edit button. */
  actions?: ReactNode;
  /** Opens under the whole row. */
  below?: ReactNode;
}

export function QuestionRow({ question, context, actions, below }: RowProps) {
  const [editing, setEditing] = useState(false);
  const [helping, setHelping] = useState(false);
  const facts = [
    question.topic,
    question.outcome && `Went ${OUTCOMES[question.outcome as keyof typeof OUTCOMES].toLowerCase()}`,
    question.practice_again && "Practice again",
  ].filter(Boolean);
  return (
    <li className="flex flex-wrap items-start gap-x-2 border-b border-line py-3">
      <div className="min-w-0 flex-1 basis-full md:basis-52">
        <p className="whitespace-pre-wrap" dir="auto">
          {question.question}
        </p>
        <p className="text-small text-muted">
          {context}
          {context && ", "}
          {facts.length ? facts.join(", ") : context ? "no details yet" : "No details yet"}
        </p>
      </div>
      <div className="flex max-md:-ml-4">
        {actions}
        <Button look="quiet" onClick={() => setEditing(true)} aria-label={`Edit question: ${question.question.slice(0, 80)}`}>
          {question.my_answer ? "Edit" : "Add answer"}
        </Button>
        <Button look="quiet" onClick={() => setHelping(true)} aria-label={`AI help with: ${question.question.slice(0, 80)}`}>
          AI help
        </Button>
      </div>
      {below}
      {helping && <QuestionHelp question={question} onClose={() => setHelping(false)} />}
      <Dialog open={editing} onOpenChange={setEditing} title="Question" size="form">
        {editing && <QuestionForm question={question} onDone={() => setEditing(false)} />}
      </Dialog>
    </li>
  );
}

function QuestionForm({ question, onDone }: { question: Question; onDone: () => void }) {
  const path = { params: { path: { question_id: question.id } } };
  const refresh = [["application"], ["questions"]];
  const save = useAction(
    (body: components["schemas"]["QuestionUpdate"]) => api.PATCH("/api/questions/{question_id}", { ...path, body }),
    { refresh, quiet: true, done: onDone },
  );
  const restore = useAction(() => api.POST("/api/questions/{question_id}/restore", path), { refresh });
  const remove = useAction(() => api.DELETE("/api/questions/{question_id}", path), {
    refresh,
    done: () => {
      toast("The question was deleted.", { action: { label: "Undo", run: () => restore.mutate() } });
      onDone();
    },
  });
  const errors = fieldErrors(save.error);
  return (
    <form
      className="flex min-h-0 flex-1 flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const text = (name: string) => String(data.get(name)).trim() || null;
        save.mutate({
          question: text("question") ?? "",
          topic: text("topic"),
          difficulty: text("difficulty"),
          outcome: text("outcome"),
          my_answer: text("my_answer"),
          better_answer: text("better_answer"),
          practice_again: data.get("practice_again") === "on",
        } as components["schemas"]["QuestionUpdate"]);
      }}
    >
      <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 pb-4 md:grid-cols-3 md:px-6">
        <TextArea label="Question" name="question" required maxLength={2000} defaultValue={question.question} error={errors.question} className="md:col-span-3" />
        <TextField label="Topic" name="topic" maxLength={100} placeholder="Databases" defaultValue={question.topic ?? ""} />
        <SelectField label="Difficulty" name="difficulty" defaultValue={question.difficulty ?? ""}>
          <option value="">Not set</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </SelectField>
        <SelectField label="How it went" name="outcome" defaultValue={question.outcome ?? ""}>
          <option value="">Not set</option>
          {Object.entries(OUTCOMES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextArea label="My answer" name="my_answer" rows={4} maxLength={10_000} defaultValue={question.my_answer ?? ""} className="md:col-span-3" />
        <TextArea label="A better answer" name="better_answer" rows={4} maxLength={10_000} defaultValue={question.better_answer ?? ""} className="md:col-span-3" />
        <label className="flex min-h-11 items-center gap-3 md:col-span-3">
          <input type="checkbox" name="practice_again" className="size-5 accent-accent" defaultChecked={question.practice_again} />
          Practice this again
        </label>
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-line px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:px-6">
        <Button look="quiet" className="text-danger" onClick={() => remove.mutate()}>
          Delete
        </Button>
        {save.error && (
          <p role="alert" className="text-small text-danger">
            {save.error.message}
          </p>
        )}
        <Button type="submit" look="main" disabled={save.isPending}>
          Save question
        </Button>
      </div>
    </form>
  );
}
