import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { LawLink } from "@/components/law-list";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { PromiseExplorer } from "@/components/promise-explorer";
import { StatusTotals } from "@/components/status-totals";
import { api } from "@/lib/api";
import { plural } from "@/lib/utils";

export async function generateStaticParams() {
  const chapters = await api.listChapters();
  return chapters.filter((c) => c.analysed).map((c) => ({ slug: c.slug }));
}

export async function generateMetadata({ params }: PageProps<"/chapitres/[slug]">): Promise<Metadata> {
  const chapter = await api.getChapter((await params).slug);
  return { title: chapter?.name ?? "Chapitre" };
}

export default async function ChapterPage({ params }: PageProps<"/chapitres/[slug]">) {
  const chapter = await api.getChapter((await params).slug);
  if (!chapter) notFound();

  return (
    <PageShell active="tracker">
      <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
        <Breadcrumb items={[{ label: "Tracker", href: "/#tracker" }, { label: chapter.name }]} />
        <div className="mb-3.5 flex flex-col gap-1">
          <span className="text-[13px] font-bold uppercase tracking-[0.06em] text-muted">Chapitre de l’accord de coalition</span>
          <h1 className="text-[44px] font-extrabold leading-[1.1] tracking-[-0.025em]">{chapter.name}</h1>
          <span className="text-base text-muted">
            {chapter.minister} · {plural(chapter.statements.length, "promesse")} · mis à jour le {chapter.updated_at}
          </span>
        </div>
        <p className="mb-6 max-w-[760px] text-lg leading-normal text-body">
          Les promesses de l’accord de coalition 2023-2028 sur le {chapter.name.toLowerCase()}, et ce que les lois déposées
          depuis en ont fait.
        </p>
        <StatusTotals counts={chapter.counts} className="mb-9" />

        <PromiseExplorer
          subTopics={chapter.sub_topics}
          statements={chapter.statements}
          aside={
          <aside className="flex min-w-0 flex-[1_1_300px] flex-col gap-3 rounded-2xl bg-soft p-5.5 lg:sticky lg:top-6">
            <h2 className="text-lg font-bold">Les lois derrière ces verdicts</h2>
            <p className="text-[15px] leading-normal text-[#26323F]">
              <strong className="text-[22px] font-extrabold">{chapter.law_total}</strong> projets de loi agissent sur ces
              promesses depuis l’entrée en fonction du gouvernement.
            </p>
            <span className="mt-1 text-[13px] font-bold uppercase tracking-[0.04em] text-muted">Les plus avancés</span>
            {chapter.laws.slice(0, 4).map((l) => (
              <LawLink key={l.number} law={l} />
            ))}
            <Link href="/lois" className="inline-flex min-h-11 items-center text-[15px] font-bold no-underline">
              Voir toutes les lois →
            </Link>
          </aside>
          }
        />
      </main>
    </PageShell>
  );
}
