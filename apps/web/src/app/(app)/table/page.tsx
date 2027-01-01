import type { Metadata } from "next";
import { Suspense } from "react";

import { ApplicationTable } from "@/components/application-table";

export const metadata: Metadata = { title: "All applications" };

export default function Page() {
  return (
    <Suspense>
      <ApplicationTable title="All applications" appliedOnly={false} hide={["via", "rounds", "questions"]} />
    </Suspense>
  );
}
