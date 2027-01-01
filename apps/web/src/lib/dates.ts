/** Today's date where the user is, as YYYY-MM-DD. */
export function today(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** A plain date such as 2026-11-03 has no timezone, so it is read as local midnight. */
export function formatDay(value: string): string {
  return new Date(`${value}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function daysSince(value: string, now = Date.now()): number {
  return Math.max(0, Math.floor((now - new Date(value).getTime()) / 86_400_000));
}

export function agoText(days: number): string {
  if (days === 0) return "today";
  return days === 1 ? "1 day ago" : `${days} days ago`;
}
