import { useQuery } from "@tanstack/react-query";

import { api } from "./api";

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: async () => (await api.GET("/api/auth/me")).data!, staleTime: 300_000 });
