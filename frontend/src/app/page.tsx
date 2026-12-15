import Link from "next/link";
import { PageShell } from "@/components/page-shell";
import { SearchForm } from "@/components/search-form";
import { StatusTotals } from "@/components/status-totals";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { VerdictBadge } from "@/components/verdict-badge";
import { Waffle } from "@/components/waffle";
import { api, ASSESSMENTS } from "@/lib/api";
import { EXAMPLE_QUESTIONS } from "@/lib/api/fixtures/questions";
import type { ChapterSummary } from "@/lib/api/types";
import { plural } from "@/lib/utils";
import { PENDING, VERDICT } from "@/lib/verdict";

const STEPS = [
  { tag: "1 · Les promesses", title: "Ce que le gouvernement a promis", text: "L’accord de coalition 2023-2028, découpé en promesses précises." },
  { tag: "2 · Les lois", title: "Ce qui a été proposé & voté", text: "Les projets de loi de la Chambre des Députés, du dépôt au texte publié, et les votes." },
  { tag: "3 · Les données", title: "Ce qui se passe sur le terrain", text: "Les études et chiffres publics du secteur, comme ceux de l’Observatoire de l’habitat." },
];

const SOON_SHOWN = 4;

export default async function HomePage() {
  const chapters = await api.listChapters();
  const live = chapters.filter((c) => c.analysed);
  const soon = chapters.filter((c) => !c.analysed);
  const anyPending = live.some((c) => c.statements.some((s) => s.assessment === null));

  return (
    <PageShell active="tracker">
      <main>
        <section className="border-b border-line bg-soft">
          <div className="mx-auto flex max-w-[1160px] flex-col gap-5 px-6 pb-16 pt-18">
            <div className="text-sm font-semibold uppercase tracking-[0.06em] text-muted">Accord de coalition 2023-2028</div>
            <h1 className="m-0 max-w-[860px] text-[40px] font-extrabold leading-[1.05] tracking-[-0.03em] sm:text-[56px]">
              Le gouvernement tient-il ses promesses ?
            </h1>
            <p className="m-0 max-w-[760px] text-lg leading-normal text-body sm:text-xl">
              LuxDem lit les promesses de l’accord de coalition, les lois déposées à la Chambre et les études publiques,
              comme celles de l’Observatoire de l’habitat. Il rend ensuite un verdict où chaque phrase renvoie au passage
              exact qui la fonde.
            </p>
            <div className="mt-3">
              <SearchForm />
            </div>
            <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
              <span>Exemples :</span>
              {EXAMPLE_QUESTIONS.map((q) => (
                <Link
                  key={q.href}
                  href={q.href}
                  className="rounded-full border border-line bg-white px-3 py-2 text-ink no-underline hover:border-line-strong hover:text-ink"
                >
                  {q.label}
                </Link>
              ))}
            </div>
          </div>
        </section>

        <section id="methode" className="mx-auto max-w-[1160px] scroll-mt-6 px-6 pb-6 pt-16">
          <h2 className="mb-2 text-[30px] font-extrabold tracking-[-0.02em]">Comment on arrive à un verdict</h2>
          <p className="mb-7 text-[17px] text-muted">
            Trois étapes, toutes vérifiables. Rien n’est affirmé sans un passage de document public pour le prouver.
          </p>
          <ol className="grid list-none grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4 p-0">
            {STEPS.map((s) => (
              <li key={s.tag} className="flex flex-col gap-2.5 rounded-[14px] border border-line p-5.5">
                <span className="text-[13px] font-bold uppercase text-brand">{s.tag}</span>
                <strong className="text-lg">{s.title}</strong>
                <span className="text-[15px] leading-normal text-body">{s.text}</span>
              </li>
            ))}
          </ol>
          <div className="pb-6 pt-10">
            <h3 className="mb-5 text-2xl font-extrabold">Ce que veulent dire les verdicts</h3>
            <div className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-3">
              {ASSESSMENTS.map((a) => (
                <div key={a} className="flex flex-col gap-2">
                  <VerdictBadge assessment={a} className="self-start" />
                  <span className="text-sm leading-snug text-body">{VERDICT[a].meaning}</span>
                </div>
              ))}
              {anyPending && (
                <div className="flex flex-col gap-2">
                  <VerdictBadge assessment={null} className="self-start" />
                  <span className="text-sm leading-snug text-body">{PENDING.meaning}</span>
                </div>
              )}
            </div>
          </div>
        </section>

        <section id="tracker" className="mx-auto flex max-w-[1160px] scroll-mt-6 flex-col gap-5 px-6 pb-16 pt-12">
          <div className="flex flex-col gap-2">
            <h2 className="text-[30px] font-extrabold tracking-[-0.02em]">Le tracker, chapitre par chapitre</h2>
            <p className="max-w-[760px] text-[17px] text-muted">
              Un carré = une promesse, coloré par son verdict. {plural(live.length, "chapitre analysé", "chapitres analysés")} sur{" "}
              {chapters.length}.
            </p>
          </div>

          <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,500px),1fr))] gap-4">
            {live.map((c) => (
              <ChapterCard key={c.slug} chapter={c} />
            ))}
          </div>

          {soon.length > 0 && (
            <>
              <h3 className="mt-2 text-lg font-bold text-body">Analyse à venir</h3>
              <SoonGrid chapters={soon.slice(0, SOON_SHOWN)} />
              {soon.length > SOON_SHOWN && (
                <Accordion type="single" collapsible>
                  <AccordionItem value="soon" className="flex flex-col gap-2.5">
                    <AccordionTrigger className="self-start">
                      Voir les {soon.length - SOON_SHOWN} autres chapitres
                    </AccordionTrigger>
                    <AccordionContent>
                      <SoonGrid chapters={soon.slice(SOON_SHOWN)} />
                    </AccordionContent>
                  </AccordionItem>
                </Accordion>
              )}
            </>
          )}
        </section>
      </main>
    </PageShell>
  );
}

function ChapterCard({ chapter: c }: { chapter: ChapterSummary }) {
  return (
    <Link
      href={`/chapitres/${c.slug}`}
      className="flex flex-col gap-4.5 rounded-[14px] border border-line bg-white p-6 text-ink no-underline transition-shadow hover:border-line-strong hover:text-ink hover:shadow-[0_6px_24px_rgba(19,32,47,0.08)]"
    >
      <div className="flex items-center gap-4">
        <div className="min-w-0 flex-1">
          <strong className="block text-[21px] leading-tight">{c.name}</strong>
          {c.minister && <span className="text-[15px] text-muted">{c.minister}</span>}
        </div>
        <span className="self-start whitespace-nowrap font-mono text-sm text-muted">{plural(c.statements.length, "promesse")}</span>
      </div>
      <Waffle squares={c.statements} size={16} />
      {c.counts && <StatusTotals counts={c.counts} plain />}
      <span className="text-[15px] font-bold text-brand">Voir les promesses →</span>
    </Link>
  );
}

function SoonGrid({ chapters }: { chapters: ChapterSummary[] }) {
  return (
    <ul className="grid list-none grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] gap-2.5 p-0">
      {chapters.map((c) => (
        <li key={c.slug} className="flex flex-col gap-2.5 rounded-xl border border-dashed border-line-strong bg-softer px-4.5 py-4">
          <strong className="text-[15px] leading-snug">{c.name}</strong>
          <span className="text-[13px] text-muted">Pas encore analysé</span>
        </li>
      ))}
    </ul>
  );
}
