"use client";

import Link from "next/link";
import { useState } from "react";
import { VerdictBadge } from "@/components/verdict-badge";
import { Waffle } from "@/components/waffle";
import type { Assessment, StatementCard, SubTopic } from "@/lib/api/types";
import { ASSESSMENTS } from "@/lib/api/types";
import { cn, plural } from "@/lib/utils";
import { INK, reviewLabel, VERDICT } from "@/lib/verdict";

/** Sub-topic grids that filter the promise list, plus a verdict filter. */
export function PromiseExplorer({
  subTopics,
  statements,
  aside,
}: {
  subTopics: SubTopic[];
  statements: StatementCard[];
  /** Shown beside the promise list on wide screens. */
  aside?: React.ReactNode;
}) {
  const [sub, setSub] = useState<string | null>(null);
  const [verdict, setVerdict] = useState<Assessment | null>(null);
  const shown = statements.filter((s) => (!verdict || s.assessment === verdict) && (!sub || s.sub_topic === sub));

  return (
    <>
      <section className="mb-11 flex flex-col gap-4">
        <h2 className="text-2xl font-extrabold">Par sous-thème</h2>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,460px),1fr))] gap-3.5">
          {subTopics.map((t) => {
            const on = sub === t.name;
            return (
              <div
                key={t.slug}
                className={cn(
                  "flex flex-col gap-3.5 rounded-xl px-5 py-4.5",
                  on ? "border-2 border-brand bg-brand-soft" : "border border-line bg-white",
                )}
              >
                <button
                  type="button"
                  onClick={() => setSub(on ? null : t.name)}
                  aria-pressed={on}
                  className="flex cursor-pointer items-baseline justify-between gap-3 text-left text-ink"
                >
                  <strong className="text-[17px] leading-snug underline-offset-2 hover:underline">{t.name}</strong>
                  <span className="whitespace-nowrap font-mono text-[13px] text-muted">{plural(t.statements.length, "promesse")}</span>
                </button>
                <Waffle squares={t.statements} size={22} linked />
              </div>
            );
          })}
        </div>
      </section>

      <div className="flex flex-wrap items-start gap-8">
      <section className="flex min-w-0 flex-[999_1_560px] flex-col gap-3.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-2xl font-extrabold">Les promesses</h2>
          {sub && (
            <button type="button" onClick={() => setSub(null)} className="min-h-10 cursor-pointer px-3 text-sm text-brand">
              Tous les sous-thèmes ×
            </button>
          )}
        </div>
        <div role="group" aria-label="Filtrer par verdict" className="flex flex-wrap gap-2">
          {[null, ...ASSESSMENTS].map((a) => {
            const on = verdict === a;
            // Each verdict filter wears its badge colours, square like the labels; the selected
            // one turns to the solid square colour.
            const v = a ? VERDICT[a] : null;
            return (
              <button
                key={a ?? "all"}
                type="button"
                onClick={() => setVerdict(on ? null : a)}
                aria-pressed={on}
                className={cn(
                  "min-h-10 cursor-pointer rounded-md border-2 px-3.5 text-sm font-semibold",
                  !v && (on ? "border-ink bg-ink text-white" : "border-line-strong bg-white text-ink hover:bg-soft"),
                  v && !on && "hover:brightness-95",
                )}
                style={
                  v
                    ? on
                      ? { background: v.square, color: a === "non vérifiable" ? INK : "#FFFFFF", borderColor: v.fg }
                      : { background: v.bg, color: v.fg, borderColor: v.bg }
                    : undefined
                }
              >
                {v ? v.label : "Toutes"}
              </button>
            );
          })}
        </div>
        <p className="text-sm text-muted" aria-live="polite">
          {plural(shown.length, "promesse affichée", "promesses affichées")}
        </p>
        <ul className="flex list-none flex-col gap-3 p-0">
          {shown.map((p) => (
            <li key={p.id}>
              <Link
                href={`/promesses/${p.id}`}
                className="flex flex-wrap gap-x-4.5 gap-y-2 rounded-xl border border-line px-5.5 py-5 text-ink no-underline transition-colors hover:border-line-strong hover:bg-softer hover:text-ink"
              >
                <span className="w-[150px] flex-none">
                  <VerdictBadge assessment={p.assessment} size="sm" />
                </span>
                <span className="flex min-w-0 flex-[1_1_360px] flex-col gap-1.5">
                  <strong className="text-[17px] leading-snug">{p.title}</strong>
                  <span className="text-[15px] leading-normal text-body">« {p.text} »</span>
                  <span className="text-sm text-faint">
                    {p.sub_topic} · {p.law_count === 0 ? "Aucune loi liée" : plural(p.law_count, "loi liée", "lois liées")}
                  </span>
                  {p.review && <span className="text-[13px] text-faint">{reviewLabel(p.review)}</span>}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      {aside}
      </div>
    </>
  );
}
