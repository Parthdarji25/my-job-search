import { type InfiniteData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, byCursor } from "./api";
import type { components } from "./api-types";
import { type Application, type Stage, stageLabel } from "./stages";
import { toast } from "./toast";
import { each } from "./use-action";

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
    queryFn: async ({ pageParam }) =>
      (
        await api.GET("/api/applications", {
          params: { query: { stage: [stage], sort: "position", descending: false, limit: 30, cursor: pageParam } },
        })
      ).data!,
    ...byCursor,
  });

export interface Move {
  application: Application;
  to: Stage;
  appliedAt?: string;
}

const moveOne = async ({ application, to, appliedAt }: Move) =>
  (
    await api.POST("/api/applications/{application_id}/stage", {
      params: { path: { application_id: application.id } },
      body: { version: application.version, stage: to, applied_at: appliedAt ?? null },
    })
  ).data!;

function useUndoMoves() {
  const queries = useQueryClient();
  const refresh = () =>
    Promise.all([["applications"], ["application"], ["home"]].map((queryKey) => queries.invalidateQueries({ queryKey })));
  const undo = async (moved: { id: string; version: number }[]) => {
    const { done, failed, reason } = await each(moved, ({ id, version }) =>
      api.POST("/api/applications/{application_id}/stage/undo", { params: { path: { application_id: id } }, body: { version } }),
    );
    if (done.length) toast(done.length === 1 ? "The move was undone." : `${done.length} moves were undone.`);
    if (failed) toast(`${failed === 1 ? "A move" : `${failed} moves`} could not be undone. ${reason}`, { tone: "error" });
    await refresh();
  };
  return { refresh, undo };
}

/** Move several applications. Each one that worked can be undone, and the rest are named as not moved. */
export function useMoveMany() {
  const { refresh, undo } = useUndoMoves();
  return useMutation({
    mutationFn: ({ items, to, appliedAt }: { items: Application[]; to: Stage; appliedAt?: string }) =>
      each(items, (application) => moveOne({ application, to, appliedAt: application.applied_at ? undefined : appliedAt })),
    onSuccess: ({ done, failed, reason }, { to }) => {
      if (done.length) {
        toast(`${done.length} moved to ${stageLabel(to)}.`, { action: { label: "Undo", run: () => void undo(done) } });
      }
      if (failed) toast(`${failed} ${failed === 1 ? "was" : "were"} not moved. ${reason}`, { tone: "error" });
      void refresh();
    },
  });
}

/** Move a card at once, then confirm with the server. A refused move puts the card back and offers a retry. */
export function useMove() {
  const queries = useQueryClient();
  const { refresh, undo } = useUndoMoves();

  const move = useMutation({
    mutationFn: moveOne,
    // region: optimistic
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
      // endregion: optimistic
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
        action: { label: "Undo", run: () => void undo([saved]) },
      });
      saved.notices.forEach((notice) => toast(notice));
      void refresh();
    },
  });
  return move;
}
