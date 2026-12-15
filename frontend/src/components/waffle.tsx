import Link from "next/link";
import type { StatementSquare } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { VERDICT } from "@/lib/verdict";

/**
 * One square per promise, coloured by verdict. `linked`: each square opens its promise
 * (only where the grid is not itself inside a link).
 */
export function Waffle({
  squares,
  size = 14,
  linked = false,
  className,
}: {
  squares: StatementSquare[];
  size?: number;
  linked?: boolean;
  className?: string;
}) {
  const style = (s: StatementSquare) => ({ width: size, height: size, background: VERDICT[s.assessment].square });
  if (!linked) {
    return (
      <div aria-hidden className={cn("flex flex-wrap gap-[3px]", className)}>
        {squares.map((s) => (
          <span key={s.id} className="rounded-[2px]" style={style(s)} />
        ))}
      </div>
    );
  }
  return (
    <ul className={cn("flex flex-wrap gap-[3px]", className)}>
      {squares.map((s) => (
        <li key={s.id} className="flex">
          <Link
            href={`/promesses/${s.id}`}
            title={`${s.title} · ${VERDICT[s.assessment].label}`}
            aria-label={`${s.title} : ${VERDICT[s.assessment].label}`}
            className="rounded-[2px] transition-transform hover:scale-125 focus-visible:scale-125"
            style={style(s)}
          />
        </li>
      ))}
    </ul>
  );
}
