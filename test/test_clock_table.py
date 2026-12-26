"""A clock beside a word for the evening or the night, in each hour of the clock.

``clock_table.tsv`` has one row for each frame and anchor:

- ``text``: the sentence, where ``{h}`` is the spoken hour (its noun does not
  always agree with the hour);
- ``part``: ``night``, ``evening`` or ``afternoon``, the part of the day that
  the text names;
- ``day``: the days from the anchor to the day that the text names, or empty;
- ``open``: the hours that no ruling settles, as ``<hour>=<reading>`` with a
  space between two hours.  A reading is ``none``, or its start, then
  ``/<minutes>`` when it is not one minute long, then ``~<remainder>`` with
  ``_`` for a space.  It is the reading that must not change without a ruling,
  not a right one.  Ruling 43 names the reason for each group;
- ``wrong``: the hours with a wrong start, a wrong end or a word that stays in
  the remainder, as ``<issue>:<hours>`` with a space
  between two issues.  Each is a strict xfail, so the run is red when a change
  repairs the reading, and that change takes the hour out of the row.

The expected time of every other hour comes from the rulings in
``docs/rulings.md`` and from the night bands in ``part_of_day.json`` of each
locale, which quote their source.  It does not come from a reading of this
library.
"""
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_recurrence, extract_timespan
from chronologia.dayparts import DAY_PARTS
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.timespan import LOCALE_DIR

URL = "https://github.com/TigreGotico/chronologia/issues/"
#: the issue of the frames and sentences that have no issue of their own
OPEN = 2108
with open(Path(__file__).with_name("clock_table.tsv"), encoding="utf-8", newline="") as f:
    ROWS = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


HOURS = {"night": range(1, 13), "evening": range(5, 13),
         "afternoon": [*range(1, 9), 12]}


#: language -> the night bands of its words
BANDS = {path.parent.name: json.loads(path.read_text(encoding="utf-8"))["night"]
         for path in Path(LOCALE_DIR).glob("*/part_of_day.json")}

#: language -> the hours that its speakers do not say with a night word: a clock
#: with one of them names no time (docs/languages/da.md)
UNSAID = {"da": range(6, 11)}

SMALL_HOURS = "it names the small hours, so no hour beside it is in the evening"
THIS_NIGHT = "it names this night, and the table has no row for that"
NO_SOURCE = "no source names this form of the night word"
#: the night words of the vocabulary that take no band, in the locales with a file
WITHOUT_BAND = {
    ("ca", "matinada"): SMALL_HOURS, ("es", "madrugada"): SMALL_HOURS,
    ("gl", "madrugada"): SMALL_HOURS, ("hu", "hajnal"): SMALL_HOURS,
    ("pt", "madrugada"): SMALL_HOURS, ("pt", "madrugadas"): SMALL_HOURS,
    ("en", "tonight"): THIS_NIGHT, ("it", "stanotte"): THIS_NIGHT,
    ("nl", "vannacht"): THIS_NIGHT, ("sq", "sonte"): THIS_NIGHT,
    ("sv", "inatt"): THIS_NIGHT,
    ("bg", "нощем"): NO_SOURCE, ("nb", "natta"): NO_SOURCE,
    ("nn", "natt"): NO_SOURCE, ("ro", "noapte"): NO_SOURCE,
    **{("oc", word): THIS_NIGHT for word in
       ("anuèch", "anuèit", "anuòch", "anèch", "anèit", "anèt")},
    **{("oc", word): NO_SOURCE for word in ("nuèit", "nuòch", "nèch", "nèit", "nèt")},
}
#: the locales with a night word and no file, because the table has no night row
#: for them, or because no source gives the hours (be)
WITHOUT_FILE = set("""an ar az be bn cy eu fa fil fy ha he hi hy id is ja ka kab lt lv ms mwr
                      sw ta th vi zh""".split())


def night_words(lang):
    """The words that make a clock a night clock, and those of a part of the day
    that holds 00:00 and 02:00."""
    spec = load_lang_spec(lang)
    parts = {word for word, part in spec.dayparts.items()
             if DAY_PARTS[part].end.hour > 2
             and (DAY_PARTS[part].start.hour == 0 or DAY_PARTS[part].crosses_midnight)}
    return parts | spec.night_meridiems | spec.am_night_meridiems | spec.tonight_words


def night_half(hour, band):
    """Ruling 43: 0 when the morning reading of ``hour`` is in the band or nearer
    to it, 12 when the evening reading is.  When both are equally near, the
    dictionary band of ``tie`` picks, and None means that the file has none."""
    start, end = (int(band[key][:2]) for key in ("start", "end"))
    length = (end - start) % 24

    def key(clock):
        passed = (clock - start) % 24
        return passed >= length, min(abs(passed - length), 24 - passed)

    morning, evening = key(hour), key(hour + 12)
    if morning == evening:
        return night_half(hour, band["tie"]) if "tie" in band else None
    return 0 if morning < evening else 12


def expected(hour, part, day, anchor, half=12):
    """The hour is in the second half of the day, but beside a night word 1 to 5
    are small hours (ruling 40) and the band picks the ``half`` for 6 to 8
    (ruling 43).  Twelve is noon beside a word for the afternoon and the midnight
    that ends the day beside the others.  Ruling C: with no day word, the time is
    the next one after the anchor."""
    if hour == 12:
        hour = 12 if part == "afternoon" else 24
    elif part != "night" or hour > 8:
        hour += 12
    elif hour > 5:
        hour += half
    start = anchor.replace(hour=0, minute=0) + timedelta(days=int(day or 0), hours=hour)
    return start if day or start > anchor else start + timedelta(days=1)


def night_band(row):
    """The band of the night word in the row, or None for a locale with no band."""
    text = " {} ".format(row["text"].replace("'", " "))
    found = [band for band in BANDS.get(row["lang"], [])
             if any(f" {word} " in text for word in band["words"])]
    assert len(found) == (row["lang"] in BANDS), row
    return found[0] if found else None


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
    band = night_band(row) if row["part"] == "night" else None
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
        half = night_half(hour, band) if band and hour < 12 else 12
        want = (expected(hour, row["part"], row["day"], anchor, half), 1, "")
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
    """Ruling 43: a change of one of these needs a ruling first."""
    assert {hour: reading(row, hour) for hour in open_hours(row)} == open_hours(row)


@pytest.mark.parametrize("row,hour", [
    pytest.param(row, hour, id=f"{name(row)}-{hour}",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=URL + issue))
    for row in ROWS for hour, issue in wrong_hours(row).items()])
def test_clock_beside_a_part_of_the_day_reads_wrong(row, hour):
    assert misread(row, [hour]) == []


@pytest.mark.parametrize("lang,band", [
    pytest.param(lang, band, id=f"{lang}-{band['words'][0]}")
    for lang, bands in sorted(BANDS.items()) for band in bands])
def test_a_night_band_agrees_with_the_older_rulings(lang, band):
    """Ruling 40 gives the small hours for 1 to 5, and ruling 36 the evening for
    9 to 11.  21:00 and 09:00 are equally near to a band of 00:00 to 06:00."""
    assert band["source"]
    assert [night_half(hour, band) for hour in range(1, 6)] == [0] * 5
    assert [night_half(hour, band) for hour in (10, 11)] == [12, 12]
    assert night_half(9, band) in ((None,) if (band["start"], band["end"]) == ("00:00", "06:00") else (12,))


@pytest.mark.parametrize("lang,hours", [
    ("de", [0, 0, 0]), ("nl", [0, 0, 0]), ("fr", [0, 0, 12]), ("en", [12, 12, 12]),
    ("es", [12, 12, 12]), ("ru", [0, 12, 12]), ("sk", [0, None, 12]), ("ko", [None, 12, 12]),
    ("mk", [0, 0, None]), ("pl", [0, 0, 12]), ("hr", [0, 12, 12]),
])
def test_the_band_picks_the_half_of_six_seven_and_eight(lang, hours):
    assert [night_half(hour, BANDS[lang][0]) for hour in (6, 7, 8)] == hours


def test_each_night_word_has_a_band_or_a_reason():
    """The words of ``part_of_day.json`` have the form of the vocabulary files."""
    langs = {path.parent.name for path in Path(LOCALE_DIR).glob("*/*.voc")}
    words = {lang: night_words(lang) for lang in langs}
    assert {lang for lang in langs if words[lang]} - set(BANDS) == WITHOUT_FILE
    assert {(lang, word) for lang, bands in BANDS.items()
            for word in words[lang] - {w.casefold() for band in bands for w in band["words"]}
            } == set(WITHOUT_BAND)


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
    ("nl", "om 6 uur 's nachts", at(28, 6), at(28, 6, 1), 2095),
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
