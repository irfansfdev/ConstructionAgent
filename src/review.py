from src.extract import FIELD_SPECS, converted_value
from src.rules import check_residential_plan


def values_from_extraction(extraction):
    """Returns (values, notes). values[key] is a converted number or None."""
    vals, notes = {}, {}
    for key, _label, kind in FIELD_SPECS:
        v, note = converted_value(getattr(extraction, key), kind)
        vals[key] = v
        notes[key] = note
    return vals, notes


def run_check(vals, provisional=None):
    """Runs the deterministic residential check, or reports which numbers are missing.
    provisional: labels of numbers that were read with low confidence (the verdict is then provisional)."""
    missing = [label for key, label, _kind in FIELD_SPECS if vals.get(key) is None]
    if missing:
        return {"status": "incomplete", "missing": missing}
    result = check_residential_plan(
        vals["plot_size"], vals["ground_floor_footprint"], vals["total_covered_area"],
        vals["front_cos"], vals["rear_cos"], vals["left_side_cos"], vals["right_side_cos"],
        vals["height"], int(vals["storeys"]))
    if provisional and "checks" in result:
        result = {**result, "provisional": list(provisional)}
    return result


def low_confidence_labels(extraction):
    """Labels of numbers that were read from the drawing with low confidence."""
    out = []
    for key, label, _kind in FIELD_SPECS:
        r = getattr(extraction, key)
        if r.value is not None and r.confidence == "low":
            out.append(label)
    return out


def overall_status(code_result, findings, is_house=True):
    """Returns (label, level). level is one of: fail, ok, provisional, incomplete, unsupported."""
    if not is_house or code_result is None:
        return "No verdict: only residential houses/bungalows can be checked right now.", "unsupported"
    violations = [f for f in (findings or []) if f.status == "violation"]
    if code_result.get("status") == "incomplete":
        if violations:
            return "NOT COMPLIANT on some items. The code checks are incomplete because numbers are missing.", "fail"
        return "INCOMPLETE: some required numbers were not found on the drawing.", "incomplete"
    if code_result.get("status") == "data_not_loaded":
        return "No verdict for the code checks: " + code_result.get("message", ""), "incomplete"
    prov = code_result.get("provisional") or []
    note = (" Some numbers were read with low confidence (" + ", ".join(prov) + "); verify them against the drawing.") if prov else ""
    if code_result["failed"] or violations:
        n = len(code_result["failed"]) + len(violations)
        return f"NOT COMPLIANT: {n} item(s) failed (pre-check)." + note, "fail"
    if prov:
        return "PROVISIONAL: no violations found on the checked items, but the result uses low-confidence numbers (" + ", ".join(prov) + "). Verify them against the drawing before relying on this.", "provisional"
    return "No violations found on the checked items (pre-check only).", "ok"
