from src.units import to_feet, to_sqft, to_sqyd


def test_feet_conversions():
    assert abs(to_feet(3, "m") - 9.84252) < 0.001
    assert to_feet(6, "in") == 0.5
    assert to_feet(10, "FT.") == 10
    assert to_feet(5, "marla") is None
    assert to_feet(None, "ft") is None


def test_area_conversions():
    assert abs(to_sqft(100, "sq m") - 1076.39) < 0.01
    assert to_sqft(1800, "sq. ft.") == 1800
    assert to_sqyd(1800, "sq ft") == 200
    assert abs(to_sqyd(167, "sq m") - 199.7) < 0.1
