import type { Metadata } from "next";

import { ResumePage } from "./resume";

export const metadata: Metadata = { title: "Resume" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  return <ResumePage id={(await params).id} />;
}
