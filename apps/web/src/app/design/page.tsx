import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Samples } from "./samples";

export const metadata: Metadata = { title: "Design", robots: { index: false } };

/** Every token and shared component on one page. It exists in development only. */
export default function Page() {
  if (process.env.NODE_ENV === "production") notFound();
  return <Samples />;
}
