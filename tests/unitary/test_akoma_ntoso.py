"""Legilux consolidations parsed as the current text (#140): struck text, metadata, anchors."""
import unittest
from datetime import date

from app.methodo.akoma_ntoso import LawArticle
from app.methodo.akoma_ntoso import parse_law_articles
from app.methodo.evidence import to_passage
from app.methodo.law_pipeline import consolidated_law_chunks
from app.methodo.legilux import BaseLaw
from app.methodo.legilux import ConsolidatedLaw

_WORK = """<scl:JOLUXWork><scl:JOLUXLegalResource>
<scl:jolux scl:name="uriThis">http://data.legilux.public.lu/eli/x/art_{id}/20240801</scl:jolux>
<scl:jolux scl:name="dateApplicability">2024-08-01</scl:jolux>
</scl:JOLUXLegalResource></scl:JOLUXWork>"""

CONSOLIDATION = f"""<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0/CSD13"
 xmlns:scl="http://www.scl.lu"><act><body>
<chapter id="chp_1"><num>Chapitre 1er.</num><heading>Champ d’application</heading>
<article id="art_1er">{_WORK.format(id="1er")}<num>Art. 1er.</num>
<content><p>La loi s’applique à la location<del><mod class="mod-start"/>, par un contrat écrit
</del><mod class="mod-end"/>, de logements.</p></content></article>
<article id="art_2ter"><num>Art. 2ter.</num><content><p>Texte 2ter.</p>
<ol scl:symbol="a."><li style="del"><del>abrogé</del></li><li>maintenu</li></ol></content>
</article>
<article id="art_6_20240801" style="del">{_WORK.format(id="6")}<num><del>Art. 6.</del></num>
<content><p><del>Les articles 3 à 5 ne s’appliquent pas.</del></p></content></article>
<article id="art_175-1"><num>Art. 175-1.</num><content><p>Opposition.</p></content></article>
<article id="art_1751"><num>Art. 1751.</num><content><p>Bail commun.</p></content></article>
</chapter></body></act></akomaNtoso>""".encode()


class ConsolidationParsingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.articles = {a.anchor: a for a in parse_law_articles(CONSOLIDATION)}

    def test_struck_text_and_repealed_articles_left_out(self) -> None:
        self.assertEqual("Art. 1er.\nLa loi s’applique à la location, de logements.",
                         self.articles["1"].text)
        self.assertNotIn("abrogé", self.articles["2ter"].text)
        self.assertIn("b. maintenu", self.articles["2ter"].text)  # a. was repealed
        self.assertNotIn("6", self.articles)

    def test_metadata_not_in_text(self) -> None:
        self.assertNotIn("data.legilux", self.articles["1"].text)

    def test_anchors_keep_suffixes_and_hyphens(self) -> None:
        self.assertEqual(["1", "2ter", "175-1", "1751"], list(self.articles))


CODE_CIVIL = BaseLaw(key="code-civil", eli="eli/etat/leg/loi/1804/03/21/n1",
                     title="Code civil, titre VIII", heading_filter="Du contrat de louage")
CURRENT = ConsolidatedLaw(base=CODE_CIVIL, eli="eli/etat/leg/code/civil/20261201",
                          applicable_from=date(2026, 12, 1))


class ConsolidatedLawChunksTest(unittest.TestCase):
    def test_keeps_filtered_titre_and_cites_by_law_key_and_article(self) -> None:
        articles = [LawArticle("1730", "Livre III > TITRE VIII. - Du contrat de louage", "a"),
                    LawArticle("1731", "Livre III > TITRE VIII. - Du contrat de louage", "b"),
                    LawArticle("2", "Livre Ier > TITRE Ier", "c")]
        chunks = consolidated_law_chunks(CURRENT, articles)
        self.assertEqual(["1730", "1731"], [c["metadata"]["anchor"] for c in chunks])
        chunk = chunks[1]
        passage = to_passage(chunk["page_content"], chunk["metadata"])
        self.assertEqual("consolidated_law/code-civil#1731", passage.id)
        self.assertEqual(date(2026, 12, 1), chunk["metadata"]["version_date"])
        self.assertIn("code/civil/20261201/fr/xml", chunk["metadata"]["source_url"])


if __name__ == "__main__":
    unittest.main()
