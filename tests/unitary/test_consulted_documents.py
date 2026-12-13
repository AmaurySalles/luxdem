"""Documents consulted, stated in no-evidence answers (#138)."""
import unittest

from app.methodo.consulted_documents import consulted_documents

METADATAS = [
    {"doc_type": "dossier", "number": "8000", "deposit_date": "2022-04-29"},
    {"doc_type": "dossier", "number": "8000", "deposit_date": "2022-04-29"},  # same doc
    {"doc_type": "dossier", "number": "8913", "deposit_date": "2026-11-03"},
    {"doc_type": "law", "number": "8197", "publication_date": "2023-07-25"},
    {"doc_type": "avis", "number": "8073", "doc_ref": "8073-02"},
    {"doc_type": "coalition"},
]


class ConsultedDocumentsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.scope = consulted_documents(METADATAS)

    def test_counts_documents_with_number_and_date_ranges(self) -> None:
        text = self.scope.describe()
        self.assertIn("2 dossiers de la Chambre (n° 8000 à 8913, déposés du 29/04/2022 au "
                      "03/11/2026)", text)
        self.assertIn("1 loi publiée", text)
        self.assertIn("1 avis", text)

    def test_names_absent_sources(self) -> None:
        text = self.scope.describe()
        self.assertIn("questions parlementaires", text)
        self.assertIn("débats", text)
        # a doc type with no chunk yet is absent too
        self.assertIn("rapports de commission", text.split("Pas encore consultés")[1])
        self.assertNotIn("avis", text.split("Pas encore consultés")[1])


if __name__ == "__main__":
    unittest.main()
