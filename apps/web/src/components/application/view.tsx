"use client";

import { ArrowLeft, ExternalLink, MoreHorizontal, X } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Tabs } from "radix-ui";
import { useState } from "react";

import { api, ApiError } from "@/lib/api";
import { useStageMove } from "@/components/stage-move";
import { formatDay, formatTime } from "@/lib/dates";
import { type Application, type Stage, STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { Button, buttonStyles } from "../ui/button";
import { Menu, MenuItem } from "../ui/menu";
import { StageRail } from "../ui/stage-rail";
import { EmptyState, ErrorState, ListSkeleton, Skeleton } from "../ui/states";
import { EmailDialog } from "../ai/email";
import { WaitingSuggestions } from "../ai/waiting";
import { appKey, type Detail, LISTS, ROUND_TYPES, useDetail, useRounds, withQuestions } from "./data";
import { Documents } from "./documents";
import { Interviews } from "./interviews";
import { Notes } from "./notes";
import { Overview } from "./overview";
import { QuestionsAsked } from "./questions";
import { Timeline } from "./timeline";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "timeline", label: "Timeline" },
  { id: "interviews", label: "Interviews" },
  { id: "questions", label: "Questions asked" },
  { id: "documents", label: "Documents" },
  { id: "notes", label: "Notes" },
] as const;
type Tab = (typeof TABS)[number]["id"];

/** On a phone not every name fits, so the chosen one moves to the middle. */
const showWhole = (chosen: HTMLElement | null) => {
  const list = chosen?.parentElement;
  if (list) list.scrollLeft = chosen.offsetLeft - (list.clientWidth - chosen.clientWidth) / 2;
};

export function ApplicationView({ id, onClose }: { id: string; onClose?: () => void }) {
  const detail = useDetail(id);
  // ?tab=questions opens a section directly, from Home or the question bank.
  const wanted = useSearchParams().get("tab");
  const [tab, setTab] = useState<Tab>(() => TABS.find((t) => t.id === wanted)?.id ?? "overview");
  if (detail.isPending) return <ViewSkeleton onClose={onClose} />;
  if (detail.isError) {
    const missing = detail.error instanceof ApiError && ["not_found", "invalid_input"].includes(detail.error.code);
    return (
      <div className="px-4 pt-4 md:px-6">
        <Leave onClose={onClose} />
        {missing ? (
          <EmptyState
            heading="h1"
            title="This application does not exist"
            text="It may have been deleted, or the link may be wrong."
            action={
              <Link href="/board" className={buttonStyles({ look: "main" })}>
                Go to the board
              </Link>
            }
          />
        ) : (
          <ErrorState heading="h1" error={detail.error} onRetry={() => void detail.refetch()} />
        )}
      </div>
    );
  }
  const application = detail.data;
  return (
    <Tabs.Root value={tab} onValueChange={(name) => setTab(name as Tab)}>
      <Header application={application} onClose={onClose} tab={tab} onTab={setTab} />
      <Tabs.List aria-label="Application sections" className="sticky top-0 z-20 flex overflow-x-auto border-b border-line bg-canvas px-4 md:px-6">
        {TABS.map(({ id, label }) => (
          <Tabs.Trigger
            key={id}
            ref={id === tab ? showWhole : undefined}
            value={id}
            className="min-h-11 shrink-0 border-b-2 border-transparent px-3 text-small text-muted first:-ml-3 data-[state=active]:border-accent data-[state=active]:font-medium data-[state=active]:text-ink"
          >
            {label}
          </Tabs.Trigger>
        ))}
      </Tabs.List>
      <div className="px-4 py-5 max-md:pb-24 md:px-6">
        <Tabs.Content value="overview">
          <Overview application={application} />
        </Tabs.Content>
        <Tabs.Content value="timeline">
          <Timeline id={id} />
        </Tabs.Content>
        <Tabs.Content value="interviews">
          <Interviews id={id} />
        </Tabs.Content>
        <Tabs.Content value="questions">
          <QuestionsAsked id={id} />
        </Tabs.Content>
        <Tabs.Content value="documents">
          <Documents application={application} />
        </Tabs.Content>
        <Tabs.Content value="notes">
          <Notes id={id} />
        </Tabs.Content>
      </div>
    </Tabs.Root>
  );
}

/** The way out: closes the panel, or goes back to the board on phones, where this page hides the menu bar. */
function Leave({ onClose }: { onClose?: () => void }) {
  if (onClose) {
    return (
      <Button look="quiet" shape="icon" aria-label="Close" className="float-right" onClick={onClose}>
        <X aria-hidden />
      </Button>
    );
  }
  return (
    <Link href="/board" aria-label="Back to board" className={`${buttonStyles({ look: "quiet", shape: "icon" })} -ml-3 md:hidden`}>
      <ArrowLeft aria-hidden />
    </Link>
  );
}

interface HeaderProps {
  application: Detail;
  onClose?: () => void;
  tab: Tab;
  onTab: (tab: Tab) => void;
}

const link = "min-h-11 text-left text-accent underline underline-offset-2 lg:min-h-7";

function Header({ application, onClose, tab, onTab }: HeaderProps) {
  const rounds = useRounds(application.id);
  const next = rounds.data
    ?.filter((r) => r.starts_at && r.result === "pending" && new Date(r.starts_at) > new Date())
    .sort((a, b) => a.starts_at!.localeCompare(b.starts_at!))[0];
  const router = useRouter();
  const [email, setEmail] = useState(false);
  const { start, dialog } = useStageMove();
  const path = { params: { path: { application_id: application.id } } };
  const refresh = [appKey(application.id), ...LISTS, ["questions"]];
  const restore = useAction(() => api.POST("/api/applications/{application_id}/restore", path), {
    refresh,
    done: () => toast(`${application.title} is back.`),
  });
  const remove = useAction(async () => (await api.DELETE("/api/applications/{application_id}", path)).data!, {
    refresh: [...LISTS, ["questions"]],
    done: ({ questions_affected: n }) => {
      toast(`${application.title} was deleted${withQuestions(n)}.`, {
        action: { label: "Undo", run: () => restore.mutate() },
      });
      if (onClose) onClose();
      else router.push("/board");
    },
  });
  return (
    <header className="grid gap-3 px-4 pt-4 pb-3 md:px-6">
      <div className="flex items-start gap-2">
        {!onClose && <Leave />}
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
          <MenuItem onSelect={() => setEmail(true)}>Paste an email about this job</MenuItem>
          <MenuItem danger onSelect={() => remove.mutate()}>
            Delete application
          </MenuItem>
        </Menu>
        {onClose && <Leave onClose={onClose} />}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <StageRail stage={application.stage} showLabel={false} />
        {application.applied_at && <span className="text-small text-muted">Applied {formatDay(application.applied_at)}</span>}
        {/* On phones this row is an action bar at the bottom. Questions uses that place for quick-add. */}
        <div
          className={`flex items-center gap-2 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:z-30 max-md:border-t max-md:border-line max-md:bg-surface max-md:px-4 max-md:pt-2 max-md:pb-[calc(0.5rem+env(safe-area-inset-bottom))] ${tab === "questions" ? "max-md:hidden" : ""}`}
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
        <Button look="quiet" className="max-md:hidden" onClick={() => setEmail(true)}>
          Paste an email
        </Button>
      </div>
      {application.listing_closed && (
        <p role="note" className="border-l-2 border-danger pl-3 text-small">
          <strong className="font-semibold">The listing is closed.</strong> The source no longer shows this job. Your record stays here.
        </p>
      )}
      {(next || application.description) && (
        <div className="flex flex-wrap items-center gap-x-4 text-small">
          {next && (
            <button type="button" className={link} onClick={() => onTab("interviews")}>
              {ROUND_TYPES[next.kind]} round, {formatTime(next.starts_at!)}
            </button>
          )}
          {application.description && (
            <button type="button" className={link} onClick={() => onTab("documents")}>
              Job description
            </button>
          )}
        </div>
      )}
      <WaitingSuggestions applicationId={application.id} title="Waiting for your decision" except={tab === "documents" ? "tailored_resume" : undefined} />
      {dialog}
      <EmailDialog open={email} onOpenChange={setEmail} applicationId={application.id} />
    </header>
  );
}

function ViewSkeleton({ onClose }: { onClose?: () => void }) {
  return (
    <div className="px-4 pt-4 md:px-6">
      <Leave onClose={onClose} />
      <div className="grid gap-3">
        <Skeleton className="h-7 w-2/3" />
        <Skeleton className="h-5 w-1/3" />
        <Skeleton className="mb-4 h-5 w-1/2" />
        <ListSkeleton rows={5} />
      </div>
    </div>
  );
}
