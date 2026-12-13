# LuxDem

Tracks whether Luxembourg's government delivers on its coalition commitments, by analysing the laws it proposes and passes and who pushes them.

## Language

### Legislative process

**Dossier**:
One legislative file at the Chambre des Députés (a projet or proposition de loi), identified by its number (e.g. `8577`).
_Avoid_: Bill, law (for the file itself)

**Document de dépôt**:
The text as first filed in a Dossier; it shows intent.
_Avoid_: Draft, original bill

**Texte voté**:
The text the Chambre adopted; stands in for the law until it is published.
_Avoid_: Final text

**Law**:
The text as published by Legilux; the authority on what was enacted.
_Avoid_: Enacted bill

**Consolidated law**:
The current text of a base law (Code civil, loi du 21 septembre 2006, …) with every amendment applied, as Legilux consolidates it; what a citizen answer cites for "what the law says now".
_Avoid_: Law (that is one amending act as published)

**Text stage**:
How far a Dossier's text got: published, voted or amended.
_Avoid_: Status (that is the CHD dossier status)

**Opposition formelle**:
A Conseil d'État objection that a provision is legally unacceptable; it blocks the dispense du second vote until lifted.
_Avoid_: Formal objection, CE veto

### Actors

**Actor**:
Anyone who authors, amends, advises on or votes on a Dossier: a Person, party, Government, ministry, Commission, the Conseil d'État, a professional chamber or another body.
_Avoid_: Stakeholder, participant

**Person**:
An Actor who is one human, independent of the Mandates they hold over time.
_Avoid_: Deputy, minister (as identities; those are Mandates)

**Mandate**:
A dated role a Person holds: deputy in a legislature, minister of a ministry, Commission member.
_Avoid_: Position (that is a Stance)

**Affiliation**:
A dated membership of one Actor in another: Person in party or Commission, ministry in Government. Mandates are Affiliations.
_Avoid_: Membership snapshot

**Government**:
One cabinet in office (e.g. Frieden–Bettel), with its coalition parties.
_Avoid_: Executive, the state

**Commission**:
A commission of the Chambre that examines a Dossier, adopts amendments and issues the rapport. Named as on chd.lu and in CHD open data.
_Avoid_: Committee

**Unresolved actor**:
An Actor created from a name that matched no known Actor; kept under its raw name until merged.

**Position**:
An Actor's Stance on a whole Dossier or one provision, backed by a source. The Conseil d'État has none; its role shows in Oppositions formelles and Triggers.
_Avoid_: Opinion, view

**Stance**:
The direction of a Position: for, against or reserved.
_Avoid_: Sentiment, vote (a vote is one source of a Stance)

**Fact row**:
One atomic fact taken from a single source document (a Position, Opposition formelle, amendment, vote or role), carrying its source and Evidence.
_Avoid_: Claim, extraction

**Evidence**:
The verbatim quote from the source document that backs a Fact row.
_Avoid_: Snippet, excerpt

**Dissent**:
A deputy voting against the majority of their own party on a Dossier.
_Avoid_: Rebellion, defection

**Ballot**:
One plenary vote on a Dossier, an amendment, a motion or a résolution; 60 seats.
_Avoid_: Scrutin, poll

**Proxy**:
A vote an absent deputy delegates to a colleague (procuration); it counts as the absent deputy's vote. A deputy holds at most one.
_Avoid_: Delegation

### Analysis

**Dossier profile**:
The per-Dossier analysis: what changed from intent to enacted, what triggered each change, Positions, the vote, Oppositions formelles, author and rapporteur, built only from the Dossier's Fact rows.
_Avoid_: Law analysis, dossier summary

**Key change**:
A provision added, removed, weakened or strengthened between the Document de dépôt and the latest text.
_Avoid_: Diff, amendment (an amendment is one possible trigger)

**Trigger**:
The Actor and source document that caused a Key change.
_Avoid_: Cause, reason

**Topic**:
One sub-section of the coalition agreement, identified by its heading path (e.g. `Logement > Location-vente`); a sub-section split over several chunks is still one Topic. The entry point for readers.
_Avoid_: Chunk, theme, chapter (a chapter holds many Topics)

**Topic query**:
A free-text subject a user types to search laws, ONH reports and coalition excerpts (the older topic analysis).
_Avoid_: Topic

**Statement**:
One atomic action or claim extracted from a Topic, with the sentence of the agreement it quotes; context counts as a Statement too. The unit the per-promise verdict judges.
_Avoid_: Commitment, promise (only a Statement with high Engagement is one), chunk

**Engagement**:
How far a Statement binds the Government to act, from 0 (context, no action) to 1 (a concrete promise to implement). Statements are judged from a threshold on it.
_Avoid_: Kind, commitment level

**Verifiability**:
How well one could check that a Statement was carried out, from 0 (vague) to 1 (precise, numbered, named). Never a filter; shown with the verdict.
_Avoid_: Precision, accuracy

**Instrument**:
The means by which a Statement would be carried out: legislation, regulation, funding, investment, study, institution or other. It decides what finding no law means.
_Avoid_: Commitment type

**Statement verdict**:
The judgement on one Statement from the dossiers filed since the Government took office: tenu, partiellement tenu, en cours, sans suite or non vérifiable, with only published text counting as delivery.
_Avoid_: Topic verdict (a Topic has none: it shows the distribution of its Statements' verdicts)

**Law verdict**:
The judgement on one Dossier: which coalition commitments it acts on and how far, and how it relates to ONH findings.
_Avoid_: Dossier verdict (that is the table's name), per-law analysis

**Citizen question**:
A French question from the curated list, answered in the monthly batch from cited passages only; a part no passage supports says the documents consulted hold no trace of it.
_Avoid_: Query (that is the search string), Topic query

**Actor record**:
An Actor's Positions, Oppositions formelles, Triggers and votes across many Dossiers.
_Avoid_: Voting record, actor profile
