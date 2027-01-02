"use client";

import "./globals.css";

import { type Stopped, StoppedPage } from "@/components/stopped-page";

/** Shown when the frame around all pages breaks. It replaces that frame, so it brings its own document. */
export default function GlobalError(props: Stopped) {
  return (
    <html lang="en">
      <body>
        <title>This page stopped working</title>
        <main>
          <StoppedPage {...props} />
        </main>
      </body>
    </html>
  );
}
