import Link from "next/link";
import type { LawCard } from "@/lib/api/types";
import { STAGE_SHORT } from "@/lib/verdict";
import { formatDate } from "@/lib/utils";

export function LawLink({ law, cta }: { law: LawCard; cta?: string }) {
  return (
    <Link
      href={`/lois/${law.number}`}
      className="flex flex-col gap-1 rounded-[10px] border border-line bg-surface p-3.5 text-ink no-underline hover:border-line-strong hover:text-ink"
    >
      <strong className="text-[15px]">Projet de loi n° {law.number}</strong>
      <span className="text-sm leading-snug text-muted">
        {law.title} · {STAGE_SHORT[law.stage]}
        {law.stage_date ? ` le ${formatDate(law.stage_date)}` : ""}
      </span>
      {cta && <span className="mt-1 text-sm font-semibold text-brand">{cta}</span>}
    </Link>
  );
}
