import { useSyncExternalStore } from "react";

export interface Toast {
  id: number;
  message: string;
  tone: "info" | "error";
  action?: { label: string; run: () => void };
}

let toasts: Toast[] = [];
let nextId = 1;
const listeners = new Set<() => void>();
const publish = (next: Toast[]) => {
  toasts = next;
  listeners.forEach((listener) => listener());
};

export const dismiss = (id: number) => publish(toasts.filter((t) => t.id !== id));

export function toast(message: string, options: Partial<Pick<Toast, "tone" | "action">> = {}) {
  const item: Toast = { id: nextId++, message, tone: options.tone ?? "info", action: options.action };
  publish([...toasts.slice(-2), item]);
  // Errors stay until closed. Others leave time to read and to reach Undo.
  if (item.tone === "info") setTimeout(() => dismiss(item.id), 10_000);
}

const empty: Toast[] = [];
export const useToasts = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => toasts,
    () => empty,
  );
