import type { AssessmentCounts } from "@/lib/api/types";
import { ASSESSMENTS } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { ringShadow, VERDICT } from "@/lib/verdict";

/** "Tenu : 6", "Partiellement tenu : 6", … as coloured chips, or as plain text when `plain`. */
export function StatusTotals({ counts, plain = false, className }: { counts: AssessmentCounts; plain?: boolean; className?: string }) {
  if (plain) {
    return (
      <div className={cn("flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-body", className)}>
        {ASSESSMENTS.map((a) => (
          <span key={a} className="inline-flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-[2px]" style={{ background: VERDICT[a].square, boxShadow: ringShadow(a) }} />
            {VERDICT[a].short} : {counts[a]}
          </span>
        ))}
      </div>
    );
  }
  return (
    <ul className={cn("flex flex-wrap gap-2.5", className)}>
      {ASSESSMENTS.map((a) => (
        <li
          key={a}
          className="rounded-lg px-3.5 py-2 text-[15px] font-semibold"
          style={{ background: VERDICT[a].bg, color: VERDICT[a].fg, boxShadow: ringShadow(a) }}
        >
          {VERDICT[a].label} : {counts[a]}
        </li>
      ))}
    </ul>
  );
}
