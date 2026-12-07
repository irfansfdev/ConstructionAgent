"""Deterministic unit conversion. The AI never converts units."""
import re

_LENGTH_TO_FT = {
    "ft": 1.0, "feet": 1.0, "foot": 1.0, "'": 1.0,
    "m": 3.28084, "meter": 3.28084, "meters": 3.28084, "metre": 3.28084, "metres": 3.28084,
    "in": 1 / 12, "inch": 1 / 12, "inches": 1 / 12, '"': 1 / 12,
    "cm": 0.0328084, "mm": 0.00328084,
}
_AREA_TO_SQFT = {
    "sq ft": 1.0, "sqft": 1.0, "sft": 1.0, "ft2": 1.0, "ft²": 1.0, "square feet": 1.0, "square foot": 1.0,
    "sq m": 10.7639, "sqm": 10.7639, "m2": 10.7639, "m²": 10.7639,
    "square meters": 10.7639, "square metres": 10.7639,
    "sq yd": 9.0, "sq yds": 9.0, "sqyd": 9.0, "sqyds": 9.0, "yd2": 9.0, "yd²": 9.0,
    "sq yards": 9.0, "square yards": 9.0, "square yard": 9.0,
}


def _norm_unit(unit):
    if unit is None:
        return ""
    u = unit.strip().lower().replace(".", "")
    return re.sub(r"\s+", " ", u)


def to_feet(value, unit):
    f = _LENGTH_TO_FT.get(_norm_unit(unit))
    return None if (value is None or f is None) else value * f


def to_sqft(value, unit):
    f = _AREA_TO_SQFT.get(_norm_unit(unit))
    return None if (value is None or f is None) else value * f


def to_sqyd(value, unit):
    v = to_sqft(value, unit)
    return None if v is None else v / 9
