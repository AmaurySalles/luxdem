import Link from "next/link";
import { Suspense } from "react";
import { DemoBanner } from "./demo-banner";
import { SiteFooter } from "./site-footer";
import { SiteHeader, type NavKey } from "./site-header";

export function PageShell({ active, children }: { active?: NavKey; children: React.ReactNode }) {
  return (
    <>
      <Suspense>
        <DemoBanner />
      </Suspense>
      <SiteHeader active={active} />
      {children}
      <SiteFooter />
    </>
  );
}

export function Breadcrumb({ items }: { items: { label: string; href?: string }[] }) {
  return (
    <nav aria-label="Fil d’Ariane" className="mb-5 text-sm text-muted">
      {items.map((it, i) => (
        <span key={i}>
          {i > 0 && " / "}
          {it.href ? <Link href={it.href}>{it.label}</Link> : <span aria-current="page">{it.label}</span>}
        </span>
      ))}
    </nav>
  );
}
