"use client";

import { MoreHorizontal } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Page, Section } from "@/components/page";
import { toList, useProfile, useSaveProfile } from "@/components/profile-form";
import { ResumeForm } from "@/components/resume/form";
import { Button, buttonStyles } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Menu, MenuItem } from "@/components/ui/menu";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/ui/states";
import { api, ApiError } from "@/lib/api";
import { originText, type Resume, type ResumeData, toText, useResume, useResumes } from "@/lib/resumes";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

const back = (
  <Link href="/settings#resumes" className={buttonStyles()}>
    All resumes
  </Link>
);

export function ResumePage({ id }: { id: string }) {
  const resume = useResume(id);
  if (resume.isPending) {
    return (
      <Page title="Resume">
        <ListSkeleton rows={6} />
      </Page>
    );
  }
  if (resume.isError) {
    const gone = resume.error instanceof ApiError && ["not_found", "invalid_input"].includes(resume.error.code);
    return (
      <Page title="Resume">
        {gone ? <EmptyState title="This resume does not exist" text="It may have been deleted, or the link may be wrong." action={back} /> : <ErrorState error={resume.error} onRetry={() => void resume.refetch()} />}
      </Page>
    );
  }
  return <Checked key={resume.data.updated_at} resume={resume.data} />;
}

function Checked({ resume }: { resume: Resume }) {
  const confirmed = Boolean(resume.confirmed_at);
  const all = useResumes().data;
  const save = useAction(
    async (body: { name: string; data: ResumeData }) => api.PUT("/api/resumes/{resume_id}", { params: { path: { resume_id: resume.id } }, body }),
    { refresh: [["resumes"], ["home"]], quiet: true, done: (_, { name }) => toast(confirmed ? "Your changes were saved." : `“${name}” is ready. AI can use it now.`) },
  );
  return (
    // On paper, the page starts with the person's own name.
    <div className="print:[&_header]:hidden">
      <Page title={confirmed ? resume.name : "Check your resume"} actions={<Actions resume={resume} />}>
        <p className="max-w-prose text-muted print:hidden">
          {confirmed
            ? `${originText(resume, all)}. Select a line to change it.`
            : `This is what we read${resume.file ? ` from ${resume.file.filename}` : ""}. Select a line to correct it. AI uses a resume only after you have saved it here.`}
        </p>
        <ResumeForm
          name={resume.name}
          data={resume.data}
          label={confirmed ? "Save changes" : "Everything is right, save it"}
          ready={!confirmed}
          saving={save.isPending}
          error={save.error}
          onSave={save.mutate}
        />
        {resume.new_skills.length > 0 && <NewSkills skills={resume.new_skills} />}
      </Page>
    </div>
  );
}

/** Skills in the resume that the profile does not list. They change which jobs fit, so the person decides. */
function NewSkills({ skills }: { skills: string[] }) {
  const profile = useProfile();
  const [chosen, setChosen] = useState(() => new Set(skills));
  const save = useSaveProfile(() => toast("The skills are in your profile. Your matches use them now."));
  if (!profile.data) return null;
  const add = skills.filter((s) => chosen.has(s));
  return (
    <div className="print:hidden">
      <Section title="Skills your profile does not list yet" text="Your profile decides which jobs fit you.">
        <div className="flex flex-wrap gap-x-5">
          {skills.map((skill) => (
            <label key={skill} className="flex min-h-11 cursor-pointer items-center gap-2 text-small lg:min-h-8">
              <input
                type="checkbox"
                className="size-5 accent-accent"
                checked={chosen.has(skill)}
                onChange={(e) => {
                  const next = new Set(chosen);
                  if (e.target.checked) next.add(skill);
                  else next.delete(skill);
                  setChosen(next);
                }}
              />
              {skill}
            </label>
          ))}
        </div>
        <Button className="justify-self-start" disabled={!add.length || save.isPending} onClick={() => save.mutate({ skills: toList([...profile.data.skills, ...add].join(",")) })}>
          Add {add.length} {add.length === 1 ? "skill" : "skills"} to my profile
        </Button>
      </Section>
    </div>
  );
}

function Actions({ resume }: { resume: Resume }) {
  const router = useRouter();
  const [deleting, setDeleting] = useState(false);
  const remove = useAction(() => api.DELETE("/api/resumes/{resume_id}", { params: { path: { resume_id: resume.id } } }), {
    refresh: [["resumes"], ["home"], ["application"]],
    done: () => {
      toast(`“${resume.name}” was deleted.`);
      router.push("/settings#resumes");
    },
  });
  const copy = () =>
    navigator.clipboard.writeText(toText(resume.data)).then(
      () => toast("The text was copied."),
      () => toast("Copying is blocked here. Print the resume instead.", { tone: "error" }),
    );
  return (
    <div className="flex gap-2 print:hidden">
      {resume.confirmed_at && (
        <Button className="max-md:hidden" onClick={() => print()}>
          Print or save as PDF
        </Button>
      )}
      <Menu
        trigger={
          <Button look="quiet" shape="icon" aria-label="More actions">
            <MoreHorizontal aria-hidden />
          </Button>
        }
      >
        {resume.confirmed_at && (
          <MenuItem className="md:hidden" onSelect={() => print()}>
            Print or save as PDF
          </MenuItem>
        )}
        <MenuItem onSelect={() => void copy()}>Copy as text</MenuItem>
        {resume.file && <MenuItem onSelect={() => location.assign(`/api/resumes/${resume.id}/file`)}>Download the original file</MenuItem>}
        <MenuItem danger onSelect={() => setDeleting(true)}>
          Delete resume
        </MenuItem>
      </Menu>
      <Dialog open={deleting} onOpenChange={setDeleting} title={`Delete “${resume.name}”?`} description="Applications that used it stay, without it. This cannot be undone.">
        <div className="flex flex-wrap gap-2 px-4 pt-2 pb-4 md:px-6 md:pb-6">
          <Button look="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
            Delete resume
          </Button>
          <Button look="quiet" onClick={() => setDeleting(false)}>
            Keep it
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
