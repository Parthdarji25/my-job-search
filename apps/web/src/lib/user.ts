import { useQuery } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

import { api } from "./api";

// region: attached
const never = () => () => undefined;
/** False while React attaches to the server's HTML. Parts of a page attach at different times, so an answer can arrive before some of them. */
const useAttached = () => useSyncExternalStore(never, () => true, () => false);
// endregion: attached

/** For public pages: whether somebody is signed in. Signed out is a normal answer, so nothing fails or redirects. */
export function useSignedIn(): boolean {
  const visitor = useQuery({ queryKey: ["visitor"], queryFn: async () => (await api.GET("/api/auth/visitor")).data!, staleTime: 300_000 });
  return useAttached() && Boolean(visitor.data?.signed_in);
}

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: async () => (await api.GET("/api/auth/me")).data!, staleTime: 300_000 });
