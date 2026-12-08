"""Docling standard PDF pipeline + OCR. Parses a PDF or an image into Markdown text."""
import io
import os
import shutil
import tempfile
from dataclasses import dataclass
from typing import Optional, Tuple

from PIL import Image as PILImage
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    EasyOcrOptions,
    PdfPipelineOptions,
    RapidOcrOptions,
    TableFormerMode,
    TableStructureOptions,
)
from docling.document_converter import DocumentConverter, PdfFormatOption

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass
class ParsedDoc:
    markdown: str
    page_count: int
    table_count: int
    ocr_engine: str


_converters = {}


def _engine() -> str:
    return os.getenv("OCR_ENGINE", "easyocr").strip().lower()


def _converter(force_full_page_ocr: bool) -> DocumentConverter:
    engine = _engine()
    key = (engine, force_full_page_ocr)
    if key not in _converters:
        opts = PdfPipelineOptions(do_ocr=True, do_table_structure=True)
        opts.table_structure_options = TableStructureOptions(do_cell_matching=True, mode=TableFormerMode.ACCURATE)
        opts.images_scale = 2.0
        if engine == "rapidocr":
            ocr = RapidOcrOptions()
        else:
            ocr = EasyOcrOptions()
            ocr.lang = ["en"]
        try:
            ocr.force_full_page_ocr = force_full_page_ocr
        except Exception:
            pass
        opts.ocr_options = ocr
        _converters[key] = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    return _converters[key]


def parse_document(file_bytes: bytes, filename: str) -> Tuple[Optional[ParsedDoc], Optional[str]]:
    """Returns (ParsedDoc, None) or (None, error_message)."""
    ext = os.path.splitext(filename)[1].lower()
    is_image = ext in IMAGE_EXTS
    tmpdir = tempfile.mkdtemp()
    try:
        pdf_path = os.path.join(tmpdir, "input.pdf")
        if is_image:
            PILImage.open(io.BytesIO(file_bytes)).convert("RGB").save(pdf_path, "PDF", resolution=150.0)
        else:
            with open(pdf_path, "wb") as f:
                f.write(file_bytes)
        result = _converter(is_image).convert(pdf_path)
        doc = result.document
        md = doc.export_to_markdown()
        try:
            pages = len(doc.pages)
        except Exception:
            pages = 0
        try:
            tables = len(doc.tables)
        except Exception:
            tables = 0
        return ParsedDoc(markdown=md, page_count=pages, table_count=tables, ocr_engine=_engine()), None
    except Exception as e:
        return None, f"Docling could not parse the file: {str(e)[:200]}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
