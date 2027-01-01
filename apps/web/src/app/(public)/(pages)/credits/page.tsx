import type { Metadata } from "next";

import { TextPage } from "@/components/text-page";

import { Credits } from "./credits";

export const metadata: Metadata = { title: "Job sources", description: "Where the jobs on this site come from.", alternates: { canonical: "/credits" } };

export default function Page() {
  return (
    <TextPage title="Job sources" intro="Every job comes from an official, public feed. We read no site that needs a login, and every job links to where it was published.">
      <Credits />
    </TextPage>
  );
}
