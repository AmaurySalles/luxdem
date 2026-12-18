"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { cn } from "@/lib/utils";

export function SearchForm({ initial = "", compact = false }: { initial?: string; compact?: boolean }) {
  const router = useRouter();
  const [q, setQ] = useState(initial);
  return (
    <form
      role="search"
      className="flex max-w-[760px] flex-wrap gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (q.trim()) router.push(`/recherche?q=${encodeURIComponent(q.trim())}`);
      }}
    >
      <label htmlFor="q" className="sr-only">
        Votre question
      </label>
      <input
        id="q"
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Posez votre question, par exemple sur un bail ou une aide au logement"
        className={cn(
          "min-w-0 flex-[1_1_420px] rounded-xl border-[1.5px] border-line-strong bg-surface px-4.5 text-ink placeholder:text-faint",
          compact ? "h-12 text-base" : "h-14 text-[17px]",
        )}
      />
      <button
        type="submit"
        className={cn(
          "inline-flex cursor-pointer items-center justify-center rounded-xl bg-brand px-7 font-bold text-surface hover:bg-brand-dark",
          compact ? "h-12 text-base" : "h-14 text-[17px]",
        )}
      >
        Demander
      </button>
    </form>
  );
}
