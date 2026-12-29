"""A week or a month behind a range of weekdays with a time of day.

The dates are counted by hand on a calendar.  10 June 2026 is a Wednesday, 23
December 2026 is a Wednesday, and a week starts on Monday.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHORS = [(6, 10), (6, 11), (6, 12), (6, 14), (12, 23)]
HOURS = (9, 14, 22)

#: friday evening, sunday evening, monday morning, wednesday evening, saturday
#: evening; the range; the periods in the order of PERIODS
WORDS = {
    "en": ("friday evening", "sunday evening", "monday morning",
           "wednesday evening", "saturday evening", "from {} to {} {}",
           ("next week", "last week", "this week", "in two weeks",
            "in week 26", "in the first week of july"), "in october"),
    "de": ("Freitag Abend", "Sonntag Abend", "Montag Vormittag",
           "Mittwoch Abend", "Samstag Abend", "von {} bis {} {}",
           ("nächste Woche", "letzte Woche", "diese Woche", "in zwei Wochen",
            "in KW 26", "in der ersten Woche im Juli"), "im Oktober"),
    "fr": ("vendredi soir", "dimanche soir", "lundi matin", "mercredi soir",
           "samedi soir", "de {} à {} {}",
           ("la semaine prochaine", "la semaine dernière", "cette semaine",
            "dans deux semaines", "en semaine 26",
            "la première semaine de juillet"), "en octobre"),
    "es": ("el viernes por la noche", "el domingo por la noche",
           "el lunes por la mañana", "el miércoles por la noche",
           "el sábado por la noche", "desde {} hasta {} {}",
           ("la próxima semana", "la semana pasada", "esta semana",
            "en dos semanas", "en la semana 26",
            "en la primera semana de julio"), "en octubre"),
    "nl": ("vrijdagavond", "zondagavond", "maandagochtend", "woensdagavond",
           "zaterdagavond", "van {} tot {} {}",
           ("volgende week", "vorige week", "deze week", "over twee weken",
            "in week 26", "in de eerste week van juli"), "in oktober"),
    "sv": ("fredag kväll", "söndag kväll", "måndag morgon", "onsdag kväll",
           "lördag kväll", "från {} till {} {}",
           ("nästa vecka", "förra veckan", "denna vecka", "om två veckor",
            "i vecka 26", "under första veckan i juli"), "i oktober"),
}
PERIODS = ("next", "last", "this", "in two", "week 26", "first of july")
#: the hours: the evening opens and ends, the morning opens and ends
TIMES = {"en": (18, 21, 6, 12), "de": (18, 24, 10, 12), "fr": (18, 24, 4, 12),
         "es": (20, 24, 6, 12), "nl": (18, 24, 6, 12), "sv": (18, 24, 5, 10)}
#: the monday of each period, said in the week of 8 June and in that of 21
#: December
MONDAYS = {
    6: ((2026, 6, 15), (2026, 6, 1), (2026, 6, 8), (2026, 6, 22),
        (2026, 6, 22), (2026, 7, 6)),
    12: ((2026, 12, 28), (2026, 12, 14), (2026, 12, 21), (2027, 1, 4),
         (2026, 6, 22), (2027, 7, 5)),
}


def at(monday, day, hour):
    return datetime(*monday) + timedelta(days=day, hours=hour)


def ends(result):
    return result.span.start_datetime, result.span.end_datetime


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("month,day", ANCHORS)
@pytest.mark.parametrize("period", range(len(PERIODS)), ids=PERIODS)
@pytest.mark.parametrize("lang", WORDS)
def test_a_week_holds_both_ends(lang, period, month, day, hour):
    fri, sun, mon, wed, _sat, frame, weeks, _october = WORDS[lang]
    opens, closes, dawn, _noon = TIMES[lang]
    monday = MONDAYS[month][period]
    anchor = datetime(2026, month, day, hour)
    for text, span in (
            (frame.format(fri, sun, weeks[period]),
             (at(monday, 4, opens), at(monday, 6, closes))),
            (frame.format(mon, wed, weeks[period]),
             (at(monday, 0, dawn), at(monday, 2, closes)))):
        got = extract_timespan(text, lang, anchor)
        assert (ends(got), got.remainder) == (span, "")
        assert ends(extract_event(text, lang, anchor)) == span
        if period != PERIODS.index("in two"):
            assert [ends(m) for m in extract_timespans(text, lang, anchor)] \
                == [span]


@pytest.mark.parametrize("month,day", ANCHORS)
@pytest.mark.parametrize("lang", WORDS)
def test_a_month_is_the_reading(lang, month, day):
    fri, sun, *_rest, frame, _weeks, october = WORDS[lang]
    anchor = datetime(2026, month, day, 9)
    year = 2026 if month == 6 else 2027
    got = extract_timespan(frame.format(fri, sun, october), lang, anchor)
    assert ends(got) == (datetime(year, 10, 1), datetime(year, 11, 1))
    assert got.remainder.startswith(f"{fri} {sun}")
