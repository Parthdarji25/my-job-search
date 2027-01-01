import type { Metadata } from "next";

import { ApplicationView } from "@/components/application/view";

export const metadata: Metadata = { title: "Application" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="mx-auto max-w-5xl">
      <ApplicationView id={id} />
    </div>
  );
}
