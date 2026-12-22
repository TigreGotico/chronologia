"""A southern summer named with one year is the summer that ends in that year.

Summer starts in December, so «verão de 2027» is 2026-12-01 .. 2027-03-01.
Sources: INMET/INPE, Nota Técnica "Prognóstico climático de verão" (2026),
which calls December 2025 to March 2026 «verão de 2026» (pt-BR); Perfil,
"Un verano 2027 ..." = "verano 2026-2027" (es-AR).  Only regions with a source
carry ``season_year: "end"``; en-AU keeps the start-year reading.  The other
seasons lie inside one calendar year and are unaffected.

Bounds are worked out by hand from the month blocks (summer Dec-Feb, spring
Sep-Nov in the south), never read from the parser.  Anchor 2017-06-27.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

_ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text,lang,expected", [
    ("o verão de 2027", "pt-BR", (date(2026, 12, 1), date(2027, 3, 1))),
    ("o verão de 2020", "pt-BR", (date(2019, 12, 1), date(2020, 3, 1))),
    ("el verano de 2027", "es-AR", (date(2026, 12, 1), date(2027, 3, 1))),
    ("a primavera de 2020", "pt-BR", (date(2020, 9, 1), date(2020, 12, 1))),
    ("o inverno de 2020", "pt-BR", (date(2020, 6, 1), date(2020, 9, 1))),
    ("o verão de 2027", "pt-PT", (date(2027, 6, 1), date(2027, 9, 1))),
    ("no verão", "pt-BR", (date(2017, 12, 1), date(2018, 3, 1))),
    # no source for en-AU: start-year reading kept
    ("summer 2027", "en-AU", (date(2027, 12, 1), date(2028, 3, 1))),
])
def test_southern_summer_year(text, lang, expected):
    result = extract_timespan(text, lang, _ANCHOR)
    assert result is not None, f"{lang}: {text!r} did not parse"
    span = result[0]
    assert (span.start_datetime.date(), span.end_datetime.date()) == expected


def test_schema_rejects_an_unknown_season_year_value():
    from chronologia.extract.schema import validate_config
    cfg = {"region_conventions": {"br": {"season_year": "finish"}}}
    assert validate_config(cfg, "pt") == [
        "[pt] region_conventions 'br' season_year must be 'start' or 'end'"]
