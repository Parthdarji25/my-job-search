"use client";

import { ArrowLeft, ExternalLink, MoreHorizontal, X } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Tabs } from "radix-ui";
import { useState } from "react";

import { api, ApiError } from "@/lib/api";
import { useStageMove } from "@/components/stage-move";
import { formatDay } from "@/lib/dates";
import { type Application, type Stage, STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { Button, buttonStyles } from "../ui/button";
import { Menu, MenuItem } from "../ui/menu";
import { StageRail } from "../ui/stage-rail";
import { EmptyState, ErrorState, Skeleton } from "../ui/states";
import { appKey, type Detail, LISTS, useDetail } from "./data";
import { Interviews } from "./interviews";
import { Notes } from "./notes";
import { Overview } from "./overview";
import { QuestionsAsked } from "./questions";
import { Timeline } from "./timeline";

const TABS = ["Overview", "Timeline", "Interviews", "Questions asked", "Documents", "Notes"] as const;

export function ApplicationView({ id, onClose }: { id: string; onClose?: () => void }) {
  const detail = useDetail(id);
  // ?tab=questions opens a section directly, from Home or the question bank.
  const wanted = useSearchParams().get("tab");
  const [tab, setTab] = useState<string>(() => TABS.find((t) => wanted && t.toLowerCase().startsWith(wanted)) ?? "Overview");
  if (detail.isPending) return <ViewSkeleton />;
  if (detail.isError) {
    const missing = detail.error instanceof ApiError && ["not_found", "invalid_input"].includes(detail.error.code);
    return (
      <div className="px-4 pt-4 md:px-6">
        {missing ? (
          <EmptyState title="This application does not exist" text="It may have been deleted, or the link may be wrong." />
        ) : (
          <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
        )}
      </div>
    );
  }
  const application = detail.data;
  return (
    <Tabs.Root value={tab} onValueChange={setTab}>
      <Header application={application} onClose={onClose} hideBar={tab === "Questions asked"} />
      <Tabs.List
        aria-label="Application sections"
        className="sticky top-0 z-20 flex overflow-x-auto border-b border-line bg-canvas px-4 md:px-6"
      >
        {TABS.map((name) => (
          <Tabs.Trigger
            key={name}
            value={name}
            className="min-h-11 shrink-0 border-b-2 border-transparent px-3 text-small text-muted first:-ml-3 data-[state=active]:border-accent data-[state=active]:font-medium data-[state=active]:text-ink"
          >
            {name}
          </Tabs.Trigger>
        ))}
      </Tabs.List>
      <div className="px-4 py-5 max-md:pb-24 md:px-6">
        <Tabs.Content value="Overview">
          <Overview application={application} />
        </Tabs.Content>
        <Tabs.Content value="Timeline">
          <Timeline id={id} />
        </Tabs.Content>
        <Tabs.Content value="Interviews">
          <Interviews id={id} />
        </Tabs.Content>
        <Tabs.Content value="Questions asked">
          <QuestionsAsked id={id} />
        </Tabs.Content>
        <Tabs.Content value="Documents">
          <Documents application={application} />
        </Tabs.Content>
        <Tabs.Content value="Notes">
          <Notes id={id} />
        </Tabs.Content>
      </div>
    </Tabs.Root>
  );
}

function Header({ application, onClose, hideBar }: { application: Detail; onClose?: () => void; hideBar: boolean }) {
  const router = useRouter();
  const { start, dialog } = useStageMove();
  const path = { params: { path: { application_id: application.id } } };
  const refresh = [appKey(application.id), ...LISTS, ["questions"]];
  const restore = useAction(() => api.POST("/api/applications/{application_id}/restore", path), {
    refresh,
    done: () => toast(`${application.title} is back.`),
  });
  const remove = useAction(() => api.DELETE("/api/applications/{application_id}", path), {
    refresh: [...LISTS, ["questions"]],
    done: () => {
      toast(`${application.title} was deleted with its rounds and questions.`, {
        action: { label: "Undo", run: () => restore.mutate() },
      });
      if (onClose) onClose();
      else router.push("/board");
    },
  });
  return (
    <header className="grid gap-3 px-4 pt-4 pb-3 md:px-6">
      <div className="flex items-start gap-2">
        {!onClose && (
          <Link href="/board" aria-label="Back to board" className={`${buttonStyles({ look: "quiet", shape: "icon" })} -ml-3 md:hidden`}>
            <ArrowLeft aria-hidden />
          </Link>
        )}
        <div className="min-w-0 flex-1">
          <h1 className="text-heading font-semibold md:text-title" dir="auto">
            {application.title}
          </h1>
          <p className="text-muted" dir="auto">
            {application.company}
          </p>
        </div>
        <Menu
          trigger={
            <Button look="quiet" shape="icon" aria-label="More actions">
              <MoreHorizontal aria-hidden />
            </Button>
          }
        >
          <MenuItem danger onSelect={() => remove.mutate()}>
            Delete application
          </MenuItem>
        </Menu>
        {onClose && (
          <Button look="quiet" shape="icon" aria-label="Close" onClick={onClose}>
            <X aria-hidden />
          </Button>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <StageRail stage={application.stage} showLabel={false} />
        {application.applied_at && <span className="text-small text-muted">Applied {formatDay(application.applied_at)}</span>}
        {/* On phones this row is an action bar at the bottom. Questions uses that place for quick-add. */}
        <div
          className={`flex items-center gap-2 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:z-30 max-md:border-t max-md:border-line max-md:bg-surface max-md:px-4 max-md:pt-2 max-md:pb-[calc(0.5rem+env(safe-area-inset-bottom))] ${hideBar ? "max-md:hidden" : ""}`}
        >
          <label className="flex items-center gap-2 text-small max-md:flex-1">
            <span className="text-muted">Stage</span>
            <select
              value={application.stage}
              onChange={(e) => start(application as unknown as Application, e.target.value as Stage)}
              className="min-h-11 rounded-control border border-field-line bg-surface px-3 font-medium max-md:flex-1 lg:min-h-9"
            >
              {STAGES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          {application.url && (
            <a href={application.url} target="_blank" rel="noopener noreferrer" className={buttonStyles({ look: "quiet" })}>
              <ExternalLink aria-hidden />
              Job page
            </a>
          )}
        </div>
      </div>
      {dialog}
    </header>
  );
}

function Documents({ application }: { application: Detail }) {
  if (!application.description) {
    return (
      <EmptyState
        title="No saved copy of the job"
        text="Listings disappear. Paste the description under Overview, Edit details, and you can still read it before an interview."
      />
    );
  }
  return (
    <section className="grid max-w-prose gap-2">
      <h2 className="text-heading font-semibold">Saved job description</h2>
      <p className="whitespace-pre-wrap" dir="auto">
        {application.description}
      </p>
    </section>
  );
}

function ViewSkeleton() {
  return (
    <div role="status" className="grid gap-4 px-4 pt-4 md:px-6">
      <span className="sr-only">Loading</span>
      <Skeleton className="h-8 w-2/3" />
      <Skeleton className="h-5 w-1/3" />
      <Skeleton className="h-11" />
      <Skeleton className="h-40" />
    </div>
  );
}
