import { reportCrash } from "@/lib/crash-report";

// Next.js runs this file before the page becomes interactive, so early crashes are seen too.
window.addEventListener("error", (event) => reportCrash(event.error));
window.addEventListener("unhandledrejection", (event) => reportCrash(event.reason));
