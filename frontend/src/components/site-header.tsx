import Link from "next/link";
import { cn } from "@/lib/utils";

const NAV = [
  { key: "tracker", label: "Tracker", href: "/#tracker" },
  { key: "lois", label: "Lois", href: "/lois" },
  { key: "questions", label: "Questions", href: "/questions" },
  { key: "methode", label: "Méthode", href: "/#methode" },
] as const;

export type NavKey = (typeof NAV)[number]["key"];

export function Logo() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden>
      <rect x="1" y="1" width="26" height="26" rx="7" fill="#13202F" />
      <path d="M8 14.5l4 4 8-9" stroke="#FFFFFF" strokeWidth="2.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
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
