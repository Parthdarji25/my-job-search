import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { useAgent } from "@/lib/agents";
import { api, ApiError, everyPage } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { formatDay, formatTime, fromLocalInput, today, toLocalInput, whenText } from "@/lib/dates";
import { useResumes } from "@/lib/resumes";
import { salaryText } from "@/lib/salary";
import { toast } from "@/lib/toast";
import { fieldErrors, useAction } from "@/lib/use-action";

import { AskAi } from "../ai/ask";
import { Outcome } from "../ai/outcome";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { SelectField, TextArea, TextField } from "../ui/field";
import { ErrorState, Skeleton } from "../ui/states";
import { appKey, type Detail, LISTS } from "./data";

const MODES: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On site" };

export function Overview({ application }: { application: Detail }) {
  const [editing, setEditing] = useState(false);
  const resume = useResumes().data?.find((r) => r.id === application.resume_version_id);
  const rows: [string, string | null | undefined][] = [
    ["Location", application.location],
    ["Work mode", application.work_mode && (MODES[application.work_mode] ?? application.work_mode)],
    ["Job type", application.employment_type],
    ["Salary", salaryText(application)],
    ["Found on", application.source],
    ["Applied through", application.applied_via],
    ["Applied on", application.applied_at && formatDay(application.applied_at)],
    ["Resume used", resume?.name],
    ["Next follow-up", application.next_follow_up_at && formatTime(application.next_follow_up_at)],
  ];
  return (
    <div className="grid gap-8">
      <section>
        <div className="flex items-center justify-between">
          <h2 className="text-heading font-semibold">Details</h2>
          <Button onClick={() => setEditing(true)}>Edit details</Button>
        </div>
        <dl className="grid sm:grid-cols-2 sm:gap-x-8">
          {rows.map(([name, value]) => (
            <div key={name} className="flex gap-4 border-b border-line py-2 text-small">
              <dt className="w-28 shrink-0 text-muted">{name}</dt>
              <dd className={value ? "min-w-0" : "text-muted"} dir="auto">
                {value ?? "Not stated"}
              </dd>
            </div>
          ))}
        </dl>
      </section>
      <Tasks id={application.id} />
      <Contacts id={application.id} />
      {application.description && <Fit id={application.id} />}
      <Dialog open={editing} onOpenChange={setEditing} title="Edit details" size="form">
        {editing && <EditForm application={application} onDone={() => setEditing(false)} />}
      </Dialog>
    </div>
  );
}

/** The score of this job in words. Code works out the score, and AI only explains it. */
function Fit({ id }: { id: string }) {
  const agent = useAgent({ agent: "match", application_id: id });
  return (
    <section className="grid grid-cols-[minmax(0,1fr)] gap-3">
      <h2 className="text-heading font-semibold">How it fits you</h2>
      {agent.run && !agent.working && <Outcome run={agent.run} />}
      <AskAi
        agent={agent}
        ask={{ agent: "match", application_id: id }}
        label={agent.run?.result ? "Explain it again" : "Explain how this job fits me"}
        manual="Compare the job description under Documents with your skills in Settings."
      />
    </section>
  );
}

const EDITABLE = [
  "title",
  "company",
  "url",
  "location",
  "work_mode",
  "employment_type",
  "salary_min",
  "salary_max",
  "salary_currency",
  "salary_period",
  "source",
  "applied_via",
  "applied_at",
  "next_follow_up_at",
  "description",
] as const;
type Name = (typeof EDITABLE)[number];
type Values = Record<Name, string>;

const toValues = (a: Detail) =>
  Object.fromEntries(
    EDITABLE.map((n) => [n, n === "next_follow_up_at" ? toLocalInput(a[n]) : String(a[n] ?? "")]),
  ) as Values;

function EditForm({ application, onDone }: { application: Detail; onDone: () => void }) {
  const [base, setBase] = useState(application);
  const [values, setValues] = useState(() => toValues(application));
  // Set when someone saved in between: the newer version is shown next to this one.
  const [newer, setNewer] = useState<Detail | null>(null);
  const changed = EDITABLE.filter((n) => values[n] !== toValues(base)[n]);
  const path = { params: { path: { application_id: application.id } } };

  const save = useAction(
    async (version: number) => {
      const body = Object.fromEntries(
        changed.map((n) => [n, n === "next_follow_up_at" ? fromLocalInput(values[n]) : values[n].trim() || null]),
      );
      try {
        const saved = await api.PATCH("/api/applications/{application_id}", {
          ...path,
          body: { version, ...body } as components["schemas"]["ApplicationUpdate"],
        });
        if (changed.includes("applied_at")) saved.data?.notices.forEach((notice) => toast(notice));
      } catch (error) {
        if (error instanceof ApiError && error.code === "version_conflict") {
          setNewer((await api.GET("/api/applications/{application_id}", path)).data!);
        }
        throw error;
      }
    },
    {
      refresh: [appKey(application.id), ...LISTS],
      quiet: true,
      done: () => {
        toast("Your changes were saved.");
        onDone();
      },
    },
  );
  const errors = fieldErrors(save.error);
  const field = (name: Name) => ({
    value: values[name],
    error: errors[name],
    onChange: (e: { target: { value: string } }) => setValues({ ...values, [name]: e.target.value }),
  });

  return (
    <form
      className="flex min-h-0 flex-1 flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        if (changed.length) save.mutate(base.version);
        else onDone();
      }}
    >
      <div className="grid min-h-0 flex-1 content-start gap-4 overflow-y-auto px-4 pb-4 md:grid-cols-2 md:px-6">
        {newer && (
          <div role="alert" className="grid gap-3 border-y border-line py-3 md:col-span-2">
            <p className="font-medium">This application was changed somewhere else. Nothing was overwritten.</p>
            <table className="w-full text-left text-small">
              <thead className="text-muted">
                <tr>
                  <th className="py-1 font-normal">Field</th>
                  <th className="py-1 font-normal">Saved now</th>
                  <th className="py-1 font-normal">Yours</th>
                </tr>
              </thead>
              <tbody>
                {EDITABLE.filter((n) => toValues(newer)[n] !== values[n]).map((n) => (
                  <tr key={n} className="border-t border-line align-top">
                    <td className="py-1 pr-2">{n.replaceAll("_", " ")}</td>
                    <td className="line-clamp-3 py-1 pr-2">{toValues(newer)[n] || "Empty"}</td>
                    <td className="py-1">{values[n] || "Empty"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => save.mutate(newer.version)}>Save my changes</Button>
              <Button
                look="quiet"
                onClick={() => {
                  setBase(newer);
                  setValues(toValues(newer));
                  setNewer(null);
                  save.reset();
                }}
              >
                Use the saved version
              </Button>
            </div>
          </div>
        )}
        <TextField data-first label="Job title" required maxLength={500} {...field("title")} />
        <TextField label="Company" required maxLength={300} {...field("company")} />
        <TextField label="Link" type="url" {...field("url")} />
        <TextField label="Location" {...field("location")} />
        <SelectField label="Work mode" {...field("work_mode")}>
          <option value="">Not stated</option>
          {Object.entries(MODES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField label="Job type" maxLength={40} {...field("employment_type")} />
        <TextField label="Salary from" inputMode="decimal" {...field("salary_min")} />
        <TextField label="Salary to" inputMode="decimal" {...field("salary_max")} />
        <TextField label="Currency" placeholder="INR" maxLength={3} {...field("salary_currency")} />
        <SelectField label="Paid per" {...field("salary_period")}>
          <option value="">Not stated</option>
          {["year", "month", "day", "hour"].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </SelectField>
        <TextField label="Found on" maxLength={100} {...field("source")} />
        <TextField label="Applied through" maxLength={100} {...field("applied_via")} />
        <TextField label="Applied on" type="date" max={today()} {...field("applied_at")} />
        <TextField label="Next follow-up" type="datetime-local" {...field("next_follow_up_at")} />
        <TextArea label="Job description" className="md:col-span-2" rows={8} {...field("description")} />
      </div>
      <div className="flex items-center justify-end gap-3 border-t border-line px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] md:px-6">
        {save.error && !newer && (
          <p role="alert" className="flex-1 text-small text-danger">
            {save.error.message}
          </p>
        )}
        <Button type="submit" look="main" disabled={save.isPending || Boolean(newer)}>
          {save.isPending ? "Saving" : "Save changes"}
        </Button>
      </div>
    </form>
  );
}

function Tasks({ id }: { id: string }) {
  const key = [...appKey(id), "tasks"];
  const refresh = [key, ...LISTS];
  const tasks = useQuery({
    queryKey: key,
    queryFn: () =>
      everyPage((cursor) => api.GET("/api/tasks", { params: { query: { application_id: id, limit: 100, cursor } } })),
  });
  const add = useAction(
    (body: components["schemas"]["TaskCreate"]) => api.POST("/api/tasks", { body }),
    { refresh },
  );
  const check = useAction(
    (task: { id: string; done: boolean }) =>
      api.PATCH("/api/tasks/{task_id}", {
        params: { path: { task_id: task.id } },
        body: { done: task.done } as components["schemas"]["TaskUpdate"],
      }),
    { refresh },
  );
  const remove = useAction(
    (task: components["schemas"]["TaskOut"]) => api.DELETE("/api/tasks/{task_id}", { params: { path: { task_id: task.id } } }),
    {
      refresh,
      done: (_, task) =>
        toast("The reminder was deleted.", {
          action: { label: "Undo", run: () => add.mutate({ title: task.title, due_at: task.due_at, application_id: id }) },
        }),
    },
  );
  return (
    <section className="grid gap-2">
      <h2 className="text-heading font-semibold">Reminders</h2>
      {tasks.isPending && <Skeleton className="h-11" />}
      {tasks.isError && <ErrorState error={tasks.error} onRetry={() => void tasks.refetch()} />}
      <ul>
        {tasks.data?.map((task) => (
          <li key={task.id} className="flex items-center gap-2 border-b border-line">
            <label className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-5 shrink-0 accent-accent"
                checked={Boolean(task.done_at)}
                onChange={(e) => check.mutate({ id: task.id, done: e.target.checked })}
              />
              <span className={task.done_at ? "text-muted line-through" : ""}>{task.title}</span>
            </label>
            {task.due_at && (
              <span className="shrink-0 text-small text-muted" title={formatTime(task.due_at)}>
                {whenText(task.due_at)}
              </span>
            )}
            <Button look="quiet" onClick={() => remove.mutate(task)} aria-label={`Delete reminder ${task.title}`}>
              Delete
            </Button>
          </li>
        ))}
      </ul>
      <form
        className="grid items-end gap-3 sm:grid-cols-[1fr_auto_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = new FormData(form);
          add.mutate(
            { title: String(data.get("title")), due_at: fromLocalInput(String(data.get("due"))), application_id: id },
            { onSuccess: () => form.reset() },
          );
        }}
      >
        <TextField label="Remind me to" name="title" required maxLength={300} placeholder="Ask for an update" />
        <TextField label="When" name="due" type="datetime-local" />
        <Button type="submit" disabled={add.isPending}>
          Add reminder
        </Button>
      </form>
    </section>
  );
}

function Contacts({ id }: { id: string }) {
  const key = [...appKey(id), "contacts"];
  const path = { params: { path: { application_id: id } } };
  const contacts = useQuery({
    queryKey: key,
    queryFn: () =>
      everyPage((cursor) =>
        api.GET("/api/applications/{application_id}/contacts", { params: { ...path.params, query: { cursor, limit: 100 } } }),
      ),
  });
  type Contact = components["schemas"]["ContactIn"];
  const [editing, setEditing] = useState<(Contact & { id?: string }) | null>(null);
  const save = useAction(
    ({ id: contactId, ...body }: Contact & { id?: string }) =>
      contactId
        ? api.PUT("/api/contacts/{contact_id}", { params: { path: { contact_id: contactId } }, body })
        : api.POST("/api/applications/{application_id}/contacts", { ...path, body }),
    { refresh: [key], quiet: true, done: () => setEditing(null) },
  );
  const remove = useAction(
    (c: components["schemas"]["ContactOut"]) => api.DELETE("/api/contacts/{contact_id}", { params: { path: { contact_id: c.id } } }),
    {
      refresh: [key],
      done: (_, { name, role, email, phone }) =>
        toast(`${name} was deleted.`, { action: { label: "Undo", run: () => save.mutate({ name, role, email, phone }) } }),
    },
  );
  const errors = fieldErrors(save.error);
  return (
    <section className="grid gap-2">
      <div className="flex items-center justify-between">
        <h2 className="text-heading font-semibold">Contacts</h2>
        <Button onClick={() => setEditing({ name: "" })}>Add contact</Button>
      </div>
      {contacts.isPending && <Skeleton className="h-11" />}
      {contacts.isError && <ErrorState error={contacts.error} onRetry={() => void contacts.refetch()} />}
      {contacts.data?.length === 0 && <p className="text-small text-muted">Nobody yet. Add a recruiter or a referral.</p>}
      <ul>
        {contacts.data?.map((c) => (
          <li key={c.id} className="flex items-center gap-2 border-b border-line py-1">
            <div className="min-w-0 flex-1">
              <p className="font-medium" dir="auto">
                {c.name}
                {c.role && <span className="font-normal text-muted">, {c.role}</span>}
              </p>
              <p className="flex flex-wrap gap-x-4 text-small">
                {c.email && (
                  <a className="inline-flex min-h-11 items-center text-accent underline lg:min-h-6" href={`mailto:${c.email}`}>
                    {c.email}
                  </a>
                )}
                {c.phone && (
                  <a className="inline-flex min-h-11 items-center text-accent underline lg:min-h-6" href={`tel:${c.phone}`}>
                    {c.phone}
                  </a>
                )}
              </p>
            </div>
            <Button look="quiet" onClick={() => setEditing(c)} aria-label={`Edit ${c.name}`}>
              Edit
            </Button>
            <Button look="quiet" onClick={() => remove.mutate(c)} aria-label={`Delete ${c.name}`}>
              Delete
            </Button>
          </li>
        ))}
      </ul>
      <Dialog open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)} title={editing?.id ? "Edit contact" : "Add contact"}>
        {editing && (
          <form
            className="grid gap-3 px-4 pb-4 md:px-6 md:pb-6"
            onSubmit={(event) => {
              event.preventDefault();
              const text = (name: string) => String(new FormData(event.currentTarget).get(name)).trim() || null;
              save.mutate({ id: editing.id, name: text("name") ?? "", role: text("role"), email: text("email"), phone: text("phone") });
            }}
          >
            <TextField data-first label="Name" name="name" required maxLength={200} defaultValue={editing.name} error={errors.name} />
            <TextField label="Role" name="role" placeholder="Recruiter" defaultValue={editing.role ?? ""} error={errors.role} />
            <TextField label="Email" name="email" type="email" defaultValue={editing.email ?? ""} error={errors.email} />
            <TextField label="Phone" name="phone" type="tel" defaultValue={editing.phone ?? ""} error={errors.phone} />
            <Button type="submit" look="main" disabled={save.isPending}>
              Save contact
            </Button>
          </form>
        )}
      </Dialog>
    </section>
  );
}
