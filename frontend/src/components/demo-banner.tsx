import { isDemoData } from "@/lib/api";

/** Says plainly that verdicts are illustrative while the app reads fixtures. */
export async function DemoBanner() {
  if (!(await isDemoData())) return null;
  return (
    <div role="note" className="border-b border-[#F3D58A] bg-[#FFF6DD] text-[13px] text-[#5C3B00] dark:border-[#5c4a1a] dark:bg-[#2a2412] dark:text-[#f3d58a]">
      <p className="mx-auto max-w-[1160px] px-6 py-2">
        <strong>Démo.</strong> Les verdicts, dates et votes sont illustratifs. Les passages de lois, de
        Legilux et de l’Observatoire de l’habitat sont des citations réelles.
      </p>
    </div>
  );
}
