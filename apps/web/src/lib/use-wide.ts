import { useSyncExternalStore } from "react";

// region: wide
/** True when two columns fit side by side. False while the server renders. */
export const useWide = (query = "(width >= 64rem)") =>
  useSyncExternalStore(
    (listener) => {
      const media = matchMedia(query);
      media.addEventListener("change", listener);
      return () => media.removeEventListener("change", listener);
    },
    () => matchMedia(query).matches,
    () => false,
  );
// endregion: wide
