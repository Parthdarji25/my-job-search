"use client";

import { type Stopped, StoppedPage } from "@/components/stopped-page";

/** Replaces the frame of the public pages, so it brings its own main part. */
export default function PageError(props: Stopped) {
  return (
    <main>
      <StoppedPage {...props} />
    </main>
  );
}
