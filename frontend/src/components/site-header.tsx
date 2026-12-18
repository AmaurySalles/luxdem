import Link from "next/link";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

const NAV = [
  { key: "tracker", label: "Tracker", href: "/#tracker" },
  { key: "lois", label: "Lois", href: "/lois" },
  { key: "questions", label: "Questions", href: "/questions" },
  { key: "methode", label: "Méthode", href: "/#methode" },
] as const;

export type NavKey = (typeof NAV)[number]["key"];

// Logo "Transparence": two see-through panes, red and blue. Where they overlap you see both.
// Source of truth: public/logo.svg (light) and public/logo-dark.svg (dark).
export function Logo({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <rect
        x="5"
        y="5"
        width="36"
        height="36"
        rx="9"
        fill="var(--color-lux-red)"
      />
      <rect
        x="23"
        y="23"
        width="36"
        height="36"
        rx="9"
        fill="var(--color-lux-sky)"
      />
      <path
        d="M23 32 A9 9 0 0 1 32 23 H41 V32 A9 9 0 0 1 32 41 H23 Z"
        fill="var(--color-lux-overlap)"
      />
    </svg>
  );
}

export function SiteHeader({ active }: { active?: NavKey }) {
  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex max-w-[1160px] flex-wrap items-center justify-between gap-4 px-6 py-4">
        <Link
          href="/"
          className="flex items-center gap-2.5 text-ink no-underline hover:text-ink"
        >
          <Logo />
          <span className="text-xl font-extrabold tracking-tight">LuxDem</span>
        </Link>
        <div className="flex flex-wrap items-center gap-1">
          <nav
            aria-label="Navigation principale"
            className="flex flex-wrap gap-1 text-[15px] font-medium"
          >
            {NAV.map((n) => (
              <Link
                key={n.key}
                href={n.href}
                aria-current={active === n.key ? "page" : undefined}
                className={cn(
                  "rounded-lg px-3.5 py-2.5 text-ink no-underline hover:bg-soft hover:text-ink",
                  active === n.key && "bg-[#EEF2F8] dark:bg-soft",
                )}
              >
                {n.label}
              </Link>
            ))}
          </nav>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
