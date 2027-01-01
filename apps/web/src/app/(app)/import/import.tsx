"use client";

import Link from "next/link";
import { useState } from "react";

import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { SelectField, TextArea } from "@/components/ui/field";
import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { formatDay } from "@/lib/dates";
import { type Stage, stageLabel } from "@/lib/stages";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

type Preview = components["schemas"]["ImportPreview"];
type Mapping = Record<string, number>;

const FIELDS = {
  title: "Job title",
  company: "Company",
  stage: "Stage",
  applied_at: "Applied on",
  applied_via: "Applied through",
  url: "Link",
  location: "Location",
  source: "Found on",
  notes: "Notes",
};
const MAX_BYTES = 3_000_000;

export function Import() {
  const [text, setText] = useState("");
  const [dayFirst, setDayFirst] = useState(true);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [done, setDone] = useState<components["schemas"]["ImportDone"] | null>(null);

  const check = useAction(
    async (next: { mapping?: Mapping; dayFirst: boolean }) =>
      (await api.POST("/api/import/preview", { body: { text, mapping: next.mapping ?? null, day_first: next.dayFirst } })).data!,
    { done: setPreview },
  );
  const run = useAction(
    async () => (await api.POST("/api/import", { body: { text, mapping: preview!.mapping, day_first: dayFirst } })).data!,
    { refresh: [["applications"], ["home"]], done: setDone },
  );

  if (done) {
    return (
      <Page title="Import">
        <div role="status" className="grid gap-2">
          <h2 className="text-heading font-semibold">
            {done.imported} {done.imported === 1 ? "application was" : "applications were"} added
          </h2>
          <p className="text-muted">
            {done.skipped_duplicates} already tracked and skipped. {done.errors.length} rows had problems.
          </p>
        </div>
        <Errors errors={done.errors} />
        <div className="flex gap-2">
          <Link href="/table" className={buttonStyles({ look: "main" })}>
            See applications
          </Link>
          <Button
            onClick={() => {
              setDone(null);
              setPreview(null);
              setText("");
            }}
          >
            Import another file
          </Button>
        </div>
      </Page>
    );
  }

  if (!preview) {
    return (
      <Page title="Import">
        <p className="max-w-prose text-muted">Bring in a spreadsheet saved as CSV. You need a job title and a company column. Nothing is saved until you check the preview.</p>
        <form
          className="grid max-w-prose gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            check.mutate({ dayFirst });
          }}
        >
          <label className="grid grid-cols-[minmax(0,1fr)] gap-1 text-small font-medium">
            CSV file
            <input
              type="file"
              accept=".csv,text/csv,text/plain"
              className="min-h-11 w-full min-w-0 rounded-control border border-field-line bg-surface p-2 font-normal file:mr-3 file:rounded-control file:border-0 file:bg-line file:px-3 file:py-1"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                if (file.size > MAX_BYTES) {
                  toast("This file is larger than 3 MB. Split it into smaller files.", { tone: "error" });
                  event.target.value = "";
                  return;
                }
                void file.text().then(setText);
              }}
            />
          </label>
          <TextArea label="Or paste the rows" required rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder={"Title,Company,Applied\nBackend Engineer,Acorn,03/11/2026"} />
          <Button type="submit" look="main" className="justify-self-start" disabled={check.isPending}>
            {check.isPending ? "Reading" : "Preview"}
          </Button>
        </form>
      </Page>
    );
  }

  const remap = (field: string, column: string) => {
    const mapping = { ...preview.mapping };
    if (column === "") delete mapping[field];
    else mapping[field] = Number(column);
    check.mutate({ mapping, dayFirst });
  };
  const adding = preview.valid_rows - preview.duplicates;
  return (
    <Page title="Check your import" size="wide">
      <p role="status">
        {preview.total_rows} rows found: <strong>{adding} will be added</strong>, {preview.duplicates} already tracked, {preview.errors.length} with problems.
      </p>
      <section className="grid gap-3">
        <h2 className="text-heading font-semibold">Columns</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
          {Object.entries(FIELDS).map(([field, label]) => (
            <SelectField key={field} label={label} value={String(preview.mapping[field] ?? "")} disabled={check.isPending} onChange={(e) => remap(field, e.target.value)}>
              <option value="">Not in this file</option>
              {preview.headers.map((h, n) => (
                <option key={n} value={n}>
                  {h || `Column ${n + 1}`}
                </option>
              ))}
            </SelectField>
          ))}
          <SelectField
            label="Dates like 03/11"
            value={dayFirst ? "day" : "month"}
            disabled={check.isPending}
            onChange={(e) => {
              const first = e.target.value === "day";
              setDayFirst(first);
              check.mutate({ mapping: preview.mapping, dayFirst: first });
            }}
          >
            <option value="day">3 November</option>
            <option value="month">March 11</option>
          </SelectField>
        </div>
      </section>
      <Errors errors={preview.errors} />
      <section className="grid gap-2">
        <h2 className="text-heading font-semibold">First rows</h2>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="First rows">
          <table className="w-full text-left text-small">
            <thead className="border-b border-field-line text-muted">
              <tr>
                {["Row", "Job", "Company", "Stage", "Applied", ""].map((h, n) => (
                  <th key={n} scope="col" className="py-2 pr-4 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {preview.sample.map((r) => (
                <tr key={r.row} className="border-b border-line">
                  <td className="py-2 pr-4 text-muted">{r.row}</td>
                  <td className="py-2 pr-4">{r.title}</td>
                  <td className="py-2 pr-4">{r.company}</td>
                  <td className="py-2 pr-4">{stageLabel(r.stage as Stage)}</td>
                  <td className="py-2 pr-4 whitespace-nowrap">{r.applied_at ? formatDay(r.applied_at) : ""}</td>
                  <td className="py-2 text-muted">{r.duplicate ? "Already tracked" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <div className="flex flex-wrap gap-2">
        <Button look="main" disabled={adding < 1 || run.isPending || check.isPending} onClick={() => run.mutate()}>
          {run.isPending ? "Adding" : `Add ${adding} ${adding === 1 ? "application" : "applications"}`}
        </Button>
        <Button look="quiet" onClick={() => setPreview(null)}>
          Back
        </Button>
      </div>
    </Page>
  );
}

function Errors({ errors }: { errors: components["schemas"]["ImportRowError"][] }) {
  if (!errors.length) return null;
  return (
    <details open={errors.length < 6}>
      <summary className="flex min-h-11 cursor-pointer items-center font-medium text-danger">
        {errors.length} {errors.length === 1 ? "row needs" : "rows need"} fixing and will be left out
      </summary>
      <ul className="max-h-60 overflow-y-auto text-small">
        {errors.map((e, n) => (
          <li key={n} className="py-1">
            Row {e.row}: {e.message}
          </li>
        ))}
      </ul>
    </details>
  );
}
