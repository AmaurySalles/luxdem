# Gold set: facts of five housing dossiers

Hand-checked facts the D2 extraction (map [#83](https://github.com/AmaurySalles/luxdem/issues/83), design [#90](https://github.com/AmaurySalles/luxdem/issues/90)) is measured against. It picks the local extraction model and checks the verdict's `key_changes` (#86).

| Dossier | Why |
|---|---|
| 8535 | logement abordable: government + 2 parliamentary amendments, many oppositions formelles |
| 8577 | recharge de véhicules: one opposition formelle raised, maintained, then lifted; voted, not yet published |
| 8353 | paquet logement: two authors, two committees, parliamentary amendments |
| 8310 | Observatoire de l'habitat: 2 amendments, oppositions formelles |
| 8548 | Administration des aides individuelles au logement: 1 amendment, rapport |

## How the drafts were made

A one-off script read every embedded chunk of the dossiers' avis, amendments, rapports and prises de position, and kept sentences matching keywords. Then a mechanical pass:

- every quote is checked verbatim against its source passage (whitespace and `’` normalised); long sentences are cut at a word and end with ` …`;
- opposition-formelle sentences that only refer to one (no raise, maintain or lift) are dropped; sentences from the same passage are one row;
- key-change sentences are merged per (document, article), up to 3 quotes;
- table-of-contents lines and bare headings are dropped;
- keyword guesses are kept as `hints`, never as labels: every label is `null` until reviewed.

`roles` (authors, rapporteurs) come from `build-actors-command` and need no review.

## How to review

For each row: fill the labels, delete the row if it is not a fact, merge rows that are the same fact. Add facts the drafts missed with a source id and a verbatim quote. Source ids are passage ids, as the verdict cites them (`avis/8535-10#3`).

- `oppositions_formelles`: one row per opposition the Conseil d'État raises. `article`; `ground` (why: sécurité juridique, …); `resolved` (true/false); `how` (source id of the amendment or later avis that lifted it). Rows hinted `lifted` or `maintained` usually belong to an earlier `raised` row: merge them into it.
- `positions`: one whole-text row per avis issuer except the Conseil d'État (#90: it has no positions). `stance`: `for` | `against` | `reserved`. Add a row with `scope: provision` and `provision: article N` only where the avis names an article.
- `key_changes`: what changed between the dépôt and the enacted text. `change`: `ajouté` | `supprimé` | `renforcé` | `affaibli`; `stage`: `amendement gouvernemental` | `amendement parlementaire`; `trigger_actor`: who caused it (often named in the quote: Conseil d'État, a chambre). Rapport rows describe each article: keep only those that state a change.

When a file is reviewed, set its `status` to `reviewed`.
