"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Page, Section } from "@/components/page";
import { ProfileForm, useProfile } from "@/components/profile-form";
import { Button, buttonStyles } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { ErrorState, Skeleton } from "@/components/ui/states";
import { api } from "@/lib/api";
import { clearDrafts } from "@/lib/drafts";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";
import { useMe } from "@/lib/user";

export function Settings() {
  const profile = useProfile();
  return (
    <Page title="Settings">
      <Section title="Profile and preferences">
        {profile.isPending && <Skeleton className="h-60" />}
        {profile.isError && <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />}
        {profile.data && <ProfileForm profile={profile.data} />}
      </Section>
      <Calendar />
      <Section title="Your data" text="Download everything you have saved. The JSON file holds every record, and the CSV file opens in a spreadsheet.">
        <div className="flex flex-wrap gap-2">
          <a href="/api/export.json" download className={buttonStyles()}>
            Export JSON
          </a>
          <a href="/api/export.csv" download className={buttonStyles()}>
            Export CSV
          </a>
        </div>
      </Section>
      <Account />
    </Page>
  );
}

function Calendar() {
  const status = useQuery({ queryKey: ["calendar"], queryFn: async () => (await api.GET("/api/calendar")).data! });
  const [link, setLink] = useState("");
  const create = useAction(async () => (await api.POST("/api/calendar")).data!, {
    refresh: [["calendar"]],
    done: ({ url }) => setLink(url),
  });
  const revoke = useAction(() => api.DELETE("/api/calendar"), {
    refresh: [["calendar"]],
    done: () => {
      setLink("");
      toast("The calendar link no longer works.");
    },
  });
  return (
    <Section title="Calendar feed" text="Show interviews and reminders in your own calendar app. Anyone with the link can read them, so keep it private.">
      {status.isPending && <Skeleton className="h-11" />}
      {status.isError && <ErrorState error={status.error} onRetry={() => void status.refetch()} />}
      {link && (
        <div className="grid items-end gap-2 sm:grid-cols-[1fr_auto]">
          <TextField label="Your private link" readOnly value={link} hint="Copy it now. We cannot show it again." onFocus={(e) => e.target.select()} />
          <Button
            className="sm:mb-6"
            onClick={() =>
              void navigator.clipboard.writeText(link).then(
                () => toast("The link was copied."),
                () => toast("Copying is blocked here. Select the link and copy it yourself.", { tone: "error" }),
              )
            }
          >
            Copy link
          </Button>
        </div>
      )}
      {status.data && (
        <div className="flex flex-wrap gap-2">
          <Button disabled={create.isPending} onClick={() => create.mutate()}>
            {status.data.enabled ? "Replace link" : "Create link"}
          </Button>
          {status.data.enabled && (
            <Button look="danger" disabled={revoke.isPending} onClick={() => revoke.mutate()}>
              Turn off
            </Button>
          )}
        </div>
      )}
    </Section>
  );
}

const NAMES: Record<string, string> = { google: "Google", github: "GitHub" };

function Account() {
  const me = useMe();
  const options = useQuery({ queryKey: ["sign-in-options"], queryFn: async () => (await api.GET("/api/auth/options")).data! });
  const [deleting, setDeleting] = useState(false);
  const [email, setEmail] = useState("");
  const leave = () => {
    clearDrafts();
    location.assign("/sign-in");
  };
  const everywhere = useAction(() => api.POST("/api/auth/sign-out-everywhere"), { done: leave });
  const link = useAction(
    async (provider: string) =>
      (await api.POST("/api/auth/{provider}/link", { params: { path: { provider: provider as "google" } } })).data!,
    { done: ({ url }) => location.assign(url) },
  );
  const remove = useAction(() => api.DELETE("/api/account", { body: { confirm_email: email } }), { quiet: true, done: leave });
  return (
    <Section title="Account" text={me.data ? `Signed in as ${me.data.email}.` : undefined}>
      <div className="flex flex-wrap gap-2">
        {options.data?.providers
          .filter((p) => p in NAMES)
          .map((p) =>
            me.data?.providers.includes(p) ? (
              <p key={p} className="flex min-h-9 items-center text-small text-muted">
                {NAMES[p]} is connected
              </p>
            ) : (
              <Button key={p} onClick={() => link.mutate(p)}>
                Connect {NAMES[p]}
              </Button>
            ),
          )}
        <Button onClick={() => everywhere.mutate()}>Sign out on all devices</Button>
        <Button look="danger" onClick={() => setDeleting(true)}>
          Delete account
        </Button>
      </div>
      <Dialog open={deleting} onOpenChange={setDeleting} title="Delete your account?" description="This removes every application, question, note and file, and stops your calendar link. It cannot be undone.">
        <form
          className="grid gap-4 px-4 pt-2 pb-4 md:px-6 md:pb-6"
          onSubmit={(event) => {
            event.preventDefault();
            remove.mutate();
          }}
        >
          <TextField data-first label="Type your email to confirm" type="email" required autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} error={remove.error?.message} />
          <Button type="submit" look="danger" disabled={remove.isPending}>
            Delete everything
          </Button>
        </form>
      </Dialog>
    </Section>
  );
}
