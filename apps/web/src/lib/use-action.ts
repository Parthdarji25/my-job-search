import { type QueryKey, useMutation, useQueryClient } from "@tanstack/react-query";

import { ApiError } from "./api";
import { toast } from "./toast";

interface Options<Result, Input> {
  /** Lists to load again afterwards. */
  refresh?: QueryKey[];
  done?: (result: Result, input: Input) => void;
  /** Forms show their own errors, so they turn the message off. */
  quiet?: boolean;
}

/** A change on the server that refreshes what it touched and never fails silently. */
export function useAction<Input = void, Result = unknown>(
  run: (input: Input) => Promise<Result>,
  { refresh = [], done, quiet = false }: Options<Result, Input> = {},
) {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: async (result, input) => {
      done?.(result, input);
      await Promise.all(refresh.map((queryKey) => queries.invalidateQueries({ queryKey })));
    },
    onError: (error) => {
      if (!quiet) toast(error instanceof ApiError ? error.message : "That did not work. Please try again.", { tone: "error" });
    },
  });
}

export const fieldErrors = (error: unknown): Record<string, string> => (error instanceof ApiError ? error.fields : {});
