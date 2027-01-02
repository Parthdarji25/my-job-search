"use client";

import { X } from "lucide-react";
import { useEffect, useState } from "react";

import { act, dismiss, type Toast, useToasts } from "@/lib/toast";

import { Button } from "./button";

const SHOWN_FOR = 10_000;

export function Toaster() {
  const toasts = useToasts();
  return (
    <div
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed inset-x-4 print:hidden bottom-[calc(5rem+env(safe-area-inset-bottom))] z-[60] grid justify-items-center gap-2 md:bottom-6"
    >
      {toasts.map((t) => (
        <Message key={t.id} toast={t} />
      ))}
    </div>
  );
}

function Message({ toast }: { toast: Toast }) {
  const [held, setHeld] = useState(false);
  // Errors stay until closed. Others leave time to read and to reach Undo, and wait while someone points at them.
  useEffect(() => {
    if (held || toast.tone === "error") return;
    const timer = setTimeout(() => dismiss(toast.id), SHOWN_FOR);
    return () => clearTimeout(timer);
  }, [held, toast]);
  const hold = () => setHeld(true);
  const release = () => setHeld(false);
  const undo = toast.action?.label === "Undo";
  if (toast.tone === "spoken") return <p className="sr-only">{toast.message}</p>;
  return (
    <div
      onPointerEnter={hold}
      onPointerLeave={release}
      onFocus={hold}
      onBlur={release}
      className="pointer-events-auto flex w-full max-w-md items-center gap-2 rounded-dialog border border-line bg-raised py-1 pr-1 pl-4 text-small shadow-float"
    >
      <p className={`flex-1 py-2 ${toast.tone === "error" ? "text-danger" : ""}`}>{toast.message}</p>
      {toast.action && (
        <Button
          look="quiet"
          className="text-accent"
          aria-keyshortcuts={undo ? "Control+Z Meta+Z" : undefined}
          title={undo ? "Undo (Ctrl Z)" : undefined}
          onClick={() => act(toast)}
        >
          {toast.action.label}
        </Button>
      )}
      <Button look="quiet" shape="icon" aria-label="Close message" onClick={() => dismiss(toast.id)}>
        <X aria-hidden />
      </Button>
    </div>
  );
}
