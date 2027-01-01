"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAddJob } from "@/components/add-context";
import { toList, useProfile, useSaveProfile } from "@/components/profile-form";
import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { useCounts } from "@/lib/applications";
import { myTimezone } from "@/lib/dates";

const STEPS = ["What you want", "Your skills", "Your first job"];

/** Three short steps. Each one is saved on its own, and every one can be skipped. */
export function Setup() {
  const router = useRouter();
  const profile = useProfile();
  const counts = useCounts();
  const addJob = useAddJob();
  const [step, setStep] = useState(0);
  const save = useSaveProfile();
  const finish = useSaveProfile(() => router.push("/home"));
  const tracked = Object.values(counts.data ?? {}).reduce((a, b) => a + b, 0);

  if (profile.isPending) {
    return (
      <Page title="Set up" size="form">
        <Skeleton className="h-60" />
      </Page>
    );
  }
  if (profile.isError) {
    return (
      <Page title="Set up" size="form">
        <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />
      </Page>
    );
  }
  const actions = (label: string) => (
    <div className="flex gap-2">
      <Button type="submit" look="main" disabled={save.isPending}>
        {label}
      </Button>
      <Button look="quiet" disabled={save.isPending} onClick={() => setStep(step + 1)}>
        Skip
      </Button>
    </div>
  );
  return (
    <Page
      title="Set up"
      size="form"
      actions={
        <Button look="quiet" onClick={() => finish.mutate({ setup_done: true })}>
          Skip setup
        </Button>
      }
    >
      <ol className="flex gap-4 text-small">
        {STEPS.map((name, n) => (
          <li key={name} aria-current={n === step ? "step" : undefined} className={`flex-1 border-t-2 pt-2 ${n <= step ? "border-ink" : "border-line text-muted"} ${n === step ? "font-medium" : ""}`}>
            {name}
          </li>
        ))}
      </ol>
      {step === 0 && (
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            save.mutate(
              {
                target_roles: toList(String(data.get("roles"))),
                target_locations: toList(String(data.get("places"))),
                timezone: myTimezone(),
              },
              { onSuccess: () => setStep(1) },
            );
          }}
        >
          <TextField label="Role you want" name="roles" required placeholder="Backend engineer" defaultValue={profile.data.target_roles.join(", ")} />
          <TextField label="Where" name="places" placeholder="Bengaluru, Remote" hint="Separate with commas" defaultValue={profile.data.target_locations.join(", ")} />
          {actions("Save and continue")}
        </form>
      )}
      {step === 1 && (
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate({ skills: toList(String(new FormData(event.currentTarget).get("skills"))) }, { onSuccess: () => setStep(2) });
          }}
        >
          <TextField label="Your main skills" name="skills" required placeholder="Python, SQL" hint="Separate with commas" defaultValue={profile.data.skills.join(", ")} />
          {actions("Save and continue")}
        </form>
      )}
      {step === 2 && (
        <div className="grid justify-items-start gap-4">
          <p>{tracked ? `You track ${tracked} ${tracked === 1 ? "job" : "jobs"}. You are ready.` : "Add a job you want, or one you already applied to. If you keep a spreadsheet, import it."}</p>
          <div className="flex flex-wrap gap-2">
            {tracked ? (
              <Button look="main" onClick={() => finish.mutate({ setup_done: true })}>
                Finish
              </Button>
            ) : (
              <>
                <Button look="main" onClick={addJob}>
                  Add a job
                </Button>
                <Link href="/import" className={buttonStyles()}>
                  Import a spreadsheet
                </Link>
                <Button look="quiet" onClick={() => finish.mutate({ setup_done: true })}>
                  Finish without a job
                </Button>
              </>
            )}
          </div>
        </div>
      )}
    </Page>
  );
}
