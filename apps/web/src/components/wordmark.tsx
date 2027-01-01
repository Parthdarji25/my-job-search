import { APP_NAME } from "@/lib/config";

export function Mark({ className = "size-6" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="7" fill="var(--accent)" />
      <path d="M8 20.5 24 8l-5.2 16-3.6-6.1z" fill="var(--on-accent)" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2 font-semibold tracking-tight">
      <Mark />
      {APP_NAME}
    </span>
  );
}
