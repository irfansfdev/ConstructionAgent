from src.regulation_check import Finding, ground_findings


SOURCE = "The height of the building shall not exceed 35 ft or three storeys, whichever is less."


def test_valid_violation_quote_is_kept():
    finding = Finding(
        topic="height",
        status="violation",
        quote="shall not exceed 35 ft or three storeys",
        clause="test",
    )
    assert ground_findings([finding], SOURCE)[0].status == "violation"


def test_missing_quote_is_cannot_verify():
    finding = Finding(
        topic="height",
        status="compliant",
        quote="shall not exceed 40 ft",
        clause="test",
    )
    assert ground_findings([finding], SOURCE)[0].status == "cannot_verify"


def test_empty_quote_is_cannot_verify():
    finding = Finding(topic="height", status="violation", quote="", clause="test")
    assert ground_findings([finding], SOURCE)[0].status == "cannot_verify"


def test_existing_cannot_verify_stays_cannot_verify():
    finding = Finding(topic="height", status="cannot_verify", quote="", clause="")
    assert ground_findings([finding], SOURCE)[0].status == "cannot_verify"
