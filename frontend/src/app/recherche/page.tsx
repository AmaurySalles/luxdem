import type { Metadata } from "next";
import { Suspense } from "react";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { SearchResults } from "@/components/search-results";

export const metadata: Metadata = { title: "Recherche" };

export default function SearchPage() {
  return (
    <PageShell>
      <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
        <Breadcrumb items={[{ label: "Accueil", href: "/" }, { label: "Recherche" }]} />
        <h1 className="mb-6 text-[44px] font-extrabold tracking-[-0.025em]">Recherche</h1>
        <Suspense fallback={<p className="text-muted">Chargement…</p>}>
          <SearchResults />
        </Suspense>
      </main>
    </PageShell>
  );
}
