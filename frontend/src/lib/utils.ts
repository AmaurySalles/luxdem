import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** "1 promesse", "3 promesses". */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/**
 * The link to a passage's official document. A PDF opens at the cited page (`#page=N`)
 * unless the URL already names a place in the document.
 */
export function officialHref(p: { official_url: string; page: number | null }): string {
  const isPdf = /\.pdf(\?|$)/i.test(p.official_url);
  return isPdf && p.page && !p.official_url.includes("#") ? `${p.official_url}#page=${p.page}` : p.official_url;
}

const DATE_FR = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** "2026-12-12" → "12 décembre 2026". Anything else is shown as given. */
export function formatDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : DATE_FR.format(d);
}
