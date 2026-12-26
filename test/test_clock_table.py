"""A clock beside a word for the evening or the night, in each hour of the clock.

``clock_table.tsv`` has one row for each frame and anchor:

- ``text``: the sentence, where ``{h}`` is the spoken hour (its noun does not
  always agree with the hour);
- ``part``: ``morning``, ``afternoon``, ``evening`` or ``night``, the part of the day that
  the text names;
- ``day``: the days from the anchor to the day that the text names, or empty;
- ``open``: the hours that no ruling settles, as ``<hour>=<reading>`` with a
  space between two hours.  A reading is ``none``, or its start, then
  ``/<minutes>`` when it is not one minute long, then ``~<remainder>`` with
  ``_`` for a space.  It is the reading that must not change without a ruling,
  not a right one.  Ruling 40 names the reason for each group;
- ``wrong``: the hours with a wrong start, a wrong end or a word that stays in
  the remainder, as ``<issue>:<hours>`` with a space
  between two issues.  Each is a strict xfail, so the run is red when a change
  repairs the reading, and that change takes the hour out of the row.

The expected time of every other hour comes from the rulings in
``docs/rulings.md``, never from a reading of this library.
"""
import csv
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_recurrence, extract_timespan

URL = "https://github.com/TigreGotico/chronologia/issues/"
#: the issue of the frames and sentences that have no issue of their own
OPEN = 2108
with open(Path(__file__).with_name("clock_table.tsv"), encoding="utf-8", newline="") as f:
    ROWS = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


HOURS = {"morning": range(4, 12), "afternoon": [*range(1, 9), 12],
         "evening": range(5, 13), "night": range(1, 13)}

#: language -> the hours that its speakers do not say with a night word: a clock
#: with one of them names no time (docs/languages/da.md)
UNSAID = {"da": range(6, 11)}


def expected(hour, part, day, anchor):
    """The hour is in the first half of the day beside a word for the morning, and
    from 1 to 5 beside a night word (ruling 40).  Twelve is noon beside a word for
    the afternoon and the midnight that ends the day beside the evening and the
    night.  Ruling C: with no day word, the time is the next one after the
    anchor."""
    if hour == 12:
        hour = 12 if part == "afternoon" else 24
    elif part != "morning" and (part != "night" or hour > 5):
        hour += 12
    start = anchor.replace(hour=0, minute=0) + timedelta(days=int(day or 0), hours=hour)
    return start if day or start > anchor else start + timedelta(days=1)


def wrong_hours(row):
    return {int(hour): issue for issue, hours in
            (entry.split(":") for entry in row["wrong"].split())
            for hour in hours.split(",")}


def open_hours(row):
    return {int(hour): reading for hour, reading in
            (entry.split("=") for entry in row["open"].split())}


def read(row, hour):
    """The start, the length in minutes and the remainder, or None."""
    found = extract_timespan(row["text"].format(h=hour), row["lang"],
                             datetime.fromisoformat(row["anchor"]))
    if not found:
        return None
    start = found.span.start.datetime()
    length = found.span.end.datetime() - start
    return start, length // timedelta(minutes=1), found.remainder


def reading(row, hour):
    got = read(row, hour)
    if not got:
        return "none"
    start, minutes, left = got
    return (f"{start:%m-%dT%H:%M}" + (f"/{minutes}" if minutes != 1 else "")
            + (f"~{left}" if left else "")).replace(" ", "_")


def misread(row, hours):
    """The hours with another reading than one minute at the expected time, and
    with no word left.  An unsaid hour leaves the day that the text names, or
    nothing, and the clock stays in the remainder."""
    anchor = datetime.fromisoformat(row["anchor"])
    unsaid = UNSAID.get(row["lang"], ()) if row["part"] == "night" else ()
    out = []
    for hour in hours:
        got = read(row, hour)
        if hour in unsaid:
            midnight = anchor.replace(hour=0, minute=0)
            want = (midnight + timedelta(days=int(row["day"])), 24 * 60) if row["day"] else None
            if (got and got[:2]) != want or got and str(hour) not in got[2]:
                out.append((row["text"], hour, str(got), str(want)))
            continue
        want = (expected(hour, row["part"], row["day"], anchor), 1, "")
        if got != want:
            out.append((row["text"], hour, str(got), str(want)))
    return out


def name(row):
    return f"{row['lang']}-{row['text']}-{row['anchor'][11:]}"


@pytest.mark.parametrize("row", [pytest.param(r, id=name(r)) for r in ROWS])
def test_clock_beside_a_part_of_the_day(row):
    skipped = {*wrong_hours(row), *open_hours(row)}
    assert misread(row, [h for h in HOURS[row["part"]] if h not in skipped]) == []


@pytest.mark.parametrize("row", [pytest.param(r, id=name(r)) for r in ROWS if r["open"]])
def test_an_open_hour_keeps_its_reading(row):
    """Ruling 40: a change of one of these needs a ruling first."""
    assert {hour: reading(row, hour) for hour in open_hours(row)} == open_hours(row)


@pytest.mark.parametrize("row,hour", [
    pytest.param(row, hour, id=f"{name(row)}-{hour}",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=URL + issue))
    for row in ROWS for hour, issue in wrong_hours(row).items()])
def test_clock_beside_a_part_of_the_day_reads_wrong(row, hour):
    assert misread(row, [hour]) == []


NOON = datetime(2017, 6, 27, 13, 4)


def at(day, hour, minute=0):
    return datetime(2017, 6, day, hour, minute)


def wrong(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}{issue}")


# A clock is one minute long, and a range ends with the minute of its last clock.
SPANS = [
    ("de", "heute Nacht um 9 Uhr", at(27, 21), at(27, 21, 1), None),
    ("de", "um 9 Uhr heute Nacht", at(27, 21), at(27, 21, 1), OPEN),
    ("fr", "cette nuit à 11 heures", at(27, 23), at(27, 23, 1), None),
    ("fr", "à 11 heures cette nuit", at(27, 23), at(27, 23, 1), OPEN),
    ("en", "tonight from 11 to 2", at(27, 23), at(28, 2, 1), None),
    ("de", "heute Nacht von 11 bis 2 Uhr", at(27, 23), at(28, 2, 1), OPEN),
    ("nl", "vannacht van 11 tot 2", at(27, 23), at(28, 2, 1), OPEN),
    ("en", "8 o'clock at night to 10 o'clock", at(27, 20), at(27, 22, 1), OPEN),
    ("en", "from 8 at night to 10", at(27, 20), at(27, 22, 1), OPEN),
    ("cs", "v 11 v noci, zítra jedeme", at(27, 23), at(27, 23, 1), None),
    ("de", "um 11 Uhr nachts, morgen fahren wir", at(27, 23), at(27, 23, 1), 2096),
    ("nl", "om 11 uur 's nachts, morgen gaan we weg", at(27, 23), at(27, 23, 1), 2096),
    ("es", "a las 11 de la noche, mañana viajamos", at(27, 23), at(27, 23, 1), 2096),
    ("fr", "à 11 heures de la nuit, demain on part", at(27, 23), at(27, 23, 1), 2096),
    ("it", "alle 11 di notte, domani partiamo", at(27, 23), at(27, 23, 1), 2096),
    ("pt", "às 11 da noite, amanhã viajamos", at(27, 23), at(27, 23, 1), 2096),
    ("pl", "o 11 w nocy, jutro jedziemy", at(27, 23), at(27, 23, 1), 2096),
    ("ru", "в 11 часов ночи, завтра едем", at(27, 23), at(27, 23, 1), 2096),
    ("da", "klokken 11 om natten, i morgen rejser vi", at(27, 23), at(27, 23, 1), 2096),
    ("en", "at 11 at night, tomorrow we travel", at(27, 23), at(27, 23, 1), 2096),
    ("de", "um 11 Uhr in der Nacht auf Samstag", at(30, 23), at(30, 23, 1), 2080),
    ("de", "in der Nacht auf Samstag um 11 Uhr", at(30, 23), at(30, 23, 1), 2080),
    ("nl", "om 11 uur in de nacht op zaterdag", at(30, 23), at(30, 23, 1), 2080),
    ("nb", "klokka 11 om natten til lørdag", at(30, 23), at(30, 23, 1), 2080),
]


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param(*row, id=row[1], marks=[wrong(issue)] if issue else [])
    for *row, issue in SPANS])
def test_sentence(lang, text, start, end):
    found = extract_timespan(text, lang, NOON)
    assert (found.span.start.datetime(), found.span.end.datetime()) == (start, end)


@pytest.mark.parametrize("lang,text,length", [
    ("nl", "ik heb vannacht 9 uur geslapen", "9 uur"),
    ("fr", "cette nuit 9 heures de sommeil", "9 heures"),
])
@wrong(OPEN)
def test_a_length_beside_a_night_is_no_clock(lang, text, length):
    assert length in extract_timespan(text, lang, NOON).remainder


@pytest.mark.parametrize("text,hour", [
    ("at 11 at night every friday", 23),
    ("every friday at 11 at night", 23),
    ("at 8 o'clock at night every friday", 20),
])
@wrong(2097)
def test_a_rule_keeps_the_night_of_its_clock(text, hour):
    assert extract_recurrence(text, "en", NOON)[0].to_string() == (
        f"FREQ=WEEKLY;BYDAY=FR;BYHOUR={hour}")
