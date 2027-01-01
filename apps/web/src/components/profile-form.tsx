"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { myTimezone } from "@/lib/dates";
import { toast } from "@/lib/toast";
import { fieldErrors, useAction } from "@/lib/use-action";

import { Button } from "./ui/button";
import { SelectField, TextField } from "./ui/field";

export type Profile = components["schemas"]["ProfileOut"];
type Update = components["schemas"]["ProfileUpdate"];

export const useProfile = () =>
  useQuery({ queryKey: ["profile"], queryFn: async () => (await api.GET("/api/profile")).data! });

export const useSaveProfile = (done?: () => void, quiet = false) =>
  useAction((body: Partial<Update>) => api.PATCH("/api/profile", { body }), { refresh: [["profile"], ["home"]], done, quiet });

/** "Python, FastAPI" becomes two entries. Empty and repeated ones are dropped. */
export const toList = (text: string) => [...new Set(text.split(/[,\n]/).map((s) => s.trim()).filter(Boolean))];

/** Asia/Calcutta and Asia/Kolkata are two names for one clock. */
const sameClock = (zone: string) => {
  const now = new Date();
  return now.toLocaleString("en", { timeZone: zone }) === now.toLocaleString("en");
};

const LEVELS = ["intern", "junior", "mid", "senior", "lead", "manager", "director"];

export function ProfileForm({ profile }: { profile: Profile }) {
  const [values, setValues] = useState({
    headline: profile.headline,
    target_roles: profile.target_roles.join(", "),
    target_locations: profile.target_locations.join(", "),
    skills: profile.skills.join(", "),
    seniority: profile.seniority ?? "",
    remote_ok: profile.remote_ok,
    timezone: profile.timezone,
  });
  const save = useSaveProfile(() => toast("Your profile was saved."), true);
  const errors = fieldErrors(save.error);
  const field = (name: Exclude<keyof typeof values, "remote_ok">) => ({
    value: values[name],
    error: errors[name],
    onChange: (e: { target: { value: string } }) => setValues({ ...values, [name]: e.target.value }),
  });
  const zones = Intl.supportedValuesOf("timeZone");
  return (
    <form
      className="grid gap-4 md:grid-cols-2"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({
          headline: values.headline,
          timezone: values.timezone,
          remote_ok: values.remote_ok,
          seniority: (values.seniority || null) as Update["seniority"],
          target_roles: toList(values.target_roles),
          target_locations: toList(values.target_locations),
          skills: toList(values.skills),
        });
      }}
    >
      <TextField label="Headline" maxLength={200} placeholder="Backend engineer, 4 years in Python" className="md:col-span-2" {...field("headline")} />
      <TextField label="Roles you want" hint="Separate with commas" {...field("target_roles")} />
      <TextField label="Locations" hint="Separate with commas" {...field("target_locations")} />
      <TextField label="Skills" hint="Separate with commas" className="md:col-span-2" {...field("skills")} />
      <SelectField label="Level" {...field("seniority")}>
        <option value="">Not set</option>
        {LEVELS.map((l) => (
          <option key={l} value={l}>
            {l.charAt(0).toUpperCase() + l.slice(1)}
          </option>
        ))}
      </SelectField>
      <SelectField label="Timezone" hint={sameClock(values.timezone) ? undefined : `This device uses ${myTimezone()}`} {...field("timezone")}>
        {(zones.includes(values.timezone) ? zones : [values.timezone, ...zones]).map((z) => (
          <option key={z}>{z}</option>
        ))}
      </SelectField>
      <label className="flex min-h-11 items-center gap-3 md:col-span-2">
        <input type="checkbox" className="size-5 accent-accent" checked={values.remote_ok} onChange={(e) => setValues({ ...values, remote_ok: e.target.checked })} />
        Include remote jobs
      </label>
      <div className="flex items-center gap-3 md:col-span-2">
        <Button type="submit" look="main" disabled={save.isPending}>
          Save profile
        </Button>
        {save.error && (
          <p role="alert" className="text-small text-danger">
            {save.error.message}
          </p>
        )}
      </div>
    </form>
  );
}
