import Link from "next/link";

import { buttonStyles } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/states";

export default function NotFound() {
  return (
    <div className="px-4 py-6 md:px-6 lg:px-8">
      <EmptyState
        heading="h1"
        title="This job is gone"
        text="The company removed it, or the link is wrong."
        action={
          <Link href="/jobs" className={buttonStyles({ look: "main" })}>
            See open jobs
          </Link>
        }
      />
    </div>
  );
}
