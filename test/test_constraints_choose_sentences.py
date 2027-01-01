"""The core on real sentences of one event.  Each expected
value is the one of docs/rulings.md."""
from datetime import datetime
from itertools import islice

import pytest

from chronologia import extract_timespan
from chronologia.extract import timespan
from chronologia.extract.constraints.choose import _allowed
from chronologia.extract.constraints.read import read_event, with_clock_parts
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.words import words_of


def in_order(solutions, anchor, spec):
    """The solutions that the chooser picks from, its pick first."""
    event, kept = _allowed(solutions, anchor, spec)
    return [solution for solution, _ in sorted(kept, key=event.order)] if kept else []


@pytest.fixture
def read(monkeypatch):
    """The ranked readings of the matches that the composer gets."""
    original = timespan._compose
    calls = []

    def recorded(resolved, engine, tokens, *args, **kwargs):
        calls.append((resolved, engine.spec, tokens))
        return original(resolved, engine, tokens, *args, **kwargs)

    monkeypatch.setattr(timespan, "_compose", recorded)

    def readings(lang, text, said):
        calls.clear()
        anchor = datetime.fromisoformat(said)
        extract_timespan(text, lang, anchor)
        # a range reader can try a part of the text first
        resolved, spec, tokens = max(calls, key=lambda call: len(call[0]))
        group = with_clock_parts(facts_of(resolved, spec, tokens, anchor, text), tokens,
                                 words_of(spec))
        assert group
        return [f"{solution.span.start.datetime():%Y-%m-%d %H:%M}" for solution in
                in_order(solve(group, anchor), anchor, spec)]
    return readings


@pytest.fixture
def first(monkeypatch):
    """The start of the reading of a whole text, with the event rules."""
    monkeypatch.setattr(timespan, "_compose", lambda resolved, engine, tokens, anchor=None,
                        text=None, *_, **__: read_event(resolved, engine.spec, tokens, anchor, text))

    def reading(lang, text, said):
        got = extract_timespan(text, lang, datetime.fromisoformat(said))
        return got and f"{got.span.start.datetime():%Y-%m-%d %H:%M}"
    return reading


TUE = "2017-06-27 13:04"
SENTENCES = {
    "C": [("en", "at seven in the morning", TUE, "2017-06-28 07:00"),
          ("en", "january 5", TUE, "2018-01-05 00:00"),
          ("de", "am 5. Januar", TUE, "2018-01-05 00:00"),
          ("pt", "às sete da manhã", TUE, "2017-06-28 07:00")],
    "1": [("en", "in january", "2017-06-15 13:04", "2018-01-01 00:00"),
          ("en", "in june", "2017-06-15 13:04", "2017-06-01 00:00"),
          ("pt", "em junho", "2017-06-15 13:04", "2017-06-01 00:00"),
          ("ru", "в январе", "2017-06-15 13:04", "2018-01-01 00:00")],
    "6": [("en", "friday", "2017-06-30 14:00", "2017-06-30 00:00"),
          ("de", "am Freitag", "2017-06-30 14:00", "2017-06-30 00:00"),
          ("pt", "na sexta", "2017-06-30 14:00", "2017-06-30 00:00")],
    "15": [("pt", "amanhã, domingo", "2017-06-24 13:04", "2017-06-25 00:00"),
           ("pt", "amanhã segunda-feira", "2017-06-24 13:04", None),
           ("en", "tomorrow, sunday", "2017-06-24 13:04", "2017-06-25 00:00"),
           ("en", "tomorrow, monday", "2017-06-24 13:04", None)],
    "16": [("en", "this tuesday at 10am", TUE, "2017-06-27 10:00"),
           ("en", "tuesday at 10am", TUE, "2017-07-04 10:00"),
           ("de", "am Dienstag um 10 Uhr", TUE, "2017-07-04 10:00"),
           ("pt", "terça às 10 da manhã", TUE, "2017-07-04 10:00")],
    "17": [("en", "at 8", "2017-06-27 15:00", "2017-06-27 20:00"),
           ("en", "at 8", "2017-06-27 06:00", "2017-06-27 08:00"),
           ("en", "at 12", "2017-06-27 15:00", "2017-06-28 00:00"),
           ("en", "tomorrow at 8", TUE, "2017-06-28 08:00"),
           ("pt", "às 10 e meia", TUE, "2017-06-27 22:30"),
           ("pt", "às 10 da manhã", TUE, "2017-06-28 10:00"),
           ("de", "um 9", TUE, "2017-06-27 21:00"),
           ("de", "um 9 Uhr", TUE, "2017-06-28 09:00"),
           ("de", "um 21 Uhr", TUE, "2017-06-27 21:00"),
           ("de", "um 9 Uhr abends", TUE, "2017-06-27 21:00"),
           ("de", "um 12 Uhr", TUE, "2017-06-28 12:00"),
           ("de", "um halb drei Uhr", TUE, "2017-06-27 14:30"),
           ("ca", "les vuit hores i cinc minuts", TUE, "2017-06-28 08:05"),
           ("ru", "в 8", TUE, "2017-06-27 20:00")],
    "20": [("en", "22:30 in the evening", TUE, "2017-06-27 22:30")],
    "23": [("en", "wake me up at 6:30", TUE, "2017-06-27 18:30"),
           ("en", "at 6:30 am", TUE, "2017-06-28 06:30"),
           ("en", "at 03:30", "2017-06-27 15:00", "2017-06-28 03:30"),
           ("en", "at 12:30", TUE, "2017-06-28 12:30"),
           ("en", "at 3:30 today", "2017-06-27 15:00", "2017-06-27 15:30"),
           ("en", "tomorrow at 6:30", TUE, "2017-06-28 06:30"),
           ("pt", "lembra-me às 3:30", "2017-06-27 15:00", "2017-06-27 15:30"),
           ("pt", "às 3:30 da manhã", "2017-06-27 15:00", "2017-06-28 03:30")],
    "26": [("en", "today at 5", "2017-06-27 15:00", "2017-06-27 17:00"),
           ("en", "remind me today at five", "2017-06-27 03:00", "2017-06-27 05:00"),
           ("en", "today at 5", "2017-06-27 18:00", "2017-06-27 05:00"),
           ("pt", "hoje às 5", "2017-06-27 15:00", "2017-06-27 17:00")],
    "36": [("de", "um elf Uhr nachts", TUE, "2017-06-27 23:00"),
           ("de", "um drei Uhr nachts", TUE, "2017-06-28 03:00"),
           ("de", "um zwölf Uhr nachts", TUE, "2017-06-28 00:00"),
           ("de", "heute Nacht um 23 Uhr", TUE, "2017-06-27 23:00")],
    "40": [("en", "tonight at 2", TUE, "2017-06-28 02:00"),
           ("en", "at 2 tonight", TUE, "2017-06-28 02:00"),
           ("en", "tonight at 2", "2017-06-28 00:30", "2017-06-28 02:00"),
           ("en", "tonight at 2", "2017-06-28 03:30", "2017-06-29 02:00"),
           ("en", "tonight at 9", TUE, "2017-06-27 21:00"),
           ("en", "tonight at 12:30", "2017-06-28 00:20", "2017-06-29 00:30"),
           ("en", "at 12:30 at night", "2017-06-28 00:20", "2017-06-28 00:30"),
           ("en", "at 2 friday night", TUE, "2017-07-01 02:00"),
           ("en", "tomorrow night at 2", TUE, "2017-06-29 02:00"),
           ("en", "at 12 tomorrow night", TUE, "2017-06-29 00:00"),
           ("de", "heute Abend um 12 Uhr", TUE, "2017-06-28 00:00"),
           ("en", "at eight at night", TUE, "2017-06-27 20:00"),
           # two parts of the day beside one clock: the night names the day
           ("en", "friday night at 2 in the morning", TUE, "2017-07-01 02:00"),
           ("en", "tonight at 2 am", TUE, "2017-06-28 02:00"),
           ("de", "Freitag Nacht um 2 Uhr morgens", TUE, "2017-07-01 02:00"),
           ("ru", "в пятницу ночью в 2 часа утра", TUE, "2017-07-01 02:00"),
           # both words belong to the day: the morning of friday
           ("en", "at night on friday morning at 2", TUE, "2017-06-30 02:00"),
           ("pt", "à noite na sexta de madrugada às 2", TUE, "2017-06-30 02:00"),
           ("de", "nachts am Freitag früh um 3 Uhr", TUE, "2017-06-30 03:00"),
           ("ru", "ночью в пятницу утром в 3 часа", TUE, "2017-06-30 03:00"),
           # the small hours belong to the evening before them
           ("en", "friday evening at 1 at night", TUE, "2017-07-01 01:00"),
           ("en", "friday evening at 1 am", TUE, "2017-07-01 01:00"),
           ("de", "Freitag Abend um 1 Uhr nachts", TUE, "2017-07-01 01:00"),
           ("en", "friday evening at 5 in the morning", TUE, "2017-07-01 05:00"),
           ("de", "Freitag Abend um 5 Uhr morgens", TUE, "2017-07-01 05:00"),
           ("en", "friday evening at 6 in the morning", TUE, None),
           ("de", "Freitag Abend um 6 Uhr morgens", TUE, None),
           # the same beside a date, which has small hours of its own
           ("en", "june 30 in the evening at 1 at night", TUE, "2017-07-01 01:00"),
           ("de", "am 30. Juni abends um 1 Uhr nachts", TUE, "2017-07-01 01:00"),
           ("ru", "30 июня вечером в 1 час ночи", TUE, "2017-07-01 01:00"),
           ("en", "june 5 at 2 at night", TUE, "2018-06-05 02:00"),
           ("ru", "в пятницу вечером в 2 часа ночи", TUE, "2017-07-01 02:00")],
}


@pytest.mark.parametrize("lang, text, said, expected", [
    pytest.param(*row, id=f"ruling {ruling}: {row[1]} ({row[2][5:]})")
    for ruling, rows in SENTENCES.items() for row in rows])
def test_the_first_reading_is_the_one_of_the_ruling(first, lang, text, said, expected):
    assert first(lang, text, said) == expected


@pytest.mark.parametrize("text, expected", [
    # open: the rulings differ for a clock whose minute holds the anchor (C against
    # 1 and 6).  Both rows are what the reader gives.
    ("tuesday at 13:04", "2017-06-27 13:04"), ("at 1:04 pm", "2017-06-28 13:04")])
def test_open_a_clock_whose_minute_holds_the_anchor(read, text, expected):
    said = "2017-06-27 13:04:30"
    assert read("en", text, said)[0] == expected
    span = extract_timespan(text, "en", datetime.fromisoformat(said))[0]
    assert f"{span.start.datetime():%Y-%m-%d %H:%M}" == expected


@pytest.mark.parametrize("lang, text", [
    ("de", "morgen um 8 Uhr"), ("en", "tomorrow at 03:30"), ("en", "tomorrow at 8 am")])
def test_a_clock_that_reads_as_written_has_one_reading(read, lang, text):
    assert len(read(lang, text, TUE)) == 1


@pytest.mark.parametrize("lang, text", [
    ("en", "friday morning at 12"), ("pt", "sexta de manhã às 12"),
    ("de", "am Freitag früh um 12")])
def test_twelve_beside_a_morning_of_the_day_is_noon(read, lang, text):
    # no ruling covers it: this is what the reader gives
    said = datetime.fromisoformat(TUE)
    span = extract_timespan(text, lang, said)[0]
    assert f"{span.start.datetime():%Y-%m-%d %H:%M}" == "2017-06-30 12:00"
    assert read(lang, text, TUE)[0] == "2017-06-30 12:00"


def test_the_other_half_stays_the_second_reading(read):
    assert list(islice(read("en", "at 8", TUE), 2)) == [
        "2017-06-27 20:00", "2017-06-28 08:00"]
    assert read("en", "tomorrow at 8", TUE) == ["2017-06-28 08:00", "2017-06-28 20:00"]


@pytest.mark.parametrize("lang, text, expected", [
    # open: no ruling names the day when every such day of the period has passed
    ("en", "monday in this month", ["2017-06-26 00:00", "2017-06-19 00:00"]),
    ("de", "Montag in diesem Monat", ["2017-06-26 00:00", "2017-06-19 00:00"]),
    ("en", "a friday in may 2017", ["2017-05-26 00:00", "2017-05-19 00:00"]),
    # open: ruling 1 makes June this June, and ruling C wants what is ahead
    ("en", "monday in june", ["2018-06-04 00:00", "2017-06-26 00:00"]),
    ("de", "Montag im Juni", ["2018-06-04 00:00", "2017-06-26 00:00"])])
def test_open_a_weekday_that_has_passed_in_its_period(read, lang, text, expected):
    assert read(lang, text, TUE)[:2] == expected


JULY = "2017-07-10 13:04"


@pytest.mark.parametrize("lang, text, said, expected", [
    # 30 June 2018 is a Saturday, and 13 July 2017 a Thursday
    ("en", "friday 30 june", JULY, "2018-06-30 00:00"),
    ("en", "june 30 friday", JULY, "2018-06-30 00:00"),
    ("ru", "в пятницу 30 июня", JULY, "2018-06-30 00:00"),
    ("en", "friday, july 13", TUE, "2017-07-13 00:00"),
    ("en", "friday 30 june 2018", TUE, "2018-06-30 00:00"),
    ("de", "am Freitag, den 30. Juni", JULY, "2018-06-30 00:00"),
    ("de", "nächsten Montag, 10. Juli", TUE, "2017-07-10 00:00"),
    ("pt", "próxima sexta, 7 de julho", TUE, "2017-07-07 00:00"),
    ("pt", "sexta-feira, 30 de junho de 2018", TUE, "2018-06-30 00:00"),
    # a thursday that has passed
    ("en", "friday 30 june 2016", TUE, "2016-06-30 00:00"),
    ("en", "friday 2018-06-30", TUE, "2018-06-30 00:00"),
    ("en", "friday 30/6/2018", TUE, "2018-06-30 00:00"),
    # the weekday that fits stays, also on the day itself
    ("en", "friday 30 june", TUE, "2017-06-30 00:00"),
    ("en", "friday 30 june", "2017-06-30 14:00", "2017-06-30 00:00"),
    ("en", "friday 27 june", TUE, "2017-06-27 00:00"),
    # "next friday" is a weekday word too, and here not the coming one
    ("en", "next friday, july 7", TUE, "2017-07-07 00:00"),
    ("ru", "в следующую пятницу 7 июля", TUE, "2017-07-07 00:00"),
    ("en", "next friday, june 30", TUE, "2017-06-30 00:00"),
    # "last friday" is 23 June, and names the year of that date
    ("en", "last friday, june 23", TUE, "2017-06-23 00:00"),
    # the clock in front, and a weekday that fits
    ("en", "at 9 am on friday june 30", TUE, "2017-06-30 09:00"),
    ("en", "friday evening june 30 at 8", TUE, "2017-06-30 20:00"),
    # a day word is no weekday word: two events, and the first one counts
    ("en", "tomorrow, july 7", TUE, "2017-06-28 00:00"),
    ("de", "morgen, 7. Juli", TUE, "2017-06-28 00:00"),
    ("pt", "amanhã, 7 de julho", TUE, "2017-06-28 00:00"),
    ("ru", "завтра, 7 июля", TUE, "2017-06-28 00:00"),
    # it waits for the date, and not for the weekday
    ("en", "friday, february 29", TUE, "2020-02-29 00:00"),
    ("de", "Freitag, 29. Februar", TUE, "2020-02-29 00:00"),
    ("en", "monday june 5", TUE, "2018-06-05 00:00"),
    ("pt", "segunda 5 de junho", TUE, "2018-06-05 00:00"),
    ("ru", "в понедельник 5 июня", TUE, "2018-06-05 00:00"),
    # a bare day number waits for its weekday
    ("en", "friday the 13th", TUE, "2017-10-13 00:00"),
    ("de", "Freitag der 13.", TUE, "2017-10-13 00:00")])
def test_a_written_date_wins_over_its_weekday(first, lang, text, said, expected):
    assert first(lang, text, said) == expected


@pytest.mark.parametrize("lang, text, said, expected", [
    # 13 July 2017 is a Thursday, 30 June 2018 a Saturday
    ("en", "at 9 am on friday, july 13", TUE, "2017-07-13 09:00"),
    ("de", "um 9 Uhr am Freitag, den 13. Juli", TUE, "2017-07-13 09:00"),
    ("pt", "às 9 na sexta, 13 de julho", TUE, "2017-07-13 09:00"),
    ("ru", "в 9 в пятницу 13 июля", TUE, "2017-07-13 09:00"),
    ("en", "at 9 am next friday, july 14", TUE, "2017-07-14 09:00"),
    ("en", "at 9 am on friday june 30", JULY, "2018-06-30 09:00"),
    ("de", "am Freitag, den 30. Juni um 9 Uhr", JULY, "2018-06-30 09:00"),
    ("pt", "sexta 30 de junho às 9", JULY, "2018-06-30 09:00"),
    ("en", "next friday, july 14 at 9", TUE, "2017-07-14 09:00"),
    ("en", "this thursday, july 6 at 9", TUE, "2017-07-06 09:00"),
    ("de", "nächsten Montag, 10. Juli um 9 Uhr", TUE, "2017-07-10 09:00"),
    ("pt", "próxima sexta, 7 de julho às 9", TUE, "2017-07-07 09:00"),
    ("en", "wednesday, february 29 at 8", TUE, "2020-02-29 08:00"),
    ("en", "friday evening, july 13", TUE, "2017-07-13 18:00"),
    ("en", "friday evening july 13 at 8", TUE, "2017-07-13 20:00"),
    ("de", "Freitag Abend, den 13. Juli um 8 Uhr", TUE, "2017-07-13 20:00"),
    ("pt", "sexta à tarde, 13 de julho, às 3", TUE, "2017-07-13 15:00"),
    ("ru", "в пятницу вечером 13 июля в 8", TUE, "2017-07-13 20:00")])
def test_a_written_date_wins_in_each_order_of_the_words(first, lang, text, said, expected):
    assert first(lang, text, said) == expected


@pytest.mark.parametrize("lang, text, said, expected", [
    # only a single day stays when its clock has passed
    ("en", "friday in this month at 9", "2017-06-23 14:00", "2017-06-30 09:00"),
    ("en", "friday in 2017 at 9", "2017-06-30 14:00", "2017-07-07 09:00"),
    ("de", "Freitag in diesem Monat um 9 Uhr", "2017-06-23 14:00", "2017-06-30 09:00"),
    ("en", "friday this summer at 8 in the evening", "2017-06-23 22:00", "2017-06-30 20:00"),
    # the period holds no later friday
    ("en", "friday this week at 9", "2017-06-30 14:00", "2017-06-30 09:00"),
    ("en", "friday in this month at 9", "2017-06-30 14:00", "2017-06-30 09:00"),
    ("ru", "в пятницу на этой неделе", "2017-07-01 13:04", "2017-06-30 00:00"),
    ("en", "friday in 2017", TUE, "2017-06-30 00:00"),
    # 1 June 2018 is a Friday
    ("en", "every monday in june 2018", TUE, "2018-06-04 00:00"),
    ("de", "Montag in 2017", TUE, "2017-07-03 00:00")])
def test_a_repeating_day_in_a_period_is_the_next_one(first, lang, text, said, expected):
    assert first(lang, text, said) == expected


@pytest.mark.parametrize("lang, text, expected", [
    # the mondays of May 2017 are 1, 8, 15, 22, 29, and of May 2018 7, 14, 21, 28
    ("en", "first monday of may", "2018-05-07 00:00"),
    ("en", "first monday of may in this year", "2017-05-01 00:00"),
    ("en", "first monday of may in 2018", "2018-05-07 00:00"),
    ("en", "last monday of may in this year at 9", "2017-05-29 09:00"),
    ("de", "am ersten Montag im Mai in diesem Jahr um 9 Uhr", "2017-05-01 09:00"),
    ("de", "erster Montag im Mai dieses Jahres", "2017-05-01 00:00"),
    ("pt", "última segunda-feira de maio deste ano", "2017-05-29 00:00"),
    ("ru", "первый понедельник мая этого года", "2017-05-01 00:00"),
    # no match reads the ordinal
    ("ru", "первый понедельник мая в этом году", "2017-05-01 00:00"),
    ("uk", "останній понеділок травня в цьому році", "2017-05-29 00:00"),
    ("uk", "другий понеділок травня в наступному році о 9", "2018-05-14 09:00"),
    ("en", "second monday in may", "2018-05-14 00:00"),
    ("pt", "primeira terça em maio", "2018-05-01 00:00"),
    ("de", "erster Montag in diesem Monat", "2017-06-05 00:00"),
    ("de", "im Mai am zweiten Montag", "2018-05-14 00:00"),
    # "last monday of may" is a day of May, and "last monday" the one before today
    ("en", "last monday in may", "2018-05-28 00:00"),
    ("pt", "última segunda em maio", "2018-05-28 00:00"),
    ("en", "last monday", "2017-06-26 00:00"),
    ("pt", "última segunda-feira", "2017-06-26 00:00"),
    ("de", "letzten Montag", "2017-06-26 00:00"),
    # no monday can be counted in a summer: the period stays, and no other monday
    ("en", "first monday in summer", "2017-06-01 00:00"),
    ("ru", "первый понедельник лета", "2017-06-01 00:00"),
    # the ordinal of another clause, and the one of a date
    ("en", "second, monday in may", "2018-05-01 00:00"),
    ("en", "monday in may at last", "2018-05-01 00:00"),
    ("en", "2 monday in may", "2018-05-01 00:00"),
    ("en", "june second monday", "2018-06-02 00:00"),
    ("en", "first monday, in summer we travel", "2017-07-03 00:00")])
def test_an_ordinal_counts_the_weekday_in_the_month(first, lang, text, expected):
    assert first(lang, text, TUE) == expected


@pytest.mark.parametrize("text", ["sixth monday in may", "0th monday in may"])
def test_no_month_has_a_sixth_monday(read, text):
    assert read("en", text, TUE) == []


def test_the_nth_monday_keeps_its_day_when_the_clock_has_passed(read):
    # as "june 27 at 9" (ruling 1); 1 May 2017 is the first monday
    assert read("en", "first monday of may at 9", "2017-05-01 14:00")[0] == "2017-05-01 09:00"


@pytest.mark.parametrize("text", ["this week tomorrow at 8", "tomorrow this week at 8"])
def test_the_day_word_counts_in_a_period_in_each_order(read, text):
    # just after midnight "tomorrow" has a second day, and the period has none
    assert read("en", text, "2017-06-27 00:30")[:2] == [
        "2017-06-28 08:00", "2017-06-27 08:00"]
