"use client";

import { ExternalLink } from "lucide-react";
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

const CITATION = /\[([^\]\s]+)\]/g;
const NARROW = "(max-width: 1023px)";

interface EvidenceState {
  passages: Passage[];
  number: (id: string) => number;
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
  initial,
  children,
}: {
  passages: Passage[];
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
      selected: passages.find((p) => p.id === selectedId),
      select,
    }),
    [passages, index, selectedId, select],
  );
  return (
    <EvidenceContext.Provider value={value}>
      {children}
      <Dialog open={sheetOpen} onOpenChange={setSheetOpen}>
        <DialogContent className="p-0" closeClassName="right-2 top-1.5 text-white hover:bg-white/10">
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
        on ? "bg-brand text-white" : "bg-brand-soft text-brand hover:bg-[#DCE6FF]",
      )}
    >
      {n}
    </button>
  );
}

/** Prose with `[passage id]` markers turned into numbered citation chips. */
export function CitedProse({ text }: { text: string }) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(CITATION)) {
    parts.push(text.slice(last, m.index));
    parts.push(<CitationChip key={`${m.index}-${m[1]}`} id={m[1]} />);
    last = m.index! + m[0].length;
  }
  parts.push(text.slice(last));
  return parts.map((p, i) => <Fragment key={i}>{p}</Fragment>);
}

/** The open passage: document, verbatim quote, link to the official text, other sources. */
export function EvidenceCard({ bare = false }: { bare?: boolean }) {
  const { passages, selected, number, select } = useEvidence();
  if (!selected) return null;
  return (
    <div className={cn("overflow-hidden bg-white", !bare && "rounded-2xl border border-line")}>
      <div className="flex items-center justify-between gap-2.5 bg-ink px-5 py-4 text-white">
        <strong className="text-[15px]">
          Source {number(selected.id)} sur {passages.length}
        </strong>
        <span className="mr-8 text-[13px] text-[#C9D3E0] lg:mr-0">{KIND_LABEL[selected.kind]}</span>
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
                    on ? "border-[1.5px] border-ink bg-ink text-white" : "border-line-strong bg-white text-ink hover:bg-soft",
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
