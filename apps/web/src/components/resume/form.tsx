import { useEffect, useState } from "react";

import { type ResumeData, tidy } from "@/lib/resumes";
import { messageOf } from "@/lib/use-action";

import { Button } from "../ui/button";
import { TextField } from "../ui/field";
import { ResumeEditor } from "./editor";

interface Props {
  name: string;
  data: ResumeData;
  label: string;
  /** Saving makes sense before anything was changed, as for a resume that was just read. */
  ready?: boolean;
  saving: boolean;
  error: unknown;
  onSave: (resume: { name: string; data: ResumeData }) => void;
  /** Says when there is something that was not saved yet. */
  onChanged?: (changed: boolean) => void;
}

/** A resume with its name and the button that saves it. The button stays in reach on a long resume. */
export function ResumeForm({ name, data, label, ready, saving, error, onSave, onChanged }: Props) {
  const [values, setValues] = useState({ name, data });
  const changed = JSON.stringify(values) !== JSON.stringify({ name, data });
  useEffect(() => onChanged?.(changed), [changed, onChanged]);
  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [changed]);
  const empty = !values.data.sections.some((s) => s.lines.some((l) => l.text.trim()));
  return (
    <form
      className="grid grid-cols-[minmax(0,1fr)] gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        onSave({ name: values.name.trim(), data: tidy(values.data) });
      }}
      onKeyDown={(event) => {
        if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) event.currentTarget.requestSubmit();
      }}
    >
      <TextField label="Name of this version" hint="Only you see it" required maxLength={120} className="max-w-md print:hidden" value={values.name} onChange={(e) => setValues({ ...values, name: e.target.value })} />
      <ResumeEditor data={values.data} update={(change) => setValues((now) => ({ ...now, data: change(now.data) }))} />
      {(ready || changed) && (
        <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-10 -mx-4 grid gap-2 border-t border-line bg-canvas px-4 py-3 md:bottom-0 md:-mx-6 md:px-6 print:hidden">
          {error !== null && error !== undefined && (
            <p role="alert" className="text-small text-danger">
              {messageOf(error)} Nothing you typed was lost.
            </p>
          )}
          <div className="flex items-center gap-3">
            <Button type="submit" look="main" disabled={saving || empty}>
              {saving ? "Saving" : label}
            </Button>
            <p role="status" className="text-small text-muted">
              {empty ? "Add at least one line." : changed ? "Not saved yet" : ""}
            </p>
          </div>
        </div>
      )}
    </form>
  );
}
