import createClient from "openapi-fetch";

import type { paths } from "./api-types";

export type ErrorCode =
  | "offline"
  | "waking"
  | "not_signed_in"
  | "not_found"
  | "invalid_input"
  | "duplicate"
  | "version_conflict"
  | "conflict"
  | "rate_limited"
  | (string & {});

export class ApiError extends Error {
  constructor(
    readonly code: ErrorCode,
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

const WAKING = new Set([502, 503, 504]);

/** Turn any failed answer into one error type. */
export async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const error = (body as { error?: { code?: string; message?: string; fields?: Record<string, string> } } | null)?.error;
  if (error?.code && error.code !== "unavailable") return new ApiError(error.code, error.message ?? "", error.fields);
  if (WAKING.has(response.status)) {
    return new ApiError("waking", "The server is waking up. This can take about a minute.");
  }
  return new ApiError("unknown", "Something went wrong. Please try again.");
}

async function send(request: Request): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(request);
  } catch {
    throw navigator.onLine
      ? new ApiError("waking", "The server is not answering yet. It may be waking up.")
      : new ApiError("offline", "You are offline. Check your connection and try again.");
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

export const api = createClient<paths>({ baseUrl: "", fetch: send });

/** Only reads are repeated: about 90 seconds while the server wakes, twice when offline, never for real errors. */
export function shouldRetry(failures: number, error: unknown): boolean {
  if (!(error instanceof ApiError)) return false;
  if (error.code === "waking") return failures < 18;
  return error.code === "offline" && failures < 2;
}

export const retryDelay = (failures: number) => Math.min(1000 * 2 ** failures, 5000);
