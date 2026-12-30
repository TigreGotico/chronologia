"""Phrases and words for a part of the day beside a clock in hr, sr, cs and bg.

Every expected instant is worked out by hand.  The anchor day is Monday 1 June
2026, so tomorrow is 2 June and Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHORS = pytest.mark.parametrize("hour", [9, 14, 22])


def _minute(day, hour, minute=0):
    start = datetime(2026, 6, day, hour, minute)
    return start, start + timedelta(minutes=1)


def _extent(span):
    return span.start.datetime(), span.end.datetime()


def _assert_reads(lang, text, anchor, extent):
    """The three readers of one span give ``extent`` and nothing else."""
    assert _extent(extract_timespan(text, lang, anchor).span) == extent
    assert [_extent(m.span) for m in extract_timespans(text, lang, anchor)] == [extent]
    assert _extent(extract_event(text, lang, anchor).span) == extent


@ANCHORS
@pytest.mark.parametrize("lang,text,at", [
    ("hr", "sutra imamo koncert u 8 sati u večer", (2, 20)),
    ("hr", "sutra imamo koncert u 8 u večer", (2, 20)),
    ("hr", "u petak igramo u 8 sati uvečer", (5, 20)),
    ("hr", "sutra letimo u 5 sati u popodnevnim satima", (2, 17)),
    ("hr", "sutra letimo u 8 sati u večernjim satima", (2, 20)),
    ("hr", "sutra letimo u 8 sati u predvečerje", (2, 20)),
    ("hr", "sutra letimo u 7 sati predvečer", (2, 19)),
    ("hr", "sutra u večer u 8", (2, 20)),
    ("sr", "sutra letimo u 11 sati u noći", (2, 23)),
    ("sr", "сутра летимо у 11 у ноћи", (2, 23)),
    ("sr", "sutra letimo u 8 sati u večernjim satima", (2, 20)),
    ("sr", "сутра летимо у 3 сата у поподневним часовима", (2, 15)),
    ("sr", "sutra imamo koncert u 8 sati u veče", (2, 20)),
    ("sr", "сутра имамо концерт у 8 часова у вече", (2, 20)),
    ("sr", "sutra dolazi majstor u 4 poslepodne", (2, 16)),
    ("sr", "сутра долази мајстор у 4 сата послеподне", (2, 16)),
    ("sr", "sutra poslepodne u 4", (2, 16)),
    ("sr", "sutra letimo u 7 sati predveče", (2, 19)),
    ("sr", "сутра летимо у 7 предвече", (2, 19)),
    ("cs", "zítra máme koncert v 8 hodin v podvečer", (2, 20)),
    ("cs", "zítra máme koncert v 6 v podvečer", (2, 18)),
    ("cs", "zítra máme koncert v 6 hodin podvečer", (2, 18)),
    ("cs", "zítra máme koncert v 8 navečer", (2, 20)),
    ("cs", "zítra letíme v 8 ve večerních hodinách", (2, 20)),
    ("cs", "zítra letíme ve 3 v odpoledních hodinách", (2, 15)),
    ("bg", "утре имаме концерт в 8 часа в късната вечер", (2, 20)),
    ("bg", "утре летим в 11 часа в нощта", (2, 23)),
    ("bg", "утре летим в 3 часа в следобеда", (2, 15)),
    ("bg", "утре летим в 5 часа в късния следобед", (2, 17)),
    ("bg", "утре летим в 8 часа във вечерните часове", (2, 20)),
    ("bg", "утре имаме концерт в 8 при залез", (2, 20)),
    ("bg", "утре летим в 7 часа привечер", (2, 19)),
    ("bg", "утре летим в 7 надвечер", (2, 19)),
])
def test_the_part_of_the_day_behind_the_clock(lang, text, at, hour):
    _assert_reads(lang, text, datetime(2026, 6, 1, hour), _minute(*at))


@ANCHORS
@pytest.mark.parametrize("lang,text,at", [
    ("hr", "sutra imam ispit u 9, uvečer slavimo", (2, 9)),
    ("hr", "sutra imam ispit u devet, uvečer slavimo", (2, 9)),
    ("hr", "sutra imam ispit u 9 sati, u večer slavimo", (2, 9)),
    ("hr", "sutra imam ispit u 9 i 30, uvečer slavimo", (2, 9, 30)),
    ("hr", "sutra imam ispit u pola 9, predvečer slavimo", (2, 8, 30)),
    ("hr", "sutra imam ispit u 9, u večernjim satima slavimo", (2, 9)),
    ("hr", "sutra dođi u 8, u popodnevnim satima ne radim", (2, 8)),
    ("hr", "sutra dođi u 8, u noći ne spavam", (2, 8)),
    ("sr", "sutra imam ispit u 9, u veče slavimo", (2, 9)),
    ("sr", "сутра имам испит у 9, у вече славимо", (2, 9)),
    ("sr", "sutra dođi u 8, u popodnevnim satima ne radim", (2, 8)),
    ("sr", "sutra dođi u 8, poslepodne ne radim", (2, 8)),
    ("sr", "сутра дођи у 8, предвече не радим", (2, 8)),
    ("sr", "sutra dođi u 8, u noći ne spavam", (2, 8)),
    ("cs", "zítra mám zkoušku v 9, v podvečer slavíme", (2, 9)),
    ("cs", "zítra mám zkoušku v 9 hodin, navečer slavíme", (2, 9)),
    ("cs", "zítra mám zkoušku ve čtvrt na 9, navečer slavíme", (2, 8, 15)),
    ("cs", "zítra mám zkoušku v 9, ve večerních hodinách slavíme", (2, 9)),
    ("bg", "утре имам изпит в 9, в късната вечер празнуваме", (2, 9)),
    ("bg", "утре имам изпит в 9 и половина, привечер празнуваме", (2, 9, 30)),
    ("bg", "утре ела в 8, в ранния следобед не работя", (2, 8)),
    ("bg", "утре ела в 8, в нощта не работя", (2, 8)),
])
def test_the_part_of_the_day_of_the_next_clause(lang, text, at, hour):
    _assert_reads(lang, text, datetime(2026, 6, 1, hour), _minute(*at))


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("hr", "sutra radim od 9 do 5, uvečer slavimo"),
    ("hr", "sutra radim od 9 do 5, u večer slavimo"),
    ("sr", "sutra radim od 9 do 5, poslepodne slavimo"),
    ("cs", "zítra pracuji od 9 do 5, navečer slavíme"),
    ("bg", "утре работя от 9 до 5, привечер празнуваме"),
])
def test_a_range_before_the_part_of_the_day_of_the_next_clause(lang, text, hour):
    found = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _extent(found.span) == (_minute(2, 9)[0], _minute(2, 17)[1])


@pytest.mark.parametrize("lang,text,at", [
    ("hr", "sutra u 8, uvečer", (2, 20)),
    ("hr", "u petak u 9, u večer, kod Ane", (5, 21)),
    ("cs", "zítra v 8, navečer", (2, 20)),
    ("bg", "в петък в 9, привечер, при Ани", (5, 21)),
    ("sr", "sutra u 4, poslepodne", (2, 16)),
])
def test_an_apposition_behind_a_comma(lang, text, at):
    """Nothing or a comma follows the word: it is the half of the clock."""
    _assert_reads(lang, text, datetime(2026, 6, 1, 9), _minute(*at))


@pytest.mark.parametrize("lang,text,start,end", [
    ("hr", "sutra u večer", (2, 18), (2, 21)),
    ("hr", "u petak, uvečer idemo u kino", (5, 18), (5, 21)),
    ("sr", "sutra poslepodne", (2, 12), (2, 18)),
    ("sr", "у петак, послеподне идемо у биоскоп", (5, 12), (5, 18)),
    ("cs", "v pátek v podvečer", (5, 18), (5, 22)),
    ("cs", "v pátek navečer jdeme do kina", (5, 18), (5, 22)),
    ("bg", "утре в късната вечер", (2, 18), (2, 22)),
    ("bg", "в ранния следобед на 5 юни", (5, 14), (5, 18)),
])
def test_the_part_of_the_day_alone(lang, text, start, end):
    _assert_reads(lang, text, datetime(2026, 6, 1, 9),
                  (datetime(2026, 6, *start), datetime(2026, 6, *end)))


@pytest.mark.parametrize("lang,text,hour", [
    ("hr", "svaki petak u 8 u večer", 20),
    ("sr", "svaki petak u 4 poslepodne", 16),
    ("cs", "každý pátek v 8 navečer", 20),
    ("bg", "всеки петък в 7 привечер", 19),
])
def test_a_recurrence(lang, text, hour):
    rule, _ = extract_recurrence(text, lang, datetime(2026, 6, 1, 9))
    assert rule.to_string() == f"FREQ=WEEKLY;BYDAY=FR;BYHOUR={hour}"
