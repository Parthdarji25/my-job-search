import type { Metadata } from "next";
import { Suspense } from "react";

import { ApplicationTable } from "@/components/application-table";

export const metadata: Metadata = { title: "Applied jobs" };

export default function Page() {
  return (
    <Suspense>
      <ApplicationTable title="Applied jobs" appliedOnly={true} hide={["location", "source"]} />
    </Suspense>
  );
}
