from src.rules import parking_required_residential, sprinklers_required_covered_parking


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
