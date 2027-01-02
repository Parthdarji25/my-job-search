import { useRouter, useSearchParams } from "next/navigation";
import { startTransition, useOptimistic } from "react";

// region: address
/**
 * State that lives in the address, so a reload, a shared link and the Back button keep it.
 * A change shows at once, also while the address is still catching up.
 */
export function useAddressState<State extends object>(base: string, read: (params: URLSearchParams) => State, write: (state: State) => string) {
  const router = useRouter();
  const [state, show] = useOptimistic(read(useSearchParams()));
  const change = (values: Partial<State>) =>
    startTransition(() => {
      const next = { ...state, ...values };
      show(next);
      const query = write(next);
      const address = query ? `${base}?${query}` : base;
      // The page that is already open needs nothing from the server.
      if (location.pathname === base) history.replaceState(null, "", address);
      else router.replace(address, { scroll: false });
    });
  return [state, change] as const;
}
// endregion: address
