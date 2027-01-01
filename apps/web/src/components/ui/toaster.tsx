"use client";

import { X } from "lucide-react";

import { dismiss, useToasts } from "@/lib/toast";

import { Button } from "./button";

export function Toaster() {
  const toasts = useToasts();
  return (
    <div
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed inset-x-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-[60] grid justify-items-center gap-2 md:bottom-6"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto flex w-full max-w-md items-center gap-2 rounded-dialog border border-line bg-raised py-1 pr-1 pl-4 text-small shadow-float"
        >
          <p className={`flex-1 py-2 ${t.tone === "error" ? "text-danger" : ""}`}>{t.message}</p>
          {t.action && (
            <Button
              look="quiet"
              className="text-accent"
              onClick={() => {
                dismiss(t.id);
                t.action?.run();
              }}
            >
              {t.action.label}
            </Button>
          )}
          <Button look="quiet" shape="icon" aria-label="Close message" onClick={() => dismiss(t.id)}>
            <X aria-hidden />
          </Button>
        </div>
      ))}
    </div>
  );
}
