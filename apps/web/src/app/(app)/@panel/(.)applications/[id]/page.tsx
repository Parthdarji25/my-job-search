"use client";

import { Dialog } from "radix-ui";
import { usePathname, useRouter } from "next/navigation";
import { use } from "react";

import { ApplicationView } from "@/components/application/view";

export default function Panel({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const path = usePathname();
  // Next.js keeps a panel mounted after moving to another page, so it hides itself there.
  if (!path.startsWith("/applications/")) return null;
  return (
    <Dialog.Root open onOpenChange={(open) => !open && router.back()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-ink/30" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-y-0 right-0 z-50 w-full overflow-y-auto border-line bg-canvas pt-[env(safe-area-inset-top)] shadow-float outline-none md:w-[46rem] md:max-w-[90vw] md:border-l"
          // Toasts sit outside the panel. Using Undo must not close it.
          onInteractOutside={(e) => (e.target as HTMLElement).closest("[role=status]") && e.preventDefault()}
        >
          <Dialog.Title className="sr-only">Application</Dialog.Title>
          <ApplicationView id={id} onClose={() => router.back()} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
