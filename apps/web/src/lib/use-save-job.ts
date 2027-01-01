import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api, ApiError } from "./api";
import type { Job } from "./jobs";
import { toast } from "./toast";
import { messageOf } from "./use-action";

/** Saves a listing to the board with one click. A likely duplicate asks first. */
export function useSaveJob(onSaved?: (applicationId: string) => void) {
  const queries = useQueryClient();
  const router = useRouter();
  const save = useMutation({
    mutationFn: async ({ job, anyway = false }: { job: Job; anyway?: boolean }) =>
      (await api.POST("/api/jobs/{job_id}/save", { params: { path: { job_id: job.id } }, body: { allow_duplicate: anyway } })).data!,
    onSuccess: ({ application, already_tracked }, { job }) => {
      onSaved?.(application.id);
      const name = `${job.title} at ${job.company}`;
      toast(already_tracked ? `${name} was already on your board.` : `${name} was added to Saved.`, {
        action: { label: "Open", run: () => router.push(`/applications/${application.id}`) },
      });
      for (const queryKey of [["jobs", "feed"], ["job", "feed"], ["applications"], ["home"]]) void queries.invalidateQueries({ queryKey });
    },
    onError: (error, { job }) => {
      if (error instanceof ApiError && error.code === "duplicate") {
        toast(`You already track ${error.fields.existing_title} at ${error.fields.existing_company}.`, { action: { label: "Save anyway", run: () => saveAnyway(job) } });
      } else toast(messageOf(error), { tone: "error" });
    },
  });
  function saveAnyway(job: Job) {
    save.mutate({ job, anyway: true });
  }
  return save;
}
