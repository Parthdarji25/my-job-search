import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type Ref, useRef } from "react";

import { againText, toProblem, useUsage } from "@/lib/agents";
import { api } from "@/lib/api";
import type { JobFields } from "@/lib/job-link";

import { Button } from "./ui/button";
import { TextArea } from "./ui/field";

const SHORTEST = 40;

interface Props {
  ref: Ref<HTMLTextAreaElement>;
  value: string;
  error?: string;
  onChange: (event: { target: { value: string } }) => void;
  /** Gets what the text states and returns the names of the fields it filled. */
  onRead: (found: JobFields) => string[];
}

/** The text of a listing. AI can fill in the form from it, and the text is kept with the job either way. */
export function JobTextField({ ref, value, error, onChange, onRead }: Props) {
  const queries = useQueryClient();
  const ready = useUsage().data?.ready !== false;
  // The answer arrives later, when the form may hold more than it did at the start.
  const latest = useRef(onRead);
  latest.current = onRead;
  const read = useMutation({
    mutationFn: async (text: string) => {
      const found = (await api.POST("/api/job-text", { body: { text } })).data!;
      return latest.current(found);
    },
    onSettled: () => void queries.invalidateQueries({ queryKey: ["ai-usage"] }),
  });
  const problem = read.isError ? toProblem(read.error) : null;
  let message = ready ? "We keep it with the job. AI can also fill in the form from it." : "We keep it with the job, so you can read it after the listing is gone.";
  if (read.isPending) message = "AI is reading the text";
  else if (problem) message = `${problem.message} ${againText(problem.again_at)} Your text is kept. Type the details yourself.`;
  else if (read.data) message = read.data.length ? `Filled in by AI: ${read.data.join(", ")}. Check them before you save.` : "The text says nothing about the fields that are still empty.";
  return (
    <div className="grid gap-2">
      <TextArea
        ref={ref}
        label="Job description"
        rows={5}
        maxLength={50_000}
        placeholder="Paste the whole listing"
        value={value}
        error={error}
        onChange={(event) => {
          read.reset();
          onChange(event);
        }}
      />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        {ready && (
          <Button disabled={value.trim().length < SHORTEST || read.isPending} onClick={() => read.mutate(value)}>
            Fill in from this text
          </Button>
        )}
        <p role="status" className={`min-w-0 flex-1 basis-60 text-small ${problem ? "text-danger" : "text-muted"}`}>
          {message}
        </p>
      </div>
    </div>
  );
}
