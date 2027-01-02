"""facts_of() on real sentences: what each match names."""
import csv
from dataclasses import replace
from datetime import datetime, time
from itertools import islice
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.extract import timespan
from chronologia.extract.constraints.facts import facts_of
from chronologia.extract.constraints.solve import solve
from chronologia.extract.constraints.read import read_event
from chronologia.extract.constraints.values import SAYS_NOTHING, DaySet, Kind

PROBES = Path(__file__).resolve().parent / "probes" / "readings"
TUESDAY = datetime(2017, 6, 27, 13, 4)


@pytest.fixture
def facts(monkeypatch):
    """The matches that the composer gets, and their facts."""
    def read(text, lang, anchor=TUESDAY):
        calls = []

        def recorded(*event, **kwargs):
            calls.append(event[:3])
            return read_event(*event, **kwargs)

        monkeypatch.setattr(timespan, "read_event", recorded)
        extract_timespan(text, lang, anchor)
        if not calls:
            return [], []
        # a range reader can try a part of the text first
        resolved, spec, tokens = max(calls, key=lambda call: len(call[0]))
        return resolved, facts_of(resolved, spec, tokens, anchor, text)[0]
    return read


def spans(solutions):
    return [f"{s.span.start.datetime():%Y-%m-%d %H:%M}/{s.span.end.datetime():%Y-%m-%d %H:%M}"
            for s in solutions]


def ahead(found, anchor=TUESDAY):
    return (s for s in solve(found, anchor) if s.span.end > anchor)


@pytest.mark.parametrize("lang, text, expected", [
    # the worked examples of the design; the rulings give the values
    ("en", "tomorrow at 8 in the evening", "2017-06-28 20:00/2017-06-28 20:01"),
    ("en", "friday evening at 8", "2017-06-30 20:00/2017-06-30 20:01"),
    ("en", "monday at 10 in the evening", "2017-07-03 22:00/2017-07-03 22:01"),
    ("en", "at 8", "2017-06-27 20:00/2017-06-27 20:01"),
    ("en", "tomorrow at 8", "2017-06-28 08:00/2017-06-28 08:01"),
    ("en", "at 2 friday night", "2017-07-01 02:00/2017-07-01 02:01"),
    ("en", "friday the 13th", "2017-10-13 00:00/2017-10-14 00:00"),
    ("en", "friday evening", "2017-06-30 18:00/2017-06-30 21:00"),
    # ruling 40, "tonight" is a day and a part of the day
    ("en", "tonight at 2", "2017-06-28 02:00/2017-06-28 02:01"),
    ("en", "at 2 tonight", "2017-06-28 02:00/2017-06-28 02:01"),
    # ruling 36, the midnight ends the named day
    ("en", "tomorrow at 12 at night", "2017-06-29 00:00/2017-06-29 00:01"),
    # ruling A: an offset runs from the anchor, and is a date beside a clock
    ("en", "in two days", "2017-06-29 13:04/2017-06-30 13:04"),
    ("en", "in two days at 10 am", "2017-06-29 10:00/2017-06-29 10:01"),
    ("de", "morgen um 8 Uhr abends", "2017-06-28 20:00/2017-06-28 20:01"),
    ("de", "Freitag Abend um 8", "2017-06-30 20:00/2017-06-30 20:01"),
    ("de", "in zwei Tagen um 10 Uhr", "2017-06-29 10:00/2017-06-29 10:01"),
    ("pt", "amanhã às 8 da noite", "2017-06-28 20:00/2017-06-28 20:01"),
    ("pt", "sexta às 10 da manhã", "2017-06-30 10:00/2017-06-30 10:01"),
    ("ru", "завтра в 8 вечера", "2017-06-28 20:00/2017-06-28 20:01"),
    # the night after the friday; CLDR 47 gives ru night1 as 00:00 to 04:00
    ("ru", "в пятницу ночью", "2017-07-01 00:00/2017-07-01 04:00"),
])
def test_the_facts_of_a_sentence_solve_to_its_reading(facts, lang, text, expected):
    _, found = facts(text, lang)
    assert spans(islice(ahead(found), 1)) == [expected]


@pytest.mark.parametrize("lang, text, day, times", [
    ("en", "monday at 3:30", DaySet(weekday=0), (time(3, 30), time(15, 30))),
    ("en", "on the 13th at 20:00", DaySet(day=13), (time(20),)),
    ("en", "5 june at 9 pm", DaySet(month=6, day=5), (time(21),)),
    ("de", "am 5. Juni um 12", DaySet(month=6, day=5), (time(12), time(0))),
    ("pt", "em junho", DaySet(month=6), ()),
    ("ru", "в понедельник в 9", DaySet(weekday=0), (time(9), time(21))),
])
def test_a_day_with_no_year_repeats_and_a_dial_hour_has_two_halves(
        facts, lang, text, day, times):
    _, found = facts(text, lang)
    assert [f.days for f in found if f.kind is Kind.DAY] == [day]
    assert [f.times for f in found if f.kind is Kind.CLOCK] == ([times] if times else [])


@pytest.mark.parametrize("text", ["next friday", "june 2019", "5 june 2019", "last march",
                                  "the week of june 15", "next week"])
def test_a_day_that_its_words_settle_is_fixed(facts, text):
    resolved, found = facts(text, "en")
    assert [f.days.spans for f in found] == [(res.value,) for _, res in resolved]


def test_tomorrow_just_after_midnight_has_a_second_date(facts):
    late = datetime(2017, 6, 28, 0, 30)
    _, found = facts("tomorrow at 8 am", "en", late)
    assert spans(solve(found, late)) == ["2017-06-28 08:00/2017-06-28 08:01",
                                         "2017-06-29 08:00/2017-06-29 08:01"]
    assert found[0].days.spans[0].start.datetime() == datetime(2017, 6, 29)


def test_tonight_just_after_midnight_can_be_the_night_that_runs(facts):
    late = datetime(2017, 6, 28, 0, 30)
    _, found = facts("tonight at 2", "en", late)
    assert spans(solve(found, late)) == ["2017-06-28 02:00/2017-06-28 02:01",
                                         "2017-06-29 02:00/2017-06-29 02:01"]


# "von zwei bis drei Uhr": the number in front is unread, so the clock behind it is the end of
# a range, and no time of its own
@pytest.mark.parametrize("lang,ends", [
    ("en", []), ("pt", []),
    ("de", ["drei Uhr", "sieben Uhr", "sieben Uhr"]), ("ru", ["пяти часов", "шести часов"])])
def test_each_match_of_the_probe_rows_is_a_fact_that_solves_to_its_span(facts, lang, ends):
    with (PROBES / f"{lang}.tsv").open(encoding="utf-8", newline="") as f:
        texts = [row["text"] for row in csv.DictReader(f, delimiter="\t",
                                                       quoting=csv.QUOTE_NONE)]
    seen, wrong, apart = 0, [], []
    for text in texts:
        resolved, found = facts(text, lang)
        for match, res in resolved:
            seen += 1
            end = next((end for end in ends if f" bis {end}" in text or f" до {end}" in text),
                       None)
            if end and match.construction == "clock_time" and not any(
                    f.match.construction == "clock_time" for f in found):
                apart.append(end)
                continue
            # "at half past three this afternoon" is one match and two facts with their
            # own words
            own = [f for f in found if match.span[0] <= f.match.span[0]
                   and f.match.span[1] <= match.span[1]]
            solutions = {s.span for s in islice(solve(own, TUESDAY), 40)}
            if res.value not in solutions:
                wrong.append((text, match.construction, str(res.value), len(own)))
    print(f"{lang}: {len(texts)} rows, {seen} matches")
    assert seen > 20
    assert wrong == []
    assert sorted(apart) == sorted(ends)


def test_a_night_word_reads_as_the_day_s_until_the_caller_gives_it_to_the_clock(facts):
    _, found = facts("friday at 2 at night", "en")
    given = [replace(f, part=f.part.on_the_date())
             if f.kind is Kind.PART and f.match.construction == "daypart_ref" else f
             for f in found]
    assert spans(islice(ahead(given), 1)) == ["2017-06-30 02:00/2017-06-30 02:01"]


def test_a_noon_word_beside_one_stays_in_the_facts(facts):
    _, found = facts("morgen um 1 Uhr mittags", "de")
    said = list(solve(found, TUESDAY))
    assert spans(said) == ["2017-06-28 01:00/2017-06-28 01:01",
                           "2017-06-28 13:00/2017-06-28 13:01"]
    assert [(f.part.word, reason) for f, reason in said[0].unused] == [
        ("mittags", SAYS_NOTHING)]


def test_a_clock_counted_back_from_one_is_said_as_twelve(facts):
    _, found = facts("morgen um halb eins", "de")
    assert [f.times for f in found if f.kind is Kind.CLOCK] == [(time(12, 30), time(0, 30))]


@pytest.mark.parametrize("lang, text, as_written", [
    # ruling 17: a lone spoken hour is open, and the clock word closes it in de
    ("en", "at 8", False), ("de", "um 9", False), ("de", "um 9 Uhr", True),
    ("de", "um halb drei Uhr", False), ("de", "um 12", True), ("pt", "às 10 e meia", False),
    # ruling 23: a digit clock is open but for a leading zero and the hour 12
    ("en", "wake me up at 6:30", False), ("en", "at 03:30", True), ("en", "at 12:30", True),
    ("pt", "às 8h30", True), ("pt", "às 8h", True), ("en", "at 8 utc", True),
    # "am" is a word of de, and it stands behind a written clock in real use
    ("de", "um 9:30 am", True),
])
def test_a_clock_that_stands_as_written(facts, lang, text, as_written):
    _, found = facts(text, lang)
    clock, = (f for f in found if f.kind is Kind.CLOCK)
    assert clock.as_written is as_written
    assert len(clock.times) == 2


@pytest.mark.parametrize("text, hour", [("às 9:30 am", 9), ("às 9:30 pm", 21)])
def test_am_and_pm_close_a_digit_clock(facts, text, hour):
    _, found = facts(text, "pt")
    assert [fact.times for fact in found if fact.kind is Kind.CLOCK] == [(time(hour, 30),)]


def test_a_part_of_the_day_that_no_match_reads_is_a_fact(facts):
    # ruling 27: es "madrugada a las 4:30" is a morning clock
    _, found = facts("madrugada a las 4:30", "es")
    assert {s.span.start.hour for s in islice(solve(found, TUESDAY), 9)} == {4}


@pytest.mark.parametrize("lang, text, word, times", [
    # a clause break: the evening can be another event
    ("en", "exam tomorrow at 9, in the evening we celebrate", "evening", (time(9), time(21))),
    ("pt", "amanhã às 8, à noite vamos ao cinema", "noite", (time(8), time(20))),
    # the night can be that of the day
    ("en", "at 2 tonight", "tonight", (time(2), time(14))),
    ("pt", "às 2 na noite de sexta", "noite", (time(2), time(14))),
])
def test_a_part_of_the_day_in_a_clock_match_is_a_fact_of_its_own(
        facts, lang, text, word, times):
    _, found = facts(text, lang)
    clock, = (f for f in found if f.kind is Kind.CLOCK)
    part, = (f for f in found if f.kind is Kind.PART)
    first, second = clock.match.span, part.match.span
    assert first[1] == second[0]
    assert set(clock.resolution.consumed).isdisjoint(part.resolution.consumed)
    assert clock.times == times
    assert part.part.word.endswith(word)


@pytest.mark.parametrize("lang, text, at", [
    ("en", "tomorrow at 8 pm", 20), ("de", "morgen um 8 Uhr morgens", 8),
    ("ru", "завтра в 8 утра", 8)])
def test_a_clock_with_its_half_of_the_day_is_one_fact(facts, lang, text, at):
    _, found = facts(text, lang)
    assert [f.times for f in found if f.kind is not Kind.DAY] == [(time(at),)]


@pytest.mark.parametrize("said, text, expected", [
    # ruling 40: twelve at night ends a day, the other small hours are on their date
    (datetime(2017, 6, 28, 0, 20), "at 12:30 at night", "2017-06-28 00:30/2017-06-28 00:31"),
    (datetime(2017, 6, 28, 23, 30), "at 12:30 at night", "2017-06-29 00:30/2017-06-29 00:31"),
    (datetime(2017, 6, 28, 1), "at 2 at night", "2017-06-28 02:00/2017-06-28 02:01"),
])
def test_the_night_that_runs_at_the_anchor(facts, said, text, expected):
    _, found = facts(text, "en", said)
    assert spans(islice(ahead(found, said), 1)) == [expected]
