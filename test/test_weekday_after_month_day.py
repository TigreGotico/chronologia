"""A date with the month first and its weekday last: "június 5-én, pénteken".

Hungarian and Basque write the weekday after the day.  The same words with an
ordinal and no comma count the weekdays of the month: "június harmadik
szerdája" is the third Wednesday.  The anchor is Monday 1 June 2026, so 3 June
is a Wednesday, 5 June a Friday, and the third Wednesday is 17 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)


@pytest.mark.parametrize("lang,text,day", [
    ("hu", "június ötödikén, pénteken", 5),
    ("hu", "június 5-én, pénteken", 5),
    ("hu", "június 5-én pénteken", 5),
    ("hu", "2026. június 5., péntek", 5),
    ("hu", "június 3-án, szerdán", 3),
    ("hu", "június harmadikán szerdán", 3),
    ("hu", "június 12. péntek", 12),
    ("eu", "ekainaren 5ean, ostiralean", 5),
    ("eu", "2026ko ekainaren 3a, asteazkena", 3),
    ("eu", "ekainaren 12an ostiralean", 12),
    ("fi", "kesäkuun 3., keskiviikkona", 3),
    ("et", "juuni 3., kolmapäeval", 3),
])
def test_the_date_wins(lang, text, day):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None
    assert (found.span.start_datetime, found.span.end_datetime,
            found.remainder) == (
        datetime(2026, 6, day), datetime(2026, 6, day + 1), "")


@pytest.mark.parametrize("lang,text,day,hour", [
    ("hu", "június ötödikén, pénteken reggel kilenc órakor", 5, 9),
    ("hu", "június 3-án, szerdán 9 órakor", 3, 9),
    ("eu", "ekainaren 5ean, ostiralean goizeko bederatzietan", 5, 9),
])
def test_a_time_after_the_weekday(lang, text, day, hour):
    found = extract_timespan(text, lang, ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, day, hour)
    assert found.remainder == ""


@pytest.mark.parametrize("lang,text,day", [
    ("hu", "június harmadik szerdája", 17),
    ("hu", "június első péntekje", 5),
    ("eu", "ekainaren hirugarren asteazkena", 17),
    ("eu", "ekainaren 3. asteazkena", 17),
    ("eu", "ekainaren 3garren asteazkena", 17),
    ("eu", "ekainaren 2garren ostirala", 12),
    ("eu", "ekainaren 3garrena", 3),
    ("fi", "kesäkuun kolmas keskiviikko", 17),
])
def test_an_ordinal_counts_the_weekdays(lang, text, day):
    found = extract_timespan(text, lang, ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, day)
    assert found.remainder == ""


@pytest.mark.xfail(strict=True, reason="#2075")
def test_a_digit_with_a_dot_and_no_comma():
    found = extract_timespan("június 3. szerda", "hu", ANCHOR)
    assert found.span.start_datetime == datetime(2026, 6, 3)
