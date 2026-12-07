from src.review import run_check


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
