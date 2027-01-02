import type { Metadata } from "next";

import { NewResume } from "./new-resume";

export const metadata: Metadata = { title: "Type in a resume" };

export default function Page() {
  return <NewResume />;
}
