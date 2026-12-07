from src.extract import Reading, converted_value


def test_convert_reading_to_feet():
    assert converted_value(Reading(value=3, unit="m"), "ft") == (9.84, "")


def test_missing_reading():
    assert converted_value(Reading(value=None), "ft")[0] is None


def test_unsupported_area_unit():
    assert converted_value(Reading(value=10, unit="marla"), "sqyd")[0] is None


def test_convert_area_reading():
    assert converted_value(Reading(value=1800, unit="sq ft"), "sqyd") == (200.0, "")


def test_convert_integer_reading():
    assert converted_value(Reading(value=3), "int") == (3, "")
