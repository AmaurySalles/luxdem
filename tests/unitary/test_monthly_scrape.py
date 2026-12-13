"""Monthly scrape report and manual PDF upload (#104)."""
import tempfile
import unittest
from pathlib import Path

import pypdfium2
import requests

from app.methodo.monthly_scrape import FileOutsideManualDirError
from app.methodo.monthly_scrape import PendingDocument
from app.methodo.monthly_scrape import UnknownDocumentError
from app.methodo.monthly_scrape import Suspicion
from app.methodo.monthly_scrape import check_documents
from app.methodo.monthly_scrape import check_pdf
from app.methodo.monthly_scrape import manual_upload_record
from app.methodo.monthly_scrape import new_onh_files

FIXTURES = Path(__file__).parent / "fixtures"


def _blank_pdf(path: Path, pages: int) -> Path:
    """A PDF of `pages` empty pages: what a scan without OCR text looks like to a parser."""
    pdf = pypdfium2.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(595, 842)
    pdf.save(path)
    return path


class CheckPdfTest(unittest.TestCase):

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def test_pdf_with_text_is_clean(self) -> None:
        self.assertEqual(check_pdf(FIXTURES / "struck_through_pages.pdf"), [])

    def test_html_error_page_saved_as_pdf_is_not_a_pdf(self) -> None:
        path = self.tmp / "avis.pdf"
        path.write_text("<html><body>Service indisponible</body></html>")
        self.assertEqual(check_pdf(path), [Suspicion.NOT_PDF])

    def test_pages_without_text_look_scanned(self) -> None:
        self.assertEqual(check_pdf(_blank_pdf(self.tmp / "scan.pdf", 3)), [Suspicion.NO_TEXT])

    def test_pdf_without_pages(self) -> None:
        self.assertEqual(check_pdf(_blank_pdf(self.tmp / "empty.pdf", 0)), [Suspicion.NO_PAGES])


AVIS = PendingDocument(url="https://wdocs-pub.chd.lu/8577_Avis.pdf", label="8577/02 - Avis")
RAPPORT = PendingDocument(url="https://wdocs-pub.chd.lu/8577_Rapport.pdf", label="8577/09")
SCAN = PendingDocument(url="https://wdocs-pub.chd.lu/8577_Scan.pdf", label="8577/10")


class CheckDocumentsTest(unittest.TestCase):

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.good = FIXTURES / "struck_through_pages.pdf"
        self.scan = _blank_pdf(self.tmp / "scan.pdf", 2)
        self.fetched: list[str] = []

    def _fetch(self, url: str) -> Path:
        self.fetched.append(url)
        if url == RAPPORT.url:
            raise requests.HTTPError("404 Client Error")
        return self.scan if url == SCAN.url else self.good

    def test_reports_failed_and_suspicious_documents(self) -> None:
        check = check_documents([AVIS, RAPPORT, SCAN], manual_files={}, fetch=self._fetch)
        self.assertEqual(check.failed, {RAPPORT.url: "404 Client Error"})
        self.assertEqual(check.suspicious, {SCAN.url: [Suspicion.NO_TEXT]})
        self.assertFalse(check.is_clean)

    def test_manual_upload_replaces_the_download(self) -> None:
        check = check_documents([AVIS, RAPPORT], manual_files={RAPPORT.url: self.good},
                                fetch=self._fetch)
        self.assertEqual(self.fetched, [AVIS.url])
        self.assertEqual(check.manual, [RAPPORT.url])
        self.assertTrue(check.is_clean)

    def test_suspicious_manual_upload_is_still_reported(self) -> None:
        check = check_documents([SCAN], manual_files={SCAN.url: self.scan}, fetch=self._fetch)
        self.assertEqual(check.suspicious, {SCAN.url: [Suspicion.NO_TEXT]})


ONH_LISTING = """
<a href="/dam-assets/fr/observatoire/Note-30.pdf">Note 30</a>
<a href="https://logement.public.lu/dam-assets/fr/observatoire/Note-31.pdf">Note 31</a>
<a href="/dam-assets/fr/observatoire/Note-31.pdf">Note 31 (again)</a>
<a href="/fr/observatoire-habitat/publications.html">Publications</a>
"""


class NewOnhFilesTest(unittest.TestCase):

    def test_lists_pdfs_whose_file_name_is_not_stored(self) -> None:
        self.assertEqual(new_onh_files(ONH_LISTING, known_file_names={"Note-30.pdf"}),
                         ["https://logement.public.lu/dam-assets/fr/observatoire/Note-31.pdf"])


class ManualUploadRecordTest(unittest.TestCase):

    def setUp(self) -> None:
        self.downloads = Path(tempfile.mkdtemp())
        self.manual_dir = self.downloads / "manual"
        self.manual_dir.mkdir()
        self.file = self.manual_dir / "8577-02.pdf"
        self.file.write_bytes(b"abc")

    def _record(self, file: Path, url: str = AVIS.url):
        return manual_upload_record(file, url, reason="404 on chd.lu", uploaded_by="Darius",
                                    known_urls={AVIS.url}, manual_dir=self.manual_dir)

    def test_records_who_why_url_and_hash(self) -> None:
        record = self._record(self.file)
        self.assertEqual((record.source_url, record.file, record.reason, record.uploaded_by),
                         (AVIS.url, "manual/8577-02.pdf", "404 on chd.lu", "Darius"))
        self.assertEqual(record.sha256,  # sha256("abc"), FIPS 180-2 test vector
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_file_must_sit_in_the_manual_dir(self) -> None:
        outside = self.downloads / "8577-02.pdf"
        outside.write_bytes(b"abc")
        with self.assertRaises(FileOutsideManualDirError):
            self._record(outside)

    def test_url_must_be_a_known_document(self) -> None:
        with self.assertRaises(UnknownDocumentError) as raised:
            self._record(self.file, url="https://wdocs-pub.chd.lu/typo.pdf")
        self.assertEqual(raised.exception.url, "https://wdocs-pub.chd.lu/typo.pdf")


if __name__ == "__main__":
    unittest.main()
