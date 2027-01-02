import { useAgent, useUsage } from "@/lib/agents";

import { ProblemNote, Working } from "../ai/ask";
import { Outcome } from "../ai/outcome";
import { SuggestionView } from "../ai/suggestion";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import type { Question } from "./data";

const HELP = [
  { action: "topic", label: "Suggest a topic", needsAi: false },
  { action: "answer", label: "Improve my answer", needsAi: true },
  { action: "follow_ups", label: "Suggest follow-up questions", needsAi: true },
] as const;

/** AI help with one recorded question. Each result is checked and saved by the person. */
export function QuestionHelp({ question, onClose }: { question: Question; onClose: () => void }) {
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()} title="Help with this question" size="form">
      <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 pb-6 md:px-6">
        <div>
          <p className="font-medium whitespace-pre-wrap" dir="auto">
            {question.question}
          </p>
          <p className="line-clamp-4 text-small text-muted" dir="auto">
            {question.my_answer ? `You answered: ${question.my_answer}` : "You have not written down your answer. With it, the help fits you better."}
          </p>
        </div>
        <Help id={question.id} />
      </div>
    </Dialog>
  );
}

function Help({ id }: { id: string }) {
  const agent = useAgent({ agent: "interview", question_id: id });
  const ready = useUsage().data?.ready !== false;
  if (agent.working) return <Working agent={agent} />;
  const run = agent.run;
  return (
    <>
      {agent.problem && <ProblemNote problem={agent.problem} manual="You can write the topic and the answer yourself with Edit." />}
      {run && <Outcome run={run} />}
      {run?.proposal?.status === "pending" && <SuggestionView key={run.id} run={run} />}
      <div className="flex flex-wrap gap-2">
        {HELP.filter((h) => ready || !h.needsAi).map(({ action, label }) => (
          <Button key={action} onClick={() => agent.start({ agent: "interview", action, question_id: id })}>
            {label}
          </Button>
        ))}
      </div>
      {!ready && <p className="text-small text-muted">AI is not set up on this server, so topics come from simple rules. You can write the answer yourself with Edit.</p>}
    </>
  );
}
