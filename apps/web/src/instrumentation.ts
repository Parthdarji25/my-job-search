import type { Instrumentation } from "next";

import { describeCrash, pagePattern } from "@/lib/crash-report";

/** A page that broke on the web server. The browser only gets its number, the digest. */
export const onRequestError: Instrumentation.onRequestError = async (error, _request, { routePath }) => {
  const report = describeCrash(error, pagePattern(routePath.replace(/^\/app|\/page$|\/\([^)]+\)/g, "")));
  if (!report) return;
  await fetch(`${process.env.API_ORIGIN ?? "http://127.0.0.1:8100"}/api/errors`, {
    method: "POST",
    // The API only accepts changes that come from our own site.
    headers: { "Content-Type": "application/json", Origin: process.env.SITE_URL ?? "http://localhost:3100" },
    body: JSON.stringify(report),
    signal: AbortSignal.timeout(3000),
  }).catch(() => undefined);
};
