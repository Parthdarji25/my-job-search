import { useSyncExternalStore } from "react";

export interface Toast {
  id: number;
  message: string;
  /** "spoken" is for screen readers only, when the screen itself shows what happened. */
  tone: "info" | "error" | "spoken";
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
  publish([...(item.tone === "spoken" ? toasts : toasts.slice(-2)), item]);
}

export function act(item: Toast) {
  dismiss(item.id);
  item.action?.run();
}

/** Ctrl+Z reaches the newest Undo from anywhere, also while a panel keeps the focus. */
export function undoLatest(): boolean {
  const item = toasts.findLast((t) => t.action?.label === "Undo");
  if (item) act(item);
  return Boolean(item);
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
