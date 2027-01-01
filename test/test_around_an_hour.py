"""A word for "around" between a day and an hour: nl "morgen rond 10 uur" is 10:00.

Anchors are Monday 1 June 2026 at 09:00, 14:00 and 22:00.  Tuesday is the 2nd and
Friday the 5th.
Issue: https://github.com/TigreGotico/chronologia/issues/2402
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, hour) for hour in (9, 14, 22)], ids="{:%H}".format)


def _bounds(span):
    return span.start.datetime(), span.end.datetime()


CLOCKS = [
    ("nl", "het concert is vanavond rond 20 uur", 1, 20, 0, "het concert is"),
    ("nl", "morgen omstreeks 9 uur", 2, 9, 0, ""),
    ("nl", "vanavond tegen 8 uur", 1, 20, 0, ""),
    ("nl", "7 juni rond 9 uur", 7, 9, 0, ""),
    ("hr", "koncert je sutra oko 20 sati", 2, 20, 0, "koncert je"),
    ("hr", "sutra ujutro oko 8 sati", 2, 8, 0, ""),
    ("cs", "zítra kolem 10 hodin", 2, 10, 0, ""),
    ("cs", "koncert je dnes večer okolo 20 hodin", 1, 20, 0, "koncert je"),
    ("cs", "zítra kolem 3 hodin odpoledne", 2, 15, 0, ""),
    ("bg", "утре около 10 часа", 2, 10, 0, ""),
    ("bg", "концертът е тази вечер около 20 часа", 1, 20, 0, "концертът е"),
    ("fr", "demain aux alentours de 10 heures", 2, 10, 0, ""),
    ("fr", "le concert est ce soir aux environs de 20 heures", 1, 20, 0,
     "le concert est"),
]
ONE_CLOCK_EVENTS = [
    ("de", "abendessen heute abend gegen 20 uhr", 1, 20, 0, "abendessen"),
    ("de", "morgen früh gegen 8 uhr", 2, 8, 0, ""),
    ("de", "7. juni gegen 9 uhr", 7, 9, 0, ""),
    ("nl", "eten vrijdag rond 19:30", 5, 19, 30, "eten"),
    ("nl", "vrijdag rond half negen", 5, 8, 30, ""),
    ("hr", "večera u petak oko 19:30", 5, 19, 30, "večera"),
    ("cs", "večeře v pátek kolem 19:30", 5, 19, 30, "večeře"),
    ("bg", "вечеря в петък около 19:30", 5, 19, 30, "вечеря"),
    ("fr", "dîner vendredi aux environs de 19h30", 5, 19, 30, "dîner"),
]


@HOURS
@pytest.mark.parametrize("lang,text,day,hour,minute,rest", CLOCKS + ONE_CLOCK_EVENTS)
def test_an_hour_behind_around(lang, text, day, hour, minute, rest, anchor):
    start = datetime(2026, 6, day, hour, minute)
    span = start, start + timedelta(minutes=1)
    got = extract_timespan(text, lang, anchor)
    assert (_bounds(got.span), got.remainder) == (span, rest)
    assert [_bounds(m.span) for m in extract_timespans(text, lang, anchor)] == [span]
    assert _bounds(extract_candidates(text, lang, anchor)[0].span) == span


@HOURS
@pytest.mark.parametrize("lang,text,day,hour,minute,rest", ONE_CLOCK_EVENTS)
def test_an_event_around_an_hour(lang, text, day, hour, minute, rest, anchor):
    got = extract_event(text, lang, anchor)
    assert (got.span.start.datetime(), got.summary) == (
        datetime(2026, 6, day, hour, minute), rest)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2471")
@pytest.mark.parametrize("lang,text,day,hour,minute,rest", [
    row for row in CLOCKS if row[1] not in (
        "zítra kolem 3 hodin odpoledne", "7 juni rond 9 uur")])
def test_the_hour_is_no_length_of_the_event(lang, text, day, hour, minute, rest):
    got = extract_event(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start.datetime() == datetime(2026, 6, day, hour, minute)


DAY = datetime(2026, 6, 2), datetime(2026, 6, 3)
COUNTS = [
    ("nl", "rond 20 gasten"), ("nl", "omstreeks 200 mensen"),
    ("nl", "eten met rond 20 gasten"), ("nl", "tegen 3 spelers"),
    ("nl", "rond 20"),
    ("de", "gegen 20 personen"), ("de", "abendessen mit gegen 20 personen"),
    ("de", "gegen 3 spieler"), ("de", "wir spielen gegen 3 spieler"),
    ("de", "gegen 20"), ("de", "gegen dortmund"),
    ("hr", "oko 20 gostiju"), ("hr", "večera za oko 20 gostiju"),
    ("hr", "oko 20"), ("hr", "vožnja traje oko 3 sata"),
    ("cs", "kolem 20 lidí"), ("cs", "večeře pro kolem 20 lidí"),
    ("cs", "okolo 20 hostů"), ("cs", "kolem 20"),
    ("bg", "около 20 души"), ("bg", "вечеря за около 20 души"),
    ("bg", "около 20"),
    ("fr", "vers 20 invités"), ("fr", "aux alentours de 20 invités"),
    ("fr", "dîner pour aux environs de 20 invités"),
    ("fr", "aux alentours de 20"), ("fr", "départ vers lyon"),
    ("fr", "une balade aux environs de paris"),
]
TOMORROW = {"nl": "morgen", "de": "morgen", "hr": "sutra", "cs": "zítra",
            "bg": "утре", "fr": "demain"}


@HOURS
@pytest.mark.parametrize("lang,text", COUNTS)
def test_a_count_behind_around_is_no_clock(lang, text, anchor):
    if "sat" not in text:    # hr "3 sata" is a length for extract_event
        assert extract_event(text, lang, anchor) is None
    assert extract_timespan(text, lang, anchor) is None
    assert extract_timespans(text, lang, anchor) == []
    assert extract_candidates(text, lang, anchor) == []
    assert extract_recurrence(text, lang, anchor) is None


@HOURS
@pytest.mark.parametrize("lang,text", COUNTS)
def test_a_count_behind_a_day_and_around_keeps_the_day(lang, text, anchor):
    text = f"{TOMORROW[lang]} {text}"
    assert _bounds(extract_timespan(text, lang, anchor).span) == DAY
    assert [_bounds(m.span) for m in extract_timespans(text, lang, anchor)] == [DAY]
    assert _bounds(extract_candidates(text, lang, anchor)[0].span) == DAY
    assert extract_recurrence(text, lang, anchor) is None
    if "sat" not in text:
        assert _bounds(extract_event(text, lang, anchor).span) == DAY


@HOURS
@pytest.mark.parametrize("lang,text,start,rest", [
    ("de", "freitag gegen bayern um 20 uhr", (5, 20), "gegen bayern"),
    ("de", "morgen impfung gegen grippe um 10 uhr", (2, 10), "impfung gegen grippe"),
    ("nl", "vrijdag tegen ajax om 8 uur", (5, 8), "tegen ajax"),
    ("fr", "demain vers paris à 10 heures", (2, 10), "vers paris"),
    ("fr", "demain aux environs de paris à 10 heures", (2, 10),
     "aux environs de paris"),
    ("hr", "sutra šetnja oko jezera u 10 sati", (2, 10), "šetnja oko jezera"),
    ("cs", "zítra procházka kolem jezera v 10 hodin", (2, 10),
     "procházka kolem jezera"),
    ("bg", "утре разходка около езерото в 10 часа", (2, 10), "разходка около езерото"),
])
def test_against_and_towards_a_name(lang, text, start, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start.datetime(), got.remainder) == (
        datetime(2026, 6, *start), rest)


@HOURS
def test_against_a_club_with_a_number(anchor):
    got = extract_timespan("morgen bayern gegen 1860", "de", anchor)
    assert (_bounds(got.span), got.remainder) == (DAY, "bayern gegen 1860")


@HOURS
@pytest.mark.parametrize("lang,text,around,at", [
    ("nl", "vandaag {} 9 uur", "rond", "om"),
    ("nl", "elke vrijdag {} 9 uur", "omstreeks", "om"),
    ("nl", "elke dag behalve vrijdag {} 9 uur", "tegen", "om"),
    ("nl", "van maandag tot vrijdag {} 9 uur", "rond", "om"),
    ("de", "heute {} 9 uhr", "gegen", "um"),
    ("de", "jeden freitag {} 9 uhr", "gegen", "um"),
    ("de", "von montag bis freitag {} 9 uhr", "gegen", "um"),
    ("de", "im juni {} 9 uhr", "gegen", "um"),
    ("hr", "danas {} 9 sati", "oko", "u"),
    ("hr", "od ponedjeljka do petka {} 9 sati", "oko", "u"),
    ("cs", "dnes {} 9 hodin", "kolem", "v"),
    ("cs", "od pondělí do pátku {} 9 hodin", "okolo", "v"),
    ("bg", "днес {} 9 часа", "около", "в"),
    ("bg", "от понеделник до петък {} 9 часа", "около", "в"),
    ("fr", "aujourd'hui {} 9 heures", "aux alentours de", "à"),
    ("fr", "du lundi au vendredi {} 9 heures", "aux environs de", "à"),
])
def test_around_reads_as_at(lang, text, around, at, anchor):
    def spans(word):
        said = text.format(word)
        one = extract_timespan(said, lang, anchor)
        rule = extract_recurrence(said, lang, anchor)
        return (one and _bounds(one.span),
                [_bounds(m.span) for m in extract_timespans(said, lang, anchor)],
                rule and rule.recurrence.to_string())
    assert spans(around) == spans(at)


NIGHT_ANCHORS = pytest.mark.parametrize("anchor", [
    datetime(2026, 6, 1, 9), datetime(2026, 6, 1, 14), datetime(2026, 6, 1, 22),
    datetime(2026, 6, 1, 0, 30)], ids="{:%H%M}".format)
TONIGHT = [("de", "heute nacht gegen {} uhr"), ("nl", "vannacht rond {} uur"),
           ("nl", "vannacht tegen {} uur"), ("fr", "cette nuit vers {} heures"),
           ("hr", "noću oko {} sati")]
FRIDAY_NIGHT = [("de", "freitag nacht gegen {} uhr"), ("nl", "vrijdag nacht rond {} uur"),
                ("nl", "vrijdagnacht omstreeks {} uur"),
                ("hr", "u petak noću oko {} sati")]
PLAIN_NIGHT = [("de", "nachts gegen {} uhr"), ("de", "in der nacht gegen {} uhr"),
               ("nl", "in de nacht rond {} uur"),
               ("fr", "dans la nuit aux environs de {} heures")]


# the written hour, and its day and hour in the night that starts on the 1st
SMALL_AND_LATE = [(22, 0, 22), (23, 0, 23), (1, 1, 1), (2, 1, 2)]
EVENING = [(10, 0, 22), (11, 0, 23)]


# "nachts um 11" reads 11:00 in the morning, so a plain night has no 10 and 11 here
@NIGHT_ANCHORS
@pytest.mark.parametrize("lang,text,said,day,hour", [
    (*night, *row) for night in TONIGHT for row in EVENING + SMALL_AND_LATE] + [
    (*night, *row) for night in PLAIN_NIGHT for row in SMALL_AND_LATE])
def test_an_hour_around_beside_the_coming_night(lang, text, said, day, hour, anchor):
    if anchor.hour == 0:    # 01:00 and 02:00 of the night that runs
        day = 0
    got = extract_timespan(text.format(said), lang, anchor)
    assert got.span.start.datetime() == datetime(2026, 6, 1 + day, hour)


@NIGHT_ANCHORS
@pytest.mark.parametrize("said,day,hour", EVENING + SMALL_AND_LATE)
@pytest.mark.parametrize("lang,text", FRIDAY_NIGHT)
def test_an_hour_around_beside_friday_night(lang, text, said, day, hour, anchor):
    got = extract_timespan(text.format(said), lang, anchor)
    assert got.span.start.datetime() == datetime(2026, 6, 5 + day, hour)


NIGHTS = [
    ("de", "heute nacht {} {} uhr", "gegen", "um"),
    ("de", "freitag nacht {} {} uhr", "gegen", "um"),
    ("de", "nachts {} {} uhr", "gegen", "um"),
    ("de", "in der nacht {} {} uhr", "gegen", "um"),
    ("nl", "vannacht {} {} uur", "rond", "om"),
    ("nl", "vrijdagnacht {} {} uur", "tegen", "om"),
    ("nl", "in de nacht {} {} uur", "omstreeks", "om"),
    ("fr", "cette nuit {} {} heures", "vers", "à"),
    ("fr", "vendredi dans la nuit {} {} heures", "aux environs de", "à"),
    ("fr", "dans la nuit {} {} heures", "aux alentours de", "à"),
    ("hr", "noćas {} {} sati", "oko", "u"),
    ("hr", "u petak noću {} {} sati", "oko", "u"),
    ("hr", "noću {} {} sati", "oko", "u"),
    ("bg", "тази нощ {} {} часа", "около", "в"),
]


def _starts(text, lang, anchor):
    return (extract_timespan(text, lang, anchor).span.start.datetime(),
            extract_timespans(text, lang, anchor)[0].span.start.datetime())


@NIGHT_ANCHORS
@pytest.mark.parametrize("hour", [10, 11, 12, 1, 2, 22, 23])
@pytest.mark.parametrize("lang,text,around,at", NIGHTS)
def test_around_reads_as_at_beside_a_night(lang, text, around, at, hour, anchor):
    assert (_starts(text.format(around, hour), lang, anchor)
            == _starts(text.format(at, hour), lang, anchor))


@pytest.mark.parametrize("lang,text,day,hour", [
    ("fr", "cette nuit aux environs de 11 heures", 1, 23),
    ("fr", "cette nuit aux alentours de 10 heures", 1, 22),
    ("cs", "dnes v noci kolem 23 hodin", 1, 23),
    ("cs", "v pátek v noci okolo 22 hodin", 5, 22),
    ("bg", "в петък през нощта около 23 часа", 5, 23),
    *(pytest.param(*row, marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2402")) for row in [
    ("nl", "'s nachts rond 2 uur", 2, 2),
    ("cs", "dnes v noci kolem 11 hodin", 1, 23),
    ("cs", "v noci kolem 2 hodin", 2, 2),
    ("bg", "през нощта около 2 часа", 2, 2),
])])
def test_a_night_phrase_that_around_parts_from_its_hour(lang, text, day, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start.datetime() == datetime(2026, 6, day, hour)


@HOURS
@pytest.mark.parametrize("lang,text", [
    ("de", "heute nacht gegen 20 personen"), ("de", "nachts gegen 23 personen"),
    ("nl", "vannacht rond 20 gasten"), ("fr", "cette nuit vers 20 invités"),
    ("de", "heute nacht gegen 11 spieler")])
def test_a_count_beside_a_night_is_no_clock(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert got.span.end.datetime() - got.span.start.datetime() > timedelta(hours=1)
