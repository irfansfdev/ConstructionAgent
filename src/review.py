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


def run_check(vals):
    """Runs the deterministic residential check, or reports which numbers are missing."""
    missing = [label for key, label, _kind in FIELD_SPECS if vals.get(key) is None]
    if missing:
        return {"status": "incomplete", "missing": missing}
    return check_residential_plan(
        vals["plot_size"], vals["ground_floor_footprint"], vals["total_covered_area"],
        vals["front_cos"], vals["rear_cos"], vals["left_side_cos"], vals["right_side_cos"],
        vals["height"], int(vals["storeys"]))
