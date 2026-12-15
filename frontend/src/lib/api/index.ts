import "server-only";
import type { LuxdemApi } from "./contract";
import { httpApi } from "./http";
import { mockApi } from "./mock";

/**
 * `LUXDEM_API_URL` set (e.g. http://luxdem_backend:80): read the FastAPI routes.
 * Unset: read the demo fixtures. Only the server reads it; the browser goes through
 * this app's own /api routes, so the backend never needs CORS for the front end.
 */
const baseUrl = process.env.LUXDEM_API_URL?.replace(/\/$/, "");

export const api: LuxdemApi = baseUrl ? httpApi(baseUrl) : mockApi;
export const isDemoData = !baseUrl;

export type { LuxdemApi } from "./contract";
export * from "./types";
