import { type Agent, useAgent } from "@/lib/agents";
import { agoText, daysSince } from "@/lib/dates";

import { AskAi } from "../ai/ask";
import { Outcome } from "../ai/outcome";

const notes = (agent: Agent) => (agent.run && !agent.working && agent.run.result ? agent.run : null);

/** Likely questions for the next round: the recorded ones, labeled as such, and new ones. */
export function Prepare({ id }: { id: string }) {
  const agent = useAgent({ agent: "interview", application_id: id });
  const pack = notes(agent);
  return (
    <section className="grid grid-cols-[minmax(0,1fr)] gap-3 border-t border-line pt-5">
      <div>
        <h2 className="text-heading font-semibold">Prepare for the next round</h2>
        <p className="max-w-prose text-small text-muted">
          {pack
            ? `Prepared ${agoText(daysSince(pack.updated_at))}. Questions you recorded since then are not in it.`
            : "Likely questions from the job, your resume and the questions you recorded, weak ones first."}
        </p>
      </div>
      {pack && <Outcome run={pack} />}
      <AskAi
        agent={agent}
        ask={{ agent: "interview", action: "pack", application_id: id }}
        label={pack ? "Prepare again" : "Prepare with AI"}
        manual="Practice your recorded questions in the question bank."
      />
    </section>
  );
}
