"""The candidates of a text, with the constraint core as the composer."""
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import (extract_candidates, extract_duration, extract_recurrence,
                         extract_timespan)
from chronologia.extract import timespan
from chronologia.extract.constraints.adapter import adapter

CASES = Path(__file__).parent / "constraints_cases.tsv"
#: the languages that show whether the core works where it was not built
HELD_BACK = {"es", "fr", "it", "nl", "pl"}


def _rows():
    rows = defaultdict(list)
    with CASES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if row["held"] == "0" and row["anchor"] != "none" \
                    and row["lang"] not in HELD_BACK:
                rows[row["lang"]].append((row["text"], datetime.fromisoformat(row["anchor"])))
    return rows


ROWS = _rows()


@pytest.fixture(autouse=True)
def core(monkeypatch):
    monkeypatch.setattr(timespan, "_compose", adapter(
        timespan._compose, timespan._fold_year_holiday, timespan._fold_apposed_weekday,
        timespan._spoken_hours.get,
        timespan._is_night_of_clock,
        timespan._fold_period_of_timed_weekday))


@pytest.mark.parametrize("lang", sorted(ROWS))
def test_the_first_candidate_is_the_reading(lang):
    differ, read = [], 0
    for text, anchor in ROWS[lang]:
        got, found = extract_timespan(text, lang, anchor), extract_candidates(text, lang, anchor)
        if got is None:
            continue    # a refused reading can still have parts among the candidates
        read += 1
        first = found[0].span if found else None
        # only extract_timespan adds a length: "friday at 9 for two hours"
        same = first and first.start == got.span.start if extract_duration(text, lang) \
            else first == got.span
        if not same:
            differ.append((text, str(got.span), [str(c.span) for c in found[:3]]))
    assert differ == []
    assert read


@pytest.mark.parametrize("lang, text", [
    ("en", "show me the camera footage from last week on friday at 9 am"),
    ("en", "email the notes from last week on friday at 9 am"),
    ("ru", "отправь отчёт за прошлую неделю в пятницу в 9 утра"),
])
def test_the_friday_of_the_past_week_of_a_thing_is_a_candidate(lang, text):
    found = [f"{c.span.start.datetime():%Y-%m-%d %H:%M}" for c in
             extract_candidates(text, lang, datetime(2026, 6, 10, 9))]
    assert found[0] == "2026-06-12 09:00"
    assert "2026-06-05 09:00" in found[1:]


@pytest.mark.parametrize("hour", [0, 9, 14])
@pytest.mark.parametrize("lang, text", [
    ("en", "at 12 at noon"), ("en", "at 12 at midnight"), ("de", "Mitternacht um 1")])
def test_noon_beside_a_clock_comes_first(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert extract_candidates(text, lang, anchor)[0].span \
        == extract_timespan(text, lang, anchor).span


@pytest.mark.parametrize("lang, text, start", [
    ("en", "tomorrow, friday, at 9 am we leave", datetime(2027, 2, 12, 9)),
    ("en", "we leave tomorrow, friday, at 9 am from porto", datetime(2027, 2, 12, 9)),
    ("en", "the day after tomorrow, saturday, at 2 pm they play chess", datetime(2027, 2, 13, 14)),
    ("de", "Morgen, Freitag, um 9 Uhr fahren wir nach Berlin", datetime(2027, 2, 12, 9)),
    ("pt", "amanhã, sexta, às 9h saímos", datetime(2027, 2, 12, 9)),
    ("ru", "послезавтра, в субботу, в 9 утра выезжаем", datetime(2027, 2, 13, 9)),
    # the clock of another day
    ("en", "exam tomorrow, friday; on monday at 9 am we celebrate", datetime(2027, 2, 12)),
])
def test_the_weekday_behind_a_day_word_belongs_to_it(lang, text, start):
    assert extract_timespan(text, lang, datetime(2027, 2, 11, 9)).span.start.datetime() == start


@pytest.mark.parametrize("text, lang, rule", [
    ("every day from 9 to 5", "en", "FREQ=DAILY;BYHOUR=9"),
    ("jeden Montag von 9 bis 17 Uhr eine Schulung", "de", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9"),
    ("todos os dias das 7 às 9 da manhã", "pt", "FREQ=DAILY;BYHOUR=7"),
])
def test_the_hours_of_a_rule_are_as_written(text, lang, rule):
    # at 13:04 a lone "at 9" is 21:00
    found = extract_recurrence(text, lang, datetime(2017, 6, 27, 13, 4))
    assert found[0].to_string().removeprefix("RRULE:") == rule


@pytest.mark.parametrize("lang, text, month, remainder", [
    # docs/extraction-dates.md: a month holds many fridays
    ("en", "friday evening in october", "2017-10-01 00:00", "friday evening"),
    ("en", "friday at 9 in october", "2017-10-01 00:00", "friday at 9"),
    ("en", "friday in october at 8 pm", "2017-10-01 00:00", "friday at 8 pm"),
    ("de", "Freitag im Oktober", "2017-10-01 00:00", "Freitag"),
    # another word takes the month from the weekday
    ("en", "friday evening next month we move", "2017-06-30 18:00", "next month we move"),
    ("en", "friday evening winter market", "2017-06-30 18:00", "winter market"),
])
def test_a_weekday_in_a_month_is_the_month(lang, text, month, remainder):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 13, 4))
    assert (f"{got.span.start.datetime():%Y-%m-%d %H:%M}", got.remainder) == (month, remainder)


@pytest.mark.parametrize("lang, text, start, remainder", [
    # a count beside a day: the written date comes first, and a day that contradicts refuses
    ("pt", "daqui a uma semana, sexta-feira 7 de julho", "2017-07-07 00:00", "daqui a uma semana"),
    ("en", "tomorrow in an hour", None, None),
    # an opening hour is a range with no end
    ("de", "morgen ab 9 uhr bin ich frei", "2017-06-28 09:00", "bin ich frei"),
    # a try and a length are no hour
    ("pt", "hoje à primeira", "2017-06-27 00:00", "à primeira"),
    ("pt", "amanhã jornada de 8h", "2017-06-28 00:00", "jornada de 8h"),
    # a pass has moved these to a day that is over
    ("en", "I have been here since january", "2017-01-01 00:00", "I have been here since"),
    ("en", "june 30 one week before", "2017-06-23 00:00", ""),
])
def test_words_that_the_old_passes_read(lang, text, start, remainder):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 13, 4))
    assert (got and f"{got.span.start.datetime():%Y-%m-%d %H:%M}",
            got and got.remainder) == (start, remainder)
