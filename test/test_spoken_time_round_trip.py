"""Read each clock time that ``spoken_time`` writes again with ``extract_timespan``.

The grid holds the 12-hour clock with a day period, in the standalone form and
in the at form (the keys that end in "at"). A reading passes when the
start of the span has the hour and the minute that the writer got. The known
misses are in test/data/spoken_time_round_trip_misses.json. A new miss fails
``test_no_new_miss``; a stored miss that reads right fails
``test_no_stale_miss``. The issues #1983, #1991, #2009, #2062 and #2143 hold most of
the misses of the at form. Regenerate the file with:

    python test/test_spoken_time_round_trip.py --update
"""
import glob
import json
import os
import sys
from datetime import datetime
from functools import lru_cache
from itertools import product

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
FORMS_24H = dict.fromkeys(("an", "ca", "es", "gl", "it"), (("digits", "24h", False),))

# A locale with no lang.json (bs, lb) has a writer and no reader.
TAGS = sorted({tag
               for path in glob.glob(os.path.join(
                   _ROOT, "chronologia", "locale", "*", "spoken.json"))
               if os.path.exists(os.path.join(os.path.dirname(path), "lang.json"))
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
    forms = FORMS + FORMS_24H.get(language, ())
    for (style, clock, period), at, hour, minute in product(
            forms, (False, True), range(24), MINUTES):
        # Ruling 17: a twelve with minutes and no day period is the
        # next of noon and midnight, so the text has two readings.
        if clock == "24h" and hour == 12 and minute:
            continue
        try:
            text = spoken_time(tag, hour, minute, clock=clock, style=style,
                               period=period, at=at, standalone=not at)
        except UnsupportedForm:
            continue
        key = f"{hour:02d}:{minute:02d} {style} {clock}" + " at" * at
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


CLOCKS_24H = [(hour, minute) for hour in (0, 1, 13, 23)
              for minute in (0, 5, 30, 45)]


@pytest.mark.parametrize("clock", CLOCKS_24H)
@pytest.mark.parametrize("language", ["ca", "gl"])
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
