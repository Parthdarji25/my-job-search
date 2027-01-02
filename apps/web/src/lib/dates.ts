/** Today's date where the user is, as YYYY-MM-DD. */
export function today(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

// region: day
/** A plain date such as 2026-11-03 has no timezone, so it is read as local midnight. */
export function formatDay(value: string): string {
  return new Date(`${value}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
// endregion: day

export function daysSince(value: string, now = Date.now()): number {
  return Math.max(0, Math.floor((now - new Date(value).getTime()) / 86_400_000));
}

export function agoText(days: number): string {
  if (days === 0) return "today";
  return days === 1 ? "1 day ago" : `${days} days ago`;
}

/** An instant, shown in the reader's own timezone. */
export function formatTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** How far away an instant is, in calendar days: "today", "tomorrow", "in 3 days", "2 days ago". */
export function whenText(value: string, now = new Date()): string {
  const start = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((start(new Date(value)) - start(now)) / 86_400_000);
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  return days > 0 ? `in ${days} days` : agoText(-days);
}

/** An instant as the value of a datetime-local field, and back. */
export function toLocalInput(value: string | null | undefined): string {
  if (!value) return "";
  const d = new Date(value);
  const time = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  return `${today(d)}T${time}`;
}
export const fromLocalInput = (value: string) => (value ? new Date(value).toISOString() : null);

export const myTimezone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
