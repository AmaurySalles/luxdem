# Legilux consolidated housing laws

Research for [#140](https://github.com/AmaurySalles/luxdem/issues/140) (map [#109](https://github.com/AmaurySalles/luxdem/issues/109)). Builds on [legilux-access.md](https://github.com/AmaurySalles/luxdem/blob/research/legilux-access/docs/research/legilux-access.md) (branch `research/legilux-access`), which settles access, licence (CC BY 4.0), robots.txt and the `/jo` original. Checked 2026-12-10 against `https://data.legilux.public.lu/sparqlendpoint` (POST, `Accept: text/csv`) and `legilux.public.lu/filestore`.

**Answer.** Every amended base law has `jolux:Consolidation` versions, linked to the base by `jolux:isMemberOf`. Exactly one of them is `inForceStatus = …/application-status/applicable` (no base has two: checked with `GROUP BY … HAVING COUNT > 1`, 0 rows). Its XML is Akoma Ntoso in the same CSD13 namespace, on the same filestore path pattern, so `PublishedLaw.xml_url` (`app/methodo/legilux.py:45-47`) builds the right URL as is. `akoma_ntoso.py` parses it but **gets the current text wrong** in three ways: it keeps struck-out `<del>` text and repealed articles, it leaks `scl:` metadata into article text, and its anchor normalisation breaks `2ter`/`2quater` and collides on Code civil hyphenated numbers. Both verbatim quotes for `etat_des_lieux.yaml` were obtained (Q4).

## 1. Which base texts

Method: laws resulting from CHD drafts ≥ 8000 (`jolux:parliamentDraftId` → `hasResultingLegalResource`), then `?law jolux:modifies ?base`, base title filtered on logement/bail/loyer/Code civil/habitation/copropriété/aménagement communal; plus drafts ≥ 8000 with no law yet, filtered on `jolux:titleDraft`. Off-topic hits (budget-law chains, eau, archivage, SIS…) dropped by hand. The repo's scraper takes every dossier from 8000 up with no topic filter (`app/methodo/scraper.py:51`), so "housing" here is the title filter, not a repo list.

| Base text | ELI (work; `/jo` = original) | Current consolidation | Published dossiers ≥ 8000 that amend it | Pending dossiers (no law yet) |
|---|---|---|---|---|
| Code civil (titre VIII *Du contrat de louage*, art. 1708–1831) | `eli/etat/leg/loi/1804/03/21/n1` | `eli/etat/leg/code/civil/20261201` | none touch titre VIII (8007, 8228, 8305, 8602, 8603 amend other titles: sociétés, adoption, SIS, art. 490-5, art. 359/368-1). Titre VIII last amended by 7642 (art. 1714) | 8272 (Code civil + 2006 law); 8516, 8643, 8860 (Code civil, topic not checked) |
| Loi mod. 21 sept. 2006 bail à usage d'habitation | `eli/etat/leg/loi/2006/09/21/n1` | `…/n1/consolide/20261002` | 8535 (also 7642, < 8000) | 8008, 8272, 8861 |
| Loi 7 août 2023 logement abordable | `eli/etat/leg/loi/2023/08/07/a611` | `…/a611/consolide/20261002` | 8353, 8358, 8444, 8535, 8600 | |
| Loi 7 août 2023 aides individuelles au logement | `eli/etat/leg/loi/2023/08/07/a554` | `…/a554/consolide/20260104` | 8353, 8357, 8463, 8532 | 8716, 8786, 8836 |
| Loi 24 avril 2017 Fonds du Logement | `eli/etat/leg/loi/2017/04/24/a479` | `…/a479/consolide/20261002` | 8359, 8534, 8600 | |
| Loi 25 févr. 1979 aide au logement | `eli/etat/leg/loi/1979/02/25/n3` | `…/n3/consolide/20240601` | 8358 | |
| Loi 25 mars 2020 Fonds spécial développement du logement | `eli/etat/leg/loi/2020/03/25/a188` | `…/a188/consolide/20240501` | 8080, 8383 | |
| Loi 30 juillet 2021 Pacte logement 2.0 | `eli/etat/leg/loi/2021/07/30/a624` | `…/a624/consolide/20231001` | 8080 (title; no `modifies` edge seen) | 8589 |
| Loi 22 oct. 2008 promotion de l'habitat / pacte logement | `eli/etat/leg/loi/2008/10/22/n1` | `…/n1/consolide/20210101` | | 8589 |
| Loi 22 mai 2024 relance du marché du logement | `eli/etat/leg/loi/2024/05/22/a219` | `…/a219/consolide/20250701` | 8444, 8470, 8547 | |
| Loi 30 juillet 2002 mesures fiscales terrains/immeubles d'habitation | `eli/etat/leg/loi/2002/07/30/n1` | `…/n1/consolide/20250701` | 8176, 8540 | 8806 |
| Loi 19 juillet 2004 aménagement communal | `eli/etat/leg/loi/2004/07/19/n1` | `…/n1/consolide/20261129` | 8369, 8481 | 8480, 8589 |
| Loi 23 déc. 2016 aides durabilité logement (Klimabonus) | `eli/etat/leg/loi/2016/12/23/n20` | `…/n20/consolide/20260104` | 8116, 8350, 8405, 8463 | |
| Loi 24 juillet 2026 aides durabilité logement (successor, 8585) | `eli/etat/leg/loi/2026/07/24/a416` | none (never amended: use `/jo`) | | 8850 |

Dropped: loi 22 juillet 2022 subvention de loyer (8073) is `no-longer-in-force`, repealed by `2023/08/07/a554` (`jolux:repeals`). Minimum for #140: the first four rows; the rest are second tier.

## 2. Finding the current consolidated version (SPARQL)

Predicates (all `jolux:` = `http://data.legilux.public.lu/resource/ontology/jolux#`): `isMemberOf` (consolidation → base work), `rdf:type jolux:Consolidation`, `inForceStatus`, `dateApplicability` / `dateEndApplicability`, `publicationDate`, `isRealizedBy` → expression (`title` "Version consolidée applicable au 02/10/2026 : …") → `isEmbodiedBy` → manifestation (`userFormat` …/user-format/xml, `dcterms:modified`, `isExemplifiedBy` file URL, `legalValue` …/statut-version/officiel on the PDF). Dump of the bail consolidation: all of these on `eli/etat/leg/loi/2006/09/21/n1/consolide/20261002`.

```sparql
PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?base ?current ?applicableFrom ?publicationDate ?xmlModified ?nVersions WHERE {
  VALUES ?base { <http://data.legilux.public.lu/eli/etat/leg/loi/1804/03/21/n1>
                 <http://data.legilux.public.lu/eli/etat/leg/loi/2006/09/21/n1> … }
  OPTIONAL {
    ?current jolux:isMemberOf ?base ; a jolux:Consolidation ;
             jolux:inForceStatus <http://data.legilux.public.lu/resource/authority/application-status/applicable> ;
             jolux:dateApplicability ?applicableFrom .
    OPTIONAL { ?current jolux:publicationDate ?publicationDate }
    OPTIONAL { ?current jolux:isRealizedBy/jolux:isEmbodiedBy ?xml .
               ?xml jolux:userFormat <http://data.legilux.public.lu/resource/authority/user-format/xml> ;
                    <http://purl.org/dc/terms/modified> ?xmlModified . }
  }
  { SELECT ?base (COUNT(?c) AS ?nVersions)
    WHERE { OPTIONAL { ?c jolux:isMemberOf ?base ; a jolux:Consolidation } } GROUP BY ?base }
} ORDER BY ?base
```

Real output (2026-12-10, `VALUES` = the 15 bases of the table; bases with no consolidation, `2026/07/24/a416` and `2022/07/22/a396`, return no row):

```
"base","current","applicableFrom","publicationDate","xmlModified","nVersions"
".../loi/1804/03/21/n1",".../code/civil/20261201",2026-12-01,2026-12-01,2026-12-01T11:59:48.760+01:00,20
".../loi/1979/02/25/n3",".../loi/1979/02/25/n3/consolide/20240601",2024-06-01,2024-07-10,2024-07-10T10:49:58.853+02:00,1
".../loi/2002/07/30/n1",".../loi/2002/07/30/n1/consolide/20250701",2025-07-01,2025-08-05,2025-08-05T09:22:37.278+02:00,5
".../loi/2004/07/19/n1",".../loi/2004/07/19/n1/consolide/20261129",2026-11-29,2026-11-30,2026-11-30T12:13:46.283+01:00,5
".../loi/2006/09/21/n1",".../loi/2006/09/21/n1/consolide/20261002",2026-10-02,2026-09-28,2026-09-28T14:22:04.248+02:00,9
".../loi/2008/10/22/n1",".../loi/2008/10/22/n1/consolide/20210101",2021-01-01,2021-11-12,,2
".../loi/2016/12/23/n20",".../loi/2016/12/23/n20/consolide/20260104",2026-01-04,2026-04-08,2026-04-08T10:59:17.164+02:00,7
".../loi/2017/04/24/a479",".../loi/2017/04/24/a479/consolide/20261002",2026-10-02,2026-09-29,2026-09-29T13:24:43.187+02:00,4
".../loi/2020/03/25/a188",".../loi/2020/03/25/a188/consolide/20240501",2024-05-01,2024-05-10,2024-05-10T15:58:52.900+02:00,4
".../loi/2021/07/30/a624",".../loi/2021/07/30/a624/consolide/20231001",2023-10-01,2024-07-09,2024-07-09T15:36:13.306+02:00,3
".../loi/2023/08/07/a554",".../loi/2023/08/07/a554/consolide/20260104",2026-01-04,2026-01-13,2026-01-13T11:34:19.314+01:00,4
".../loi/2023/08/07/a611",".../loi/2023/08/07/a611/consolide/20261002",2026-10-02,2026-10-26,2026-10-26T14:22:15.989+01:00,4
".../loi/2024/05/22/a219",".../loi/2024/05/22/a219/consolide/20250701",2025-07-01,2025-07-23,2025-07-23T10:13:03.827+02:00,2
```
(`...` = `http://data.legilux.public.lu/eli/etat/leg`, shortened here only.)

Version history of the bail law (same predicates, one base): `consolide/20081101` … `20200101` (2020-01-01 → 2024-08-01), `20240801` (→ 2026-10-02), `20261002` (applicable, no end date); the `/jo` original itself carries `inForceStatus …/in-force`, not `applicable`, so filter on `a jolux:Consolidation`. The Code civil's consolidations live at `eli/etat/leg/code/civil/YYYYMMDD`, not under `…/consolide/`, but are still `isMemberOf …/1804/03/21/n1`.

Status values across all consolidations: `applicable` 1,191, `not-applicable` 3,495, `not-yet-applicable` 32 (max `dateApplicability` 2030-09-15).

**Detecting a newer version.**
- Re-run the query; a new `?current` IRI (the date is in it) means a new version → re-ingest, delete chunks of the old one.
- Same IRI, later `xmlModified` → file republished in place → re-ingest.
- Scheduled future versions show up first as `not-yet-applicable`; ignore until they flip (inferred: the bail `20261002` was created 2026-09-28, four days before applicability; its interim status was not observed).
- Lag: consolidation can trail the amending law (a611's `20261002` was published 2026-10-26, 24 days after applicability). To flag stale text, also watch `?law jolux:modifies ?baseJo ; jolux:dateEntryInForce ?d` with `?d > ?applicableFrom`. The join `dateEntryInForce` = `dateApplicability` holds for every pair checked: 7642 → 2024-08-01, 8535 → 2026-10-02 (bail); 7642 → 2024-08-01, 8602 → 2026-12-01 (Code civil). Note `modifies` targets the `/jo` IRI, `isMemberOf` the work IRI (strip `/jo`).
- A never-amended law (e.g. `2026/07/24/a416`) has no consolidation: fall back to its `/jo` original.

## 3. Machine-readable text per article

- Files: `https://legilux.public.lu/filestore/{eli}/fr/{xml,html,pdf,docx}/{eli with / → -}-fr-{fmt}.{ext}`, the `isExemplifiedBy` value with host swapped as in the prior doc. Fetched 200 with `User-Agent: luxdem-research`:
  - [bail XML](https://legilux.public.lu/filestore/eli/etat/leg/loi/2006/09/21/n1/consolide/20261002/fr/xml/eli-etat-leg-loi-2006-09-21-n1-consolide-20261002-fr-xml.xml) 148 KB, 42 articles
  - [Code civil XML](https://legilux.public.lu/filestore/eli/etat/leg/code/civil/20261201/fr/xml/eli-etat-leg-code-civil-20261201-fr-xml.xml) 5.4 MB, 2,302 articles; titre VIII = 136 articles (1708–1831), ~89 k chars
  - [logement abordable XML](https://legilux.public.lu/filestore/eli/etat/leg/loi/2023/08/07/a611/consolide/20261002/fr/xml/eli-etat-leg-loi-2023-08-07-a611-consolide-20261002-fr-xml.xml) 491 KB, 100 articles
  - [bail HTML](https://legilux.public.lu/filestore/eli/etat/leg/loi/2006/09/21/n1/consolide/20261002/fr/html/eli-etat-leg-loi-2006-09-21-n1-consolide-20261002-fr-html.html) static, 213 KB (not the JS shell). Consolidations have PDF, not PDF/A.
- `PublishedLaw.xml_url` (`app/methodo/legilux.py:45-47`) derives exactly these paths from `eli`, but `PublishedLaw` requires a `dossier_number` (`legilux.py:37`), so consolidations need their own record (base ELI, consolidation ELI, `applicableFrom`).

**Does `akoma_ntoso.py` handle consolidations as is?** It runs without error on all three files (bail, Code civil, a611) and finds `<body>`, chapters and articles. The output is not usable as is:

1. **Deleted text kept.** Consolidations mark struck-out words and repealed articles with `<del>` (and `<li style="del">`), wrapped in `<mod class="mod-start|mod-end">` markers; 10 `<del>` in the bail XML, 53 in a611. `_append_text` (`akoma_ntoso.py:93`) has no case for them. Example, bail art. 1er (2): the parser emits "…exclusivement à la location , par un contrat de bail écrit ou verbal , de logements…" where the XML has `<del>…, par un contrat de bail écrit ou verbal</del>`. Repealed art. 6 (`<article id="art_6_20240801">`, body all `<del>`) comes out as article `620240801`. Fix: skip `del` subtrees (keep their tail), drop articles left empty, strip a `_YYYYMMDD` id suffix.
2. **Metadata leaks into text.** Each consolidated `<article>` starts with `<scl:JOLUXWork>` (article URI, version URI, `dateApplicability`) and, in the Code civil, `<scl:indexterms>`; the parser prints them as the first line, e.g. "http://data.legilux.public.lu/eli/…/art_5 …/art_5/20240801 … Art. 5. 2024-08-01 …#Article". Fix: skip `{http://www.scl.lu}*` elements in text; read `dateApplicability` from them instead (per-article version date: art. 5 → 2024-08-01, art. 1731 → 2018-04-01).
3. **Anchors.** `article_anchor` ends with `.removesuffix("er")` (`akoma_ntoso.py:73`): `art_2ter` → `2t`, `art_2quater` → `2quat` (bail). Hyphenated Code civil ids lose the hyphen: `art_1762-2` → `17622`, and 8 anchors collide (`61`, `791`, `991`–`993`, `1701`, `1751`, `1752`, e.g. `art_175-1` vs `art_1751`). Fix: strip `er` only for `1er`; keep `-`.
4. Unchanged: `<noteRef>` markers carry no text, so footnote numbers don't leak. Modification notes sit in `<meta>` (outside `<body>`, so ignored), as `<note refersTo="pmN" title="A|2024-07-25|2024-07-23|L|311">` + `<ref>` to the amending law's ELI; usable later for per-paragraph provenance (bail (2bis) = `pm18` → loi du 23 juillet 2024, `2024/07/23/a311`). `embeddedStructure` skipping (line 55) is irrelevant here. The Code civil root is `<act name="Code civil">` (no `contains`); titre VIII is selectable by heading path "TITRE VIII. - Du contrat de louage …".
5. Chunk ids are `md5(xml_url::i)` (`law_pipeline.py:99-101`); the consolidation date is in the URL, so a new version gets new ids and the old chunks must be deleted explicitly (by base ELI metadata), not overwritten.

## 4. Verbatim quotes

Copied from the parsed `<p>` text of the fetched XML (whitespace normalised; list labels `1°`… come from `scl:symbol="1°"`, not the text).

**Loi modifiée du 21 septembre 2006, art. 5.** Source: [consolidation applicable au 02/10/2026](https://legilux.public.lu/filestore/eli/etat/leg/loi/2006/09/21/n1/consolide/20261002/fr/xml/eli-etat-leg-loi-2006-09-21-n1-consolide-20261002-fr-xml.xml) (`publicationDate` 2026-09-28); article version `art_5/20240801` (`dateApplicability` 2024-08-01). Paragraph (2bis) was inserted by the loi du 23 juillet 2024 (`a311`, dossier 7642; modification note M17). No `<del>` inside art. 5.

> Art. 5.
> (1) La conclusion du bail ne peut être liée au paiement de sommes autres que le loyer. Sous peine de nullité, tout bail est établi par écrit, qui stipule au moins :
> 1° l’identité complète de toutes les parties contractantes ;
> 2° la date de prise d’effet du bail ;
> 3° la désignation de toutes les pièces et parties d’immeuble couvrant l’objet du bail, ainsi que l’adresse et la référence cadastrale de l’objet du bail ;
> 4° le montant du loyer sans les charges ;
> 5° le montant des acomptes sur les charges ou du forfait pour charges éventuelles ;
> 6° le supplément de loyer pour le mobilier, en cas d’un logement meublé ;
> 7° le montant de la garantie locative éventuellement stipulée ;
> 8° l’indication que les parties contractantes ont la possibilité de saisir la commission des loyers conformément à l’article 8 en cas de litige sur la fixation du loyer.
> En cas d’intervention d’un agent immobilier ou d’un autre tiers dans la location d’un logement à usage d’habitation, les frais et honoraires de ces personnes sont partagés par moitié entre le bailleur et le locataire.
>
> (2) Il est toutefois permis aux parties de convenir d’une garantie locative, qui ne pourra dépasser deux mois de loyer, pour garantir le paiement du loyer ou des autres obligations découlant du contrat de bail.
> En cas de stipulation d’une garantie locative, un constat écrit et contradictoire des lieux doit être signé au plus tard le jour de l’entrée en jouissance des lieux par le locataire.
> Le bailleur ne peut refuser, même après la conclusion du bail, une garantie locative sous forme d’une garantie bancaire.
>
> (2bis) Lorsque à la fin du bail, l’état des lieux de sortie est conforme à l’état des lieux d’entrée, sauf usure et vétusté normale, et que le bailleur n’a pas de revendication en matière d’arriérés de loyer ou de dégâts locatifs, la moitié de la garantie locative est à restituer dans un délai maximal d’un mois à partir de la remise en mains propres, ou par lettre recommandée avec avis de réception, des clés au bailleur ou à son mandataire.
> La régularisation définitive et la restitution du solde de la garantie locative, déduction faite, le cas échéant, des sommes restant encore dues au bailleur, pour autant qu’elles sont dûment justifiées, sont effectuées au plus tard dans le mois qui suit soit la réception des décomptes relatifs aux charges locatives que le bailleur est tenu de demander auprès des différents services et administrations au plus tard un mois après la fin du bail soit l’approbation définitive des comptes annuels de l’immeuble lors de la prochaine assemblée générale des copropriétaires.
> Peu importe le type de logement mis en location, si l’état des lieux d’entrée n’est pas conforme à l’état des lieux de sortie, sauf usure ou vétusté normale, ou en cas d’une contestation du bailleur, ce dernier peut retenir de la garantie locative non seulement les sommes qui lui restent encore dues mais également toute somme dont celui-ci pourrait être tenu, en lieu et place du locataire, sous réserve qu’elle soit dûment justifiée par le bailleur endéans le prédit délai maximal d’un mois par des pièces à l’appui.
> À défaut de restitution dans les délais prévus et à partir d’une mise en demeure par lettre recommandée avec avis de réception adressée par le locataire au bailleur ou à son mandataire, la partie du dépôt de garantie restant due au locataire est majorée d’une somme égale à 10 pour cent du loyer mensuel en principal, pour chaque période mensuelle commencée en retard. Cette majoration n’est pas due lorsque le défaut de restitution dans les délais résulte d’un motif imputable au locataire.
> En cas de transfert de propriété d’un immeuble loué en tout ou en partie, les garanties sont transférées de plein droit au nouveau propriétaire. Toute convention contraire n’a d’effet qu’entre les parties au transfert de propriété.

Paragraphs (3)–(5) (charges, forfait, clauses de valeur) follow in the same file; not reproduced. The `dossier/8535` quote already in `etat_des_lieux.yaml` matches the first sentence of (2bis) word for word.

Suggested yaml quote (`consolidated_law/loi-2006-09-21-bail`, art. 5): the first alinea of (2bis) above, plus "En cas de stipulation d’une garantie locative, un constat écrit et contradictoire des lieux doit être signé au plus tard le jour de l’entrée en jouissance des lieux par le locataire." from (2).

**Code civil, art. 1731.** Source: [Code civil consolidation applicable au 01/12/2026](https://legilux.public.lu/filestore/eli/etat/leg/code/civil/20261201/fr/xml/eli-etat-leg-code-civil-20261201-fr-xml.xml) (`publicationDate` 2026-12-01); article version `code/civil/art_1731/20180401` (`dateApplicability` 2018-04-01). Heading path: Livre III > TITRE VIII. Du contrat de louage > Chapitre II. Du louage des choses > Section Ire. Des règles communes aux baux des maisons et des biens ruraux.

> S'il n'a pas été fait d'état des lieux, le preneur est présumé les avoir reçus en bon état de réparations locatives, et doit les rendre tels, sauf la preuve contraire.

## Open points

- Base list is a title-keyword filter on Legilux titles, not checked against the dossiers actually in our DB; pending drafts 8516, 8643, 8860 (Code civil) not read for whether they touch titre VIII.
- 8080 names the Pacte logement 2.0 in its title, yet no `modifies` edge to `2021/07/30/a624` appeared; `modifies` coverage not measured.
- `2016/12/23/n20` (Klimabonus) still `in-force` with an `applicable` consolidation although 8585 created a successor law; whether a416 repeals it (no `jolux:repeals` edge found) not checked.
- Consolidation trigger still inferred from date equality; no direct consolidation → amending-act property found.
- Some `not-applicable` consolidations have `dateApplicability` in 2027 (max 2027-09-15); not explained.
- Code civil XML is 5.4 MB for 136 needed articles; no per-titre or per-article file found (article URIs `…/code/civil/art_1731/20180401` exist in the XML, dereferencing them not tried).
- `etat_des_lieux.yaml` keys (`consolidated_law/loi-2006-09-21-bail`, `consolidated_law/code-civil`) are tentative; #140 sets the final doc key/anchor scheme.
