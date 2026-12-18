import type { AssessmentCounts, MaybeAssessment } from "@/lib/api/types";
import { ASSESSMENTS } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { squareStyle, tagStyle, verdictStyle } from "@/lib/verdict";

/**
 * "Tenu : 6", "Partiellement tenu : 6", … as verdict tags, or as a legend of squares when
 * `plain`. `pending`: promises without a verdict yet, shown last as "Verdict à venir" when
 * there are any.
 */
export function StatusTotals({
  counts,
  pending = 0,
  plain = false,
  className,
}: {
  counts: AssessmentCounts;
  pending?: number;
  plain?: boolean;
  className?: string;
}) {
  const rows: [MaybeAssessment, number][] = [
    ...ASSESSMENTS.map((a): [MaybeAssessment, number] => [a, counts[a]]),
    ...(pending > 0 ? [[null, pending] as [MaybeAssessment, number]] : []),
  ];
  if (plain) {
    return (
      <div className={cn("flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-body", className)}>
        {rows.map(([a, n]) => (
          <span key={a ?? "pending"} className="inline-flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-[2px]" style={squareStyle(a)} />
            {verdictStyle(a).short} : {n}
          </span>
        ))}
      </div>
    );
  }
  return (
    <ul className={cn("flex flex-wrap gap-2.5", className)}>
      {rows.map(([a, n]) => (
        <li key={a ?? "pending"} className="rounded-md px-3.5 py-2 text-[15px] font-semibold" style={tagStyle(a)}>
          {verdictStyle(a).label} : {n}
        </li>
      ))}
    </ul>
  );
}
