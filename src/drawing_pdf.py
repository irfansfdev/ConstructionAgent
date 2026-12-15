"""Copy selected PDF pages for native review without rasterizing the drawing."""
from dataclasses import dataclass
from io import BytesIO
from threading import Lock

from pypdfium2 import PdfDocument


# PDFium objects must only be used from one thread at a time.
_pdfium_lock = Lock()


@dataclass(frozen=True)
class SelectedPdf:
    name: str
    content: bytes
    pages: tuple[int, ...]
    total_pages: int

    def getvalue(self):
        return self.content


def pdf_page_count(content):
    with _pdfium_lock, PdfDocument(content) as document:
        return len(document)


def select_pdf_pages(name, content, pages):
    """Copy the chosen one-based page numbers in source order."""
    pages = tuple(sorted(set(pages)))
    if not pages:
        raise ValueError("Select at least one page.")
    with _pdfium_lock, PdfDocument(content) as source:
        total_pages = len(source)
        if pages[0] < 1 or pages[-1] > total_pages:
            raise ValueError("Page selection is outside the source PDF.")
        if len(pages) == total_pages:
            return SelectedPdf(name, content, pages, total_pages)
        with PdfDocument.new() as selected:
            selected.import_pages(source, pages=[page - 1 for page in pages])
            output = BytesIO()
            selected.save(output)
    return SelectedPdf(name, output.getvalue(), pages, total_pages)
