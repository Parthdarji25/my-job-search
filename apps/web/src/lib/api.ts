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

/** Turn any failed answer into one error type. */
export async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const error = (body as { error?: { code?: string; message?: string; fields?: Record<string, string> } } | null)?.error;
  if (error?.code && error.code !== "unavailable") return new ApiError(error.code, error.message ?? "", error.fields);
  // Our API names every error. Without a name, the answer comes from a host in between that could not reach it.
  if (response.status >= 500) {
    return new ApiError("waking", "The server is waking up. This can take one or two minutes.");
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
  // While the server starts, its host can answer with a page of its own. The API itself never sends one.
  if (response.headers.get("content-type")?.startsWith("text/html")) throw await toApiError(new Response(null, { status: 503 }));
  return response;
}

// region: client
export const api = createClient<paths>({ baseUrl: "", fetch: send });
// endregion: client

/** Only reads are repeated: about 3 minutes while the server wakes, twice when offline, never for real errors. */
export function shouldRetry(failures: number, error: unknown): boolean {
  if (!(error instanceof ApiError)) return false;
  if (error.code === "waking") return failures < 36;
  return error.code === "offline" && failures < 2;
}

export const retryDelay = (failures: number) => Math.min(1000 * 2 ** failures, 5000);

interface ListPage<Item> {
  items: Item[];
  next_cursor: string | null;
}

/** Reads a short list to its end, for screens that need all of it at once. */
export async function everyPage<Item>(read: (cursor?: string) => Promise<{ data?: ListPage<Item> }>): Promise<Item[]> {
  const items: Item[] = [];
  let cursor: string | undefined;
  do {
    const page = (await read(cursor)).data!;
    items.push(...page.items);
    cursor = page.next_cursor ?? undefined;
  } while (cursor);
  return items;
}

/** The same settings for every list with a "Show more" button. */
export const byCursor = {
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (page: ListPage<unknown>) => page.next_cursor ?? undefined,
};
