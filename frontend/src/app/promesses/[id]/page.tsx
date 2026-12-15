import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CitedProse, EvidenceCard, EvidenceProvider } from "@/components/evidence/evidence";
import { FeedbackDialog } from "@/components/feedback-dialog";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { VerdictBadge } from "@/components/verdict-badge";
import { api } from "@/lib/api";
import { INK, STAGE_SHORT, VERDICT } from "@/lib/verdict";

export async function generateStaticParams() {
  const chapters = await api.listChapters();
  return chapters.flatMap((c) => c.statements.map((s) => ({ id: String(s.id) })));
}

async function load(params: PageProps<"/promesses/[id]">["params"]) {
  const id = Number((await params).id);
  return Number.isInteger(id) ? api.getStatement(id) : null;
}

export async function generateMetadata({ params }: PageProps<"/promesses/[id]">): Promise<Metadata> {
  const s = await load(params);
  return s ? { title: s.title, description: `${VERDICT[s.assessment].label}. ${s.text}` } : { title: "Promesse" };
}

export default async function PromisePage({ params }: PageProps<"/promesses/[id]">) {
  const s = await load(params);
  if (!s) notFound();
  const coalition = s.passages.find((p) => p.id === s.coalition_passage_id);

  return (
    <PageShell active="tracker">
      <EvidenceProvider passages={s.passages}>
        <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
          <Breadcrumb
            items={[
              { label: "Tracker", href: "/#tracker" },
              { label: s.chapter.name, href: `/chapitres/${s.chapter.slug}` },
              { label: "Promesse" },
            ]}
          />

          <section className="flex flex-col gap-3.5">
            <span className="text-[13px] font-bold uppercase tracking-[0.06em] text-muted">
              La promesse · Accord de coalition 2023-2028{coalition?.page ? `, p. ${coalition.page}` : ""} · {s.sub_topic}
            </span>
            <blockquote className="m-0 rounded-[14px] bg-soft px-6 py-5.5 text-[22px] font-semibold leading-[1.45]">
              « {s.text} »
            </blockquote>
            <div className="flex flex-wrap gap-2 text-[13px] text-body">
              {[
                `Moyen prévu : ${s.instrument}`,
                `Engagement : ${s.engagement}`,
                `Vérifiabilité : ${s.verifiability}`,
              ].map((t) => (
                <span key={t} className="rounded-lg border border-line px-2.5 py-1.5">
                  {t}
                </span>
              ))}
            </div>
          </section>

          <div className="mt-7 flex flex-wrap items-start gap-8">
            <article className="flex min-w-0 flex-[999_1_520px] flex-col gap-7">
              <section
                className="flex flex-col gap-3 rounded-2xl border-[1.5px] p-6"
                style={{ borderColor: VERDICT[s.assessment].ring ? INK : VERDICT[s.assessment].square }}
              >
                <div className="flex flex-wrap items-center gap-3">
                  <VerdictBadge assessment={s.assessment} size="lg" />
                  <span className="text-sm text-muted">Verdict relu le {s.reviewed_at}</span>
                </div>
                <h1 className="text-[30px] font-extrabold leading-tight tracking-[-0.02em]">{s.title}</h1>
                <p className="text-lg leading-relaxed">
                  <CitedProse text={s.conclusion} />
                </p>
                <p className="text-sm text-muted">Cliquez sur un numéro pour lire le passage exact.</p>
              </section>

              {s.analysis.length > 0 && (
                <section className="flex flex-col gap-3">
                  <h2 className="text-[22px] font-extrabold">Pourquoi ce verdict</h2>
                  {s.analysis.map((t, i) => (
                    <p key={i} className="text-[17px] leading-[1.65]">
                      <CitedProse text={t} />
                    </p>
                  ))}
                </section>
              )}

              {s.gaps.length > 0 && (
                <section className="flex flex-col gap-2.5">
                  <h2 className="text-[22px] font-extrabold">Ce qui manque</h2>
                  <ul className="list-disc pl-5 text-[17px] leading-[1.65]">
                    {s.gaps.map((t, i) => (
                      <li key={i}>
                        <CitedProse text={t} />
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              <section className="flex flex-col gap-3 rounded-2xl bg-soft p-5.5">
                <h2 className="text-lg font-extrabold">Les lois qui agissent sur cette promesse</h2>
                {s.laws.length === 0 && (
                  <p className="text-[15px] text-body">Aucun projet de loi déposé depuis l’entrée en fonction du gouvernement.</p>
                )}
                {s.laws.map((l) => (
                  <div key={l.number} className="flex flex-col gap-1.5 rounded-xl border border-line bg-white p-4">
                    <Link href={`/lois/${l.number}`} className="text-base font-bold text-ink no-underline hover:underline">
                      Projet de loi n° {l.number}
                    </Link>
                    <span className="text-sm text-muted">
                      {l.title} · {STAGE_SHORT[l.stage]}
                      {l.stage_date ? ` le ${l.stage_date}` : ""}
                    </span>
                    <span className="text-[15px] leading-normal">
                      <CitedProse text={l.contribution} />
                    </span>
                    <Link href={`/lois/${l.number}`} className="text-sm font-semibold no-underline">
                      Qui l’a porté, qui l’a voté →
                    </Link>
                  </div>
                ))}
              </section>
            </article>

            <aside aria-label="Sources citées" className="flex min-w-0 flex-[1_1_380px] flex-col gap-3 lg:sticky lg:top-6">
              <h2 className="text-[22px] font-extrabold">Les sources citées</h2>
              <div className="hidden lg:block">
                <EvidenceCard />
              </div>
              <p className="text-[15px] text-body lg:hidden">Touchez un numéro dans le texte pour lire le passage exact.</p>
              <section className="mt-3 flex flex-col gap-2 rounded-2xl bg-soft p-5.5 text-sm leading-normal text-body">
                <strong className="text-[15px] text-ink">Comment ce verdict a été produit</strong>
                <span>
                  Analyse rédigée par un modèle d’IA ouvert exécuté localement ({s.model}), à partir de{" "}
                  {s.passages.length} passages de {s.documents_consulted} documents publics, puis relue par une personne avant
                  publication.
                </span>
                <FeedbackDialog target={`promesse/${s.id}`} label="Signaler une erreur dans ce verdict" />
              </section>
            </aside>
          </div>
        </main>
      </EvidenceProvider>
    </PageShell>
  );
}
