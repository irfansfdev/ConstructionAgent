"""Extract a readable England reference while preserving PDF page citations."""
import hashlib
from bisect import bisect_right
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdfium2 import PdfDocument

from src.config import REGULATIONS_FILE, REGULATIONS_PDF


def pdf_pages(source):
    with PdfDocument(source) as pdf:
        titles = {}
        for bookmark in pdf.get_toc():
            destination = bookmark.get_dest()
            if destination is not None and bookmark.level < 2:
                titles[destination.get_index()] = bookmark.get_title().strip()
        starts = sorted(titles)
        for index in range(len(pdf)):
            pos = bisect_right(starts, index)
            title = titles[starts[pos - 1]] if pos else "England Building Regulations Reference"
            page = pdf[index]
            try:
                text_page = page.get_textpage()
                try:
                    text = text_page.get_text_bounded()
                finally:
                    text_page.close()
            finally:
                page.close()
            yield index + 1, title, text.replace("\r\n", "\n").replace("\x00", "")


def clean_source():
    source, target = Path(REGULATIONS_PDF), Path(REGULATIONS_FILE)
    with source.open("rb") as stream:
        pdf_hash = hashlib.file_digest(stream, "sha256").hexdigest()[:16]
    pages = [
        f"--- Reference PDF p. {page} | {title} ---\n{text.strip()}\n\n"
        for page, title, text in pdf_pages(source)
    ]
    if not pages:
        raise RuntimeError("The England reference PDF has no pages.")
    body = "".join(pages).encode("utf-8")
    text_hash = hashlib.sha256(body).hexdigest()[:16]
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        stream.write(f"England reference fingerprints: {pdf_hash} {text_hash}\n\n".encode("ascii"))
        stream.write(body)
        temporary = Path(stream.name)
    temporary.replace(target)
    print(f"Extracted {len(pages)} PDF pages to {target}.")


if __name__ == "__main__":
    clean_source()
