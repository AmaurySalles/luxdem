import Link from "next/link";
import { cn } from "@/lib/utils";

const NAV = [
  { key: "tracker", label: "Tracker", href: "/#tracker" },
  { key: "lois", label: "Lois", href: "/lois" },
  { key: "questions", label: "Questions", href: "/questions" },
  { key: "methode", label: "Méthode", href: "/#methode" },
] as const;

export type NavKey = (typeof NAV)[number]["key"];

// Logo "Agora": citizens and sources, in the flag colours, gathered around one shared centre.
// Source of truth: public/logo.svg (light) and public/logo-dark.svg (dark).
const AGORA_DOTS = [
  { cx: 32, cy: 9, fill: "var(--color-lux-red)" },
  { cx: 46.78, cy: 14.38, fill: "#FFFFFF" },
  { cx: 54.65, cy: 28.01, fill: "var(--color-lux-sky)" },
  { cx: 51.92, cy: 43.5, fill: "var(--color-lux-red)" },
  { cx: 39.87, cy: 53.61, fill: "#FFFFFF" },
  { cx: 24.13, cy: 53.61, fill: "var(--color-lux-sky)" },
  { cx: 12.08, cy: 43.5, fill: "var(--color-lux-red)" },
  { cx: 9.35, cy: 28.01, fill: "#FFFFFF" },
  { cx: 17.22, cy: 14.38, fill: "var(--color-lux-sky)" },
] as const;

export function Logo({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      {AGORA_DOTS.map((d) =>
        d.fill === "#FFFFFF" ? (
          <circle key={d.cx} cx={d.cx} cy={d.cy} r="5.2" fill="#FFFFFF" stroke="var(--color-ink)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        ) : (
          <circle key={d.cx} cx={d.cx} cy={d.cy} r="5.8" fill={d.fill} />
        ),
      )}
      <circle cx="32" cy="32" r="8.5" fill="var(--color-ink)" />
    </svg>
  );
}

export function SiteHeader({ active }: { active?: NavKey }) {
  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex max-w-[1160px] flex-wrap items-center justify-between gap-4 px-6 py-4">
        <Link href="/" className="flex items-center gap-2.5 text-ink no-underline hover:text-ink">
          <Logo />
          <span className="text-xl font-extrabold tracking-tight">LuxDem</span>
        </Link>
        <nav aria-label="Navigation principale" className="flex flex-wrap gap-1 text-[15px] font-medium">
          {NAV.map((n) => (
            <Link
              key={n.key}
              href={n.href}
              aria-current={active === n.key ? "page" : undefined}
              className={cn(
                "rounded-lg px-3.5 py-2.5 text-ink no-underline hover:bg-soft hover:text-ink",
                active === n.key && "bg-[#EEF2F8]",
              )}
            >
              {n.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
