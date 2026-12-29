"""An hour from 21 to 23 beside a night word whose band starts at midnight.

Ruling 40 gives 9, 10 and 11 beside such a word to the evening, so 21, 22 and
23 name the same times: de "heute Nacht um 11" and "heute Nacht um 23 Uhr".

Every expected instant is worked out by hand from the anchor.  1 June 2026 is a
Monday, and Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans

URL = "https://github.com/TigreGotico/chronologia/issues/"
#: the night is running at 00:30 and 03:00, and has not begun at the others
ANCHORS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, 0, 30), datetime(2026, 6, 1, 3), datetime(2026, 6, 1, 9),
    datetime(2026, 6, 1, 14), datetime(2026, 6, 1, 22),
    datetime(2026, 6, 1, 23, 30)], ids=lambda a: f"{a:%H:%M}")


def _wrong(issue):
    return pytest.mark.xfail(strict=True, raises=(AssertionError, AttributeError),
                             reason=f"{URL}{issue}")


def _read(lang, text, anchor):
    found = extract_timespan(text, lang, anchor)
    return found.span.start.datetime(), found.span.end.datetime(), found.remainder


def _minute(start):
    return start, start + timedelta(minutes=1)


_NEXT_NIGHT = {"um 23 uhr in der nacht", "vannacht om 23 uur", "klokken 23 i nat",
               "klockan 23 i natt", "klokken 23 i natt"}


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
    ("de", "in der nacht des 5. juni um 22 uhr", 5, 22, "in"),
    ("de", "in der nacht am freitag um 23 uhr", 5, 23, "in"),
    ("de", "heute nacht um 22 uhr dienst, morgen frei", 1, 22, "dienst, morgen frei"),
    ("de", "erinnere mich heute nacht um 23 uhr an die wäsche", 1, 23,
     "erinnere mich an die wäsche"),
    ("nl", "vannacht om 23 uur", 1, 23, ""),
    ("nl", "morgennacht om 21 uur", 2, 21, ""),
    ("nl", "vrijdagnacht om 22 uur", 5, 22, ""),
    ("nl", "op vrijdag in de nacht om 23 uur", 5, 23, ""),
    ("nl", "in de nacht van vrijdag om 23 uur", 5, 23, "in"),
    ("nl", "morgen in de nacht om 22 uur", 2, 22, ""),
    ("da", "klokken 23 i nat", 1, 23, ""),
    ("da", "fredag nat klokken 23", 5, 23, ""),
    ("sv", "klockan 23 i natt", 1, 23, ""),
    ("sv", "fredag natt klockan 22", 5, 22, ""),
    ("nb", "klokken 23 i natt", 1, 23, ""),
    ("nb", "fredag natt klokken 22", 5, 22, ""),
    ("fr", "cette nuit à 23 heures", 1, 23, ""),
    ("fr", "à 23 heures cette nuit", 1, 23, ""),
    ("fr", "vendredi dans la nuit à 22 heures", 5, 22, ""),
    ("fr", "la nuit de vendredi à 23 heures", 5, 23, ""),
    ("fr", "la nuit du 5 juin à 22 heures", 5, 22, ""),
    ("it", "venerdì notte alle 23", 5, 23, ""),
    ("it", "domani notte alle 22", 2, 22, ""),
    ("it", "la notte di venerdì alle 23", 5, 23, ""),
    ("fr", "cette nuit à 11 heures du soir", 1, 23, ""),
])
def test_the_evening_part_of_the_night(lang, text, day, hour, rest, anchor):
    # an hour that has passed is that of the next night, where no word names today
    if anchor > datetime(2026, 6, day, hour) and text in _NEXT_NIGHT:
        day += 1
    assert _read(lang, text, anchor) == (*_minute(datetime(2026, 6, day, hour)), rest)


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("de", "gestern nacht um 23 uhr"),
    ("nl", "gisternacht om 23 uur"),
    ("it", "ieri notte alle 23"),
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


@pytest.mark.parametrize("lang,text,rule", [
    ("de", "jede nacht um 22 uhr", "FREQ=DAILY;BYHOUR=22"),
    ("de", "jede nacht um 23 uhr", "FREQ=DAILY;BYHOUR=23"),
    ("de", "jede nacht im juni um 22 uhr", "FREQ=DAILY;BYMONTH=6;BYHOUR=22"),
    ("de", "jede nacht um 22 uhr im juni", "FREQ=DAILY;BYMONTH=6;BYHOUR=22"),
    ("de", "jeden freitag in der nacht um 22 uhr", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=22"),
    ("nl", "elke nacht om 22 uur", "FREQ=DAILY;BYHOUR=22"),
    ("nl", "elke nacht om 23 uur", "FREQ=DAILY;BYHOUR=23"),
    ("nl", "elke nacht in juni om 22 uur", "FREQ=DAILY;BYMONTH=6;BYHOUR=22"),
    ("nl", "elke nacht om 22 uur in juni", "FREQ=DAILY;BYMONTH=6;BYHOUR=22"),
    ("da", "hver nat klokken 22", "FREQ=DAILY;BYHOUR=22"),
    ("nb", "hver natt klokken 22", "FREQ=DAILY;BYHOUR=22"),
])
def test_a_rule_of_every_night(lang, text, rule):
    assert extract_recurrence(text, lang, datetime(2026, 6, 1, 14))[0].to_string() == rule


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    # the day is that of the noun, not of the night
    ("de", "morgen dienst in der nacht um 22 uhr"),
    ("de", "freitag feier in der nacht um 23 uhr"),
    ("nl", "morgen vlucht in de nacht om 22 uur"),
    ("it", "domani turno di notte alle 22"),
    # the night before Friday
    ("de", "in der nacht auf freitag um 23 uhr"),
    ("nl", "in de nacht op vrijdag om 23 uur"),
])
def test_a_night_that_is_not_of_the_day_is_refused(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None


@ANCHORS
@_wrong(2080)
@pytest.mark.parametrize("lang,text,day,hour", [
    ("de", "in der nacht auf freitag um 23 uhr", 4, 23),
    ("de", "in der nacht auf freitag um 11 uhr", 4, 23),
    ("de", "in der nacht auf freitag um 2 uhr", 5, 2),
    ("nl", "in de nacht op vrijdag om 23 uur", 4, 23),
    ("nl", "in de nacht op vrijdag om 11 uur", 4, 23),
    ("nl", "in de nacht op vrijdag om 2 uur", 5, 2),
])
def test_the_night_before_a_day(lang, text, day, hour, anchor):
    assert _read(lang, text, anchor)[:2] == _minute(datetime(2026, 6, day, hour))


@pytest.mark.parametrize("text,start,end", [
    ("cette nuit de 23 heures à 5 heures", datetime(2026, 6, 1, 23),
     datetime(2026, 6, 2, 5, 1)),
    ("la nuit de vendredi de 22 heures à 5 heures", datetime(2026, 6, 5, 22),
     datetime(2026, 6, 6, 5, 1)),
])
def test_a_french_range_stays_beside_its_night(text, start, end):
    spans = [m.span for m in extract_timespans(text, "fr", datetime(2026, 6, 1, 14))]
    assert (start, end) in [(s.start.datetime(), s.end.datetime()) for s in spans]


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "freitag nacht von 22 uhr bis 5 uhr", datetime(2026, 6, 5, 22),
     datetime(2026, 6, 6, 5, 1)),
    ("nl", "vrijdagnacht van 23 uur tot 5 uur", datetime(2026, 6, 5, 23),
     datetime(2026, 6, 6, 5, 1)),
])
def test_a_range_of_a_named_night(lang, text, start, end):
    assert _read(lang, text, datetime(2026, 6, 1, 14)) == (start, end, "")


@pytest.mark.parametrize("lang,text", [("nb", "sist natt"), ("nn", "sist natt")])
def test_the_norwegian_last_night(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[0] == datetime(2026, 5, 31)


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
    ("nb", "sist natt klokken 23"),
    ("nn", "sist natt klokka 23"),
])
def test_the_last_night(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[:2] == _minute(
        datetime(2026, 5, 31, 23))
