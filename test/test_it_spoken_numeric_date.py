"""Italian dates dictated as three bare numbers: "del cinque tre duemilaventisei".

Expected values are worked out by hand from the calendar, never read back from
the parser.  The rows in ``data/it_dictated_dates.tsv`` are synthetic and shaped
on dictated text.
"""
from datetime import datetime, timedelta
from pathlib import Path

import numtag
import pytest

from chronologia import (ImpossibleDateError, extract_candidates,
                        extract_timespan, extract_timespans)

ANCHOR = datetime(2026, 4, 21, 10, 0)
ROWS = [line.split("\t") for line in
        (Path(__file__).parent / "data" / "it_dictated_dates.tsv")
        .read_text().splitlines() if not line.startswith("#")][1:]


def _expected(date):
    """The (start, end) a row's date column names."""
    parts = [int(p) for p in date.split("/")]
    if len(parts) == 3:
        day, month, year = parts
        start = datetime(year, month, day)
        return start, start + timedelta(days=1)
    if len(parts) == 2:
        month, year = parts
        return (datetime(year, month, 1),
                datetime(year + month // 12, month % 12 + 1, 1))
    return datetime(parts[0], 1, 1), datetime(parts[0] + 1, 1, 1)


def _read(text):
    result = extract_timespan(text, "it", ANCHOR)
    return result.span.start_datetime, result.span.end_datetime


def _dates(text):
    """The (start, text slice) of each date-sized reading in ``text``."""
    return [(m.span.start_datetime, text[slice(*m.char_span)])
            for m in extract_timespans(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,date,phrase", ROWS)
def test_dictated_rows_value(text, date, phrase):
    assert _read(text) == _expected(date)


@pytest.mark.parametrize("text,date,phrase", ROWS)
def test_dictated_rows_char_span(text, date, phrase):
    start = text.index(phrase)
    for found in (extract_timespans(text, "it", ANCHOR)[0],
                  extract_candidates(text, "it", ANCHOR)[0]):
        assert found.char_span == (start, start + len(phrase))
        assert text[slice(*found.char_span)] == phrase


@pytest.mark.parametrize("text,day", [
    ("del zero cinque zero tre duemilaventisei", datetime(2026, 3, 5)),
    ("del cinque zero tre duemilaventisei", datetime(2026, 3, 5)),
    ("del zero cinque tre duemilaventisei", datetime(2026, 3, 5)),
    ("del primo due duemilaventi", datetime(2020, 2, 1)),
    ("del uno due duemilaventi", datetime(2020, 2, 1)),
    ("del 5 3 2026", datetime(2026, 3, 5)),
    ("del 05 03 2026", datetime(2026, 3, 5)),
    ("del 0 5 0 3 2026", datetime(2026, 3, 5)),
    ("del 31 12 2022", datetime(2022, 12, 31)),
])
def test_zero_one_and_digit_forms(text, day):
    assert _read(text) == (day, day + timedelta(days=1))


@pytest.mark.parametrize("text,day", [
    ("del trenta quattro duemilaventi", datetime(2020, 4, 30)),
    ("del venti tre duemilaventi", datetime(2020, 3, 20)),
    ("del venti uno duemilaventi", datetime(2020, 1, 20)),
    ("del trenta uno duemilaventi", datetime(2020, 1, 30)),
    ("del trentuno uno duemilaventi", datetime(2020, 1, 31)),
    ("rispetto al venti nove duemilaventi", datetime(2020, 9, 20)),
])
def test_tens_word_and_unit_word_joined_by_numtag(text, day):
    assert _read(text) == (day, day + timedelta(days=1))


def test_joined_pair_char_span():
    text = "del venti tre duemilaventi"
    found = extract_timespans(text, "it", ANCHOR)[0]
    assert text[slice(*found.char_span)] == "venti tre duemilaventi"


@pytest.mark.parametrize("text", ["del ventitré duemilaventi",
                                  "del trentaquattro duemilaventi",
                                  "del 23 2020"])
def test_one_number_and_a_year_is_no_date(text):
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,day", [
    ("confronto con il precedente del cinque tre duemilaventisei "
     "invariato il quadro polmonare", datetime(2026, 3, 5)),
    ("esame del cinque tre duemilaventisei limitato da artefatti",
     datetime(2026, 3, 5)),
    ("in data otto tre duemilaventisei limitato", datetime(2026, 3, 8)),
    ("esame del venti tre duemilaventi limitato da artefatti",
     datetime(2020, 3, 20)),
])
def test_after_a_cue_any_word_may_follow_the_year(text, day):
    assert _read(text)[0] == day


def test_two_dates_in_one_line():
    text = ("confronto tra il cinque tre duemilaventisei "
            "e il dieci nove duemilaventicinque")
    assert _dates(text) == [(datetime(2026, 3, 5), "cinque tre duemilaventisei"),
                            (datetime(2025, 9, 10),
                             "dieci nove duemilaventicinque")]


def test_two_dates_with_comma():
    text = "del cinque tre duemilaventisei, del dieci nove duemilaventicinque"
    assert [d for d, _ in _dates(text)] == [datetime(2026, 3, 5),
                                             datetime(2025, 9, 10)]


@pytest.mark.parametrize("text", [
    "trentuno due duemilaventi",
    "trenta due duemilaventi",
    "ventinove due duemilaventitre",
])
def test_impossible_day_gives_nothing(text):
    assert extract_timespan(text, "it", ANCHOR) is None


@pytest.mark.parametrize("text,year", [
    ("zero zero uno duemilaventi", 2020),
    ("del tredici tredici duemilaventi", 2020),
    ("del trentadue due duemilaventi", 2020),
])
def test_unreadable_run_keeps_the_year_only_reading(text, year):
    assert _read(text) == (datetime(year, 1, 1), datetime(year + 1, 1, 1))


@pytest.mark.parametrize("text", [
    "del cinque tre",
    "lesione di cinque tre millimetri",
    "tre quattro noduli",
    "cinque tre duemila euro",
    "cinque tre duemilaventi unità",
    "zero sei zero sette zero otto duemilaventisei",
    "zero sei zero sette duemilaventisei 4",
    "cinque tre duemilaventisei noduli",
    "cinque tre duemilaventisei limitato",
    "del cinque tre duemilaventisei noduli",
    "del cinque tre duemilaventisei mm",
    "del cinque tre duemilaventisei 4",
    "del venti tre duemila euro",
    "cinque, tre, duemilaventisei",
    "pazienti numero quattro cinque duemilaventi",
])
def test_guards_give_no_day_month_year(text):
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,year", [
    ("cinque tre duemila euro", 2000),
    ("zero sei zero sette zero otto duemilaventisei", 2026),
])
def test_guards_keep_the_dev_reading(text, year):
    assert _read(text) == (datetime(year, 1, 1), datetime(year + 1, 1, 1))


def test_other_languages_do_not_read_spoken_runs():
    result = extract_timespan("on five three 2026", "en", ANCHOR)
    assert result is None or result.span.start_datetime == datetime(2026, 1, 1)


def test_impossible_day_raises_on_request():
    with pytest.raises(ImpossibleDateError):
        extract_timespan("del trentuno due duemilaventi", "it", ANCHOR,
                         impossible="raise")


@pytest.mark.parametrize("text,day", [
    ("sette quattro duemilaventisei punto", datetime(2026, 4, 7)),
    ("ventiotto due duemilaventi chiusaparentesi", datetime(2020, 2, 28)),
    ("sette quattro duemilaventisei duepunti esiti", datetime(2026, 4, 7)),
    ("sette quattro duemilaventisei due punti", datetime(2026, 4, 7)),
    ("tre cinque duemilaventi a capo", datetime(2020, 5, 3)),
    ("sette quattro duemilaventisei punto e virgola", datetime(2026, 4, 7)),
    ("sette quattro duemilaventisei aperta parentesi", datetime(2026, 4, 7)),
    ("chiusaparentesi sette quattro duemilaventisei punto",
     datetime(2026, 4, 7)),
    ("apertaparentesi sette quattro duemilaventisei chiusaparentesi",
     datetime(2026, 4, 7)),
    ("del ventitre zero sei duemilaventisei", datetime(2026, 6, 23)),
    ("del ventiuno dieci duemiladiciannove", datetime(2019, 10, 21)),
    ("ventiotto due duemilaventi punto", datetime(2020, 2, 28)),
    ("sette quattro duemilaventisei ore", datetime(2026, 4, 7)),
])
def test_spoken_punctuation_and_nonstandard_spellings(text, day):
    assert _read(text)[0] == day


@pytest.mark.parametrize("text", ["sette quattro duemilaventisei ore dieci",
                                  "del sette quattro duemilaventisei ore dieci"])
def test_date_before_a_clock_composes_with_it(text):
    assert _read(text) == (datetime(2026, 4, 7, 10, 0),
                           datetime(2026, 4, 7, 10, 1))


@pytest.mark.parametrize("text", ["punto cinque tre",
                                  "tre quattro duemila punti",
                                  "del tre quattro duemila punti"])
def test_punctuation_word_and_count_noun_guards(text):
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(text, "it", ANCHOR)]


@pytest.mark.parametrize("text,day", [
    ("del dieci zero due duemilaventisei", datetime(2026, 2, 10)),
    ("del zero uno zero sei duemilaventisei", datetime(2026, 6, 1)),
    ("dell'otto quattro duemilaventisei", datetime(2026, 4, 8)),
    ("del sette zero sette duemilaventisei", datetime(2026, 7, 7)),
])
def test_leading_zero_rows(text, day):
    assert _read(text) == (day, day + timedelta(days=1))


@pytest.mark.parametrize("text,day,phrase", [
    ("del ventitré punto zero sei punto duemilaventisei",
     datetime(2026, 6, 23), "ventitré punto zero sei punto duemilaventisei"),
    ("del dieci punto due punto duemilaventi punto",
     datetime(2020, 2, 10), "dieci punto due punto duemilaventi"),
    ("del 23 punto 06 punto 2026", datetime(2026, 6, 23),
     "23 punto 06 punto 2026"),
    ("venti punto tre punto duemilaventi", datetime(2020, 3, 20),
     "venti punto tre punto duemilaventi"),
])
def test_spoken_separator_between_the_parts(text, day, phrase):
    assert _read(text) == (day, day + timedelta(days=1))
    found = extract_timespans(text, "it", ANCHOR)[0]
    start = text.index(phrase)
    assert found.char_span == (start, start + len(phrase))


@pytest.mark.parametrize("text", [
    "tre punto cinque centimetri",
    "del ventitré punto zero sei duemilaventisei",
    "versione due punto zero punto duemilaventi",
])
def test_one_separator_or_a_version_is_no_date(text):
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(text, "it", ANCHOR)]


def test_version_number_is_no_date():
    assert "spoken_numeric_date" not in [
        c.construction for c in extract_candidates(
            "la versione tre punto due punto duemilaventi", "it", ANCHOR)]


@pytest.mark.parametrize("text,day", [
    ("del sette punto uno punto duemilaventisei", datetime(2026, 1, 7)),
    ("del dieci punto uno punto duemilaventi", datetime(2020, 1, 10)),
    ("del sette uno duemilaventisei", datetime(2026, 1, 7)),
    ("del sette punto due punto duemilaventisei", datetime(2026, 2, 7)),
    ("del uno punto uno punto duemilaventi", datetime(2020, 1, 1)),
    ("dell'uno punto due punto duemilaventi", datetime(2020, 2, 1)),
    ("del primo punto uno punto duemilaventi", datetime(2020, 1, 1)),
    ("uno uno duemilaventi punto", datetime(2020, 1, 1)),
    ("del trentuno punto uno punto duemilaventi", datetime(2020, 1, 31)),
    ("del dieci punto zero uno punto duemilaventi", datetime(2020, 1, 10)),
])
def test_one_said_as_uno_in_day_and_month(text, day):
    assert _read(text) == (day, day + timedelta(days=1))


def _word(number):
    return numtag.spell(str(number), "it")[0].text


def _systematic_rows():
    year = _word(2026)
    for month in range(1, 13):
        for day in (1, 9, 10, 21, 31):
            try:
                when = datetime(2026, month, day)
            except ValueError:
                continue
            d, m = _word(day), _word(month)
            zd = f"zero {d}" if day < 10 else d
            zm = f"zero {m}" if month < 10 else m
            texts = [f"del {d} {m} {year}", f"del {zd} {zm} {year}",
                     f"del {d} punto {m} punto {year}",
                     f"del {zd} punto {zm} punto {year}"]
            if day == 1:
                texts += [f"del primo {m} {year}",
                          f"del primo punto {m} punto {year}"]
            for text in texts:
                yield text, when


@pytest.mark.parametrize("text,when", list(_systematic_rows()))
def test_every_month_and_day_in_every_form(text, when):
    assert _read(text) == (when, when + timedelta(days=1))
