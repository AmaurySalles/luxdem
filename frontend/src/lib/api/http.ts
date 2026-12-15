import { cacheLife } from "next/cache";
import type { LuxdemApi } from "./contract";

/**
 * The FastAPI read routes. Responses are cached for an hour: verdicts change with the
 * monthly batch, not per request.
 */
export function httpApi(baseUrl: string): LuxdemApi {
  async function get<T>(path: string): Promise<T | null> {
    "use cache";
    cacheLife("hours");
    const res = await fetch(`${baseUrl}${path}`, { headers: { Accept: "application/json" } });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`GET ${path}: HTTP ${res.status}`);
    return (await res.json()) as T;
  }

  async function getList<T>(path: string): Promise<T[]> {
    return (await get<T[]>(path)) ?? [];
  }

  return {
    listChapters: () => getList("/api/topics"),
    getChapter: (slug) => get(`/api/topics/${encodeURIComponent(slug)}`),
    getStatement: (id) => get(`/api/statements/${id}`),
    listLaws: () => getList("/api/laws"),
    getLaw: (n) => get(`/api/laws/${encodeURIComponent(n)}`),
    listQuestions: () => getList("/api/questions"),
    getQuestion: (id) => get(`/api/questions/${encodeURIComponent(id)}`),
    async search(q) {
      // search is per request: never cached
      const res = await fetch(`${baseUrl}/api/search?q=${encodeURIComponent(q)}`);
      if (!res.ok) throw new Error(`search: HTTP ${res.status}`);
      return res.json();
    },
    async sendFeedback(input) {
      const res = await fetch(`${baseUrl}/api/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });
      return { ok: res.ok };
    },
  };
}
