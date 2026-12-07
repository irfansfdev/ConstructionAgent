"""Deterministic compliance checks from KBTPR 2002 (web copy, updated 2014).
Numbers come from the regulation text, never from the LLM."""
import math

SOURCE_NOTE = ("Source: KBTPR 2002 web copy (updated 2014). Recent amendments are not included; "
               "verify against the official current regulations.")
CLAUSE_25_9_NOTE = "Another provision of KBTPR chapter 25 (clause 25-9, whose text is not loaded here) may override this standard; verify with the official regulations."

RESIDENTIAL_BULK = [
    {"min": 0, "max": 59, "footprint_pct": 85, "far": 2.0, "far_text": "1:2", "front_ft": 0, "side_ft": 0,
     "side_rule": "none", "rear": {"kind": "area", "min_sqft": 15, "min_width_ft": 3},
     "rear_text": "15 sq ft (4.5 sq m) with min width 3 ft (0.9 m)",
     "verify": "Source text lists rear COS as 15 sq ft and 4.5 sq m; the two values do not match each other."},
    {"min": 60, "max": 119, "footprint_pct": 85, "far": 2.0, "far_text": "1:2", "front_ft": 3, "side_ft": 0,
     "side_rule": "none", "rear": {"kind": "courtyard", "min_ft": [5, 5]},
     "rear_text": "Courtyard 5 ft x 5 ft (1.5 m x 1.5 m)"},
    {"min": 120, "max": 199, "footprint_pct": 75, "far": 2.0, "far_text": "1:2", "front_ft": 3, "side_ft": 0,
     "side_rule": "none", "rear": {"kind": "depth", "min_ft": 3}, "rear_text": "3 ft (0.9 m)"},
    {"min": 200, "max": 299, "footprint_pct": 65, "far": 2.0, "far_text": "1:2", "front_ft": 5, "side_ft": 5,
     "side_rule": "one_side", "rear": {"kind": "depth", "min_ft": 7}, "rear_text": "7 ft (2.13 m)"},
    {"min": 300, "max": 399, "footprint_pct": 65, "far": 1.8, "far_text": "1:1.8", "front_ft": 5, "side_ft": 5,
     "side_rule": "one_side", "rear": {"kind": "depth", "min_ft": 7}, "rear_text": "7 ft (2.13 m)"},
    {"min": 400, "max": 499, "footprint_pct": 55, "far": 1.5, "far_text": "1:1.5", "front_ft": 7.5, "side_ft": 5,
     "side_rule": "both", "rear": {"kind": "depth", "min_ft": 7}, "rear_text": "7 ft (2.13 m)",
     "verify": "Source lists side COS as 5 ft without 'on one side'; interpreted as both sides."},
    {"min": 500, "max": 999, "footprint_pct": 50, "far": 1.0, "far_text": "1:1", "front_ft": 10, "side_ft": 7,
     "side_rule": "both", "rear": {"kind": "depth", "min_ft": 7.5}, "rear_text": "7.5 (2.25 m)",
     "verify": "Source gives rear COS as '7.5 (2.25m)' without a unit; ft assumed (2.25 m = 7.4 ft)."},
    {"min": 1000, "max": 1499, "footprint_pct": 45, "far": 1.0, "far_text": "1:1", "front_ft": 15, "side_ft": 7,
     "side_rule": "both", "rear": {"kind": "depth", "min_ft": 10}, "rear_text": "10 ft (3 m)"},
    {"min": 1500, "max": None, "footprint_pct": 40, "far": 1.0, "far_text": "1:1", "front_ft": 15, "side_ft": 7,
     "side_rule": "both", "rear": {"kind": "depth", "min_ft": 10}, "rear_text": "10 ft (3 m)"},
]

FAR_NOTE = ("FAR is the total floor area of a building divided by the area of the plot (KBTPR 2.56). "
            "The table notation '1:N' is interpreted as plot : floor area, i.e. total covered area up to N times "
            "the plot area. Where original allotment conditions or previous rules give a higher FAR, the higher "
            "FAR applies (note under 25-2.1).")


def _find_residential_row(plot_size_sq_yards):
    for row in RESIDENTIAL_BULK:
        if plot_size_sq_yards >= row["min"] and (row["max"] is None or plot_size_sq_yards <= row["max"]):
            return row
    return None


def parking_required_residential(residential_floor_area_sqft: float) -> dict:
    """Minimum motor-vehicle parking spaces for the RESIDENTIAL floor area of an apartment building,
    residential building or residential-cum-commercial building (KBTPR clause 24-4.1.11:
    one space for every 1200 sq ft of floor area of only residential use).
    Commercial floor area is NOT covered by this tool.

    Args:
        residential_floor_area_sqft (float): Floor area of residential use only, in square feet.
    """
    if residential_floor_area_sqft < 0:
        return {"error": "floor area cannot be negative"}
    ratio = residential_floor_area_sqft / 1200
    return {
        "clause": "24-4.1.11",
        "rule": "1 motor vehicle parking space for every 1200 sq ft of residential floor area",
        "inputs": {"residential_floor_area_sqft": residential_floor_area_sqft},
        "exact_ratio": round(ratio, 3),
        "spaces_if_fractions_ignored": math.floor(ratio),
        "spaces_if_rounded_up": math.ceil(ratio),
        "caveat": ("The text of 24-4.1.11 does not say how fractions are treated. Search the knowledge "
                   "base for the rounding/fraction rule in chapter 24 before giving a final number. "
                   "Commercial floor area follows other parking rules."),
    }


def sprinklers_required_covered_parking(parking_area_sqft: float, upper_storeys_other_use: bool) -> dict:
    """Check KBTPR clause 13-3.1.2: automatic sprinklers in covered car parking areas of buildings whose
    upper storeys are designed for other uses, when the parking area exceeds 5000 sq ft (464.6 sq m).

    Args:
        parking_area_sqft (float): Covered car parking area in square feet.
        upper_storeys_other_use (bool): True if the upper storeys are designed for other uses.
    """
    applies = bool(upper_storeys_other_use) and parking_area_sqft > 5000
    return {
        "clause": "13-3.1.2",
        "rule": "Sprinklers in covered car parking when upper storeys have other uses and parking area exceeds 5000 sq ft",
        "inputs": {"parking_area_sqft": parking_area_sqft, "upper_storeys_other_use": upper_storeys_other_use},
        "sprinklers_required_by_this_clause": applies,
        "caveat": "This checks clause 13-3.1.2 only. Other clauses in 13-3.1 may require sprinklers for other reasons.",
    }


def residential_bulk_standards(plot_size_sq_yards: float) -> dict:
    """Residential house/bungalow bulk standards from KBTPR clause 25-2.1 for a plot size in square yards:
    footprint (ground coverage) %, FAR, and minimum COS (compulsory open space) at front, sides and rear.

    Args:
        plot_size_sq_yards (float): Plot size in square yards.
    """
    if plot_size_sq_yards <= 0:
        return {"error": "plot size must be positive"}
    row = _find_residential_row(plot_size_sq_yards)
    if row is None:
        return {"status": "data_not_loaded", "clause": "25-2.1", "plot_size_sq_yards": plot_size_sq_yards,
                "message": "This plot size falls between two rows of the table (the table lists whole numbers of sq yards). Do not guess.",
                "caveats": [SOURCE_NOTE]}
    caveats = [CLAUSE_25_9_NOTE, FAR_NOTE, SOURCE_NOTE] + ([row["verify"]] if "verify" in row else [])
    return {"clause": "25-2.1", "plot_size_sq_yards": plot_size_sq_yards,
            "footprint_pct": row["footprint_pct"], "far": row["far_text"], "cos_front_ft": row["front_ft"],
            "cos_sides": {"min_ft": row["side_ft"], "rule": row["side_rule"]},
            "cos_rear": row["rear_text"], "caveats": caveats}


def check_residential_plan(plot_size_sq_yards: float, ground_floor_footprint_sqft: float,
                           total_covered_area_sqft: float, front_cos_ft: float, rear_cos_ft: float,
                           left_side_cos_ft: float, right_side_cos_ft: float,
                           height_ft: float, storeys: int) -> dict:
    """Check a residential house/bungalow design against KBTPR clauses 25-2.1 (footprint, FAR, COS) and
    25-2.2.2 (height and storeys). Returns pass/fail for every check with the limit and the proposed value.
    One square yard is 9 square feet.

    Args:
        plot_size_sq_yards (float): Plot size in square yards.
        ground_floor_footprint_sqft (float): Ground floor covered area in square feet.
        total_covered_area_sqft (float): Total covered area of all floors in square feet.
        front_cos_ft (float): Open space left at the front, in feet.
        rear_cos_ft (float): Open space left at the rear, in feet.
        left_side_cos_ft (float): Open space on the left side, in feet.
        right_side_cos_ft (float): Open space on the right side, in feet.
        height_ft (float): Height from plinth level (excluding parapet, tank, lift machine room, stair tower), in feet.
        storeys (int): Number of storeys.
    """
    row = _find_residential_row(plot_size_sq_yards) if plot_size_sq_yards > 0 else None
    if row is None:
        return {"status": "data_not_loaded", "clause": "25-2.1", "plot_size_sq_yards": plot_size_sq_yards,
                "message": "No table row for this plot size. Do not guess.", "caveats": [SOURCE_NOTE]}
    plot_sqft = plot_size_sq_yards * 9
    checks = []

    def add(name, ok, limit, actual, clause):
        checks.append({"check": name, "result": ("PASS" if ok else "FAIL") if ok is not None else "MANUAL_CHECK",
                       "limit": limit, "proposed": actual, "clause": clause})

    max_fp = plot_sqft * row["footprint_pct"] / 100
    add("ground coverage (footprint)", ground_floor_footprint_sqft <= max_fp,
        f"{row['footprint_pct']}% of plot = {round(max_fp, 1)} sq ft", ground_floor_footprint_sqft, "25-2.1")
    max_far = plot_sqft * row["far"]
    add("FAR (total covered area)", total_covered_area_sqft <= max_far,
        f"FAR {row['far_text']} = {round(max_far, 1)} sq ft", total_covered_area_sqft, "25-2.1")
    add("front COS", front_cos_ft >= row["front_ft"], f"min {row['front_ft']} ft", front_cos_ft, "25-2.1")
    if row["side_rule"] == "none":
        add("side COS", True, "none required", [left_side_cos_ft, right_side_cos_ft], "25-2.1")
    elif row["side_rule"] == "one_side":
        add("side COS", max(left_side_cos_ft, right_side_cos_ft) >= row["side_ft"],
            f"min {row['side_ft']} ft on one side", [left_side_cos_ft, right_side_cos_ft], "25-2.1")
    else:
        add("side COS", min(left_side_cos_ft, right_side_cos_ft) >= row["side_ft"],
            f"min {row['side_ft']} ft on each side", [left_side_cos_ft, right_side_cos_ft], "25-2.1")
    if row["rear"]["kind"] == "depth":
        add("rear COS", rear_cos_ft >= row["rear"]["min_ft"], f"min {row['rear']['min_ft']} ft", rear_cos_ft, "25-2.1")
    else:
        add("rear COS", None, row["rear_text"], rear_cos_ft, "25-2.1")
    h = check_residential_height(plot_size_sq_yards, height_ft, storeys)
    add("height", h["height_ok"], f"max {h['max_height_ft']} ft", height_ft, "25-2.2.2")
    add("storeys", h["storeys_ok"], f"max {h['max_storeys']} storeys", storeys, "25-2.2.2")

    failed = [c["check"] for c in checks if c["result"] == "FAIL"]
    manual = [c["check"] for c in checks if c["result"] == "MANUAL_CHECK"]
    caveats = [CLAUSE_25_9_NOTE, FAR_NOTE, SOURCE_NOTE] + ([row["verify"]] if "verify" in row else [])
    return {"plot_size_sq_yards": plot_size_sq_yards, "plot_area_sqft": plot_sqft, "checks": checks,
            "failed": failed, "needs_manual_check": manual, "compliant_on_checked_items": not failed,
            "caveats": caveats}


def check_residential_height(plot_size_sq_yards: float, proposed_height_ft: float, proposed_storeys: int) -> dict:
    """Check house/bungalow height against KBTPR clause 25-2.2.2: height from plinth level (excluding parapet,
    overhead tank, lift machine room, staircase tower and barsati) must not exceed 35 ft (10.66 m) or three
    storeys, whichever is less. For category H plots (4000 sq yd and above): 72 ft or 6 storeys, whichever is less.

    Args:
        plot_size_sq_yards (float): Plot size in square yards.
        proposed_height_ft (float): Proposed height in feet, measured as described above.
        proposed_storeys (int): Proposed number of storeys.
    """
    if plot_size_sq_yards >= 4000:
        max_ft, max_storeys, category = 72, 6, "H (plots of 4000 sq yd and above)"
    else:
        max_ft, max_storeys, category = 35, 3, "standard houses/bungalows"
    ok_h, ok_s = proposed_height_ft <= max_ft, proposed_storeys <= max_storeys
    return {
        "clause": "25-2.2.2",
        "category": category,
        "max_height_ft": max_ft, "max_storeys": max_storeys,
        "inputs": {"plot_size_sq_yards": plot_size_sq_yards, "proposed_height_ft": proposed_height_ft,
                   "proposed_storeys": proposed_storeys},
        "height_ok": ok_h, "storeys_ok": ok_s, "compliant": ok_h and ok_s,
        "caveats": [CLAUSE_25_9_NOTE, SOURCE_NOTE],
    }


def mausoleum_height_check(distance_from_mausoleum_miles: float, top_elevation_ft_msl: float) -> dict:
    """Check KBTPR clause 25-1.10.2: within 3/4 mile (1.2 km) radius of Quaid-e-Azam's Mausoleum the height of
    the building shall not be above the podium level of 91 ft (27.72 m) MSL (mean sea level).
    The limit is an elevation above mean sea level, not a height above ground.

    Args:
        distance_from_mausoleum_miles (float): Distance of the site from the Mausoleum in miles.
        top_elevation_ft_msl (float): Elevation of the top of the building above mean sea level, in feet.
    """
    inside = distance_from_mausoleum_miles <= 0.75
    return {
        "clause": "25-1.10.2",
        "inside_restricted_radius": inside,
        "limit_ft_msl": 91,
        "compliant": (top_elevation_ft_msl <= 91) if inside else None,
        "note": "Not applicable outside the 3/4 mile radius." if not inside else "Applies: the limit is an elevation (MSL).",
        "caveats": ["Clause 25-1.10.1 also requires Civil Aviation Authority and PAF height restrictions to be considered.",
                    SOURCE_NOTE],
    }


def plan_report_markdown(result: dict) -> str:
    """Deterministic markdown report for a check_residential_plan() result. No AI involved."""
    if result.get("status") == "data_not_loaded":
        return "**Data not available:** " + result.get("message", "") + "\n"
    icon = {"PASS": "PASS", "FAIL": "FAIL", "MANUAL_CHECK": "MANUAL CHECK"}
    lines = ["| Check | Limit | Proposed | Result | Clause |", "|---|---|---|---|---|"]
    for c in result["checks"]:
        lines.append(f"| {c['check']} | {c['limit']} | {c['proposed']} | {icon[c['result']]} | {c['clause']} |")
    lines.append("")
    if result["failed"]:
        lines.append("**Failed checks:** " + ", ".join(result["failed"]))
    else:
        lines.append("**All checked items pass.**")
    if result["needs_manual_check"]:
        lines.append("**Needs manual verification:** " + ", ".join(result["needs_manual_check"]))
    lines.append("")
    lines.append("**Caveats:**")
    for cv in result["caveats"]:
        lines.append(f"- {cv}")
    return "\n".join(lines) + "\n"


RULE_TOOLS = [parking_required_residential, sprinklers_required_covered_parking,
              residential_bulk_standards, check_residential_height, mausoleum_height_check,
              check_residential_plan]
