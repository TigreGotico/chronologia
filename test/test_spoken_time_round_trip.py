"""Read each clock time that ``spoken_time`` writes again with ``extract_timespan``.

The grid holds the 12-hour clock with a day period. A reading passes when the
start of the span has the hour and the minute that the writer got. The known
misses are in test/data/spoken_time_round_trip_misses.json. A new miss fails
``test_no_new_miss``; a stored miss that reads right fails
``test_no_stale_miss``. Regenerate the file with:

    python test/test_spoken_time_round_trip.py --update
"""
import glob
import json
import os
import sys
from datetime import datetime
from functools import lru_cache

import pytest

from chronologia import extract_timespan
from chronologia.spoken import UnsupportedForm, spoken_time, writes

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MISSES = os.path.join(_ROOT, "test", "data",
                       "spoken_time_round_trip_misses.json")
ANCHOR = datetime(2026, 6, 1)
MINUTES = (0, 5, 15, 20, 30, 45)
# The 12-hour forms carry the day period: with no period they are ambiguous.
FORMS = (("digits", "12h", True), ("phrase", "12h", True))
# The 24-hour form reads with the article of the hour, so only a language
# whose writer gives that article has it here.
FORMS_24H = {"es": (("digits", "24h", False),)}

TAGS = sorted({tag
               for path in glob.glob(os.path.join(
                   _ROOT, "chronologia", "locale", "*", "spoken.json"))
               for tag in json.load(open(path, encoding="utf8"))["tags"]
               if writes(tag)})


@lru_cache(maxsize=None)
def _read(text: str, language: str):
    # The region of a tag changes only the number scale of the reader, never
    # a clock time, so one reading per language serves every region.
    found = extract_timespan(text, language, ANCHOR)
    start = found.span.start_datetime if found else None
    return None if start is None else (start.hour, start.minute)


def grid(tag: str):
    """(key, text, reading) for each clock time that the tag writes."""
    language = tag.split("-")[0]
    for style, clock, period in FORMS + FORMS_24H.get(language, ()):
        for hour in range(24):
            for minute in MINUTES:
                # Ruling 17: a twelve with minutes and no day period is the
                # next of noon and midnight, so the text has two readings.
                if clock == "24h" and hour == 12 and minute:
                    continue
                try:
                    text = spoken_time(tag, hour, minute, clock=clock,
                                       style=style, period=period,
                                       standalone=True)
                except UnsupportedForm:
                    continue
                key = f"{hour:02d}:{minute:02d} {style} {clock}"
                yield key, text, _read(text, language), (hour, minute)


@lru_cache(maxsize=None)
def misses(tag: str) -> tuple:
    return tuple(sorted(key for key, _, got, want in grid(tag)
                        if got != want))


def _stored() -> dict:
    with open(_MISSES, encoding="utf8") as fh:
        return json.load(fh)


def stored(tag: str) -> set:
    """The stored misses of a tag; a regional tag with no entry has the base list."""
    table = _stored()
    return set(table.get(tag, table.get(tag.split("-")[0], ())))


@pytest.mark.parametrize("tag", TAGS)
def test_no_new_miss(tag):
    new = set(misses(tag)) - stored(tag)
    assert not new, sorted(new)


@pytest.mark.parametrize("tag", TAGS)
def test_no_stale_miss(tag):
    stale = stored(tag) - set(misses(tag))
    assert not stale, f"reads right now, remove from the file: {sorted(stale)}"


def test_stored_tags_are_written():
    assert set(_stored()) <= set(TAGS)


ISSUE = "https://github.com/TigreGotico/chronologia/issues/1993"
#: The standalone 24-hour digits forms that read back, by language.
READ_24H = {"ca": {(0, 0), (1, 0), (13, 0), (23, 0)},
            "gl": {(0, 0), (1, 0)}}
CLOCKS_24H = [(hour, minute) for hour in (0, 1, 13, 23)
              for minute in (0, 5, 30, 45)]


@pytest.mark.parametrize("language,clock", [
    pytest.param(language, clock, marks=() if clock in reads else
                 pytest.mark.xfail(strict=True, raises=AssertionError,
                                   reason=ISSUE))
    for language, reads in READ_24H.items() for clock in CLOCKS_24H])
def test_standalone_24h_reads_back(language, clock):
    text = spoken_time(language, *clock, standalone=True)
    assert _read(text, language) == clock


@pytest.mark.parametrize("clock", CLOCKS_24H)
def test_standalone_24h_has_no_asturian_reading(clock):
    assert _read(spoken_time("ast", *clock, standalone=True), "ast") is None


if __name__ == "__main__" and sys.argv[1:] == ["--update"]:
    table = {}
    for tag in TAGS:
        base = tag.split("-")[0]
        if tag == base:
            if misses(tag):
                table[tag] = list(misses(tag))
        elif misses(tag) != misses(base):
            table[tag] = list(misses(tag))
    with open(_MISSES, "w", encoding="utf8") as fh:
        json.dump(table, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{len(TAGS)} tags in, {len(table)} tags with misses out, "
          f"{sum(map(len, table.values()))} misses")
