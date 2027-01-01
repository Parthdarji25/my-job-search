const SITE = "https://site.invalid";

/** The page to open after signing in. Only addresses inside this site are followed, read the way a browser reads them. */
export function safeNext(value: unknown): string {
  if (typeof value !== "string" || !value.startsWith("/") || !URL.canParse(value, SITE)) return "/home";
  const url = new URL(value, SITE);
  const path = url.pathname + url.search + url.hash;
  return url.origin === SITE && !path.startsWith("//") ? path : "/home";
}
