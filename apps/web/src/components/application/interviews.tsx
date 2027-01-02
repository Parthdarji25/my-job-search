import { useState } from "react";

import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { formatTime, fromLocalInput, myTimezone, toLocalInput } from "@/lib/dates";
import { toast } from "@/lib/toast";
import { fieldErrors, useAction } from "@/lib/use-action";

import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { SelectField, TextField } from "../ui/field";
import { EmptyState, ErrorState, ListSkeleton } from "../ui/states";
import { appKey, LISTS, type Round, ROUND_MODES, ROUND_RESULTS, ROUND_TYPES, useRounds } from "./data";
import { Prepare } from "./prepare";

type Body = components["schemas"]["InterviewFields"];

export const roundTime = (round: Round) => (round.starts_at ? formatTime(round.starts_at) : "Date not set");

/** The round's own clock, shown only when it differs from the reader's. */
function originalTime(round: Round): string | null {
  if (!round.starts_at || round.timezone === myTimezone()) return null;
  const options = { hour: "numeric", minute: "2-digit", day: "numeric", month: "short" } as const;
  const there = new Date(round.starts_at).toLocaleString(undefined, { ...options, timeZone: round.timezone });
  return there === new Date(round.starts_at).toLocaleString(undefined, options) ? null : `${there} in ${round.timezone.replaceAll("_", " ")}`;
}

export function Interviews({ id }: { id: string }) {
  const rounds = useRounds(id);
  const [editing, setEditing] = useState<Round | "new" | null>(null);
  const refresh = [appKey(id), ...LISTS, ["questions"]];
  const restore = useAction(
    (roundId: string) => api.POST("/api/interviews/{interview_id}/restore", { params: { path: { interview_id: roundId } } }),
    { refresh, done: () => toast("The round is back.") },
  );
  const remove = useAction(
    async (round: Round) =>
      (await api.DELETE("/api/interviews/{interview_id}", { params: { path: { interview_id: round.id } } })).data!,
    {
      refresh,
      done: ({ questions_affected: n }, round) =>
        toast(
          `The ${ROUND_TYPES[round.kind]} round was deleted${n ? ` with ${n} ${n === 1 ? "question" : "questions"}` : ""}.`,
          { action: { label: "Undo", run: () => restore.mutate(round.id) } },
        ),
    },
  );
  if (rounds.isPending) return <ListSkeleton heading={false} />;
  if (rounds.isError) return <ErrorState error={rounds.error} onRetry={() => void rounds.refetch()} />;
  return (
    <div className="grid gap-2">
      {rounds.data.length === 0 ? (
        <EmptyState title="No rounds yet" text="Add an interview to see it on Home and in your calendar." action={<Button look="main" onClick={() => setEditing("new")}>Add round</Button>} />
      ) : (
        <Button className="justify-self-end" onClick={() => setEditing("new")}>
          Add round
        </Button>
      )}
      <ul>
        {rounds.data.map((round) => (
          <li key={round.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line py-3">
            <div className="min-w-0 flex-1 basis-60">
              <p className="font-medium">
                {ROUND_TYPES[round.kind]}
                <span className="ml-3 text-small font-normal text-muted">{ROUND_RESULTS[round.result]}</span>
              </p>
              <p className="text-small">{roundTime(round)}</p>
              <p className="text-small text-muted">
                {[
                  originalTime(round),
                  round.mode && ROUND_MODES[round.mode as keyof typeof ROUND_MODES],
                  round.interviewer && `With ${round.interviewer}`,
                  `${round.questions.length} ${round.questions.length === 1 ? "question" : "questions"} recorded`,
                ]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </div>
            <div className="flex max-md:-ml-4">
              <Button look="quiet" onClick={() => setEditing(round)}>
                Edit
              </Button>
              <Button look="quiet" onClick={() => remove.mutate(round)}>
                Delete
              </Button>
            </div>
          </li>
        ))}
      </ul>
      <Dialog open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)} title={editing === "new" ? "Add round" : "Edit round"} size="form">
        {editing && <RoundForm id={id} round={editing === "new" ? null : editing} onDone={() => setEditing(null)} />}
      </Dialog>
      <Prepare id={id} />
    </div>
  );
}

function RoundForm({ id, round, onDone }: { id: string; round: Round | null; onDone: () => void }) {
  const save = useAction(
    (body: Body) =>
      round
        ? api.PATCH("/api/interviews/{interview_id}", { params: { path: { interview_id: round.id } }, body })
        : api.POST("/api/applications/{application_id}/interviews", { params: { path: { application_id: id } }, body }),
    { refresh: [appKey(id), ...LISTS], quiet: true, done: onDone },
  );
  const errors = fieldErrors(save.error);
  return (
    <form
      className="flex min-h-0 flex-1 flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const text = (name: string) => String(data.get(name)).trim() || null;
        const starts = fromLocalInput(text("starts_at") ?? "");
        save.mutate({
          kind: text("kind") as Body["kind"],
          mode: text("mode") as Body["mode"],
          starts_at: starts,
          ends_at: fromLocalInput(text("ends_at") ?? ""),
          // Times are typed on the reader's clock. An unchanged time keeps the timezone it was created with.
          timezone: round && round.starts_at === starts ? round.timezone : myTimezone(),
          interviewer: text("interviewer"),
          result: text("result") as Body["result"],
        });
      }}
    >
      <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 pb-4 md:grid-cols-2 md:px-6">
        <SelectField data-first label="Type" name="kind" defaultValue={round?.kind ?? "technical"}>
          {Object.entries(ROUND_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="How" name="mode" defaultValue={round?.mode ?? ""}>
          <option value="">Not stated</option>
          {Object.entries(ROUND_MODES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField label="Starts" name="starts_at" type="datetime-local" defaultValue={toLocalInput(round?.starts_at)} hint={`Your time, ${myTimezone()}`} error={errors.starts_at} />
        <TextField label="Ends" name="ends_at" type="datetime-local" defaultValue={toLocalInput(round?.ends_at)} error={errors.ends_at} />
        <TextField label="Interviewer (optional)" name="interviewer" maxLength={200} defaultValue={round?.interviewer ?? ""} />
        <SelectField label="Result" name="result" defaultValue={round?.result ?? "pending"}>
          {Object.entries(ROUND_RESULTS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
      </div>
      <div className="flex items-center justify-end gap-3 border-t border-line px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:px-6">
        {save.error && (
          <p role="alert" className="flex-1 text-small text-danger">
            {Object.values(errors)[0] ?? save.error.message}
          </p>
        )}
        <Button type="submit" look="main" disabled={save.isPending}>
          Save round
        </Button>
      </div>
    </form>
  );
}
