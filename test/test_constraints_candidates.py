"""The candidates of a text, with the constraint core as the composer."""
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_candidates, extract_duration, extract_timespan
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
        timespan._compose, timespan._fold_year_holiday, timespan._fold_apposed_weekday))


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
