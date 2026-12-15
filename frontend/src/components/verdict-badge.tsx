import type { MaybeAssessment } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { ringShadow, verdictStyle } from "@/lib/verdict";

export function VerdictBadge({
  assessment,
  size = "md",
  className,
}: {
  assessment: MaybeAssessment;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const v = verdictStyle(assessment);
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap font-bold",
        size === "sm" && "rounded-md px-2.5 py-1 text-[13px]",
        size === "md" && "rounded-full px-3 py-1.5 text-sm",
        size === "lg" && "rounded-full px-3.5 py-2 text-[15px] font-extrabold",
        className,
      )}
      style={{ background: v.bg, color: v.fg, boxShadow: ringShadow(assessment) }}
    >
      {v.label}
    </span>
  );
}
