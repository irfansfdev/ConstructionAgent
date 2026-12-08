import types

from src.extract import FIELD_SPECS, Reading
from src.review import low_confidence_labels, run_check


def test_run_check_incomplete():
    assert run_check({})["status"] == "incomplete"


def test_run_check_passing_residential_values():
    vals = {
        "plot_size": 200,
        "ground_floor_footprint": 1100,
        "total_covered_area": 3400,
        "front_cos": 5,
        "rear_cos": 7,
        "left_side_cos": 5,
        "right_side_cos": 0,
        "height": 35,
        "storeys": 3,
    }
    assert run_check(vals)["failed"] == []


def test_run_check_front_setback_failure():
    vals = {
        "plot_size": 200,
        "ground_floor_footprint": 1100,
        "total_covered_area": 3400,
        "front_cos": 4,
        "rear_cos": 7,
        "left_side_cos": 5,
        "right_side_cos": 0,
        "height": 35,
        "storeys": 3,
    }
    assert "front COS" in run_check(vals)["failed"]


def test_run_check_provisional():
    vals = {
        "plot_size": 200,
        "ground_floor_footprint": 1100,
        "total_covered_area": 3400,
        "front_cos": 5,
        "rear_cos": 7,
        "left_side_cos": 5,
        "right_side_cos": 0,
        "height": 35,
        "storeys": 3,
    }
    assert run_check(vals, provisional=["Right side open space (ft)"])["provisional"] == ["Right side open space (ft)"]


def test_run_check_not_provisional_without_label():
    vals = {
        "plot_size": 200,
        "ground_floor_footprint": 1100,
        "total_covered_area": 3400,
        "front_cos": 5,
        "rear_cos": 7,
        "left_side_cos": 5,
        "right_side_cos": 0,
        "height": 35,
        "storeys": 3,
    }
    assert "provisional" not in run_check(vals)


def test_low_confidence_labels_only_include_read_values():
    readings = {}
    for index, (key, _label, _kind) in enumerate(FIELD_SPECS):
        confidence = "low" if index % 2 == 0 else "high"
        readings[key] = Reading(
            value=None if index == 1 else float(index + 1),
            confidence=confidence,
        )
    extraction = types.SimpleNamespace(**readings)
    labels = low_confidence_labels(extraction)
    assert "Plot size (sq yards)" in labels
    assert "Ground floor covered area (sq ft)" not in labels
