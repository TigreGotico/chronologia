"""A region subtag may place a language's seasons in the southern hemisphere.

``hemisphere`` is a property of the country, not of the language: the bare
``pt``, ``es`` and ``en`` locales read the northern meteorological blocks, and
the southern regions flip them (``docs/edtf.md`` and
``docs/sun-moon-and-seasons.md`` define the blocks): southern summer is
December to February, autumn March to May, winter June to August and spring
September to November.  Colombia, Ecuador and Venezuela lie on or near the
equator and keep the language default.

Anchor: 2017-06-27.  A bare season word reads the occurrence that contains the
anchor, and otherwise the occurrence that starts in the anchor's calendar year.
In the south 2017-06-27 is inside winter (2017-06-01 .. 2017-09-01), so
"summer" is the one that starts 2017-12-01 and ends 2018-03-01, "spring" starts
2017-09-01 and ends 2017-12-01, and "autumn" starts 2017-03-01 and ends
2017-06-01.  In the north the same anchor is inside summer
(2017-06-01 .. 2017-09-01).  Every bound is worked out from those month blocks,
never read back from the parser.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

_ANCHOR = datetime(2017, 6, 27, 13, 4)

_S_SUMMER = (date(2017, 12, 1), date(2018, 3, 1))
_S_SPRING = (date(2017, 9, 1), date(2017, 12, 1))
_S_AUTUMN = (date(2017, 3, 1), date(2017, 6, 1))
_S_WINTER = (date(2017, 6, 1), date(2017, 9, 1))
_N_SUMMER = (date(2017, 6, 1), date(2017, 9, 1))
_N_SPRING = (date(2017, 3, 1), date(2017, 6, 1))
_N_WINTER = (date(2017, 12, 1), date(2018, 3, 1))


@pytest.mark.parametrize("text,lang,expected", [
    ("no verão", "pt-BR", _S_SUMMER),
    ("na primavera", "pt-BR", _S_SPRING),
    ("no outono", "pt-BR", _S_AUTUMN),
    ("no inverno", "pt-BR", _S_WINTER),
    ("en verano", "es-AR", _S_SUMMER),
    ("en verano", "es-CL", _S_SUMMER),
    ("en verano", "es-UY", _S_SUMMER),
    ("en verano", "es-PY", _S_SUMMER),
    ("en verano", "es-BO", _S_SUMMER),
    ("en verano", "es-PE", _S_SUMMER),
    ("en primavera", "es-AR", _S_SPRING),
    ("in summer", "en-AU", _S_SUMMER),
    ("in summer", "en-NZ", _S_SUMMER),
    ("in summer", "en-ZA", _S_SUMMER),
    ("in spring", "en-AU", _S_SPRING),
    ("in winter", "en-AU", _S_WINTER),
])
def test_southern_region_reads_southern_seasons(text, lang, expected):
    result = extract_timespan(text, lang, _ANCHOR)
    assert result is not None, f"{lang}: {text!r} did not parse"
    span = result[0]
    assert (span.start_datetime.date(), span.end_datetime.date()) == expected


@pytest.mark.parametrize("text,lang,expected", [
    ("no verão", "pt-PT", _N_SUMMER),
    ("no verão", "pt", _N_SUMMER),
    ("na primavera", "pt-PT", _N_SPRING),
    ("en verano", "es-ES", _N_SUMMER),
    ("en verano", "es", _N_SUMMER),
    ("en verano", "es-MX", _N_SUMMER),
    ("en verano", "es-CO", _N_SUMMER),
    ("en verano", "es-EC", _N_SUMMER),
    ("en verano", "es-VE", _N_SUMMER),
    ("in summer", "en-GB", _N_SUMMER),
    ("in summer", "en-US", _N_SUMMER),
    ("in summer", "en", _N_SUMMER),
    ("in winter", "en-GB", _N_WINTER),
])
def test_other_regions_keep_the_language_default(text, lang, expected):
    result = extract_timespan(text, lang, _ANCHOR)
    assert result is not None, f"{lang}: {text!r} did not parse"
    span = result[0]
    assert (span.start_datetime.date(), span.end_datetime.date()) == expected


def test_region_engine_does_not_leak_into_the_base_language():
    first = extract_timespan("no verão", "pt-BR", _ANCHOR)[0]
    second = extract_timespan("no verão", "pt", _ANCHOR)[0]
    assert first.start_datetime.date() == _S_SUMMER[0]
    assert second.start_datetime.date() == _N_SUMMER[0]


def test_schema_rejects_an_unknown_hemisphere_value():
    from chronologia.extract.schema import validate_config
    cfg = {"region_conventions": {"br": {"hemisphere": "sourth"}}}
    assert validate_config(cfg, "pt") == [
        "[pt] region_conventions 'br' hemisphere must be 'north' or 'south'"]
