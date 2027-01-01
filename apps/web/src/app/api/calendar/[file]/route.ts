const api = process.env.API_ORIGIN ?? "http://127.0.0.1:8100";
const waking = () => new Response("The calendar is not available right now.", { status: 503, headers: { "Retry-After": "60" } });

/** Passes a private calendar feed on. Its address is the key, so nothing here logs it. */
export async function GET(request: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  const from = request.headers.get("x-forwarded-for");
  try {
    const answer = await fetch(`${api}/api/calendar/${encodeURIComponent(file)}`, {
      headers: from ? { "X-Forwarded-For": from } : {},
      cache: "no-store",
      signal: AbortSignal.timeout(20_000),
    });
    const headers = new Headers({ "Cache-Control": "no-store" });
    for (const name of ["Content-Type", "Retry-After"]) {
      const value = answer.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(answer.body, { status: answer.status, headers });
  } catch {
    return waking();
  }
}
