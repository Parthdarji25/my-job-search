"use client";

import { useMutation } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";

import { api } from "@/lib/api";
import { isLink, type LinkFields } from "@/lib/job-link";
import { fieldErrors, messageOf } from "@/lib/use-action";

import { Button } from "./ui/button";
import { TextField } from "./ui/field";

interface Props {
  value: string;
  error?: string;
  onChange: (url: string) => void;
  /** Gets what the link says and returns the names of the fields it filled. */
  onRead: (found: LinkFields) => string[];
  /** Opens the field for the job text. */
  onPasteText: () => void;
}

/** A job link that fills the form when its site has an official API. Any other link is kept as it is. */
export function JobLinkField({ value, error, onChange, onRead, onPasteText }: Props) {
  const id = useId();
  const [filled, setFilled] = useState<string[]>([]);
  // The answer arrives later, when the form may hold more than it did at the start.
  const latest = useRef(onRead);
  latest.current = onRead;
  const read = useMutation({ mutationFn: async (url: string) => (await api.POST("/api/job-links", { body: { url } })).data! });
  const run = (url: string) => read.mutate(url.trim(), { onSuccess: (found) => setFilled(latest.current(found)) });

  const found = value ? read.data : undefined;
  const failed = Boolean(value) && read.isError;
  let message = "A Greenhouse, Lever or Ashby link fills in this form.";
  if (failed) message = fieldErrors(read.error).url ?? messageOf(read.error);
  else if (read.isPending) message = "Reading the link";
  else if (found && !found.supported) message = "We keep this link, but cannot read that site. Type the title and company yourself, and paste the job text so you still have it when the page is gone.";
  else if (found) message = filled.length ? `Filled in from ${found.source}: ${filled.join(", ")}. Check them before you save.` : "You had already filled in everything this link says.";

  return (
    <div className="grid gap-1">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2">
        <TextField
          label="Job link (optional)"
          type="url"
          inputMode="url"
          placeholder="https://"
          autoComplete="off"
          value={value}
          error={error}
          {...(!error && { "aria-describedby": id })}
          onChange={(event) => {
            read.reset();
            onChange(event.target.value);
          }}
          onPaste={(event) => {
            const text = event.clipboardData.getData("text").trim();
            if (!isLink(text)) return;
            event.preventDefault();
            onChange(text);
            run(text);
          }}
          onKeyDown={(event) => {
            // Enter reads the link. Ctrl or Cmd with Enter still saves the form.
            if (event.key !== "Enter" || event.ctrlKey || event.metaKey || !isLink(value)) return;
            event.preventDefault();
            if (!read.isPending) run(value);
          }}
        />
        <Button className="mt-6 self-start" disabled={!isLink(value) || read.isPending} onClick={() => run(value)}>
          Fill in
        </Button>
      </div>
      <p id={id} role="status" className={`text-small ${failed ? "text-danger" : "text-muted"}`}>
        {message}
      </p>
      {found && !found.supported && (
        <button type="button" className="min-h-11 justify-self-start text-small font-medium text-accent underline lg:min-h-6" onClick={onPasteText}>
          Paste the job text
        </button>
      )}
    </div>
  );
}
