import Link from "next/link";
import type { StatementSquare } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { byVerdict, squareStyle, verdictStyle } from "@/lib/verdict";

/** The promise's title and verdict, shown above a square on hover or keyboard focus. */
function SquareTip({ square }: { square: StatementSquare }) {
  return (
    <span
      aria-hidden
      className={cn(
        "pointer-events-none absolute bottom-full left-1/2 z-20 mb-2 w-max max-w-[260px] -translate-x-1/2 rounded-lg bg-ink px-2.5 py-1.5 text-left text-[13px] font-medium leading-snug text-surface shadow-lg",
        "invisible opacity-0 transition-opacity duration-100 group-hover:visible group-hover:opacity-100 group-focus-visible:visible group-focus-visible:opacity-100",
      )}
    >
      {square.title}
      <span className="mt-0.5 block text-[12px] font-normal text-surface/75">
        {verdictStyle(square.assessment).label}
      </span>
    </span>
  );
}

/**
 * One square per promise, coloured by verdict and sorted by it; hovering a square shows the promise's title.
 * `linked`: each square opens its promise and shows its title on keyboard focus too (only
 * where the grid is not itself inside a link).
 */
export function Waffle({
  squares,
  size = 14,
  linked = false,
  tone = "mid",
  className,
}: {
  squares: StatementSquare[];
  size?: number;
  linked?: boolean;
  /** "mid": lighter squares, halfway to the badge background. */
  tone?: "strong" | "mid";
  className?: string;
}) {
  const style = (s: StatementSquare) => ({ width: size, height: size, ...squareStyle(s.assessment, tone) });
  // Sorted by verdict, so a grid reads like a stacked bar whatever order the API sends.
  const sorted = byVerdict(squares);
  if (!linked) {
    // Inside a card link: the squares are decoration for screen readers, hover only.
    return (
      <div aria-hidden className={cn("flex flex-wrap gap-[3px]", className)}>
        {sorted.map((s) => (
          <span key={s.id} className="group relative rounded-[2px] hover:outline-2 hover:outline-offset-1 hover:outline-ink" style={style(s)}>
            <SquareTip square={s} />
          </span>
        ))}
      </div>
    );
  }
  return (
    <ul className={cn("flex flex-wrap gap-[3px]", className)}>
      {sorted.map((s) => (
        <li key={s.id} className="flex">
          <Link
            href={`/promesses/${s.id}`}
            aria-label={`${s.title} : ${verdictStyle(s.assessment).label}`}
            className="group relative flex rounded-[2px] hover:outline-2 hover:outline-offset-1 hover:outline-ink"
          >
            <span
              className="rounded-[2px] transition-transform group-hover:scale-125 group-focus-visible:scale-125"
              style={style(s)}
            />
            <SquareTip square={s} />
          </Link>
        </li>
      ))}
    </ul>
  );
}
