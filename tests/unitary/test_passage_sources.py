"""Where a cited passage comes from (#108): the official document a reader can open."""
import unittest

from app.methodo.passage_sources import COALITION_TITLE
from app.methodo.passage_sources import ONH_PUBLICATIONS_URL
from app.methodo.passage_sources import source_document

DEPOT = {"doc_type": "dossier", "number": "8535", "title": "Projet de loi relatif au bail",
         "source_url": "https://wdocs-pub.chd.lu/docs/Dossiers_parlementaires/8535/Depot.pdf"}
AVIS = {"doc_type": "avis", "doc_ref": "8073-02", "number": "8073",
        "label": "8073/02 - Avis du Conseil d'Etat (25.10.2022)",
        "source_url": "https://wdocs-pub.chd.lu/docs/Dossiers_parlementaires/8073/Avis.pdf"}
LAW = {"doc_type": "law", "number": "8197", "eli": "eli/etat/leg/loi/2023/07/20/a448/jo",
       "title": "Loi du 20 juillet 2023",
       "source_url": "https://legilux.public.lu/filestore/eli/x.xml"}
ONH = {"doc_type": "onh", "source_url": "onh/rapport-analyse-23.pdf",
       "title": "rapport analyse 23"}
COALITION = {"doc_type": "coalition", "title": "Accord de coalition 2023-2028"}


class SourceDocumentTest(unittest.TestCase):
    def test_depot_links_its_chd_pdf(self) -> None:
        source = source_document("dossier/8535", DEPOT)
        self.assertEqual(DEPOT["source_url"], source.url)
        self.assertEqual("Dossier 8535, document de dépôt : Projet de loi relatif au bail",
                         source.title)

    def test_chd_document_is_named_by_its_label(self) -> None:
        source = source_document("avis/8073-02", AVIS)
        self.assertEqual("8073/02 - Avis du Conseil d'Etat (25.10.2022)", source.title)
        self.assertEqual(AVIS["source_url"], source.url)

    def test_published_law_links_its_legilux_page_not_the_xml(self) -> None:
        source = source_document("law/8197", LAW)
        self.assertEqual("https://legilux.public.lu/eli/etat/leg/loi/2023/07/20/a448/jo",
                         source.url)
        self.assertEqual("Loi du 20 juillet 2023", source.title)

    def test_onh_report_links_the_publications_page(self) -> None:
        # ONH PDFs were ingested from disk: no original URL is stored
        source = source_document("onh/rapport-analyse-23.pdf", ONH,
                                 onh_titles={"onh/rapport-analyse-23.pdf": "Rapport 23"})
        self.assertEqual(ONH_PUBLICATIONS_URL, source.url)
        self.assertEqual("Observatoire de l'habitat : Rapport 23", source.title)

    def test_coalition_links_the_configured_url(self) -> None:
        source = source_document("coalition", COALITION, coalition_url="https://gov.lu/a.pdf")
        self.assertEqual(COALITION_TITLE, source.title)
        self.assertEqual("https://gov.lu/a.pdf", source.url)

    def test_unknown_document_keeps_its_key(self) -> None:
        source = source_document("dossier/0000", None)
        self.assertEqual("dossier/0000", source.title)
        self.assertIsNone(source.url)


if __name__ == "__main__":
    unittest.main()
