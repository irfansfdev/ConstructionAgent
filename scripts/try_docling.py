"""Usage:
  python -m scripts.try_docling path\to\file.pdf          # parse and show a preview
  python -m scripts.try_docling path\to\file.pdf --save   # also save data/processed/<name>.md
"""
import pathlib
import sys
import time

from src.docparse import parse_document

if len(sys.argv) < 2:
    print(__doc__)
    sys.exit(1)

src = pathlib.Path(sys.argv[1])
t0 = time.time()
parsed, err = parse_document(src.read_bytes(), src.name)
if err:
    print("ERROR:", err)
    sys.exit(1)
print(f"Parsed in {time.time() - t0:.0f}s | pages={parsed.page_count} | tables={parsed.table_count} | "
      f"ocr={parsed.ocr_engine} | characters={len(parsed.markdown)}")
print("----- preview (first 1500 characters) -----")
print(parsed.markdown[:1500])
if "--save" in sys.argv:
    out = pathlib.Path("data/processed") / (src.stem + ".md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(parsed.markdown, encoding="utf-8")
    print("Saved:", out)
