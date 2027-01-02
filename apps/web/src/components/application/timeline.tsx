import { useInfiniteQuery } from "@tanstack/react-query";

import { api, byCursor } from "@/lib/api";
import { formatTime } from "@/lib/dates";
import { type Stage, stageLabel } from "@/lib/stages";

import { MoreButton } from "../ui/more-button";
import { ErrorState, ListSkeleton } from "../ui/states";
import { appKey } from "./data";

interface Event {
  actor: string;
  kind: string;
  from_stage: string | null;
  to_stage: string | null;
  data: Record<string, unknown>;
}

/** Names that a person would not use. The others read well without their underscores. */
const FIELDS: Record<string, string> = { resume_version_id: "resume used", url: "link", description: "job description", applied_at: "applied date", applied_via: "applied through", source: "found on" };

function describe({ kind, from_stage, to_stage, data }: Event): string {
  const to = to_stage ? stageLabel(to_stage as Stage) : "";
  const from = from_stage ? stageLabel(from_stage as Stage) : "";
  if (kind === "created") return `Added to ${to}`;
  if (kind === "stage_changed") return `Moved from ${from} to ${to}`;
  if (kind === "stage_undone") return `Move undone, back to ${to}`;
  if (kind === "edited" && Array.isArray(data.fields)) return `Edited ${data.fields.map((name) => FIELDS[name] ?? String(name).replaceAll("_", " ")).join(", ")}`;
  const text = kind.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function Timeline({ id }: { id: string }) {
  const events = useInfiniteQuery({
    queryKey: [...appKey(id), "events"],
    ...byCursor,
    queryFn: async ({ pageParam: cursor }) =>
      (await api.GET("/api/applications/{application_id}/events", { params: { path: { application_id: id }, query: { cursor } } }))
        .data!,
  });
  if (events.isPending) return <ListSkeleton heading={false} />;
  if (events.isError) return <ErrorState error={events.error} onRetry={() => void events.refetch()} />;
  return (
    <>
      <ol className="grid max-w-prose">
        {events.data.pages.flatMap((p) => p.items).map((event) => (
          <li key={event.id} className="grid gap-x-4 border-b border-line py-3 last:border-0 sm:grid-cols-[11rem_1fr]">
            <time dateTime={event.created_at} className="text-small text-muted">
              {formatTime(event.created_at)}
            </time>
            <span>
              {describe(event)}
              {event.actor === "assistant" && <span className="text-muted">, suggested by AI and approved by you</span>}
            </span>
          </li>
        ))}
      </ol>
      <MoreButton list={events} />
    </>
  );
}
