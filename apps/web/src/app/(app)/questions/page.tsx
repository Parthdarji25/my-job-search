import type { Metadata } from "next";
import { Suspense } from "react";

import { Bank } from "./bank";

export const metadata: Metadata = { title: "Question bank" };

export default function Page() {
  return (
    <Suspense>
      <Bank />
    </Suspense>
  );
}
