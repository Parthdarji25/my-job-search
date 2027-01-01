import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { formatTime } from "@/lib/dates";
import { type Stage, stageLabel } from "@/lib/stages";

import { ErrorState, Skeleton } from "../ui/states";
import { appKey } from "./data";

interface Event {
  kind: string;
  from_stage: string | null;
  to_stage: string | null;
  data: Record<string, unknown>;
}

function describe({ kind, from_stage, to_stage, data }: Event): string {
  const to = to_stage ? stageLabel(to_stage as Stage) : "";
  const from = from_stage ? stageLabel(from_stage as Stage) : "";
  if (kind === "created") return `Added to ${to}`;
  if (kind === "stage_changed") return `Moved from ${from} to ${to}`;
  if (kind === "stage_undone") return `Move undone, back to ${to}`;
  if (kind === "edited" && Array.isArray(data.fields)) return `Edited ${data.fields.join(", ").replaceAll("_", " ")}`;
  const text = kind.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function Timeline({ id }: { id: string }) {
  const events = useQuery({
    queryKey: [...appKey(id), "events"],
    queryFn: async () =>
      (await api.GET("/api/applications/{application_id}/events", { params: { path: { application_id: id } } })).data!,
  });
  if (events.isPending) return <Skeleton className="h-40" />;
  if (events.isError) return <ErrorState error={events.error} onRetry={() => void events.refetch()} />;
  return (
    <ol className="grid max-w-prose">
      {events.data.map((event) => (
        <li key={event.id} className="grid gap-x-4 border-b border-line py-3 last:border-0 sm:grid-cols-[11rem_1fr]">
          <time dateTime={event.created_at} className="text-small text-muted">
            {formatTime(event.created_at)}
          </time>
          <span>{describe(event)}</span>
        </li>
      ))}
    </ol>
  );
}
