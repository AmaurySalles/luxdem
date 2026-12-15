import { api } from "@/lib/api";

/** Browser-facing proxy to GET /api/search, so the backend URL stays server-side. */
export async function GET(request: Request) {
  const q = new URL(request.url).searchParams.get("q")?.trim() ?? "";
  if (!q) return Response.json([]);
  return Response.json(await api.search(q));
}
