"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAddJob } from "@/components/add-context";
import { type Profile, toList, useProfile, useSaveProfile } from "@/components/profile-form";
import { Page } from "@/components/page";
import { ResumeUpload } from "@/components/resume/upload";
import { Button, buttonStyles } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { useCounts } from "@/lib/applications";
import { myTimezone } from "@/lib/dates";
import type { Resume } from "@/lib/resumes";

const STEPS = ["What you want", "Your resume", "Your first job"];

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
          <Skills profile={profile.data} />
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

/** A resume fills in the skills. Typing them is enough, because the resume is optional. */
function Skills({ profile }: { profile: Profile }) {
  const [skills, setSkills] = useState(profile.skills.join(", "));
  const [resume, setResume] = useState<Resume | null>(null);
  const read = (found: Resume) => {
    setResume(found);
    setSkills((now) => toList([now, ...found.new_skills].join(",")).join(", "));
  };
  const found = resume?.new_skills.length;
  return (
    <>
      {resume ? (
        <p role="status">
          We read {resume.file?.filename ?? "your resume"}
          {found ? ` and found ${found} ${found === 1 ? "skill" : "skills"}` : ""}. Check the skills here. Check the rest in Settings before you use AI.
        </p>
      ) : (
        <div className="grid gap-2">
          <p className="text-muted">Upload your resume and we fill in the skills it names. This is optional: PDF or Word, up to 2 MB.</p>
          <ResumeUpload label="Upload your resume" onDone={read} manual="For now, typing your main skills below is enough." />
        </div>
      )}
      <TextField label="Your main skills" name="skills" required placeholder="Python, SQL" hint="Separate with commas" value={skills} onChange={(event) => setSkills(event.target.value)} />
    </>
  );
}
