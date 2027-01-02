"use client";

import { X } from "lucide-react";
import { Dialog as Base } from "radix-ui";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Button } from "./button";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  /** Full screen on phones, for forms. A sheet rises from the bottom. Small dialogs stay centred. */
  size?: "form" | "sheet" | "small";
  children: ReactNode;
}

export function Dialog({ open, onOpenChange, title, description, size = "small", children }: Props) {
  return (
    <Base.Root open={open} onOpenChange={onOpenChange}>
      <Base.Portal>
        <Base.Overlay className="fixed inset-0 z-40 bg-scrim" />
        <Base.Content
          {...(description ? {} : { "aria-describedby": undefined })}
          // region: first-field
          onOpenAutoFocus={(event) => {
            const field = (event.currentTarget as HTMLElement).querySelector<HTMLElement>("[data-first]");
            if (field) {
              event.preventDefault();
              field.focus();
            }
          }}
          // endregion: first-field
          className={cn(
            "fixed z-50 flex flex-col bg-raised shadow-float",
            size === "form"
              ? "inset-0 pt-[env(safe-area-inset-top)] md:inset-auto md:top-1/2 md:left-1/2 md:max-h-[90dvh] md:w-[44rem] md:max-w-[92vw] md:-translate-1/2 md:rounded-dialog"
              : size === "sheet"
                ? "inset-x-0 bottom-0 max-h-[85dvh] rounded-t-dialog pb-[env(safe-area-inset-bottom)] md:inset-x-auto md:top-1/2 md:bottom-auto md:left-1/2 md:w-[26rem] md:-translate-1/2 md:rounded-dialog"
                : "top-1/2 left-1/2 w-[26rem] max-w-[calc(100vw-2rem)] -translate-1/2 rounded-dialog",
          )}
        >
          <header className="flex items-center justify-between gap-4 px-4 pt-3 pb-2 md:px-6">
            <div>
              <Base.Title className="text-heading font-semibold">{title}</Base.Title>
              {description && <Base.Description className="text-small text-muted">{description}</Base.Description>}
            </div>
            <Base.Close asChild>
              <Button look="quiet" shape="icon" aria-label="Close">
                <X aria-hidden />
              </Button>
            </Base.Close>
          </header>
          {children}
        </Base.Content>
      </Base.Portal>
    </Base.Root>
  );
}
