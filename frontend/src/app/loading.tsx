/** Shown while a page reads its data (pages read the API per request). */
export default function Loading() {
  return (
    <div role="status" aria-live="polite" className="mx-auto w-full max-w-[1160px] px-6 py-16 text-sm text-muted">
      Chargement…
    </div>
  );
}
