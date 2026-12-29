"""An hour from 21 to 23 beside a night word whose band starts at midnight.

Ruling 40 gives 9, 10 and 11 beside such a word to the evening, so 21, 22 and
23 name the same times: de "heute Nacht um 11" and "heute Nacht um 23 Uhr".

Every expected instant is worked out by hand from the anchor.  1 June 2026 is a
Monday, and Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan

URL = "https://github.com/TigreGotico/chronologia/issues/"
#: the night is running at 00:30 and 03:00, and has not begun at the others
ANCHORS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, 0, 30), datetime(2026, 6, 1, 3), datetime(2026, 6, 1, 9),
    datetime(2026, 6, 1, 14), datetime(2026, 6, 1, 22)], ids=lambda a: f"{a:%H:%M}")


def _wrong(issue):
    return pytest.mark.xfail(strict=True, raises=(AssertionError, AttributeError),
                             reason=f"{URL}{issue}")


def _read(lang, text, anchor):
    found = extract_timespan(text, lang, anchor)
    return found.span.start.datetime(), found.span.end.datetime(), found.remainder


def _minute(start):
    return start, start + timedelta(minutes=1)


@ANCHORS
@pytest.mark.parametrize("lang,text,day,hour,rest", [
    ("de", "heute nacht um 23 uhr", 1, 23, ""),
    ("de", "um 23 uhr heute nacht", 1, 23, ""),
    ("de", "heute nacht um 21 uhr", 1, 21, ""),
    ("de", "morgen nacht um 22 uhr", 2, 22, ""),
    ("de", "freitag nacht um 22 uhr", 5, 22, ""),
    ("de", "um 22 uhr freitag nacht", 5, 22, ""),
    ("de", "freitag in der nacht um 23 uhr", 5, 23, ""),
    ("de", "am 5. juni in der nacht um 23 uhr", 5, 23, ""),
    ("de", "um 23 uhr am 5. juni in der nacht", 5, 23, ""),
    ("de", "um 23 uhr in der nacht", 1, 23, ""),
    ("de", "heute nacht um 11 uhr abends", 1, 23, ""),
    ("de", "erinnere mich heute nacht um 23 uhr an die wäsche", 1, 23,
     "erinnere mich an die wäsche"),
    ("nl", "vannacht om 23 uur", 1, 23, ""),
    ("nl", "morgennacht om 21 uur", 2, 21, ""),
    ("nl", "vrijdagnacht om 22 uur", 5, 22, ""),
    ("da", "klokken 23 i nat", 1, 23, ""),
    ("da", "fredag nat klokken 23", 5, 23, ""),
    ("sv", "klockan 23 i natt", 1, 23, ""),
    ("sv", "fredag natt klockan 22", 5, 22, ""),
    ("nb", "klokken 23 i natt", 1, 23, ""),
    ("nb", "fredag natt klokken 22", 5, 22, ""),
    ("fr", "cette nuit à 23 heures", 1, 23, ""),
    ("fr", "à 23 heures cette nuit", 1, 23, ""),
    ("fr", "vendredi dans la nuit à 22 heures", 5, 22, ""),
    ("fr", "cette nuit à 11 heures du soir", 1, 23, ""),
])
def test_the_evening_part_of_the_night(lang, text, day, hour, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(datetime(2026, 6, day, hour)), rest)


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("de", "gestern nacht um 23 uhr"),
    ("nl", "gisternacht om 23 uur"),
])
def test_the_night_of_yesterday(lang, text, anchor):
    assert _read(lang, text, anchor) == (*_minute(datetime(2026, 5, 31, 23)), "")


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("de", "heute nacht um 2 uhr"),
    ("nl", "vannacht om 2 uur"),
    ("fr", "cette nuit à 2 heures"),
])
def test_the_small_hours_stay_in_the_night(lang, text, anchor):
    day = 1 if anchor.hour < 2 else 2
    assert _read(lang, text, anchor) == (*_minute(datetime(2026, 6, day, 2)), "")


@ANCHORS
def test_the_minutes_stay(anchor):
    assert _read("fr", "cette nuit à 23 h 30", anchor)[:2] == _minute(
        datetime(2026, 6, 1, 23, 30))


@pytest.mark.parametrize("lang,text", [
    ("de", "heute nacht um 13 uhr"),
    ("fr", "cette nuit à 13 heures"),
])
def test_an_afternoon_is_in_no_night(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 14)) is None


@pytest.mark.parametrize("lang,text", [
    ("de", "jede nacht um 23 uhr"),
    ("nl", "elke nacht om 23 uur"),
])
def test_a_rule_of_every_night(lang, text):
    assert extract_recurrence(text, lang, datetime(2026, 6, 1, 14))[0].to_string() == (
        "FREQ=DAILY;BYHOUR=23")


@ANCHORS
@_wrong(2470)
@pytest.mark.parametrize("lang,text", [
    ("ru", "сегодня ночью в 23:00"),
    ("ru", "сегодня ночью в 22:00"),
    ("uk", "сьогодні вночі о 23:00"),
    ("uk", "сьогодні вночі о 22:00"),
])
def test_a_night_named_from_the_day_before_it(lang, text, anchor):
    hour = int(text[-5:-3])
    assert _read(lang, text, anchor)[:2] == _minute(datetime(2026, 6, 1, hour))


@_wrong(2084)
@pytest.mark.parametrize("lang,text", [
    ("de", "letzte nacht um 23 uhr"),
    ("nl", "afgelopen nacht om 23 uur"),
])
def test_the_last_night(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[:2] == _minute(
        datetime(2026, 5, 31, 23))
