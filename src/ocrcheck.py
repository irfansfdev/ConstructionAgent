"""Cross-checks numbers read by the AI against the text found by OCR. Supporting evidence only."""
import re

from src.extract import FIELD_SPECS

MIN_TOKENS = 20
MIN_VALUE = 50


def numeric_tokens(text):
    out = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text or ""):
        s = m.group(0).replace(",", "")
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out


def ocr_support(extraction, doc_text):
    """Returns {field_key: None | 'found' | 'NOT found' | 'n/a (small number)' | 'no OCR text'}."""
    toks = numeric_tokens(doc_text)
    enough = len(toks) >= MIN_TOKENS
    tokset = {round(t, 2) for t in toks}
    out = {}
    for key, _label, _kind in FIELD_SPECS:
        r = getattr(extraction, key)
        if r.value is None:
            out[key] = None
        elif not enough:
            out[key] = "no OCR text"
        elif r.value < MIN_VALUE:
            out[key] = "n/a (small number)"
        else:
            out[key] = "found" if round(float(r.value), 2) in tokset else "NOT found"
    return out


def apply_ocr_check(extraction, doc_text):
    """Returns (copy_of_extraction, support). A number that is NOT found in the OCR text gets confidence 'low'."""
    support = ocr_support(extraction, doc_text)
    ex = extraction.model_copy(deep=True)
    for key, _label, _kind in FIELD_SPECS:
        if support.get(key) == "NOT found":
            r = getattr(ex, key)
            r.confidence = "low"
            r.evidence = (r.evidence + " [value not found in the OCR text]").strip()
    return ex, support
