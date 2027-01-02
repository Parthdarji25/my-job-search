import Link from "next/link";
import { type ReactNode, useState } from "react";

import { useAgent } from "@/lib/agents";
import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { useResumes } from "@/lib/resumes";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { AskAi } from "../ai/ask";
import { Outcome } from "../ai/outcome";
import { SuggestionView } from "../ai/suggestion";
import { ResumeSelect } from "../resume/select";
import { Button, buttonStyles } from "../ui/button";
import { TextArea } from "../ui/field";
import { ErrorState, Loading } from "../ui/states";
import { appKey, type Detail, LISTS } from "./data";

/** Saves one field of the application. Its version stops it from overwriting a change made elsewhere. */
function useSaveField(application: Detail, message: string, done?: () => void) {
  return useAction(
    (values: Partial<components["schemas"]["ApplicationUpdate"]>) =>
      api.PATCH("/api/applications/{application_id}", {
        params: { path: { application_id: application.id } },
        body: { version: application.version, ...values } as components["schemas"]["ApplicationUpdate"],
      }),
    {
      refresh: [appKey(application.id), ...LISTS, ["resumes"]],
      done: () => {
        toast(message);
        done?.();
      },
    },
  );
}

const Part = ({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) => (
  <section className="grid grid-cols-[minmax(0,1fr)] gap-3">
    <div className="flex min-h-11 items-center justify-between gap-3 lg:min-h-9">
      <h2 className="text-heading font-semibold">{title}</h2>
      {action}
    </div>
    {children}
  </section>
);

export function Documents({ application }: { application: Detail }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-8">
      <ResumePart application={application} />
      <Letter key={application.cover_letter} application={application} />
      <Part title="Saved job description">
        {application.description ? (
          <p className="max-w-prose whitespace-pre-wrap" dir="auto">
            {application.description}
          </p>
        ) : (
          <p className="max-w-prose text-muted">There is no saved copy. Listings disappear, so paste the description under Overview, Edit details, and you can still read it before an interview.</p>
        )}
      </Part>
    </div>
  );
}

function ResumePart({ application }: { application: Detail }) {
  const resumes = useResumes();
  const agent = useAgent({ agent: "tailor", application_id: application.id });
  const [parts, setParts] = useState({ resume: true, letter: true });
  const save = useSaveField(application, "The resume for this application was saved.");
  const ready = resumes.data?.some((r) => r.confirmed_at);
  const chosen = resumes.data?.find((r) => r.id === application.resume_version_id);
  const wanted = (["resume", "letter"] as const).filter((part) => parts[part]);
  const before = agent.run?.proposal;
  let ask: ReactNode;
  if (!ready) {
    ask = (
      <div className="grid justify-items-start gap-3">
        <p className="max-w-prose text-muted">
          {resumes.data?.length ? "Check your resume first. Then AI can fit it to this job, using only what it says." : "Add your resume once. Then AI can fit it to this job, using only what it says."}
        </p>
        <Link href={resumes.data?.[0] ? `/resumes/${resumes.data[0].id}` : "/settings#resumes"} className={buttonStyles({ look: "main" })}>
          {resumes.data?.length ? "Check your resume" : "Add your resume"}
        </Link>
      </div>
    );
  } else if (!application.description) ask = <p className="max-w-prose text-small text-muted">To fit your resume to this job, AI needs the job description. Paste it under Overview, Edit details.</p>;
  else {
    ask = (
      <div className="grid gap-2">
        {!agent.working && (
          <fieldset className="flex flex-wrap gap-x-5">
            <legend className="text-small text-muted">Let AI suggest, from facts in your resume only:</legend>
            {(["resume", "letter"] as const).map((part) => (
              <label key={part} className="flex min-h-11 cursor-pointer items-center gap-2 text-small lg:min-h-8">
                <input type="checkbox" className="size-5 accent-accent" checked={parts[part]} onChange={(e) => setParts({ ...parts, [part]: e.target.checked })} />
                {part === "resume" ? "Changes to my resume" : "A cover letter"}
              </label>
            ))}
          </fieldset>
        )}
        {wanted.length > 0 || agent.working ? (
          <AskAi
            agent={agent}
            ask={{ agent: "tailor", application_id: application.id, resume_id: chosen?.confirmed_at ? chosen.id : null, parts: wanted }}
            label={before ? "Suggest again" : "Suggest changes for this job"}
            look={before ? "plain" : "main"}
            manual="You can still choose a resume and write the letter yourself."
          />
        ) : (
          <p className="text-small text-muted">Choose at least one.</p>
        )}
      </div>
    );
  }
  return (
    <Part title="Resume">
      {resumes.isPending && <Loading className="h-16" />}
      {resumes.isError && <ErrorState error={resumes.error} onRetry={() => void resumes.refetch()} />}
      {resumes.data && (
        <div className="flex flex-wrap items-end gap-3">
          <ResumeSelect className="w-full max-w-sm" value={application.resume_version_id ?? ""} disabled={save.isPending} onChange={(e) => save.mutate({ resume_version_id: e.target.value || null })} />
          {chosen && (
            <Link href={`/resumes/${chosen.id}`} className={buttonStyles({ look: "quiet", className: "max-md:-ml-4" })}>
              Open it
            </Link>
          )}
        </div>
      )}
      {agent.run && !agent.working && (
        <>
          <Outcome run={agent.run} />
          {before?.status === "pending" && <SuggestionView run={agent.run} />}
        </>
      )}
      {resumes.data && ask}
    </Part>
  );
}

function Letter({ application }: { application: Detail }) {
  const [text, setText] = useState<string | null>(null);
  const saved = application.cover_letter;
  const save = useSaveField(application, "The cover letter was saved.", () => setText(null));
  const copy = () =>
    navigator.clipboard.writeText(saved ?? "").then(
      () => toast("The letter was copied."),
      () => toast("Copying is blocked here. Select the text and copy it yourself.", { tone: "error" }),
    );
  if (text !== null) {
    return (
      <Part title="Cover letter">
        <form
          className="grid max-w-prose gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate({ cover_letter: text.trim() || null });
          }}
        >
          <TextArea label="Your letter" autoFocus rows={14} maxLength={20_000} value={text} onChange={(e) => setText(e.target.value)} />
          <div className="flex gap-2">
            <Button type="submit" look="main" disabled={save.isPending}>
              Save letter
            </Button>
            <Button look="quiet" onClick={() => setText(null)}>
              Cancel
            </Button>
          </div>
        </form>
      </Part>
    );
  }
  return (
    <Part
      title="Cover letter"
      action={
        <div className="flex gap-1">
          {saved && (
            <Button look="quiet" onClick={() => void copy()}>
              Copy
            </Button>
          )}
          <Button look="quiet" onClick={() => setText(saved ?? "")}>
            {saved ? "Edit" : "Write one"}
          </Button>
        </div>
      }
    >
      {saved ? (
        <p className="max-w-prose whitespace-pre-wrap" dir="auto">
          {saved}
        </p>
      ) : (
        <p className="text-muted">No letter yet.</p>
      )}
    </Part>
  );
}
