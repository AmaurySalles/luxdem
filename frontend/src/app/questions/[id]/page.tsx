import { CircleAlert } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CitedProse, EvidenceCard, EvidenceProvider } from "@/components/evidence/evidence";
import { FeedbackDialog } from "@/components/feedback-dialog";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { api } from "@/lib/api";

export async function generateStaticParams() {
  return (await api.listQuestions()).map((q) => ({ id: q.id }));
}

export async function generateMetadata({ params }: PageProps<"/questions/[id]">): Promise<Metadata> {
  const q = await api.getQuestion((await params).id);
  return { title: q?.question ?? "Question" };
}

export default async function QuestionPage({ params }: PageProps<"/questions/[id]">) {
  const q = await api.getQuestion((await params).id);
  if (!q) notFound();
  const others = (await api.listQuestions()).filter((o) => o.id !== q.id);

  return (
    <PageShell active="questions">
      <EvidenceProvider passages={q.passages}>
        <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
          <Breadcrumb items={[{ label: "Accueil", href: "/" }, { label: "Questions", href: "/questions" }, { label: q.category }]} />
          <div className="flex flex-wrap items-start gap-8">
            <article className="flex min-w-0 flex-[999_1_560px] flex-col gap-7">
              <div className="flex flex-col gap-3">
                <span className="text-[13px] font-bold uppercase tracking-[0.06em] text-muted">
                  Question de citoyen · {q.category}
                </span>
                <h1 className="text-[28px] font-extrabold leading-tight tracking-[-0.02em] sm:text-[34px]">{q.question}</h1>
              </div>
              {q.parts.map((part) =>
                part.answer ? (
                  <section key={part.heading} className="flex flex-col gap-3.5 rounded-2xl border border-line p-6">
                    <h2 className="text-xl font-extrabold">{part.heading}</h2>
                    <p className="text-lg leading-[1.65]">
                      <CitedProse text={part.answer} />
                    </p>
                  </section>
                ) : (
                  <section
                    key={part.heading}
                    className="flex flex-col gap-3 rounded-2xl border-[1.5px] border-dashed border-[#9AA3AF] bg-softer p-6"
                  >
                    <h2 className="text-xl font-extrabold">{part.heading}</h2>
                    <div className="flex items-start gap-3">
                      <CircleAlert aria-hidden className="mt-1 size-6 flex-none text-[#3B4452]" />
                      <p className="text-lg leading-relaxed">Les documents consultés ne contiennent aucune trace d’une telle initiative.</p>
                    </div>
                  </section>
                ),
              )}
              <p className="text-sm text-muted">Publiée le {q.published_at}. Cliquez sur un numéro pour lire le passage exact.</p>
            </article>

            <aside className="flex min-w-0 flex-[1_1_320px] flex-col gap-5 lg:sticky lg:top-6">
              <div className="hidden lg:block">
                <EvidenceCard />
              </div>
              <div className="flex flex-col gap-2.5 rounded-2xl bg-soft p-5">
                <h2 className="text-[17px] font-extrabold">Autres questions</h2>
                {others.length === 0 && <span className="text-[15px] text-body">D’autres réponses seront publiées chaque mois.</span>}
                {others.map((o) => (
                  <Link key={o.id} href={`/questions/${o.id}`} className="text-[15px] leading-snug">
                    {o.question}
                  </Link>
                ))}
                <Link href="/" className="text-[15px] font-bold">
                  Poser une question →
                </Link>
              </div>
              <section className="flex flex-col gap-2 rounded-[14px] bg-soft px-5.5 py-5 text-sm leading-normal text-body">
                <strong className="text-[15px] text-ink">À savoir</strong>
                <span>
                  Réponse rédigée par un modèle d’IA local à partir des seuls passages cités, relue avant publication, mise à jour
                  chaque mois. Ce n’est pas un conseil juridique.
                </span>
                <FeedbackDialog target={`question/${q.id}`} label="Signaler une erreur dans cette réponse" />
              </section>
            </aside>
          </div>
        </main>
      </EvidenceProvider>
    </PageShell>
  );
}
