import type { Metadata } from "next";
import Link from "next/link";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { SearchForm } from "@/components/search-form";
import { api } from "@/lib/api";

export const metadata: Metadata = { title: "Questions" };

export default async function QuestionsPage() {
  const questions = await api.listQuestions();
  return (
    <PageShell active="questions">
      <main className="mx-auto w-full max-w-[1160px] px-6 pb-16 pt-8">
        <Breadcrumb items={[{ label: "Accueil", href: "/" }, { label: "Questions" }]} />
        <h1 className="mb-2 text-[44px] font-extrabold tracking-[-0.025em]">Questions de citoyens</h1>
        <p className="mb-6 max-w-[760px] text-lg text-body">
          Des réponses rédigées à partir des seuls textes publics, chaque phrase renvoyant au passage qui la fonde. Quand les
          documents ne disent rien, la réponse le dit.
        </p>
        <div className="mb-10">
          <SearchForm compact />
        </div>
        <h2 className="mb-3 text-xl font-extrabold">Réponses publiées</h2>
        <ul className="flex list-none flex-col gap-3 p-0">
          {questions.map((q) => (
            <li key={q.id}>
              <Link
                href={`/questions/${q.id}`}
                className="flex flex-col gap-1.5 rounded-xl border border-line px-5.5 py-5 text-ink no-underline hover:border-line-strong hover:bg-softer hover:text-ink"
              >
                <span className="text-[13px] font-bold uppercase tracking-[0.06em] text-muted">{q.category}</span>
                <strong className="text-[17px] leading-snug">{q.question}</strong>
              </Link>
            </li>
          ))}
        </ul>
      </main>
    </PageShell>
  );
}
