import { useSyncExternalStore } from "react";

const query = "(width >= 64rem)";

/** True when two columns fit side by side. False while the server renders. */
export const useWide = () =>
  useSyncExternalStore(
    (listener) => {
      const media = matchMedia(query);
      media.addEventListener("change", listener);
      return () => media.removeEventListener("change", listener);
    },
    () => matchMedia(query).matches,
    () => false,
  );
