import { ExternalLink } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Markdown, plainText } from "@/components/markdown";
import { Breadcrumb, PageShell } from "@/components/page-shell";
import { Votes } from "@/components/votes";
import { api } from "@/lib/api";
import type { LawStep } from "@/lib/api/types";
import { cn, formatDate } from "@/lib/utils";
import { STAGE_LABEL } from "@/lib/verdict";

export async function generateMetadata({ params }: PageProps<"/lois/[number]">): Promise<Metadata> {
  const law = await api.getLaw((await params).number);
  return law ? { title: `Projet de loi n° ${law.number}`, description: plainText(law.summary).slice(0, 300) } : { title: "Projet de loi" };
}

function Check() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden>
      <path d="M4 9.5l3.2 3.2L14 5.8" stroke="#FFFFFF" strokeWidth="2.4" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function Stepper({ steps }: { steps: LawStep[] }) {
  return (
    <ol className="flex list-none flex-wrap gap-y-5 p-0">
      {steps.map((s, i) => {
        const next = steps[i + 1];
        return (
          <li key={s.stage} className="flex min-w-[150px] flex-1 flex-col gap-3">
            <span aria-hidden className="flex items-center">
              {s.done ? (
                <span className="flex size-10 flex-none items-center justify-center rounded-full bg-[#2F8F5B]">
                  <Check />
                </span>
              ) : (
                <span className="size-10 flex-none rounded-full border-[2.5px] border-dashed border-[#9AA3AF] bg-surface" />
              )}
              {next && <span className={cn("mx-2 h-1 flex-1 rounded-sm", next.done ? "bg-[#2F8F5B]" : "bg-line")} />}
            </span>
            <span className="flex flex-col gap-1 pr-4">
              <strong className={cn("text-base", s.done ? "text-ink" : "text-muted")}>{STAGE_LABEL[s.stage]}</strong>
              <span className="text-sm text-muted">{s.detail || (s.date && formatDate(s.date))}</span>
              <span className="sr-only">{s.done ? "Étape franchie" : "Pas encore"}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

export default async function LawPage({ params }: PageProps<"/lois/[number]">) {
  const law = await api.getLaw((await params).number);
  if (!law) notFound();

  return (
    <PageShell active="lois">
      <main className="mx-auto flex w-full max-w-[1160px] flex-col gap-8 px-6 pb-16 pt-8">
        <div className="flex flex-col gap-3">
          <Breadcrumb items={[{ label: "Lois", href: "/lois" }, { label: `Projet de loi n° ${law.number}` }]} />
          <span className="text-sm font-bold uppercase tracking-[0.06em] text-muted">Projet de loi n° {law.number}</span>
          <h1 className="text-[30px] font-extrabold leading-[1.15] tracking-[-0.02em] sm:text-[38px]">{law.title}</h1>
        </div>

        <section aria-label="Parcours du texte" className="rounded-2xl border border-line p-6">
          <h2 className="mb-5 text-xl font-extrabold">Où en est le texte</h2>
          <Stepper steps={law.steps} />
          <p className="mt-4 text-sm leading-normal text-muted">
            Seul un texte voté ou publié compte comme promesse tenue. Un texte seulement déposé reste une intention.
          </p>
        </section>

        <div className="flex flex-wrap items-start gap-8">
          <section className="flex min-w-0 flex-[999_1_560px] flex-col gap-3.5">
            <h2 className="text-[34px] font-extrabold leading-tight tracking-[-0.02em]">En résumé</h2>
            <Markdown text={law.summary} className="text-[17px] leading-[1.65] text-[#26323F] dark:text-body" />
            <h3 className="mt-1.5 text-[15px] font-bold text-body">Promesses de l’accord de coalition concernées</h3>
            {law.statements.length === 0 ? (
              <p className="text-[15px] text-body">Aucune promesse analysée ne renvoie à ce texte.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {law.statements.map((s) => (
                  <Link
                    key={s.id}
                    href={`/promesses/${s.id}`}
                    className="inline-flex max-w-[340px] flex-col gap-0.5 rounded-[10px] border border-[#C9D6F2] bg-[#F3F6FD] dark:border-line-strong dark:bg-brand-soft px-3.5 py-2.5 text-ink no-underline hover:border-brand hover:text-ink"
                  >
                    <span className="text-xs font-bold uppercase tracking-[0.04em] text-brand-dark">
                      {s.chapter} · {s.sub_topic}
                    </span>
                    <span className="text-sm leading-snug">{s.title}</span>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <aside className="flex min-w-0 flex-[1_1_300px] flex-col gap-3.5 rounded-2xl bg-soft p-5.5">
            <h2 className="text-lg font-extrabold">Qui a porté le texte</h2>
            <Fact label="Auteur" value={law.author} />
            {law.rapporteur && <Fact label="Rapporteur" value={law.rapporteur} />}
            <Fact label="Examiné par" value={law.commission} />
            {law.onh && (
              <>
                <h2 className="mt-2.5 text-lg font-extrabold">Face aux études</h2>
                <span className="text-[15px] leading-normal">
                  Suit {law.onh.follows} recommandations de l’Observatoire de l’habitat, en contredit {law.onh.contradicts}, n’en
                  traite pas {law.onh.ignores}.
                </span>
              </>
            )}
            <a
              href={law.official_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] border-[1.5px] border-brand bg-surface px-4 text-[15px] font-bold no-underline"
            >
              Dossier officiel sur chd.lu <ExternalLink aria-hidden className="size-4" />
            </a>
          </aside>
        </div>

        <section className="flex max-w-[760px] flex-col gap-3.5">
          <h2 className="text-[22px] font-extrabold">Qui a voté quoi</h2>
          {law.votes ? (
            <>
              <Votes votes={law.votes} />
              <p className="text-sm text-muted">
                Votes issus des bulletins officiels de la Chambre et de data.public.lu. Une procuration non identifiable reste
                marquée « inconnue », jamais devinée.
              </p>
            </>
          ) : (
            <p className="rounded-xl border border-dashed border-line-strong bg-softer p-5 text-[15px] text-body">
              Ce texte n’a pas encore été voté en séance plénière.
            </p>
          )}
        </section>
      </main>
    </PageShell>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[13px] text-muted">{label}</span>
      <strong className="text-[15px]">{value}</strong>
    </div>
  );
}
