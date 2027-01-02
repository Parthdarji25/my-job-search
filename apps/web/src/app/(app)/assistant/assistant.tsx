"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { ProblemNote, Working } from "@/components/ai/ask";
import { Outcome } from "@/components/ai/outcome";
import { SuggestionView } from "@/components/ai/suggestion";
import { Page } from "@/components/page";
import { Button } from "@/components/ui/button";
import { TextArea } from "@/components/ui/field";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { isWorking, type Run, suggestionTitle, toProblem, useFollow, useStartRun, useUsage } from "@/lib/agents";
import type { components } from "@/lib/api-types";

interface Turn {
  text: string;
  run: string;
}

const EXAMPLES = ["Which applications got no reply for 14 days?", "What is in the interview stage?", "Find remote Python jobs"];

/** The chat of this visit. It stays while you look at an answer's records, and a reload or sign-out forgets it. */
function useChat() {
  const queries = useQueryClient();
  const turns = useQuery<Turn[]>({ queryKey: ["chat"], queryFn: () => [], initialData: [], staleTime: Infinity, gcTime: Infinity }).data;
  return {
    turns,
    add: (turn: Turn) => queries.setQueryData<Turn[]>(["chat"], (now = []) => [...now, turn]),
    clear: () => queries.setQueryData<Turn[]>(["chat"], []),
    runOf: (turn: Turn) => queries.getQueryData<Run>(["run", "one", turn.run]),
  };
}

/** What an answer said, short enough to send along with the next question. */
function said(run: Run | undefined): string {
  if (run?.proposal) return `Suggested: ${suggestionTitle(run.proposal.suggestion)}`;
  const result = run?.result;
  if (!result) return "No answer";
  if (result.kind === "pack") return `Interview questions for ${result.title} at ${result.company}`;
  if (result.kind === "match") return result.summary;
  return "text" in result ? result.text : "No answer";
}

export function Assistant() {
  const { turns, add, clear, runOf } = useChat();
  const usage = useUsage();
  const queries = useQueryClient();
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const start = useStartRun((run) => {
    queries.setQueryData(["run", "one", run.id], run);
    add({ text, run: run.id });
    setText("");
  });
  const last = turns.at(-1);
  // Follows the last answer, so the button knows when the next question can go.
  const follow = useFollow(last?.run ?? null);
  const busy = start.isPending || isWorking(follow.data);
  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: "end" });
  }, [turns.length, follow.data?.status]);

  const ask = (question: string) => {
    if (!question.trim() || busy) return;
    const history = turns.slice(-3).flatMap((turn): components["schemas"]["ChatTurn"][] => [
      { role: "person", text: turn.text.slice(0, 2000) },
      { role: "assistant", text: said(runOf(turn)).slice(0, 2000) },
    ]);
    setText(question);
    start.mutate({ agent: "assistant", text: question.trim(), history });
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(text);
  };
  return (
    <Page
      fill
      title="Assistant"
      actions={
        turns.length > 0 && (
          <Button look="quiet" disabled={busy} onClick={clear}>
            Start again
          </Button>
        )
      }
    >
      <div className="grid grid-cols-[minmax(0,1fr)] content-start gap-5">
        {turns.length === 0 && (
          <div className="grid gap-4">
            <p className="max-w-prose text-muted">Ask about your applications, find jobs, or paste an email from a recruiter. It can also fit your resume to a job and prepare an interview: name the company. It never changes anything without your approval.</p>
            {usage.data?.ready === false && <p className="max-w-prose text-small">AI is not set up on this server, so only simple questions work, such as these:</p>}
            <ul className="grid justify-items-start gap-2">
              {EXAMPLES.map((example) => (
                <li key={example}>
                  <Button className="text-left" disabled={busy} onClick={() => ask(example)}>
                    {example}
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <ol className="grid grid-cols-[minmax(0,1fr)] gap-8">
          {turns.map((turn) => (
            <li key={turn.run} className="grid grid-cols-[minmax(0,1fr)] gap-3">
              <h2 className="line-clamp-6 font-semibold whitespace-pre-wrap" dir="auto">
                <span className="sr-only">You asked: </span>
                {turn.text}
              </h2>
              <Reply id={turn.run} />
            </li>
          ))}
        </ol>
        <div ref={end} className="scroll-mb-40" />
      </div>
      <form onSubmit={submit} className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-10 -mx-4 -mb-4 grid gap-2 border-t border-line bg-canvas px-4 py-3 md:bottom-0 md:-mx-6 md:-mb-6 md:px-6">
        {start.isError && <ProblemNote problem={toProblem(start.error)} manual="Your question is still here." />}
        <div className="flex items-end gap-2">
          <TextArea
            label="Your question or an email"
            className="flex-1"
            rows={2}
            required
            maxLength={10_000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(event) => {
              // While a word is being composed, Enter belongs to the keyboard, as in Hindi input.
              if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing || matchMedia("(pointer: coarse)").matches) return;
              submit(event);
            }}
          />
          <Button type="submit" look="main" disabled={busy || !text.trim()}>
            Ask
          </Button>
        </div>
      </form>
    </Page>
  );
}

function Reply({ id }: { id: string }) {
  const { data: run, isError, error, refetch, cancel } = useFollow(id);
  if (isError && !run) return <ErrorState error={error} onRetry={() => void refetch()} />;
  if (!run) return <Skeleton className="h-16" />;
  if (isWorking(run)) return <Working agent={{ run, cancel }} />;
  if (run.status === "failed" && run.error) return <ProblemNote problem={run.error} manual="You can find everything on the board and in the lists." />;
  if (run.status === "cancelled" && !run.result && !run.proposal) return <p className="text-small text-muted">You stopped this.</p>;
  return (
    <>
      <Outcome run={run} />
      {run.proposal?.status === "pending" && <SuggestionView run={run} />}
    </>
  );
}
