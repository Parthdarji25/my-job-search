import type { ReactNode } from "react";

import { type Agent, againText, type Ask, type Problem, type Run, useUsage } from "@/lib/agents";

import { Button, type ButtonProps } from "../ui/button";

/** Everything that AI wrote stands behind this line with this note, so nobody takes it for a record. */
export function FromAi({ run, byRules = false, children }: { run: Pick<Run, "used_backup">; byRules?: boolean; children: ReactNode }) {
  const note = byRules ? "Worked out with simple rules, without AI." : "Written by AI. Check it before you use it.";
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 border-l-2 border-field-line pl-4">
      <p className="text-tiny text-muted">
        {note}
        {run.used_backup && !byRules && " Using a backup model, so check it with more care."}
      </p>
      {children}
    </div>
  );
}

export function Working({ agent }: { agent: Pick<Agent, "run" | "cancel"> }) {
  return (
    <div role="status" className="flex min-h-11 items-center gap-3 border-l-2 border-field-line pl-4 text-small">
      <span aria-hidden className="size-2 shrink-0 animate-pulse rounded-full bg-ink" />
      <span className="min-w-0 flex-1">
        {agent.run?.progress ?? "Starting"}. <span className="text-muted">This takes up to a minute. You can leave this page.</span>
      </span>
      {agent.run && (
        <Button look="quiet" onClick={agent.cancel}>
          Cancel
        </Button>
      )}
    </div>
  );
}

export function ProblemNote({ problem, manual }: { problem: Problem; manual?: string }) {
  return (
    <div role="alert" className="grid gap-1 border-l-2 border-danger pl-4 text-small">
      <p>
        {problem.message} {againText(problem.again_at)}
      </p>
      {manual && <p className="text-muted">{manual}</p>}
    </div>
  );
}

interface Props {
  agent: Agent;
  ask: Ask;
  label: string;
  /** What the person can do when AI cannot help. */
  manual: string;
  /** False for tasks that simple rules can do as well. */
  needsAi?: boolean;
  look?: ButtonProps["look"];
}

/** The one way to ask AI: a button, then its progress, then what went wrong. The outcome is shown by the screen. */
export function AskAi({ agent, ask, label, manual, needsAi = true, look }: Props) {
  const usage = useUsage();
  if (agent.working) return <Working agent={agent} />;
  if (needsAi && usage.data?.ready === false) return <p className="text-small text-muted">AI is not set up on this server. {manual}</p>;
  return (
    <div className="grid justify-items-start gap-3">
      {agent.problem && <ProblemNote problem={agent.problem} manual={manual} />}
      <Button look={look} onClick={() => agent.start(ask)}>
        {agent.problem ? "Try again" : label}
      </Button>
    </div>
  );
}
