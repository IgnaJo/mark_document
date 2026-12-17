from datetime import date, datetime

from mark_document.domain.dates import parse_fecha


def test_parse_spanish_date():
    assert parse_fecha("07 diciembre, 2026") == date(2026, 12, 7)
    assert parse_fecha("23 julio, 2021") == date(2021, 7, 23)


def test_parse_spanish_date_with_accents_and_de():
    assert parse_fecha("28 de septiembre de 2021") == date(2021, 9, 28)


def test_parse_spanish_date_with_period():
    assert parse_fecha("10 diciembre. 2026") == date(2026, 12, 10)


def test_parse_spanish_date_range_is_not_a_single_date():
    assert parse_fecha("30 al 03 noviembre. 2026") is None


def test_parse_iso_and_slash():
    assert parse_fecha("2026-12-07") == date(2026, 12, 7)
    assert parse_fecha("07/12/2026") == date(2026, 12, 7)


def test_parse_native_objects_and_empty():
    assert parse_fecha(datetime(2021, 7, 23, 10, 0)) == date(2021, 7, 23)
    assert parse_fecha(None) is None
    assert parse_fecha("") is None
