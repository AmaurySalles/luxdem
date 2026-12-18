import type { MaybeAssessment } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { tagStyle, verdictStyle } from "@/lib/verdict";

/**
 * A verdict as a square-cornered tag, in the badge colours. The same shape and colours as
 * the chapter totals and the verdict filters (`tagStyle`); "Verdict à venir" is hatched.
 */
export function VerdictBadge({
  assessment,
  size = "md",
  className,
}: {
  assessment: MaybeAssessment;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-md font-bold",
        size === "sm" && "px-2.5 py-1 text-[13px]",
        size === "md" && "px-3 py-1.5 text-sm",
        size === "lg" && "rounded-lg px-3.5 py-2 text-[15px] font-extrabold",
        className,
      )}
      style={tagStyle(assessment)}
    >
      {verdictStyle(assessment).label}
    </span>
  );
}
