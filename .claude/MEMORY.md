# Next steps

Follow-ups decided but not yet done. Remove an entry once it is done or dropped.

## Per-promise verdict pipeline (`verdict_per_promise`)

- **Add a "Contredit" verdict**: for a law that acts against a statement of the coalition
  agreement. Left out of the first version (2026-12): expected to be rare and over-used by
  the model. Until then such cases are reported in the verdict's gaps text.
- **Manually review the dossiers with no status**: 280 of 741 dossiers have `status = NULL`
  (2026-12-08), so the data cannot tell a pending bill from a rejected or withdrawn one, and
  the per-promise verdict counts them as "en cours" at most. Review them in a Jupyter
  notebook under `scripts/`.
- **Count bills filed before 17.11.2023 but finished by this Government**: the first version
  only considers dossiers filed on or after 17.11.2023, so a promise delivered through an
  older bill reads "sans suite". Needs the vote or publication date, which is not stored on
  `dossier` (derive it from `dossier_activity`).
- **Run the chapters other than "Logement"**: the pipeline takes chapters as a parameter but
  has only been run on "Logement". Before running others, law summaries must stop being
  housing-focused (`SUMMARY_FOCUS_QUERY`): a health law is summarised from its most
  housing-like passages, so matching it to a health promise would be unreliable.
