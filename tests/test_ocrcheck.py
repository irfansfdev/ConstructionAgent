from src.extract import PlanExtraction, Reading
from src.ocrcheck import numeric_tokens, ocr_support, apply_ocr_check


def make(**kw):
    values = dict(
        plot_size=Reading(),
        ground_floor_footprint=Reading(),
        total_covered_area=Reading(),
        front_cos=Reading(),
        rear_cos=Reading(),
        left_side_cos=Reading(),
        right_side_cos=Reading(),
        height=Reading(),
        storeys=Reading(),
    )
    values.update(kw)
    return PlanExtraction(**values)


def test_numeric_tokens():
    tokens = numeric_tokens("AREA 4,607 SQ FT and 29'-0\" height 1:100")
    assert 4607.0 in tokens
    assert 29.0 in tokens
    assert 100.0 in tokens


def test_ocr_support():
    text = " ".join(str(n) for n in range(1000, 1030)) + " 4607 2150"
    extraction = make(
        plot_size=Reading(value=4607, unit="sq ft", confidence="high"),
        ground_floor_footprint=Reading(value=2150, unit="sq ft", confidence="high"),
        total_covered_area=Reading(value=3690, unit="sq ft", confidence="high"),
        storeys=Reading(value=2, confidence="high"),
    )
    support = ocr_support(extraction, text)
    assert support["plot_size"] == "found"
    assert support["ground_floor_footprint"] == "found"
    assert support["total_covered_area"] == "NOT found"
    assert support["storeys"] == "n/a (small number)"
    assert support["front_cos"] is None


def test_apply_ocr_check_is_deep_and_adds_evidence():
    text = " ".join(str(n) for n in range(1000, 1030)) + " 4607 2150"
    extraction = make(
        plot_size=Reading(value=4607, unit="sq ft", confidence="high"),
        total_covered_area=Reading(value=3690, unit="sq ft", confidence="high", evidence="area schedule"),
    )
    original_confidence = extraction.total_covered_area.confidence
    checked, support = apply_ocr_check(extraction, text)
    assert support["plot_size"] == "found"
    assert checked.plot_size.confidence == "high"
    assert checked.total_covered_area.confidence == "low"
    assert "not found in the OCR text" in checked.total_covered_area.evidence
    assert extraction.total_covered_area.confidence == original_confidence


def test_sparse_ocr_does_not_change_confidence():
    extraction = make(plot_size=Reading(value=4607, unit="sq ft", confidence="high"))
    support = ocr_support(extraction, "4607")
    checked, _ = apply_ocr_check(extraction, "4607")
    assert support["plot_size"] == "no OCR text"
    assert checked.plot_size.confidence == "high"
