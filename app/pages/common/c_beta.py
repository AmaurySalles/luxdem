"""
Components shared by the beta pages (#108): navigation, and citations that open their verbatim
passage and its official source. French only.
"""
import dash_mantine_components as dmc

from app.domain_model import ReviewLevel
from app.methodo.evidence import Passage
from app.methodo.evidence import split_citations
from app.methodo.passage_sources import SourceDocument
from app.methodo.verdict_review import PublishedLawVerdict
from app.pages.common.beta_gate import LOGOUT_PATH

# Paths of the beta pages, here so pages can link to each other without importing each other
VERDICTS_PATH = '/verdicts'
VERDICT_PATH = '/verdict'
SEARCH_PATH = '/recherche'


def verdict_url(number: str) -> str:
    return f'{VERDICT_PATH}?numero={number}'


def review_label(published: PublishedLawVerdict) -> str:
    """Who reviewed the verdict, how deeply and when: a source check says the expert is due."""
    on = f'le {published.reviewed_at:%d.%m.%Y}'
    if published.level is ReviewLevel.Expert:
        organisation = f' ({published.organisation})' if published.organisation else ''
        return f'Revu par {published.reviewer}{organisation} {on}'
    return (f'Vérifié par rapport aux sources par {published.reviewer} {on} ; '
            f"revue d'expert en attente")


def review_badge(published: PublishedLawVerdict) -> dmc.Badge:
    expert = published.level is ReviewLevel.Expert
    return dmc.Badge(published.level.value, color='teal' if expert else 'gray',
                     variant='light' if expert else 'outline', size='sm')


def beta_nav() -> dmc.Group:
    """Links between the beta pages, under the app header."""
    return dmc.Group([
        dmc.Anchor('Verdicts', href=VERDICTS_PATH, fz=14),
        dmc.Anchor('Recherche', href=SEARCH_PATH, fz=14),
        dmc.Anchor('Déconnexion', href=LOGOUT_PATH, fz=14, c='dimmed', refresh=True),
        dmc.Badge('bêta privée', color='gray', variant='outline', size='sm'),
    ], gap='lg', justify='center', mt='xs')


class Citations:
    """
    Numbers the passages a page cites, in order of first citation, and renders each citation
    as a clickable number that opens the verbatim passage and a link to its source.

    Purpose: every claim on a beta verdict page shows its evidence (#108).
    """

    def __init__(self, passages: list[Passage], sources: dict[str, SourceDocument]) -> None:
        self._passages = {p.id: p for p in passages}
        self._sources = sources
        self._numbers: dict[str, int] = {}

    def text(self, text: str, **text_props: object) -> dmc.Text:
        """`text` with each `[id; id]` replaced by clickable passage numbers."""
        children: list = []
        for part in split_citations(text):
            if isinstance(part, str):
                children.append(part)
            else:
                children.extend(self._marker(pid) for pid in part)
        return dmc.Text(children, **text_props)

    def cited_passages(self) -> list[tuple[int, Passage]]:
        """The passages cited so far, numbered, for the list at the bottom of the page."""
        return [(n, self._passages[pid]) for pid, n in self._numbers.items()
                if pid in self._passages]

    def source(self, passage_id: str) -> SourceDocument | None:
        return self._sources.get(passage_id.split('#')[0])

    def _marker(self, passage_id: str) -> dmc.Popover | dmc.Text:
        passage = self._passages.get(passage_id)
        if passage is None:  # cited but not among the verdict's passages: shown, not linked
            return dmc.Text(f' [{passage_id}]', span=True, c='red', fz='xs')
        number = self._numbers.setdefault(passage_id, len(self._numbers) + 1)
        return dmc.Popover([
            dmc.PopoverTarget(dmc.Badge(str(number), size='xs', variant='light',
                                        style={'cursor': 'pointer', 'verticalAlign': 'super'})),
            dmc.PopoverDropdown(passage_card(number, passage, self.source(passage_id))),
        ], width=420, position='bottom', withArrow=True, shadow='md')


def passage_card(number: int | None, passage: Passage,
                 source: SourceDocument | None) -> dmc.Stack:
    """A verbatim passage with its id and a link to its official source."""
    title = source.title if source else passage.id.split('#')[0]
    link = (dmc.Anchor(f'{title} ↗', href=source.url, target='_blank', fz=12)
            if source and source.url else dmc.Text(title, fz=12, c='dimmed'))
    return dmc.Stack([
        dmc.Text(f'[{number}] {passage.id}' if number else passage.id, fz=11, c='dimmed'),
        dmc.Blockquote(passage.text[:1500] + ('…' if len(passage.text) > 1500 else ''),
                       fz=12, p='xs'),
        link,
    ], gap=4)
