"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { api, ApiError } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { fromLocalInput, today } from "@/lib/dates";
import { readDraft, saveDraft } from "@/lib/drafts";
import { fillEmpty } from "@/lib/job-link";
import { CURRENCIES } from "@/lib/jobs";
import { type Stage, stageLabel, STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";

import { JobLinkField } from "./job-link-field";
import { JobTextField } from "./job-text-field";
import { ResumeSelect } from "./resume/select";
import { Button, buttonStyles } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { SelectField, TextArea, TextField } from "./ui/field";

type Body = components["schemas"]["ApplicationCreate"];

const blank = {
  applied: false,
  stage: "applied" as Stage,
  title: "",
  company: "",
  applied_at: "",
  applied_via: "",
  url: "",
  location: "",
  work_mode: "",
  employment_type: "",
  salary_min: "",
  salary_max: "",
  salary_currency: "",
  salary_period: "",
  source: "",
  description: "",
  resume_version_id: "",
  next_follow_up_at: "",
  contact_name: "",
  contact_role: "",
  contact_email: "",
  note: "",
};
type Form = typeof blank;
type TextName = Exclude<keyof Form, "applied" | "stage">;

/** Fields outside "More details". */
const UP_FRONT = new Set(["applied", "stage", "title", "company", "applied_at", "applied_via", "url", "description"]);
const hasContent = (form: Form) =>
  (Object.keys(blank) as (keyof Form)[]).some((k) => k !== "applied" && k !== "stage" && k !== "applied_at" && form[k]);

function toBody(form: Form, allowDuplicate: boolean): Body {
  const { applied, stage, applied_at, applied_via, title, company, next_follow_up_at, contact_name, contact_role, contact_email, ...rest } = form;
  const filled = Object.fromEntries(Object.entries(rest).filter(([, value]) => value.trim()));
  return {
    ...filled,
    title,
    company,
    stage: applied ? stage : "saved",
    ...(applied ? { applied_at: applied_at || today(), applied_via: applied_via || null } : {}),
    next_follow_up_at: fromLocalInput(next_follow_up_at),
    contact: contact_name.trim() ? { name: contact_name, role: contact_role.trim() || null, email: contact_email.trim() || null } : null,
    allow_duplicate: allowDuplicate,
  } as Body;
}

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  userId: string;
}

export function AddApplication({ open, onOpenChange, userId }: Props) {
  const queries = useQueryClient();
  const [form, setForm] = useState<Form>(blank);
  const [restored, setRestored] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const [pasting, setPasting] = useState(false);
  const titleRef = useRef<HTMLInputElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);
  // One key per form content, so a double click or a retry saves one record.
  const attempt = useRef({ content: "", key: "" });

  const save = useMutation({
    mutationFn: async ({ allowDuplicate }: { again: boolean; allowDuplicate: boolean }) => {
      const body = toBody(form, allowDuplicate);
      const content = JSON.stringify(body);
      if (attempt.current.content !== content) attempt.current = { content, key: crypto.randomUUID() };
      return (await api.POST("/api/applications", { body, params: { header: { "Idempotency-Key": attempt.current.key } } })).data!;
    },
    onSuccess: ({ application }, { again }) => {
      saveDraft(userId, "add", null);
      attempt.current = { content: "", key: "" };
      setRestored(false);
      for (const key of ["applications", "home"]) void queries.invalidateQueries({ queryKey: [key] });
      application.notices.forEach((notice) => toast(notice));
      const message = `${application.title} at ${application.company} was added to ${stageLabel(application.stage)}.`;
      if (again) {
        setForm({ ...blank, applied: form.applied, stage: form.stage, applied_at: form.applied_at, source: form.source });
        setAnnouncement(message);
        titleRef.current?.focus();
      } else {
        setForm(blank);
        toast(message);
        onOpenChange(false);
      }
    },
  });

  useEffect(() => {
    if (!open) return;
    const draft = readDraft<Form>(userId, "add");
    setRestored(Boolean(draft));
    setForm({ ...blank, applied_at: today(), ...draft });
    setPasting(Boolean(draft?.description));
    setAnnouncement("");
  }, [open, userId]);

  const change = (values: Partial<Form>) => {
    const next = { ...form, ...values };
    setForm(next);
    saveDraft(userId, "add", hasContent(next) ? next : null);
    if (save.isError) save.reset();
  };
  const submit = (event: FormEvent, again = false) => {
    event.preventDefault();
    if (!save.isPending && formRef.current?.reportValidity()) save.mutate({ again, allowDuplicate: false });
  };

  const showText = () => {
    flushSync(() => setPasting(true));
    textRef.current?.focus();
  };

  const error = save.error instanceof ApiError ? save.error : null;
  const duplicate = error?.code === "duplicate" ? error.fields : null;
  const more = Object.entries(form).filter(([name, value]) => value && !UP_FRONT.has(name)).length;
  const text = (name: TextName) => ({
    value: form[name],
    onChange: (e: { target: { value: string } }) => change({ [name]: e.target.value }),
    error: duplicate ? undefined : error?.fields[name],
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Add a job" size="form">
      <form
        ref={formRef}
        onSubmit={submit}
        onKeyDown={(event) => {
          if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) submit(event);
        }}
        className="flex min-h-0 flex-1 flex-col"
      >
        <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 pb-4 md:grid-cols-2 md:px-6">
          <fieldset className="grid grid-cols-2 gap-1 rounded-control border border-line bg-canvas p-1 md:col-span-2">
            <legend className="sr-only">Have you applied?</legend>
            {[false, true].map((applied) => (
              <label
                key={String(applied)}
                className="flex min-h-11 cursor-pointer items-center justify-center rounded-control border border-transparent px-2 text-center text-small text-muted has-checked:border-field-line has-checked:bg-surface has-checked:font-medium has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-accent lg:min-h-9"
              >
                <input
                  type="radio"
                  name="applied"
                  className="sr-only"
                  checked={form.applied === applied}
                  onChange={() => change({ applied })}
                />
                {applied ? "I already applied" : "I want to apply"}
              </label>
            ))}
          </fieldset>
          {restored && (
            <p className="text-small text-muted md:col-span-2">
              We restored what you typed earlier.{" "}
              <button
                type="button"
                className="min-h-6 font-medium text-accent underline"
                onClick={() => {
                  setForm({ ...blank, applied_at: today() });
                  saveDraft(userId, "add", null);
                  setRestored(false);
                }}
              >
                Start empty
              </button>
            </p>
          )}
          <div className="md:col-span-2">
            <JobLinkField
              {...text("url")}
              onChange={(url) => change({ url })}
              onRead={(found) => {
                // "Save and add another" can empty the form while a link is being read.
                if (!form.url) return [];
                if (!found.supported) {
                  setPasting(true);
                  return [];
                }
                const { values, names } = fillEmpty(form, found);
                change({ url: found.url, ...values });
                return names;
              }}
            />
            {pasting ? (
              <div className="mt-3">
                <JobTextField
                  ref={textRef}
                  {...text("description")}
                  onRead={(found) => {
                    if (!form.description) return [];
                    const { values, names } = fillEmpty(form, found);
                    change({ ...(found.url && !form.url && { url: found.url }), ...values });
                    return names;
                  }}
                />
              </div>
            ) : (
              <button type="button" className="min-h-11 text-small font-medium text-accent underline lg:min-h-7" onClick={showText}>
                {form.description ? "Show the job description" : "Or paste the job text"}
              </button>
            )}
          </div>
          <TextField ref={titleRef} data-first label="Job title" required maxLength={500} autoComplete="off" {...text("title")} />
          <TextField label="Company" required maxLength={300} autoComplete="off" {...text("company")} />
          {form.applied && (
            <>
              <TextField label="Applied on" type="date" max={today()} required {...text("applied_at")} />
              <TextField label="Where you applied" placeholder="Company site, referral" maxLength={100} {...text("applied_via")} />
              <SelectField label="Stage now" value={form.stage} onChange={(e) => change({ stage: e.target.value as Stage })}>
                {STAGES.filter((s) => s.id !== "saved").map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </SelectField>
            </>
          )}
          <details className="group md:col-span-2" open={Boolean(error && !duplicate && Object.keys(error.fields).length) || undefined}>
            <summary className="flex min-h-11 cursor-pointer items-center text-small font-medium text-accent">
              More details {more ? `(${more} filled in)` : "(optional)"}
            </summary>
            <div className="grid gap-4 pt-2 md:grid-cols-2">
              <TextField label="Location" {...text("location")} />
              <SelectField label="Work mode" {...text("work_mode")}>
                <option value="">Not stated</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On site</option>
              </SelectField>
              <TextField label="Job type" placeholder="Full-time" maxLength={40} {...text("employment_type")} />
              <TextField label="Salary from" inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" {...text("salary_min")} />
              <TextField label="Salary to" inputMode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" {...text("salary_max")} />
              <SelectField label="Currency" {...text("salary_currency")}>
                <option value="">Not stated</option>
                {[...new Set([...CURRENCIES, form.salary_currency].filter(Boolean))].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </SelectField>
              <SelectField label="Paid per" {...text("salary_period")}>
                <option value="">Not stated</option>
                <option value="year">Year</option>
                <option value="month">Month</option>
                <option value="day">Day</option>
                <option value="hour">Hour</option>
              </SelectField>
              <TextField label="Found on" placeholder="LinkedIn, a friend" maxLength={100} {...text("source")} />
              <ResumeSelect {...text("resume_version_id")} />
              <TextField label="Next follow-up" type="datetime-local" {...text("next_follow_up_at")} />
              <TextField label="Contact name" maxLength={200} autoComplete="off" {...text("contact_name")} />
              <TextField label="Contact role" placeholder="Recruiter" maxLength={200} {...text("contact_role")} />
              <TextField label="Contact email" type="email" autoComplete="off" {...text("contact_email")} error={error?.fields["contact.email"]} />
              <TextArea label="Note" className="md:col-span-2" maxLength={20_000} {...text("note")} />
            </div>
          </details>
        </div>
        <div className="border-t border-line px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:px-6">
          <p role="status" className="sr-only">
            {announcement}
          </p>
          {announcement && !error && <p className="pb-2 text-small text-muted">{announcement}</p>}
          {duplicate ? (
            <div role="alert" className="grid gap-2">
              <p className="text-small">
                You already track <strong>{duplicate.existing_title}</strong> at {duplicate.existing_company}, in{" "}
                {stageLabel(duplicate.existing_stage as Stage)}.
              </p>
              <div className="flex flex-wrap gap-2">
                <Link
                  href={`/applications/${duplicate.existing_id}`}
                  className={buttonStyles({ look: "main" })}
                  onClick={() => onOpenChange(false)}
                >
                  Open it
                </Link>
                <Button onClick={() => save.mutate({ again: false, allowDuplicate: true })}>Add anyway</Button>
                <Button look="quiet" onClick={() => save.reset()}>
                  Keep editing
                </Button>
              </div>
            </div>
          ) : (
            <>
              {error && (
                <p role="alert" className="pb-2 text-small text-danger">
                  {error.message} Nothing you typed was lost.
                </p>
              )}
              <div className="flex flex-wrap justify-end gap-2">
                <Button look="quiet" disabled={save.isPending} onClick={(event) => submit(event, true)}>
                  Save and add another
                </Button>
                <Button type="submit" look="main" disabled={save.isPending} aria-keyshortcuts="Control+Enter Meta+Enter">
                  {save.isPending ? "Saving" : "Save job"}
                </Button>
              </div>
            </>
          )}
        </div>
      </form>
    </Dialog>
  );
}
