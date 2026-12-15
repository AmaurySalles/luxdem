"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { SearchForm } from "@/components/search-form";
import type { SearchKind, SearchResult } from "@/lib/api/types";

const KIND_LABEL: Record<SearchKind, string> = { question: "Question", promesse: "Promesse", loi: "Loi" };

export function SearchResults() {
  const q = useSearchParams().get("q")?.trim() ?? "";
  const { data, isPending, isError } = useQuery({
    queryKey: ["search", q],
    enabled: q.length > 0,
    queryFn: async (): Promise<SearchResult[]> => {
      const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
      if (!res.ok) throw new Error(String(res.status));
      return res.json();
    },
  });

  return (
    <div className="flex flex-col gap-6">
      <SearchForm key={q} initial={q} compact />
      {q && (
        <div aria-live="polite">
          {isPending && <p className="text-muted">Recherche…</p>}
          {isError && <p className="text-[#8A1C1C]">La recherche a échoué. Réessayez dans un instant.</p>}
          {data && data.length === 0 && (
            <div className="rounded-2xl border-[1.5px] border-dashed border-[#9AA3AF] bg-softer p-6 text-lg">
              Les documents consultés ne contiennent rien sur « {q} » pour l’instant.
            </div>
          )}
          {data && data.length > 0 && (
            <ul className="flex list-none flex-col gap-3 p-0">
              {data.map((r) => (
                <li key={`${r.kind}-${r.id}`}>
                  <Link
                    href={r.href}
                    className="flex flex-col gap-1.5 rounded-xl border border-line px-5.5 py-5 text-ink no-underline hover:border-line-strong hover:bg-softer hover:text-ink"
                  >
                    <span className="text-[13px] font-bold uppercase tracking-[0.06em] text-brand">{KIND_LABEL[r.kind]}</span>
                    <strong className="text-[17px] leading-snug">{r.title}</strong>
                    <span className="text-[15px] leading-normal text-body">{r.snippet}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
