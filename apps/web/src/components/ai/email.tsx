import { useEffect, useRef, useState } from "react";

import { useAgent } from "@/lib/agents";

import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { TextArea } from "../ui/field";
import { ProblemNote, Working } from "./ask";
import { Outcome } from "./outcome";
import { SuggestionView } from "./suggestion";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** When it is opened from an application, the email is about that one. */
  applicationId?: string;
}

/** A pasted email becomes a suggested stage, interview and reminder. */
export function EmailDialog({ open, onOpenChange, applicationId }: Props) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Paste an email" description="AI reads what a recruiter wrote and suggests what to change. You decide." size="form">
      {open && <ReadEmail applicationId={applicationId} onDone={() => onOpenChange(false)} />}
    </Dialog>
  );
}

function ReadEmail({ applicationId, onDone }: { applicationId?: string; onDone: () => void }) {
  const [text, setText] = useState("");
  const agent = useAgent({ agent: "email", application_id: applicationId }, true);
  const clear = useRef(agent.clear);
  clear.current = agent.clear;
  // The next time this opens, it starts empty. A suggestion that waits is on Home.
  useEffect(() => () => clear.current(), []);
  const run = agent.run;
  const read = run && !agent.working && !agent.problem && run.status !== "cancelled";
  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] content-start gap-4 overflow-y-auto px-4 pt-2 pb-[calc(1rem+env(safe-area-inset-bottom))] md:px-6 md:pb-6">
      {read ? (
        <>
          <Outcome run={run} />
          <SuggestionView key={run.id} run={run} onDone={onDone} />
          {run.result && (
            <Button
              className="justify-self-start"
              onClick={() => {
                setText("");
                agent.clear();
              }}
            >
              Paste another email
            </Button>
          )}
        </>
      ) : (
        <form
          className="grid gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            agent.start({ agent: "email", text, application_id: applicationId ?? null });
          }}
        >
          <TextArea
            data-first
            label="Email from a recruiter"
            required
            rows={10}
            minLength={20}
            maxLength={10_000}
            placeholder="Paste the whole email, with its subject"
            hint="Contact details are removed before AI reads it, and we do not keep the email."
            readOnly={agent.working}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          {agent.problem && <ProblemNote problem={agent.problem} manual="Your text is still here. You can also change the application yourself." />}
          {agent.working ? (
            <Working agent={agent} />
          ) : (
            <Button type="submit" look="main" className="justify-self-start">
              Read the email
            </Button>
          )}
        </form>
      )}
    </div>
  );
}
