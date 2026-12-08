from src.regulation_check import Finding
from src.review import overall_status


def test_overall_incomplete():
    assert overall_status({"status": "incomplete", "missing": ["x"]}, [], True)[1] == "incomplete"


def test_overall_ok():
    result = {"failed": [], "checks": [], "caveats": [], "needs_manual_check": []}
    assert overall_status(result, [], True)[1] == "ok"


def test_overall_code_failure():
    result = {"failed": ["front COS"], "checks": [], "caveats": [], "needs_manual_check": []}
    assert overall_status(result, [], True)[1] == "fail"


def test_overall_ai_violation():
    result = {"failed": [], "checks": [], "caveats": [], "needs_manual_check": []}
    finding = Finding(topic="parking", status="violation", explanation="Not enough parking.")
    assert overall_status(result, [finding], True)[1] == "fail"


def test_overall_provisional():
    result = {
        "failed": [],
        "checks": [],
        "caveats": [],
        "needs_manual_check": [],
        "provisional": ["Right side open space (ft)"],
    }
    assert overall_status(result, [], True)[1] == "provisional"


def test_overall_unsupported():
    assert overall_status(None, [], False)[1] == "unsupported"
