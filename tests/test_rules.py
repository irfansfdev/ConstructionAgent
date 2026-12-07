from src.rules import (
    check_residential_plan,
    check_residential_height,
    mausoleum_height_check,
    parking_required_residential,
    residential_bulk_standards,
    sprinklers_required_covered_parking,
)


def test_parking_required_for_2400_sqft():
    result = parking_required_residential(2400)
    assert result["exact_ratio"] == 2.0
    assert result["spaces_if_fractions_ignored"] == 2
    assert result["spaces_if_rounded_up"] == 2


def test_parking_fraction_is_reported_both_ways():
    result = parking_required_residential(2500)
    assert result["spaces_if_fractions_ignored"] == 2
    assert result["spaces_if_rounded_up"] == 3


def test_negative_parking_area_returns_error():
    result = parking_required_residential(-1)
    assert isinstance(result, dict)
    assert "error" in result


def test_sprinklers_required_above_limit_with_other_uses():
    result = sprinklers_required_covered_parking(6000, True)
    assert result["sprinklers_required_by_this_clause"] is True


def test_sprinklers_not_required_at_limit():
    result = sprinklers_required_covered_parking(5000, True)
    assert result["sprinklers_required_by_this_clause"] is False


def test_sprinklers_not_required_without_other_uses():
    result = sprinklers_required_covered_parking(6000, False)
    assert result["sprinklers_required_by_this_clause"] is False


def test_residential_bulk_standards_for_loaded_plot_sizes():
    assert residential_bulk_standards(30)["footprint_pct"] == 85
    assert residential_bulk_standards(100)["footprint_pct"] == 85
    assert residential_bulk_standards(100)["cos_front_ft"] == 3
    assert residential_bulk_standards(150)["footprint_pct"] == 75
    result_250 = residential_bulk_standards(250)
    assert result_250["footprint_pct"] == 65
    assert result_250["cos_sides"]["rule"] == "one_side"
    assert residential_bulk_standards(350)["far"] == "1:1.8"
    result_450 = residential_bulk_standards(450)
    assert result_450["footprint_pct"] == 55
    assert result_450["cos_sides"]["rule"] == "both"
    assert residential_bulk_standards(500)["footprint_pct"] == 50
    assert residential_bulk_standards(1200)["footprint_pct"] == 45
    assert residential_bulk_standards(2000)["footprint_pct"] == 40


def test_residential_bulk_standards_for_unloaded_plot_sizes():
    assert residential_bulk_standards(59.5)["status"] == "data_not_loaded"


def test_residential_height_limits():
    assert check_residential_height(200, 35, 3)["compliant"] is True
    assert check_residential_height(200, 36, 3)["compliant"] is False
    assert check_residential_height(200, 30, 4)["compliant"] is False
    assert check_residential_height(4000, 70, 6)["compliant"] is True


def test_mausoleum_height_limits():
    assert mausoleum_height_check(0.5, 80)["compliant"] is True
    assert mausoleum_height_check(0.5, 100)["compliant"] is False
    assert mausoleum_height_check(2, 100)["compliant"] is None


def test_residential_plan_compliant_values():
    result = check_residential_plan(200, 1100, 3400, 5, 7, 5, 0, 35, 3)

    assert result["checks"][0]["result"] == "PASS"
    assert result["checks"][1]["result"] == "PASS"
    assert result["checks"][3]["result"] == "PASS"
    assert result["failed"] == []


def test_residential_plan_fails_front_cos():
    result = check_residential_plan(200, 1100, 3400, 3, 7, 5, 0, 35, 3)

    assert "front COS" in result["failed"]


def test_residential_plan_fails_ground_coverage():
    result = check_residential_plan(200, 1300, 3400, 5, 7, 5, 0, 35, 3)

    assert "ground coverage (footprint)" in result["failed"]


def test_residential_plan_fails_height_and_storeys():
    result = check_residential_plan(200, 1100, 3400, 5, 7, 5, 0, 38, 4)

    assert "height" in result["failed"]
    assert "storeys" in result["failed"]


def test_residential_plan_for_unloaded_plot_size():
    assert check_residential_plan(59.5, 500, 1000, 3, 3, 2, 2, 20, 2)["status"] == "data_not_loaded"
