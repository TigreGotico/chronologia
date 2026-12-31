"""The half of last, this or next year, and "половина" of other things, said on
27 June 2017."""
from datetime import datetime

import pytest

from chronologia import extract_duration, extract_event, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang,text,lo,hi", [
    ("en", "the first half of last year", (2016, 1), (2016, 7)),
    ("en", "the second half of next year", (2018, 7), (2019, 1)),
    ("ru", "первая половина прошлого года", (2016, 1), (2016, 7)),
    ("bg", "втората половина на миналата година", (2016, 7), (2017, 1)),
    ("mk", "првата половина на минатата година", (2016, 1), (2016, 7)),
])
def test_the_half(lang, text, lo, hi):
    span = extract_timespan(text, lang, ANCHOR).span
    assert (span.start, span.end) == (datetime(*lo, 1), datetime(*hi, 1))


def spans(text):
    """The span of ``text`` in the two readers of a Macedonian date."""
    said = extract_timespan(text, "mk", ANCHOR)
    event = extract_event(text, "mk", ANCHOR)
    return said and said.span, event and event.span


@pytest.mark.parametrize("text", [
    "гол во првата половина", "во втората половина на натпреварот",
    "во првата половина на годинава", "во втората половина на денот",
    "во втората половина на неделата", "во првата половина на 20 век",
])
def test_a_macedonian_half_is_no_clock(text):
    assert spans(text) == (None, None)


@pytest.mark.parametrize("text,lo,hi", [
    # Tuesday 27 June: the weekend is 1 and 2 July, "следната недела" Sunday
    ("во втората половина на викендот", (2017, 7, 1), (2017, 7, 3)),
    ("во втората половина на следната недела", (2017, 7, 2), (2017, 7, 3)),
    ("втората половина на следниот месец", (2017, 7, 1), (2017, 8, 1)),
    ("втората половина на минатиот месец", (2017, 5, 1), (2017, 6, 1)),
])
def test_a_macedonian_half_of_another_period_keeps_the_period(text, lo, hi):
    got = extract_timespan(text, "mk", ANCHOR)
    assert (got.span.start, got.span.end) == (datetime(*lo), datetime(*hi))
    assert "половина" in got.remainder


@pytest.mark.parametrize("text,lo,hi", [
    ("втората половина на 2027 година", (2027, 7), (2028, 1)),
    ("во првата половина на годината", (2017, 1), (2017, 7)),
])
def test_a_macedonian_half_of_a_year(text, lo, hi):
    for span in spans(text):
        assert (span.start, span.end) == (datetime(*lo, 1), datetime(*hi, 1))
    assert extract_duration(text, "mk", ANCHOR) is None


@pytest.mark.parametrize("text", [
    "у сарака пяці хвілінах", "у дваццаці чатырох гадзінах",
    "у трох гадзінах ад Мінска",
])
def test_a_belarusian_locative_count_is_no_length_and_no_clock(text):
    assert extract_duration(text, "be", ANCHOR) is None
    assert extract_timespan(text, "be", ANCHOR) is None


def test_half_of_a_count_of_years_is_a_length():
    # 500 years of 365.2425 days
    assert extract_duration("half of 1000 years", "en", ANCHOR).duration.days == 182621
