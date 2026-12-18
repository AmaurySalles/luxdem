import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CitedParagraphs, CitedProse, EvidenceCard, EvidenceProvider } from "@/components/evidence/evidence";
import { FeedbackDialog } from "@/components/feedback-dialog";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { VerdictBadge } from "@/components/verdict-badge";
import { formatDate, officialHref } from "@/lib/utils";
import { api } from "@/lib/api";
import { INK, reviewLabel, STAGE_SHORT, verdictStyle } from "@/lib/verdict";

async function load(params: PageProps<"/promesses/[id]">["params"]) {
  const id = Number((await params).id);
  return Number.isInteger(id) ? api.getStatement(id) : null;
}

export async function generateMetadata({ params }: PageProps<"/promesses/[id]">): Promise<Metadata> {
  const s = await load(params);
  return s ? { title: s.title, description: `${verdictStyle(s.assessment).label}. ${s.text}` } : { title: "Promesse" };
}

export default async function PromisePage({ params }: PageProps<"/promesses/[id]">) {
  const s = await load(params);
  if (!s) notFound();
  const coalition = s.passages.find((p) => p.id === s.coalition_passage_id);
  const verdict = verdictStyle(s.assessment);
  // The promise quotes the agreement itself (linked above it), so the agreement is not
  // listed among the sources of the verdict, and citations of it are dropped.
  const sources = s.passages.filter((p) => p.kind !== "coalition");
  // "#8480" in the verdict links to the law's page when the law is listed below.
  const laws = new Set(s.laws.map((l) => l.number));

  return (
    <PageShell active="tracker">
      <EvidenceProvider passages={sources} unlisted={s.passages.filter((p) => p.kind === "coalition")}>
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
              La promesse ·{" "}
              {coalition ? (
                <a href={officialHref(coalition)} target="_blank" rel="noreferrer" className="text-muted underline-offset-2">
                  Accord de coalition 2023-2028{coalition.page ? `, p. ${coalition.page}` : ""}
                </a>
              ) : (
                "Accord de coalition 2023-2028"
              )}{" "}
              · {s.sub_topic}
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
                style={{
                  borderColor: s.assessment === null ? "#C3C9D2" : verdict.ring ? INK : verdict.square,
                  borderStyle: s.assessment === null ? "dashed" : "solid",
                }}
              >
                <div className="flex flex-wrap items-center gap-3">
                  <VerdictBadge assessment={s.assessment} size="lg" />
                  {s.review && (
                    <span className="text-sm text-muted">
                      {reviewLabel(s.review)} · {formatDate(s.review.reviewed_at)}
                    </span>
                  )}
                </div>
                <h1 className="text-[30px] font-extrabold leading-tight tracking-[-0.02em]">{s.title}</h1>
                {s.conclusion ? (
                  <>
                    <CitedParagraphs texts={[s.conclusion]} laws={laws} className="text-lg leading-relaxed" />
                    {sources.length > 0 && (
                      <p className="text-sm text-muted">Cliquez sur un numéro pour lire le passage exact.</p>
                    )}
                  </>
                ) : (
                  <p className="text-lg leading-relaxed text-body">
                    Le verdict n’est pas encore publié. LuxDem ne publie un verdict qu’après une vérification
                    automatique : chaque passage cité doit exister mot pour mot dans sa source.
                  </p>
                )}
              </section>

              {s.analysis.length > 0 && (
                <section className="flex flex-col gap-3">
                  <h2 className="text-[22px] font-extrabold">Pourquoi ce verdict</h2>
                  <CitedParagraphs texts={s.analysis} laws={laws} className="text-[17px] leading-[1.65]" />
                </section>
              )}

              {s.gaps.length > 0 && (
                <section className="flex flex-col gap-2.5">
                  <h2 className="text-[22px] font-extrabold">Ce qui manque</h2>
                  <ul className="list-disc pl-5 text-[17px] leading-[1.65]">
                    {s.gaps.map((t, i) => (
                      <li key={i}>
                        <CitedProse text={t} laws={laws} />
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              {s.assessment !== null && (
              <section className="flex flex-col gap-3 rounded-2xl bg-soft p-5.5">
                <h2 className="text-lg font-extrabold">Les lois qui agissent sur cette promesse</h2>
                {s.laws.length === 0 && (
                  <p className="text-[15px] text-body">Aucun projet de loi déposé depuis l’entrée en fonction du gouvernement.</p>
                )}
                {s.laws.map((l) => (
                  <div key={l.number} className="flex flex-col gap-1.5 rounded-xl border border-line bg-surface p-4">
                    <Link href={`/lois/${l.number}`} className="text-base font-bold text-ink no-underline hover:underline">
                      Projet de loi n° {l.number}
                    </Link>
                    <span className="text-sm text-muted">
                      {l.title} · {STAGE_SHORT[l.stage]}
                      {l.stage_date ? ` le ${formatDate(l.stage_date)}` : ""}
                    </span>
                    <span className="text-[15px] leading-normal">
                      <CitedProse text={l.contribution} laws={laws} />
                    </span>
                    <Link href={`/lois/${l.number}`} className="text-sm font-semibold no-underline">
                      Qui l’a porté, qui l’a voté →
                    </Link>
                  </div>
                ))}
              </section>
              )}
            </article>

            <aside aria-label="Sources citées" className="flex min-w-0 flex-[1_1_380px] flex-col gap-3 lg:sticky lg:top-6">
              {sources.length > 0 && (
                <>
                  <h2 className="text-[22px] font-extrabold">Les sources citées</h2>
                  <div className="hidden lg:block">
                    <EvidenceCard />
                  </div>
                  <p className="text-[15px] text-body lg:hidden">Touchez un numéro dans le texte pour lire le passage exact.</p>
                </>
              )}
              <section className="mt-3 flex flex-col gap-2 rounded-2xl bg-soft p-5.5 text-sm leading-normal text-body">
                {s.review ? (
                  <>
                    <strong className="text-[15px] text-ink">Comment ce verdict a été produit</strong>
                    <span>
                      Analyse rédigée par un modèle d’IA ouvert exécuté localement ({s.model}), à partir de{" "}
                      {s.passages.length} passages de {s.documents_consulted} documents publics.{" "}
                      {s.review.level === "expert"
                        ? `${reviewLabel(s.review)} le ${formatDate(s.review.reviewed_at)}.`
                        : "Chaque passage cité a été retrouvé mot pour mot dans sa source par une vérification automatique. La revue par un expert est en attente."}
                    </span>
                  </>
                ) : (
                  <strong className="text-[15px] text-ink">Une erreur dans cette promesse ?</strong>
                )}
                <FeedbackDialog
                  target={`promesse/${s.id}`}
                  label={s.review ? "Signaler une erreur dans ce verdict" : "Signaler une erreur"}
                />
              </section>
            </aside>
          </div>
        </main>
      </EvidenceProvider>
    </PageShell>
  );
}
