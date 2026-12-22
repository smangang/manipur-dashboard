import { API_BASE } from "@/lib/api";

/** Passes the API's CSV through, because the API itself may not be public. */
export async function GET(request: Request) {
  const query = new URLSearchParams(
    [...new URL(request.url).searchParams].filter(([, value]) => value),
  );
  const response = await fetch(`${API_BASE}/export/projects.csv?${query}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) return new Response("The download is not available.", { status: 502 });
  return new Response(response.body, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": response.headers.get("content-disposition") ?? "attachment",
    },
  });
}
