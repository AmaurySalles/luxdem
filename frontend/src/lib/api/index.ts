import "server-only";
import { connection } from "next/server";
import type { LuxdemApi } from "./contract";
import { httpApi } from "./http";
import { mockApi } from "./mock";

/**
 * `LUXDEM_API_URL` set (e.g. http://luxdem_backend:80): read the FastAPI routes.
 * Unset: read the demo fixtures. Only the server reads it; the browser goes through
 * this app's own /api routes, so the backend never needs CORS for the front end.
 *
 * The variable is read per request, not at build: the Docker image is built without it,
 * and the same image must serve fixtures or the real API depending on how it is started.
 */
function apiUrl(): string | undefined {
  return process.env.LUXDEM_API_URL?.replace(/\/$/, "") || undefined;
}

let http: { url: string; api: LuxdemApi } | null = null;

async function current(): Promise<LuxdemApi> {
  await connection();
  const url = apiUrl();
  if (!url) return mockApi;
  if (http?.url !== url) http = { url, api: httpApi(url) };
  return http.api;
}

export const api: LuxdemApi = {
  listChapters: async () => (await current()).listChapters(),
  getChapter: async (slug) => (await current()).getChapter(slug),
  getStatement: async (id) => (await current()).getStatement(id),
  listLaws: async () => (await current()).listLaws(),
  getLaw: async (n) => (await current()).getLaw(n),
  listQuestions: async () => (await current()).listQuestions(),
  getQuestion: async (id) => (await current()).getQuestion(id),
  search: async (q) => (await current()).search(q),
  sendFeedback: async (input) => (await current()).sendFeedback(input),
};

/** True while the app reads the fixtures. Request-time, like `api`. */
export async function isDemoData(): Promise<boolean> {
  await connection();
  return !apiUrl();
}

export type { LuxdemApi } from "./contract";
export * from "./types";
