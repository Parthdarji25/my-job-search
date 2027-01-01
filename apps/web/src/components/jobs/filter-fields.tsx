import { useQuery } from "@tanstack/react-query";
import { useId } from "react";

import { api } from "@/lib/api";
import { activeFilters, CURRENCIES, type JobFilters, type JobMode, LEVELS, NO_FILTERS, POSTED } from "@/lib/jobs";
import { readAmount, shortAmount } from "@/lib/salary";
import { useDelayed } from "@/lib/use-delayed";

import { Button } from "../ui/button";
import { SelectField, TextField } from "../ui/field";

interface Props {
  mode: JobMode;
  filters: JobFilters;
  onChange: (values: Partial<JobFilters>) => void;
}

const check = "flex min-h-11 items-center gap-3 text-small lg:min-h-8";
const swap = <T,>(list: T[], item: T, on: boolean) => (on ? [...list, item] : list.filter((i) => i !== item));

/** Every filter except words and place. It sits beside the list on wide screens and in a sheet on small ones. */
export function FilterFields({ mode, filters, onChange }: Props) {
  const sources = useQuery({
    queryKey: ["job-sources"],
    queryFn: async () => (await api.GET("/api/jobs/sources")).data!,
    staleTime: Infinity,
  });
  const salary = useDelayed(filters.salary_min, (salary_min) => onChange({ salary_min }), readAmount);
  const salaryNote = useId();
  const usable = (sources.data ?? []).filter((s) => s.active && (mode === "public" || !s.public_only));
  const others = activeFilters(filters).filter((name) => name !== "q" && name !== "location");

  return (
    <div className="grid gap-5">
      <label className={`${check} font-medium`}>
        <input type="checkbox" className="size-5 accent-accent lg:size-4" checked={filters.remote} onChange={(e) => onChange({ remote: e.target.checked })} />
        Remote only
      </label>
      <SelectField label="Posted" value={filters.posted_days ?? ""} onChange={(e) => onChange({ posted_days: Number(e.target.value) || null })}>
        <option value="">Any time</option>
        {POSTED.map((p) => (
          <option key={p.days} value={p.days}>
            {p.label}
          </option>
        ))}
      </SelectField>
      <fieldset>
        <legend className="pb-1 text-small font-medium">Level</legend>
        {LEVELS.map((level) => (
          <label key={level.id} className={check}>
            <input
              type="checkbox"
              className="size-5 accent-accent lg:size-4"
              checked={filters.seniority.includes(level.id)}
              onChange={(e) => onChange({ seniority: swap(filters.seniority, level.id, e.target.checked) })}
            />
            {level.label}
          </label>
        ))}
      </fieldset>
      <div className="grid grid-cols-[minmax(0,1fr)_5.5rem] items-end gap-2">
        <TextField label="Yearly salary from" className="[&>label]:whitespace-nowrap" maxLength={20} autoComplete="off" placeholder={filters.salary_currency === "INR" ? "20L" : "150k"} aria-describedby={salaryNote} {...salary} />
        <SelectField label="Currency" className="[&>label]:sr-only" value={filters.salary_currency} onChange={(e) => onChange({ salary_currency: e.target.value })}>
          {CURRENCIES.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </SelectField>
        <p id={salaryNote} className="col-span-2 text-tiny text-muted">
          {filters.salary_min
            ? `Only jobs that state ${shortAmount(filters.salary_min, filters.salary_currency)} a year or more.`
            : salary.value.trim()
              ? "Type an amount, such as 20L, 1.2 cr or 150k."
              : "Jobs that state no salary are then hidden."}
        </p>
      </div>
      {usable.length > 1 && (
        <fieldset>
          <legend className="pb-1 text-small font-medium">Source</legend>
          {usable.map((source) => (
            <label key={source.name} className={check}>
              <input
                type="checkbox"
                className="size-5 accent-accent lg:size-4"
                checked={filters.source.some((s) => s === source.name)}
                onChange={(e) => onChange({ source: swap(filters.source, source.name as JobFilters["source"][number], e.target.checked) })}
              />
              {source.label}
            </label>
          ))}
        </fieldset>
      )}
      {others.length > 0 && (
        <Button look="quiet" className="-ml-4 justify-self-start" onClick={() => onChange({ ...NO_FILTERS, q: filters.q, location: filters.location })}>
          Clear these filters
        </Button>
      )}
    </div>
  );
}
