import { type InfiniteData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError } from "./api";
import type { components } from "./api-types";
import { type Application, type Stage, stageLabel } from "./stages";
import { toast } from "./toast";

type Page = components["schemas"]["ApplicationPage"];
type Column = InfiniteData<Page, string | undefined>;
type Counts = Record<string, number>;

const columnKey = (stage: Stage) => ["applications", "column", stage] as const;
const countsKey = ["applications", "counts"] as const;

export const useCounts = () =>
  useQuery({ queryKey: countsKey, queryFn: async (): Promise<Counts> => (await api.GET("/api/applications/counts")).data! });

export const useColumn = (stage: Stage, enabled = true) =>
  useInfiniteQuery({
    queryKey: columnKey(stage),
    enabled,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) =>
      (
        await api.GET("/api/applications", {
          params: { query: { stage: [stage], sort: "position", descending: false, limit: 30, cursor: pageParam } },
        })
      ).data!,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });

export interface Move {
  application: Application;
  to: Stage;
  appliedAt?: string;
}

/** Move a card at once, then confirm with the server. A refused move puts the card back and offers a retry. */
export function useMove() {
  const queries = useQueryClient();
  const refresh = () =>
    Promise.all([["applications"], ["application"], ["home"]].map((queryKey) => queries.invalidateQueries({ queryKey })));

  const undo = async (id: string, version: number) => {
    try {
      await api.POST("/api/applications/{application_id}/stage/undo", {
        params: { path: { application_id: id } },
        body: { version },
      });
      toast("The move was undone.");
    } catch (error) {
      toast(error instanceof ApiError ? error.message : "The move could not be undone.", { tone: "error" });
    }
    await refresh();
  };

  const move = useMutation({
    mutationFn: async ({ application, to, appliedAt }: Move) =>
      (
        await api.POST("/api/applications/{application_id}/stage", {
          params: { path: { application_id: application.id } },
          body: { version: application.version, stage: to, applied_at: appliedAt ?? null },
        })
      ).data!,
    onMutate: async ({ application, to }) => {
      await queries.cancelQueries({ queryKey: ["applications"] });
      const before = queries.getQueriesData({ queryKey: ["applications"] });
      queries.setQueryData<Column>(columnKey(application.stage), (old) =>
        old && { ...old, pages: old.pages.map((p) => ({ ...p, items: p.items.filter((i) => i.id !== application.id) })) },
      );
      queries.setQueryData<Column>(columnKey(to), (old) =>
        old && {
          ...old,
          pages: old.pages.map((p, n) => (n ? p : { ...p, items: [{ ...application, stage: to }, ...p.items] })),
        },
      );
      queries.setQueryData<Counts>(countsKey, (old) =>
        old && { ...old, [application.stage]: (old[application.stage] ?? 1) - 1, [to]: (old[to] ?? 0) + 1 },
      );
      return { before };
    },
    onError: (error, variables, context) => {
      context?.before.forEach(([key, data]) => queries.setQueryData(key, data));
      const conflict = error instanceof ApiError && error.code === "version_conflict";
      const name = `${variables.application.title} went back to ${stageLabel(variables.application.stage)}.`;
      if (conflict) {
        toast(`${name} It was changed in another tab, so the latest version is shown now.`, { tone: "error" });
        void refresh();
      } else {
        toast(`${name} ${error.message}`, { tone: "error", action: { label: "Retry", run: () => move.mutate(variables) } });
      }
    },
    onSuccess: (saved, { to }) => {
      toast(`${saved.title} moved to ${stageLabel(to)}.`, {
        action: { label: "Undo", run: () => void undo(saved.id, saved.version) },
      });
      saved.notices.forEach((notice) => toast(notice));
      void refresh();
    },
  });
  return move;
}
