"""A weekday and a part of the day in one word.  The bands are those of CLDR 47.

The first tests are said on Tuesday 27 June 2017 at 13:04.  The tests of a week,
a month and a range are said on Wednesday 10 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHOR = datetime(2017, 6, 27, 13, 4)


def at(day, hour, month=6, minute=0):
    return datetime(2017, month, day, hour, minute)


def read(lang, text):
    got = extract_timespan(text, lang, ANCHOR)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "am Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "am Montagmorgen", at(3, 5, 7), at(3, 10, 7)),
    ("de", "Samstagnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "Sonntagnacht", at(2, 0, 7), at(2, 5, 7)),
    ("de", "Dienstagvormittag", at(4, 10, 7), at(4, 12, 7)),
    ("de", "Mittwochmittag", at(28, 12), at(28, 12, minute=1)),
    ("de", "Sonnabendabend", at(1, 18, 7), at(2, 0, 7)),
    ("de", "Sonnabendnachmittag", at(1, 13, 7), at(1, 18, 7)),
    ("de", "letzten Freitagabend", at(23, 18), at(24, 0)),
    ("de", "nächsten Freitagabend", at(30, 18), at(1, 0, 7)),
    ("de", "Freitagabend, 30. Juni", at(30, 18), at(1, 0, 7)),
    ("nl", "vrijdagmorgen", at(30, 6), at(30, 12)),
    ("sv", "fredagskväll", at(30, 18), at(1, 0, 7)),
    ("sv", "på lördagsmorgonen", at(1, 5, 7), at(1, 10, 7)),
    ("nb", "fredagskvelden", at(30, 18), at(1, 0, 7)),
    ("nb", "lørdagsmorgen", at(1, 6, 7), at(1, 10, 7)),
    ("nn", "laurdagskveld", at(1, 18, 7), at(2, 0, 7)),
])
def test_the_part_of_the_weekday(lang, text, start, end):
    assert read(lang, text)[:2] == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("de", "am Freitagabend um 8", at(30, 20)),
    ("de", "am Freitagabend um 12", at(1, 0, 7)),
    ("de", "am Montagmorgen um 9", at(3, 9, 7)),
    ("de", "am Samstagabend um halb acht", at(1, 19, 7, 30)),
    ("nl", "vrijdagmorgen om 9", at(30, 9)),
    ("sv", "på fredagskvällen klockan 8", at(30, 20)),
    ("nb", "fredagskveld klokken 8", at(30, 20)),
])
def test_the_clock_after_the_compound(lang, text, start):
    assert read(lang, text)[0] == start


@pytest.mark.parametrize("text,start,end", [
    ("Freitagabend von 7 bis 9", at(30, 19), at(30, 21, minute=1)),
    ("Montagmorgen von 9 bis 11", at(3, 9, 7), at(3, 11, 7, 1)),
    ("heute Morgen von 9 bis 11", at(27, 9), at(27, 11, minute=1)),
    ("heute Morgen zwischen 8 und 10", at(27, 8), at(27, 10, minute=1)),
])
def test_a_clock_range_in_the_part_of_the_day(text, start, end):
    assert read("de", text) == (start, end, "")


def test_a_range_of_compounds():
    assert read("de", "von Freitagabend bis Sonntagabend") == (
        at(30, 18), at(3, 0, 7), "")


def test_sonnabend_is_the_whole_saturday():
    assert read("de", "Sonnabend") == (at(1, 0, 7), at(2, 0, 7), "")


@pytest.mark.parametrize("text", ["der Montagabendfilm", "das Freitagabendspiel"])
def test_a_longer_compound_is_no_day(text):
    assert extract_timespan(text, "de", ANCHOR) is None


@pytest.mark.parametrize("text,weekday,hour", [
    ("jeden Freitagabend um 8", 4, 20), ("freitagabends um 8", 4, 20),
    ("samstagmorgens um 9", 5, 9),
])
def test_the_weekly_rule(text, weekday, hour):
    rule = extract_recurrence(text, "de", ANCHOR).recurrence
    assert (rule.freq, rule.byday, rule.byhour) == (
        "WEEKLY", ((None, weekday),), (hour,))


@pytest.mark.parametrize("text,start,end,left", [
    ("heute Morgen", at(27, 5), at(27, 10), ""),
    ("gestern Morgen", at(26, 5), at(26, 10), ""),
    ("heute Morgen um halb sechs", at(27, 5, minute=30), at(27, 5, minute=31), ""),
    ("gestern Morgen um 9", at(26, 9), at(26, 9, minute=1), ""),
    ("Notier bitte, dass der Rasensprenger heute Morgen um halb sieben gelaufen ist.",
     at(27, 6, minute=30), at(27, 6, minute=31),
     "Notier bitte, dass der Rasensprenger gelaufen ist"),
    ("vorgestern Morgen", at(25, 5), at(25, 10), ""),
    ("am Freitag Morgen", at(30, 5), at(30, 10), ""),
    ("morgen", at(28, 0), at(29, 0), ""),
    # a list of days keeps its first day
    ("heute morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
    ("heute, morgen und übermorgen", at(27, 0), at(28, 0), "morgen und übermorgen"),
])
def test_morgen_is_the_morning_after_a_day_and_tomorrow_alone(text, start, end, left):
    assert read("de", text) == (start, end, left)


HOURS = (9, 14, 22)
OCTOBER = (datetime(2026, 10, 1), datetime(2026, 11, 1))


def june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def span(got):
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "Freitagabend nächste Woche", june(19, 18), june(20)),
    ("de", "nächste Woche Freitagabend", june(19, 18), june(20)),
    ("de", "Freitagabend nächste Woche um 8", june(19, 20), june(19, 20, 1)),
    ("de", "um 8 Freitagabend nächste Woche", june(19, 20), june(19, 20, 1)),
    ("de", "Freitagabend letzte Woche", june(5, 18), june(6)),
    ("de", "Montagabend dieser Woche", june(8, 18), june(9)),
    ("de", "Freitag Morgen nächste Woche", june(19, 5), june(19, 10)),
    ("nb", "fredagskveld neste uke", june(19, 18), june(20)),
    ("nl", "vrijdagmorgen volgende week", june(19, 6), june(19, 12)),
    ("nn", "fredagskveld neste veke", june(19, 18), june(20)),
    ("sv", "fredagskväll nästa vecka", june(19, 18), june(20)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_week_names_the_week_of_the_compound(lang, text, start, end, hour):
    anchor = june(10, hour)
    for got in (extract_timespan(text, lang, anchor),
                extract_event(text, lang, anchor),
                extract_candidates(text, lang, anchor)[0]):
        assert span(got) == (start, end)
    assert extract_timespan(text, lang, anchor).remainder == ""


@pytest.mark.parametrize("lang,text,left", [
    ("de", "Freitagabend im Oktober", "Freitagabend"),
    ("de", "im Oktober Freitagabend", "Freitagabend"),
    ("nb", "fredagskveld i oktober", "fredagskveld i"),
    ("nb", "i oktober fredagskveld", "i fredagskveld"),
    ("nl", "vrijdagmorgen in oktober", "vrijdagmorgen"),
    ("nl", "in oktober vrijdagmorgen", "vrijdagmorgen"),
    ("nn", "fredagskveld i oktober", "fredagskveld i"),
    ("nn", "i oktober fredagskveld", "i fredagskveld"),
    ("sv", "fredagskväll i oktober", "fredagskväll i"),
    ("sv", "i oktober fredagskväll", "i fredagskväll"),
    # two words, and the month first
    ("en", "in october on friday evening", "on friday evening"),
    ("en", "in october friday evening at 8", "friday evening at 8"),
    ("en", "at 8 in october on friday evening", "at 8 on friday evening"),
    ("es", "en octubre el viernes por la noche", "el viernes por la noche"),
    ("fr", "en octobre vendredi soir", "vendredi soir"),
    ("ru", "в октябре в пятницу вечером", "в пятницу вечером"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_month_beside_the_weekday_is_the_reading(lang, text, left, hour):
    got = extract_timespan(text, lang, june(10, hour))
    assert (*span(got), got.remainder) == (*OCTOBER, left)


def test_a_day_of_the_month_keeps_the_part_of_the_day():
    got = extract_timespan("october 5 friday evening", "en", june(10, 9))
    assert span(got) == (datetime(2026, 10, 5, 18), datetime(2026, 10, 5, 21))


@pytest.mark.parametrize("hour", HOURS)
def test_two_days_that_each_have_a_part(hour):
    text, anchor = "gestern abend und heute morgen", june(10, hour)
    got = extract_timespan(text, "de", anchor)
    assert (*span(got), got.remainder) == (june(9, 18), june(10),
                                           "und heute morgen")
    assert [span(m) for m in extract_timespans(text, "de", anchor)] == [
        (june(9, 18), june(10)), (june(10, 5), june(10, 10))]


@pytest.mark.parametrize("lang,text,until", [
    ("de", "jeden Tag bis Freitagabend", june(12, 18)),
    ("de", "jeden Tag von Montagmorgen bis Freitagabend", june(20)),
    ("nb", "hver dag til fredagskveld", june(12, 18)),
    ("nl", "elke dag tot vrijdagmorgen", june(12, 6)),
    ("nl", "elke dag van maandagmorgen tot vrijdagmorgen", june(19, 12)),
    ("nn", "kvar dag til fredagskveld", june(12, 18)),
    ("sv", "varje dag till fredagskväll", june(12, 18)),
    ("sv", "varje dag från söndagskväll till fredagskväll", june(20)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_rule_that_ends_at_a_compound(lang, text, until, hour):
    rule = extract_recurrence(text, lang, june(10, hour)).recurrence
    assert (rule.freq, rule.until.datetime()) == ("DAILY", until)


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "von Freitagabend bis Sonntagabend nächste Woche",
     june(19, 18), june(22)),
    ("de", "vom Freitagabend bis zum Sonntagabend der nächsten Woche",
     june(19, 18), june(22)),
    ("de", "von Freitagabend bis Sonntagabend letzte Woche",
     june(5, 18), june(8)),
    ("nb", "fra fredagskveld til søndagskveld neste uke",
     june(19, 18), june(22)),
    ("nl", "van vrijdagmorgen tot zondagmorgen volgende week",
     june(19, 6), june(21, 12)),
    ("nn", "frå fredagskveld til sundagskveld neste veke",
     june(19, 18), june(22)),
    ("sv", "från fredagskväll till söndagskväll nästa vecka",
     june(19, 18), june(22)),
    ("de", "von Freitagabend bis Sonntagabend im Oktober", *OCTOBER),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_week_or_the_month_behind_a_range(lang, text, start, end, hour):
    assert span(extract_timespan(text, lang, june(10, hour))) == (start, end)


@pytest.mark.parametrize("lang,text,end", [
    ("de", "am Freitagabend ein Treffen von 7 bis 9", june(13)),
    ("nl", "vrijdagmorgen een afspraak van 7 tot 9", june(12, 12)),
])
def test_a_part_of_a_day_does_not_take_the_hours_behind_other_words(
        lang, text, end):
    start = june(12, 6 if lang == "nl" else 18)
    assert span(extract_timespan(text, lang, june(10, 9))) == (start, end)


JULY = datetime(2026, 7, 1), datetime(2026, 8, 1)
SUMMER = datetime(2026, 6, 1), datetime(2026, 9, 1)
NEXT_YEAR = datetime(2027, 1, 1), datetime(2028, 1, 1)
WEEKEND = june(20), june(22)


@pytest.mark.parametrize("lang,text,start,end,left", [
    ("de", "Freitagabend nächsten Monat", *JULY, "Freitagabend"),
    ("de", "nächsten Monat Freitagabend", *JULY, "Freitagabend"),
    ("de", "nächsten Monat am Freitagabend", *JULY, "am Freitagabend"),
    ("de", "Freitagabend nächstes Jahr", *NEXT_YEAR, "Freitagabend"),
    ("de", "2027 Freitagabend um 8", *NEXT_YEAR, "Freitagabend um 8"),
    ("de", "Freitagabend im Sommer", *SUMMER, "Freitagabend"),
    ("de", "im Sommer Freitagabend um 8", *SUMMER, "Freitagabend um 8"),
    ("de", "nächstes Quartal Freitagabend",
     datetime(2026, 7, 1), datetime(2026, 10, 1), "Freitagabend"),
    ("de", "nächstes Wochenende Freitagabend", *WEEKEND, "Freitagabend"),
    ("de", "an Weihnachten Freitagabend um 8",
     datetime(2026, 12, 25), datetime(2026, 12, 26), "Freitagabend um 8"),
    ("nb", "neste helg fredagskveld", *WEEKEND, "fredagskveld"),
    ("nl", "vrijdagmorgen in de zomer", *SUMMER, "vrijdagmorgen"),
    ("nl", "in de zomer vrijdagmorgen om 9", *SUMMER, "vrijdagmorgen om 9"),
    ("sv", "fredagskväll i sommar", *SUMMER, "fredagskväll i"),
    ("sv", "nästa månad på fredagskväll", *JULY, "på fredagskväll"),
    ("sv", "nästa helg fredagskväll", *WEEKEND, "fredagskväll"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_longer_period_beside_the_compound(lang, text, start, end, left, hour):
    got = extract_timespan(text, lang, june(10, hour))
    assert (*span(got), got.remainder) == (start, end, left)


@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "KW 26 Freitagabend", june(26, 18), june(27)),
    ("de", "Freitagabend KW 26", june(26, 18), june(27)),
    ("de", "KW 26 am Freitagabend um 8", june(26, 20), june(26, 20, 1)),
    ("nb", "uke 26 fredagskveld", june(26, 18), june(27)),
    ("nl", "week 26 vrijdagmorgen", june(26, 6), june(26, 12)),
    ("sv", "vecka 26 fredagskväll", june(26, 18), june(27)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_number_of_the_week_beside_the_compound(lang, text, start, end, hour):
    got = extract_timespan(text, lang, june(10, hour))
    assert (*span(got), got.remainder) == (start, end, "")


def no_date(text, anchor):
    return (extract_timespan(text, "de", anchor) is None
            and not extract_timespans(text, "de", anchor)
            and not extract_candidates(text, "de", anchor))


@pytest.mark.parametrize("text,weekday", [
    ("der Kurs ist freitagabends", 4), ("sonntagabends läuft der Tatort", 6),
    ("freitagabends um 8", 4), ("sonntagmorgens um 10 ist Messe", 6),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_weekday_that_repeats_is_a_rule_and_no_date(text, weekday, hour):
    anchor = june(10, hour)
    assert no_date(text, anchor)
    rule = extract_recurrence(text, "de", anchor).recurrence
    assert (rule.freq, rule.byday) == ("WEEKLY", ((None, weekday),))


@pytest.mark.parametrize("text", ["im Laufe des Freitagabends",
                                  "am Ende des Freitagabends"])
def test_the_genitive_is_not_this_evening(text):
    assert no_date(text, june(10, 9))
    assert extract_event(text, "de", june(10, 9)) is None


def test_the_date_beside_a_weekday_that_repeats():
    text = "sonntagabends läuft der Tatort, morgen kommt Besuch"
    assert span(extract_timespan(text, "de", june(10, 9))) == (june(11), june(12))
    assert [span(m) for m in extract_timespans(text, "de", june(10, 9))] == [
        (june(11), june(12))]
    assert span(extract_timespan("freitagabends im Sommer", "de", june(10, 9))) == SUMMER


@pytest.mark.parametrize("lang,text,start,end,left", [
    ("de", "nimm den Samstagabend-Film heute um 20:15 auf",
     june(10, 20, 15), june(10, 20, 16), "nimm den Samstagabend-Film auf"),
    ("de", "der Sonntagabend-Krimi läuft morgen", june(11), june(12),
     "der Sonntagabend-Krimi läuft"),
    ("nl", "de vrijdagavond-film is morgen om 8", june(11, 8), june(11, 8, 1),
     "de vrijdagavond-film is"),
])
def test_a_compound_in_a_name_is_no_day(lang, text, start, end, left):
    got = extract_timespan(text, lang, june(10, 9))
    assert (*span(got), got.remainder) == (start, end, left)


@pytest.mark.parametrize("text", ["der Sonntagabend-Krimi",
                                  "jeden Montagabend-Kurs besuchen"])
def test_a_name_alone_has_no_reading(text):
    assert extract_timespan(text, "de", june(10, 9)) is None
    assert extract_recurrence(text, "de", june(10, 9)) is None


def test_a_hyphen_before_a_clock_is_no_name():
    assert span(extract_timespan("Freitagabend-20 Uhr", "de", june(10, 9))) == (
        june(12, 20), june(12, 20, 1))


def test_frueh_is_the_morning():
    assert read("de", "Freitagfrüh um 7")[0] == at(30, 7)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2563")
@pytest.mark.parametrize("lang,text,end", [
    ("de", "bis Freitagabend nächste Woche", june(20)),
    ("de", "bis Freitag Abend nächste Woche", june(20)),
    ("en", "until friday evening next week", june(19, 21)),
])
def test_an_open_range_ends_in_the_week_that_is_named(lang, text, end):
    assert span(extract_timespan(text, lang, june(10, 9))) == (june(10, 9), end)


# The comma behind a day, or the full stop, divides two appointments.
FIRST_CLOCK = [
    ("de", "Meeting am Montag um 14 Uhr. Freitagabend Essen mit Anna.", june(15, 14)),
    ("de", "Zahnarzt morgen um 9, Freitagabend Party", june(11, 9)),
    ("de", "Abholung heute um 17 Uhr, Freitagabend Konzert", june(10, 17)),
    ("de", "Erinnere mich morgen um 9, Freitagabend auch", june(11, 9)),
    ("de", "Er kommt am Montag um 8. Freitagabend fährt er.", june(15, 8)),
    ("de", "Zahnarzt morgen um halb neun, Freitagabend Party", june(11, 8, 30)),
    ("de", "Zahnarzt morgen um 9:30, Freitagabend Party", june(11, 9, 30)),
    ("nl", "Tandarts morgen om 9, vrijdagmorgen vergadering", june(11, 9)),
    ("nl", "Tandarts morgen om half negen, vrijdagavond feest", june(11, 8, 30)),
    ("sv", "Tandläkare i morgon klockan 9, fredagskväll fest", june(11, 9)),
    ("nb", "Tannlege i morgen klokken 9, fredagskveld fest", june(11, 9)),
    ("nn", "Tannlege i morgon klokka 9, fredagskveld fest", june(11, 9)),
    ("de", "Zahnarzt morgen halb neun, Freitagabend Party", june(11, 8, 30)),
    ("de", "Zahnarzt morgen Viertel nach neun, Freitagabend Party", june(11, 9, 15)),
    ("de", "Zahnarzt am Montag Viertel vor drei, Freitagabend Party",
     june(15, 2, 45)),
    ("de", "Treffen morgen Mittag, Freitagabend Party", june(11, 12)),
    ("de", "weck mich morgen halb sieben, Samstagmorgen auch", june(11, 6, 30)),
    ("nl", "Tandarts morgen half negen, vrijdagavond feest", june(11, 8, 30)),
    ("sv", "Tandläkare i morgon halv nio, fredagskväll fest", june(11, 8, 30)),
    ("nb", "Tannlege i morgen halv ni, fredagskveld fest", june(11, 8, 30)),
    ("nn", "Tannlege i morgon halv ni, fredagskveld fest", june(11, 8, 30)),
    # a date is a day too
    ("de", "Zahnarzt am 12. Juni um 9, Samstagabend Party", june(12, 9)),
    ("de", "Zahnarzt am zwölften Juni um 9, Samstagabend Party", june(12, 9)),
    ("nl", "Tandarts op 12 juni om 9, zaterdagavond feest", june(12, 9)),
    ("nb", "Tannlege 12. juni klokken 9, lørdagskveld fest", june(12, 9)),
    ("de", "Zahnarzt am 12.06.2026 um 9, Samstagabend Party", june(12, 9)),
    ("de", "Zahnarzt am 12.06.26 um 9:30, Samstagabend Party", june(12, 9, 30)),
    ("nl", "Tandarts 12-06-2026 om 9, zaterdagavond feest", june(12, 9)),
    ("sv", "Tandläkare 2026-06-12 klockan 9, lördagskväll fest", june(12, 9)),
    ("nb", "Tannlege 12.06.2026 klokken 9, lørdagskveld fest", june(12, 9)),
    # the full stop of an abbreviation ends no sentence
    ("sv", "Tandläkare i morgon kl. 9, fredagskväll fest", june(11, 9)),
    ("sv", "Tandläkare i morgon kl. nio, fredagskväll fest", june(11, 9)),
    ("nb", "Tannlege i morgen kl. 9, fredagskveld fest", june(11, 9)),
    ("nn", "Tannlege i morgon kl. 9, fredagskveld fest", june(11, 9)),
    ("sv", "Tandläkare i morgon kl. halv nio, fredagskväll fest", june(11, 8, 30)),
    ("nb", "Tannlege i morgen kl. halv ni, fredagskveld fest", june(11, 8, 30)),
    ("de", "Zahnarzt morgen ca. 9 Uhr, Freitagabend Party", june(11, 9)),
]

SHORT_MONTHS = [
    ("de", "Zahnarzt am 15. Okt. um 9 Uhr, Freitagabend Kino",
     datetime(2026, 10, 15, 9)),
    ("de", "Zahnarzt am 15. Aug. um 9:30, Freitagabend Kino",
     datetime(2026, 8, 15, 9, 30)),
    ("sv", "tandläkare 12 jan. klockan 9, lördagskväll fest",
     datetime(2027, 1, 12, 9)),
    ("nb", "tannlege 12. aug. kl. 9, fredagskveld fest", datetime(2026, 8, 12, 9)),
]

#: Each way to write 12 June, in front of its clock.
DATES = {
    "de": ("Zahnarzt am {} um 9, Samstagabend Party",
           ("12.06.2026", "12.06.26", "2026-06-12", "12. Juni", "12. Juni 2026",
            "12. Jun", "12. Jun 2026", "12. Jun.", "12. Jun. 2026")),
    "sv": ("Tandläkare den {} klockan 9, lördagskväll fest",
           ("2026-06-12", "12 juni", "12 juni 2026",
            "12 jun", "12 jun 2026", "12 jun.", "12 jun. 2026")),
    "nb": ("Tannlege {} klokken 9, lørdagskveld fest",
           ("12.06.2026", "12.06.26", "2026-06-12", "12. juni", "12. juni 2026",
            "12. jun", "12. jun 2026", "12. jun.", "12. jun. 2026")),
    "nn": ("Tannlege {} klokka 9, laurdagskveld fest",
           ("12.06.2026", "12.06.26", "2026-06-12", "12. juni", "12. juni 2026",
            "12. jun", "12. jun 2026", "12. jun.", "12. jun. 2026")),
    "nl": ("Tandarts op {} om 9, zaterdagavond feest",
           ("12-06-2026", "12-06-26", "2026-06-12", "12 juni", "12 juni 2026",
            "12 jun", "12 jun 2026", "12 jun.", "12 jun. 2026")),
}
for _lang, (_frame, _dates) in DATES.items():
    for _date in _dates:
        (SHORT_MONTHS if "jun." in _date.lower() else FIRST_CLOCK).append(
            (_lang, _frame.format(_date), june(12, 9)))


@pytest.mark.parametrize("lang,text,start", [
    pytest.param("de", "Zahnarzt am 24. um 9, Samstagabend Party", june(24, 9),
                 marks=pytest.mark.xfail(reason="#2553", strict=True)),
    pytest.param("de", "Heiligabend um 18 Uhr, Freitagabend Party",
                 datetime(2026, 12, 24, 18),
                 marks=pytest.mark.xfail(reason="#2601", strict=True)),
    pytest.param("de", "Zahnarzt an Weihnachten um 9, Freitagabend Party",
                 datetime(2026, 12, 25, 9),
                 marks=pytest.mark.xfail(reason="#2601", strict=True)),
    pytest.param("de", "Zahnarzt in 3 Tagen um 9, Freitagabend Party", june(13, 9),
                 marks=pytest.mark.xfail(reason="#2601", strict=True)),
])
def test_the_first_clock_that_a_compound_takes_away(lang, text, start):
    assert span(extract_timespan(text, lang, june(10, 9))) == (
        start, start + timedelta(minutes=1))


def starts(text, lang, anchor):
    """The start in the four readers of dates; the text is no rule."""
    assert extract_recurrence(text, lang, anchor) is None
    return [span(got)[0] for got in (
        extract_timespan(text, lang, anchor), extract_event(text, lang, anchor),
        extract_candidates(text, lang, anchor)[0],
        extract_timespans(text, lang, anchor)[0])]


@pytest.mark.parametrize("lang,text,start", FIRST_CLOCK)
@pytest.mark.parametrize("hour", HOURS)
def test_the_first_appointment_keeps_its_clock(lang, text, start, hour):
    assert starts(text, lang, june(10, hour)) == [start] * 4


@pytest.mark.parametrize("lang,text,start", SHORT_MONTHS)
@pytest.mark.parametrize("hour", HOURS)
def test_a_short_month_with_a_full_stop_keeps_its_clock(lang, text, start, hour):
    # extract_timespans lists the date and its clock apart
    assert starts(text, lang, june(10, hour))[:3] == [start] * 3


# No day stands in front of the comma, so the clock is that of the evening.
@pytest.mark.parametrize("lang,text,start", [
    ("nl", "bioscoop om 8, vrijdagavond", june(12, 20)),
    ("nl", "tafel voor twee om 7, zaterdagavond", june(13, 19)),
    ("nl", "film om half negen, vrijdagavond", june(12, 20, 30)),
    ("de", "Kino um 8, Freitagabend", june(12, 20)),
    ("sv", "bio klockan 8, fredagskväll", june(12, 20)),
    ("nb", "kino klokken 8, fredagskveld", june(12, 20)),
    ("nn", "kino klokka 8, fredagskveld", june(12, 20)),
    ("nl", "het gaat om het feest volgende week, vrijdagavond om 8", june(19, 20)),
    # "so" and "man" are abbreviations of a day and common words
    ("de", "so machen wir das nächste Woche, Freitagabend um 8", june(19, 20)),
    ("nb", "kan man komme neste uke, fredagskveld klokken 8", june(19, 20)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_comma_behind_no_day_does_not_divide(lang, text, start, hour):
    assert starts(text, lang, june(10, hour)) == [start] * 4


@pytest.mark.parametrize("lang,text", [
    ("de", "Zahnarzt morgen, Freitagabend Party"),
    ("de", "Zahnarzt morgen, Freitagabend um 8 Party"),
    ("de", "Zahnarzt morgen, Freitagmittag Essen"),
    ("sv", "Tandläkare i morgon, fredagskväll fest"),
    ("nb", "Tannlege i morgen, fredagskveld fest"),
    ("nn", "Tannlege i morgon, fredagskveld fest"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_first_of_two_days_that_disagree(lang, text, hour):
    assert starts(text, lang, june(10, hour)) == [june(11)] * 4


@pytest.mark.parametrize("lang,text", [
    ("de", "Zahnarzt am 12. Juni. Um 9 Samstagabend Party"),
    ("de", "Zahnarzt am 12. Jun. Um 9 Samstagabend Party"),
    ("de", "Zahnarzt am 12. Juni. Um 9 Samstag Abend Party"),
    ("sv", "Tandläkare 12 juni. Klockan 9 lördagskväll fest"),
    ("nl", "Tandarts op 12 juni. Om 9 zaterdagavond feest"),
    ("en", "dentist on june 12. At 9 saturday evening party"),
    ("de", "Zahnarzt am 12. Juni. 9 Leute kommen Samstagabend"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_full_stop_that_ends_the_sentence(lang, text, hour):
    for read in (extract_timespan, extract_event):
        assert span(read(text, lang, june(10, hour)))[0] != june(12, 21)


@pytest.mark.parametrize("hour", HOURS)
def test_a_dutch_compound_that_agrees_with_the_day(hour):
    # extract_timespans lists the two mentions
    text = "Tandarts morgen, donderdagavond om 8"
    assert starts(text, "nl", june(10, hour))[:3] == [june(11, 20)] * 3


@pytest.mark.parametrize("hour", HOURS)
def test_a_numbered_day_in_front_of_a_friday_evening(hour):
    text = "le 24 à 9h dentiste, vendredi soir fête"
    assert starts(text, "fr", june(10, hour)) == [june(24, 9)] * 4


# Ruling 15: two words name no single day, and in Dutch one word does not either.
@pytest.mark.parametrize("lang,text", [
    ("nl", "Tandarts morgen, vrijdagavond feest"),
    ("nl", "niet morgen, vrijdagavond om 8"),
    ("de", "Zahnarzt morgen, Freitag Abend Party"),
    ("en", "dentist tomorrow, friday evening party"),
    ("en", "wake me up tomorrow, friday morning at 7"),
    ("en", "not free tomorrow, friday evening at 8 is fine"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_two_days_that_disagree_have_no_reading(lang, text, hour):
    assert extract_timespan(text, lang, june(10, hour)) is None


def test_the_evening_of_the_day_in_front_of_the_comma():
    # 11 June is a Thursday
    got = extract_timespan("morgen, Donnerstagabend um 8", "de", june(10, 9))
    assert (*span(got), got.remainder) == (june(11, 20), june(11, 20, 1), "")


@pytest.mark.parametrize("lang,text,minute", [
    ("de", "weck mich jeden Montagmorgen 5 vor 7", 55),
    ("de", "weck mich jeden Montagmorgen um 5 vor 7", 55),
    ("de", "weck mich jeden Montag Morgen um 5 vor 7", 55),
    ("de", "weck mich jeden Montagmorgen um zehn vor sieben", 50),
    ("nl", "wek me elke maandagmorgen om vijf voor zeven", 55),
])
@pytest.mark.parametrize("hour", HOURS)
def test_the_minutes_before_the_hour_end_no_rule(lang, text, minute, hour):
    rule = extract_recurrence(text, lang, june(10, hour)).recurrence
    assert (rule.byday, rule.byhour, rule.byminute, rule.until) == (
        ((None, 0),), (6,), (minute,), None)


@pytest.mark.parametrize("lang,text", [
    ("en", "every day at 9 before 5 july"),
    ("de", "jeden Tag um 9 vor 5. Juli"),
])
def test_a_rule_that_ends_before_a_date(lang, text):
    rule = extract_recurrence(text, lang, june(10, 9)).recurrence
    assert rule.until.datetime() == datetime(2026, 7, 5)


@pytest.mark.parametrize("lang,text", [
    ("en", "every day at 9 before 2027"),
    ("de", "jeden Tag um 9 vor 2027"),
    ("nl", "elke dag om 9 voor 2027"),
])
def test_a_rule_that_ends_before_a_year(lang, text):
    rule = extract_recurrence(text, lang, june(10, 9)).recurrence
    assert rule.until.datetime() == datetime(2027, 1, 1)


@pytest.mark.parametrize("lang,text", [
    ("de", "jeden Freitagabend von 8 bis 10"),
    ("de", "freitagabends von 8 bis 10"),
    ("sv", "varje fredagskväll från 8 till 10"),
    ("nb", "hver fredagskveld fra 8 til 10"),
    ("nn", "kvar fredagskveld frå 8 til 10"),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_weekly_range_of_the_evening(lang, text, hour):
    rule = extract_recurrence(text, lang, june(10, hour)).recurrence
    assert (rule.freq, rule.byday, rule.byhour) == ("WEEKLY", ((None, 4),), (20,))


@pytest.mark.parametrize("hour", HOURS)
def test_a_late_hour_of_the_night_compound(hour):
    assert span(extract_timespan("Samstagnacht um 23 Uhr", "de", june(10, hour))) == (
        june(13, 23), june(13, 23, 1))


@pytest.mark.parametrize("lang,text,start", [
    ("de", "Ich war in Berlin letzte Woche. Freitagabend fahre ich wieder hin.",
     june(12, 18)),
    ("de", "Wir sehen uns nächste Woche. Freitagabend gehe ich ins Kino.",
     june(12, 18)),
    ("nl", "Ik was in Berlijn vorige week. Vrijdagavond ga ik weer.", june(12, 18)),
    ("sv", "Jag var i Berlin förra veckan. Fredagskväll åker jag igen.",
     june(12, 18)),
    ("nb", "Jeg var i Berlin forrige uke. Fredagskveld drar jeg igjen.",
     june(12, 18)),
    ("de", "Party nächste Woche, Freitagabend um 8", june(19, 20)),
    ("nl", "feest volgende week, vrijdagavond om 8", june(19, 20)),
    ("de", "im Sommer, Freitagabend um 8", june(1)),
])
@pytest.mark.parametrize("hour", HOURS)
def test_a_full_stop_divides_the_week_and_a_comma_does_not(lang, text, start, hour):
    assert span(extract_timespan(text, lang, june(10, hour)))[0] == start


@pytest.mark.xfail(reason="#2575", strict=True)
@pytest.mark.parametrize("lang,text", [
    ("de", "Wir fahren im Sommer. Freitagabend um 8 packen wir"),
    ("en", "we travel in summer. friday evening at 8 we pack"),
])
def test_the_evening_behind_a_season_is_not_this_evening(lang, text):
    assert span(extract_timespan(text, lang, june(10, 9)))[0] in (
        june(1), june(12, 20))
