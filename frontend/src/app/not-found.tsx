import Link from "next/link";
import { PageShell } from "@/components/page-shell";

export default function NotFound() {
  return (
    <PageShell>
      <main className="mx-auto flex w-full max-w-[1160px] flex-col gap-4 px-6 py-20">
        <h1 className="text-[44px] font-extrabold tracking-[-0.025em]">Page introuvable</h1>
        <p className="text-lg text-body">Cette page n’existe pas, ou elle n’est pas encore publiée.</p>
        <Link href="/" className="font-bold">
          Retour à l’accueil →
        </Link>
      </main>
    </PageShell>
  );
}
