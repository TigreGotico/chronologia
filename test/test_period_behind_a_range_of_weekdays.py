"""A week or a month behind a range of weekdays with a time of day.

The dates are counted by hand on a calendar.  10 June 2026 is a Wednesday, 23
December 2026 is a Wednesday, and a week starts on Monday.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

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


WEDNESDAY = datetime(2026, 6, 10, 9)
SUNDAY = datetime(2026, 6, 14, 9)


def june(day, hour=0):
    return datetime(2026, 6, 1) + timedelta(days=day - 1, hours=hour)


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
        first = extract_candidates(text, lang, anchor)[0].span
        assert (first.start_datetime, first.end_datetime) == span
        assert [ends(m) for m in extract_timespans(text, lang, anchor)] == [span]
        assert extract_recurrence(text, lang, anchor) is None
        # #2520: "la semaine prochaine" is a length when the range starts within
        # seven days
        if lang != "fr" or period or (span[0].date() - anchor.date()).days >= 7:
            assert ends(extract_event(text, lang, anchor)) == span


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("month,day", ANCHORS)
@pytest.mark.parametrize("lang", WORDS)
def test_a_month_is_the_reading(lang, month, day, hour):
    fri, sun, *_days, frame, _weeks, october = WORDS[lang]
    anchor = datetime(2026, month, day, hour)
    year = 2026 if month == 6 else 2027
    whole = datetime(year, 10, 1), datetime(year, 11, 1)
    text = frame.format(fri, sun, october)
    got = extract_timespan(text, lang, anchor)
    assert ends(got) == whole
    # sv leaves its "i" too
    assert got.remainder.startswith(f"{fri} {sun}")
    assert [ends(m) for m in extract_timespans(text, lang, anchor)] == [whole]
    assert ends(extract_event(text, lang, anchor)) == whole


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("period", range(len(PERIODS)), ids=PERIODS)
@pytest.mark.parametrize("lang", WORDS)
def test_a_range_over_the_weekend_leaves_the_week(lang, period, hour):
    """Its saturday can be in the week of the monday or in the one before."""
    *_days, mon, _wed, sat, frame, weeks, _october = WORDS[lang]
    text = frame.format(sat, mon, weeks[period])
    got = extract_timespan(text, lang, datetime(2026, 6, 10, hour))
    assert got.span.start_datetime == june(13, TIMES[lang][0])
    assert got.span.end_datetime in (june(15, TIMES[lang][3]), june(16))
    assert got.remainder.endswith(weeks[period])


@pytest.mark.parametrize("text,anchor,start,end,left", [
    ("from friday evening to monday morning this week", WEDNESDAY,
     (12, 18), (15, 12), "this week"),
    ("from friday evening to sunday evening and back next week", WEDNESDAY,
     (12, 18), (14, 21), "and back next week"),
    ("from friday evening to sunday evening, next week i work", WEDNESDAY,
     (12, 18), (14, 21), "next week i work"),
    ("from friday evening to sunday evening, in two weeks i work", WEDNESDAY,
     (12, 18), (15, 0), "evening, in two weeks i work"),
    ("from friday evening to sunday evening. next week i work", WEDNESDAY,
     (12, 18), (14, 21), "next week i work"),
    ("from friday evening to friday next week", WEDNESDAY, (12, 18), (20, 0), ""),
    ("from friday evening to friday next week", SUNDAY, (19, 18), (20, 0), ""),
    ("from friday evening to friday evening next week", WEDNESDAY,
     (12, 18), (12, 21), "next week"),
    ("from friday evening to sunday evening every week", WEDNESDAY,
     (12, 18), (14, 21), "every week"),
    ("from friday evening to sunday evening the week after next", WEDNESDAY,
     (12, 18), (14, 21), "the week after next"),
    # the week in front
    ("next week from friday evening to sunday evening", WEDNESDAY,
     (12, 18), (14, 21), "next week"),
    # the start has a day of its own, or no day
    ("from this friday evening to sunday evening next week", WEDNESDAY,
     (12, 18), (14, 21), "next week"),
    ("from friday evening june 12 to sunday evening next week", WEDNESDAY,
     (12, 18), (14, 21), "next week"),
    ("from 8 pm to sunday evening next week", WEDNESDAY,
     (10, 20), (14, 21), "next week"),
    # no start
    ("until sunday evening next week", WEDNESDAY, (10, 9), (14, 21), "next week"),
])
def test_these_ranges_leave_the_week(text, anchor, start, end, left):
    got = extract_timespan(text, "en", anchor)
    assert (ends(got), got.remainder) == ((june(*start), june(*end)), left)


@pytest.mark.parametrize("text,lang,start,end,left", [
    ("we booked the hotel from friday evening to sunday evening in the first"
     " week of july", "en", (40, 18), (42, 21), "we booked the hotel"),
    ("von Freitag Abend bis Sonntag Abend nächste Woche mit dem Zug", "de",
     (19, 18), (22, 0), "mit dem Zug"),
    ("friday evening to sunday evening last week", "en", (5, 18), (7, 21), ""),
    ("between friday evening and sunday evening next week", "en",
     (19, 18), (21, 21), ""),
    ("from friday evening until sunday evening of next week", "en",
     (19, 18), (21, 21), ""),
    ("from friday morning to friday evening next week", "en",
     (19, 6), (19, 21), ""),
    # one of the two ends has no time
    ("from friday evening to sunday next week", "en", (19, 18), (22, 0), ""),
    ("from friday to sunday evening next week", "en", (19, 0), (21, 21), ""),
    ("from friday 5 pm to sunday 8 pm next week", "en", (19, 17), (21, 20), ""),
    ("from friday at 8 pm to sunday at 9 pm in two weeks", "en",
     (26, 20), (28, 21), ""),
    ("de sexta-feira à noite a domingo à noite na próxima semana", "pt",
     (19, 19), (22, 0), ""),
    # the clocks of each day
    ("from monday morning to wednesday evening next week from 9 to 5", "en",
     (15, 6), (17, 21), "from 9 to 5"),
])
def test_the_week_of_a_range_in_a_sentence(text, lang, start, end, left):
    got = extract_timespan(text, lang, WEDNESDAY)
    span = got.span.start_datetime, got.span.end_datetime.replace(minute=0)
    assert (span, got.remainder) == ((june(*start), june(*end)), left)


#: The clock of the end takes the article: "alle 17 la".
@pytest.mark.parametrize("anchor", [
    datetime(2026, 6, day, hour) for day in (10, 14) for hour in (9, 14, 22)])
@pytest.mark.parametrize("text,lang,start,end", [
    ("da lunedì alle 9 a mercoledì alle 17 la prossima settimana", "it",
     (15, 9), (17, 17)),
    ("da lunedì alle 9 a mercoledì alle 17 della prossima settimana", "it",
     (15, 9), (17, 17)),
    ("da lunedì mattina alle 9 a mercoledì pomeriggio alle 5 la prossima"
     " settimana", "it", (15, 9), (17, 17)),
    ("da venerdì alle 14 a domenica alle 20 la prossima settimana", "it",
     (19, 14), (21, 20)),
    ("da venerdì alle 14 a domenica alle 20 la settimana scorsa", "it",
     (5, 14), (7, 20)),
    ("de dilluns a les 9 a dimecres a les 17 la setmana vinent", "ca",
     (15, 9), (17, 17)),
    ("de dilluns a les 9 a dimecres a les 17 de la setmana vinent", "ca",
     (15, 9), (17, 17)),
    ("desde el lunes a las 9 hasta el miércoles a las 17 de la próxima semana",
     "es", (15, 9), (17, 17)),
    ("de segunda às 9 a quarta às 17 da próxima semana", "pt", (15, 9), (17, 17)),
    ("do luns ás 9 ao mércores ás 17 da próxima semana", "gl", (15, 9), (17, 17)),
    ("du lundi 9h au mercredi 17h de la semaine prochaine", "fr",
     (15, 9), (17, 17)),
    # it "da", pl "od" and ru "с" are "since" too
    ("da venerdì sera a domenica sera la prossima settimana", "it",
     (19, 18), (22, 0)),
    ("od piątku wieczorem do niedzieli wieczorem w przyszłym tygodniu", "pl",
     (19, 18), (21, 21)),
    ("od poniedziałku o 9 do środy o 17 w przyszłym tygodniu", "pl",
     (15, 9), (17, 17)),
    ("с понедельника в 9 до среды в 17 на следующей неделе", "ru",
     (15, 9), (17, 17)),
])
def test_an_article_or_a_since_word_keeps_the_clocks(text, lang, start, end,
                                                     anchor):
    span = june(*start), june(*end)
    got = extract_timespan(text, lang, anchor)
    mention, = extract_timespans(text, lang, anchor)
    for reading in (got, mention, extract_candidates(text, lang, anchor)[0]):
        first, last = ends(reading)
        assert (first, last.replace(minute=0)) == span
    assert got.remainder == ""


def test_since_reads_the_range_back():
    text = "since friday evening until sunday evening next week"
    assert ends(extract_timespans(text, "en", WEDNESDAY)[0]) == (
        june(5, 18), june(7, 21))


def test_two_ranges_with_a_week_each():
    text = ("from friday evening to sunday evening next week and from monday"
            " morning to tuesday evening in two weeks")
    assert [ends(m) for m in extract_timespans(text, "en", WEDNESDAY)] == [
        (june(19, 18), june(21, 21)), (june(22, 6), june(23, 21))]


def test_a_count_behind_a_comma_is_a_mention_of_its_own():
    text = "from friday evening to sunday, in two weeks i work"
    assert [ends(m) for m in extract_timespans(text, "en", WEDNESDAY)] == [
        (june(12, 18), june(15)), (june(24, 9), june(31, 9))]


@pytest.mark.parametrize("text,end", [
    ("from friday evening to christmas", datetime(2026, 12, 26)),
    ("from friday evening to easter next year", datetime(2027, 3, 29)),
    ("from friday evening june 12 to sunday evening in october",
     datetime(2026, 10, 1, 21)),
])
def test_a_range_to_a_date_keeps_its_start(text, end):
    assert ends(extract_timespan(text, "en", WEDNESDAY)) == (june(12, 18), end)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2519")
@pytest.mark.parametrize("text", [
    "every day until sunday evening next week",
    "every day from friday evening to sunday evening next week",
])
def test_a_rule_ends_in_the_week_that_is_named(text):
    rule = str(extract_recurrence(text, "en", WEDNESDAY).recurrence)
    assert "UNTIL=20260621" in rule


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2520")
@pytest.mark.parametrize("text,start,end", [
    ("de lundi matin à mercredi soir la semaine prochaine", (15, 4), (18, 0)),
    ("de lundi à mercredi la semaine prochaine", (15, 0), (18, 0)),
])
def test_la_semaine_prochaine_is_no_length_of_an_event(text, start, end):
    assert ends(extract_event(text, "fr", SUNDAY)) == (june(*start), june(*end))


@pytest.mark.parametrize("text,lang,start,end", [
    pytest.param("fra fredag kl. 20 til søndag kl. 21 næste uge", "da",
                 (19, 20), (21, 21), marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason="chronologia#2534")),
    pytest.param("friday evening from 7 to 9 next week", "en",
                 (19, 19), (19, 21), marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason="chronologia#2535")),
])
def test_a_gap_beside_the_week(text, lang, start, end):
    first, last = ends(extract_timespan(text, lang, WEDNESDAY))
    assert (first, last.replace(minute=0)) == (june(*start), june(*end))
