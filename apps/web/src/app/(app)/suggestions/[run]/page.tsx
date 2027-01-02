import type { Metadata } from "next";

import { SuggestionPage } from "./suggestion";

export const metadata: Metadata = { title: "Suggestion" };

export default async function Page({ params }: { params: Promise<{ run: string }> }) {
  return <SuggestionPage id={(await params).run} />;
}
