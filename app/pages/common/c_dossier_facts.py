"""
The official-facts section of a beta verdict page (#150): authors, rapporteurs, issuers of
avis, amendments and prises de position, and every vote by party and deputy, proxies
attributed. Each fact links its official source. French only.
"""
import dash_mantine_components as dmc

from app.methodo.dossier_facts import DossierFacts
from app.methodo.dossier_facts import SourcedBallot
from app.pages.common.c_accountability import choice_text
from app.pages.common.c_accountability import party_table
from app.pages.common.c_accountability import tally


def _source(label: str, url: str | None) -> dmc.Anchor | dmc.Text:
    if url is None:
        return dmc.Text(label, fz=11, c='dimmed', span=True)
    return dmc.Anchor(f'{label} ↗', href=url, target='_blank', fz=11)


def _people_block(facts: DossierFacts) -> dmc.Stack:
    profile = facts.author_profile
    details = []
    if profile is not None:
        functions = ' ; '.join(profile.functions) if profile.functions else 'député(e)'
        details.append(dmc.Text(f'Au dépôt : {functions}'
                                + (f' ({profile.party})' if profile.party else ''), fz=12))
        details.append(dmc.Group([_source('fonctions : gouvernement.lu', profile.functions_source)
                                  if profile.functions_source else dmc.Box(),
                                  dmc.Text(f'parti : {profile.party_source}', fz=11, c='dimmed')
                                  if profile.party_source else dmc.Box()], gap='md'))
    return dmc.Stack([
        dmc.Text([dmc.Text('Auteur : ', fw=600, span=True),
                  ' ; '.join(facts.authors) or 'non renseigné'], fz=13),
        *details,
        dmc.Text([dmc.Text('Rapporteur : ', fw=600, span=True),
                  ' ; '.join(facts.rapporteurs) or 'pas encore désigné'], fz=13),
        _source('Source : page du dossier sur chd.lu', facts.dossier_url),
    ], gap=2)


def _documents_block(facts: DossierFacts) -> dmc.Stack | dmc.Text:
    if not facts.documents:
        return dmc.Text('Aucun avis, amendement ni prise de position relevé.', fz=13, c='dimmed')
    rows = [dmc.TableTr([
        dmc.TableTd(dmc.Anchor(document.label, href=document.url, target='_blank', fz=12)),
        dmc.TableTd(' ; '.join(document.issuers), fz=12),
    ]) for document in facts.documents]
    return dmc.Table([dmc.TableThead(dmc.TableTr([dmc.TableTh('Document (PDF sur chd.lu)'),
                                                  dmc.TableTh('Émis par')])),
                      dmc.TableTbody(rows)], striped=True, fz=12)


def _ballot_item(sourced: SourcedBallot, votes_source_url: str) -> dmc.AccordionItem:
    ballot = sourced.record
    seats = dmc.Table([
        dmc.TableThead(dmc.TableTr([dmc.TableTh(h) for h in ('Député(e)', 'Parti', 'Vote',
                                                             'Procuration')])),
        dmc.TableTbody([dmc.TableTr([
            dmc.TableTd(seat.deputy),
            dmc.TableTd(seat.political_group),
            dmc.TableTd(choice_text(seat.choice)),
            dmc.TableTd(f'votée par {seat.proxy_holder}' if seat.proxy_holder
                        else 'non résolue' if not seat.owner_known else ''),
        ]) for seat in ballot.seats]),
    ], fz=12, striped=True)
    unresolved = (dmc.Alert(f'{ballot.unresolved_proxies} sièges votés par procuration sans '
                            'bulletin lisible : leur titulaire reste inconnu.', color='yellow',
                            mt='xs') if ballot.unresolved_proxies else dmc.Box())
    return dmc.AccordionItem([
        dmc.AccordionControl(dmc.Group([
            dmc.Text(f'{ballot.held_at:%d.%m.%Y} — {ballot.label}', fw=600, fz=13),
            tally(ballot)], justify='space-between', pr='md')),
        dmc.AccordionPanel([
            party_table(ballot), unresolved,
            dmc.Title('Vote de chaque député(e)', order=6, mt='md'), seats,
            dmc.Group([
                _source('Bulletin de vote (PDF)', sourced.bulletin_url) if sourced.bulletin_url
                else dmc.Text('Bulletin non identifié pour ce vote', fz=11, c='dimmed'),
                _source('Votes : données ouvertes de la Chambre', votes_source_url),
            ], gap='md', mt='xs'),
        ]),
    ], value=f'{ballot.label}{ballot.held_at}')


def dossier_facts_block(facts: DossierFacts) -> dmc.Stack:
    """Who tabled, reported on and gave an opinion on the text, and how the Chambre voted."""
    return dmc.Stack([
        dmc.Title('Qui a porté ce texte', order=5, mt='lg'),
        _people_block(facts),
        dmc.Title('Avis, amendements et prises de position', order=5, mt='md'),
        _documents_block(facts),
        dmc.Title('Votes à la Chambre', order=5, mt='md'),
        dmc.Accordion([_ballot_item(b, facts.votes_source_url) for b in facts.ballots],
                      multiple=True, variant='separated')
        if facts.ballots else dmc.Text('Pas encore voté en séance plénière.', fz=13,
                                       c='dimmed'),
        dmc.Text('Faits tirés des seuls documents officiels ; aucune position n’est déduite par '
                 'un modèle.', fz=11, c='dimmed'),
    ], gap=4)
