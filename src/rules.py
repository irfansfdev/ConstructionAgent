"""Deterministic compliance checks from KBTPR 2002.
Numbers come from the regulation text, never from the LLM."""
import math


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
    limit = 5000
    applies = bool(upper_storeys_other_use) and parking_area_sqft > limit
    return {
        "clause": "13-3.1.2",
        "rule": "Sprinklers in covered car parking when upper storeys have other uses and parking area exceeds 5000 sq ft",
        "inputs": {"parking_area_sqft": parking_area_sqft, "upper_storeys_other_use": upper_storeys_other_use},
        "sprinklers_required_by_this_clause": applies,
        "caveat": "This checks clause 13-3.1.2 only. Other clauses in 13-3.1 may require sprinklers for other reasons.",
    }


RULE_TOOLS = [parking_required_residential, sprinklers_required_covered_parking]
