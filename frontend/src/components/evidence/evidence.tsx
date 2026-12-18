"use client";

import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { createContext, Fragment, useCallback, useContext, useMemo, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import type { Passage, PassageKind } from "@/lib/api/types";
import { cn, officialHref } from "@/lib/utils";

const KIND_LABEL: Record<PassageKind, string> = {
  coalition: "Promesse",
  dossier: "Projet de loi",
  onh: "Donnée",
  consolidated_law: "Loi en vigueur",
  law: "Loi publiée",
};

/** A citation group: `[id]` or `[id1; id2]`, as `app/methodo/evidence.find_citations` reads it. */
const CITATION = /\[([^[\]]+)\]/g;
/** A law named by its number, as the verdicts write it: "le projet de loi #8480". */
const LAW_NUMBER = /(^|[\s(«])#(\d{4,5})\b/g;
const NARROW = "(max-width: 1023px)";

interface EvidenceState {
  passages: Passage[];
  number: (id: string) => number;
  /** True for a passage id of the page, listed or not. */
  known: (id: string) => boolean;
  selected: Passage | undefined;
  select: (id: string, fromChip?: boolean) => void;
}

const EvidenceContext = createContext<EvidenceState | null>(null);

function useEvidence(): EvidenceState {
  const ctx = useContext(EvidenceContext);
  if (!ctx) throw new Error("useEvidence outside EvidenceProvider");
  return ctx;
}

/**
 * Holds the passages a page cites and which one is open. Sources are numbered in the order
 * the page first cites them. On wide screens the open passage shows in the aside; on phones
 * a chip opens it in a bottom sheet.
 */
export function EvidenceProvider({
  passages,
  unlisted = [],
  initial,
  children,
}: {
  passages: Passage[];
  /** Passages the page's text cites but does not list: their citations are dropped. */
  unlisted?: Passage[];
  initial?: string;
  children: React.ReactNode;
}) {
  const [selectedId, setSelectedId] = useState(initial ?? passages[0]?.id);
  const [sheetOpen, setSheetOpen] = useState(false);
  const index = useMemo(() => new Map(passages.map((p, i) => [p.id, i + 1])), [passages]);
  const select = useCallback((id: string, fromChip = false) => {
    setSelectedId(id);
    if (fromChip && window.matchMedia(NARROW).matches) setSheetOpen(true);
  }, []);
  const value = useMemo<EvidenceState>(
    () => ({
      passages,
      number: (id) => index.get(id) ?? 0,
      known: (id) => index.has(id) || unlisted.some((p) => p.id === id),
      selected: passages.find((p) => p.id === selectedId),
      select,
    }),
    [passages, unlisted, index, selectedId, select],
  );
  return (
    <EvidenceContext.Provider value={value}>
      {children}
      <Dialog open={sheetOpen} onOpenChange={setSheetOpen}>
        <DialogContent className="p-0" closeClassName="right-2 top-1.5 text-surface hover:bg-surface/10">
          <DialogTitle className="sr-only">Passage cité</DialogTitle>
          <DialogDescription className="sr-only">Le passage exact du document officiel.</DialogDescription>
          <EvidenceCard bare />
        </DialogContent>
      </Dialog>
    </EvidenceContext.Provider>
  );
}

export function CitationChip({ id }: { id: string }) {
  const { number, selected, select } = useEvidence();
  const n = number(id);
  if (!n) return null;
  const on = selected?.id === id;
  return (
    <button
      type="button"
      onClick={() => select(id, true)}
      aria-label={`Voir la source ${n}`}
      aria-pressed={on}
      className={cn(
        "mx-px inline-flex h-7 min-w-7 cursor-pointer items-center justify-center rounded-lg border-[1.5px] border-brand px-1.5 align-middle text-[13px] font-extrabold transition-colors",
        on ? "bg-brand text-surface" : "bg-brand-soft text-brand hover:bg-[#DCE6FF] dark:hover:bg-line",
      )}
    >
      {n}
    </button>
  );
}

/** The ids of a citation group, or null when the brackets are not a citation. */
function citedIds(group: string, known: (id: string) => boolean): string[] | null {
  const ids = group.split(/[;,]/).map((id) => id.trim()).filter(Boolean);
  return ids.some((id) => id.includes("#") || known(id)) ? ids : null;
}

/** Plain text with "#8480" turned into "n° 8480", linked to the law's page when it has one. */
function LawNumbers({ text, laws }: { text: string; laws?: ReadonlySet<string> }) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(LAW_NUMBER)) {
    const start = m.index! + m[1].length;
    parts.push(text.slice(last, start));
    const n = m[2];
    parts.push(
      laws?.has(n) ? (
        <Link key={start} href={`/lois/${n}`} className="font-semibold">
          n° {n}
        </Link>
      ) : (
        `n° ${n}`
      ),
    );
    last = start + n.length + 1;
  }
  parts.push(text.slice(last));
  return parts.map((p, i) => <Fragment key={i}>{p}</Fragment>);
}

/**
 * Prose with `[passage id]` or `[id1; id2]` markers turned into numbered citation chips.
 * Citations of passages the page does not list (such as the coalition agreement on a
 * promise's page) are dropped. "#8480" reads "n° 8480", linked when `laws` holds it.
 */
export function CitedProse({ text, laws }: { text: string; laws?: ReadonlySet<string> }) {
  const { number, known } = useEvidence();
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(CITATION)) {
    const ids = citedIds(m[1], known);
    if (!ids) continue;
    // the space before a citation goes with it, so a dropped one leaves none behind
    const before = text.slice(last, m.index);
    const shown = ids.filter((id) => number(id) > 0);
    parts.push(<LawNumbers key={`t${last}`} text={shown.length ? before : before.replace(/\s+$/, "")} laws={laws} />);
    shown.forEach((id, j) => parts.push(<CitationChip key={`${m.index}-${j}`} id={id} />));
    last = m.index! + m[0].length;
  }
  parts.push(<LawNumbers key={`t${last}`} text={text.slice(last)} laws={laws} />);
  return parts;
}

/**
 * Cited prose in paragraphs: the verdicts separate theirs with a blank line.
 * `className` styles each paragraph.
 */
export function CitedParagraphs({
  texts,
  laws,
  className,
}: {
  texts: string[];
  laws?: ReadonlySet<string>;
  className?: string;
}) {
  const paragraphs = texts.flatMap((t) => t.split(/\n\s*\n/)).map((t) => t.trim()).filter(Boolean);
  return paragraphs.map((t, i) => (
    <p key={i} className={className}>
      <CitedProse text={t} laws={laws} />
    </p>
  ));
}

/** The open passage: document, verbatim quote, link to the official text, other sources. */
export function EvidenceCard({ bare = false }: { bare?: boolean }) {
  const { passages, selected, number, select } = useEvidence();
  if (!selected) return null;
  return (
    <div className={cn("overflow-hidden bg-surface", !bare && "rounded-2xl border border-line")}>
      <div className="flex items-center justify-between gap-2.5 bg-ink px-5 py-4 text-surface">
        <strong className="text-[15px]">
          Source {number(selected.id)} sur {passages.length}
        </strong>
        <span className="mr-8 text-[13px] text-surface/75 lg:mr-0">{KIND_LABEL[selected.kind]}</span>
      </div>
      <div className="flex flex-col gap-3.5 p-5">
        <span className="text-[15px] font-bold">{selected.document_title}</span>
        <blockquote key={selected.id} className="m-0 rounded-[10px] bg-quote px-4.5 py-4 text-base leading-relaxed">
          « {selected.quote} »
        </blockquote>
        <span className="text-[13px] text-muted">
          Passage reproduit mot pour mot.{selected.page ? ` Page ${selected.page}.` : ""}
        </span>
        <a
          href={officialHref(selected)}
          target="_blank"
          rel="noreferrer"
          className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-[10px] border-[1.5px] border-brand px-4 text-[15px] font-bold no-underline"
        >
          Ouvrir le document officiel <ExternalLink aria-hidden className="size-4" />
        </a>
        {passages.length > 1 && (
          <div role="group" aria-label="Autres sources" className="flex flex-wrap gap-2">
            {passages.map((p) => {
              const on = p.id === selected.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => select(p.id)}
                  aria-label={`Source ${number(p.id)}`}
                  aria-pressed={on}
                  className={cn(
                    "size-11 cursor-pointer rounded-[10px] border text-[15px] font-bold",
                    on ? "border-[1.5px] border-ink bg-ink text-surface" : "border-line-strong bg-surface text-ink hover:bg-soft",
                  )}
                >
                  {number(p.id)}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
