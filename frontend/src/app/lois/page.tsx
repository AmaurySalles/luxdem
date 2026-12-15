import type { Metadata } from "next";
import { LawLink } from "@/components/law-list";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { api, TEXT_STAGES } from "@/lib/api";
import { plural } from "@/lib/utils";
import { STAGE_LABEL } from "@/lib/verdict";

export const metadata: Metadata = { title: "Lois" };

export default async function LawsPage() {
  const laws = await api.listLaws();
  const stages = [...TEXT_STAGES].reverse();
  return (
    <PageShell active="lois">
      <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
        <Breadcrumb items={[{ label: "Accueil", href: "/" }, { label: "Lois" }]} />
        <h1 className="mb-2 text-[44px] font-extrabold tracking-[-0.025em]">Les lois</h1>
        <p className="mb-8 max-w-[760px] text-lg text-body">
          Les projets de loi qui agissent sur les promesses analysées, du dépôt à la publication au Journal officiel.
        </p>
        <div className="flex flex-col gap-8">
          {stages.map((stage) => {
            const group = laws.filter((l) => l.stage === stage);
            if (!group.length) return null;
            return (
              <section key={stage} className="flex flex-col gap-3">
                <h2 className="text-xl font-extrabold">
                  {STAGE_LABEL[stage]} <span className="font-mono text-sm font-normal text-muted">{plural(group.length, "texte")}</span>
                </h2>
                <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,340px),1fr))] gap-3">
                  {group.map((l) => (
                    <LawLink key={l.number} law={l} />
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      </main>
    </PageShell>
  );
}
