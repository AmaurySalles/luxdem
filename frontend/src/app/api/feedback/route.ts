import { api } from "@/lib/api";
import type { FeedbackInput } from "@/lib/api/types";

const KINDS = new Set(["erroné", "incomplet", "peu clair", "autre"]);

/** Browser-facing proxy to POST /api/feedback. */
export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as FeedbackInput | null;
  if (!body || !KINDS.has(body.kind) || !body.message?.trim() || body.message.length > 4000) {
    return Response.json({ ok: false }, { status: 400 });
  }
  const res = await api.sendFeedback({ target: String(body.target).slice(0, 200), kind: body.kind, message: body.message });
  return Response.json(res, { status: res.ok ? 200 : 502 });
}
