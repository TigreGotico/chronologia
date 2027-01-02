"""An hour from 21 to 23 beside a night word whose band starts at midnight.

Ruling 40 gives 9, 10 and 11 beside such a word to the evening, so 21, 22 and
23 name the same times: de "heute Nacht um 11" and "heute Nacht um 23 Uhr".

Every expected instant is worked out by hand from the anchor.  1 June 2026 is a
Monday, and Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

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


_NEXT_NIGHT = {"um 23 uhr in der nacht", "klokken 23 i nat",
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
    ("nl", "in de nacht van de 24e om 23 uur", 24, 23, "in"),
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


@pytest.mark.parametrize("sep", [", ", " "])
@pytest.mark.parametrize("day,date", [(0, 2), (1, 5)])
@pytest.mark.parametrize("lang,night,days", [
    ("nl", "vannacht om 23 uur", ("morgen vrij", "vrijdag vrij")),
    ("da", "i nat klokken 23", ("i morgen fri", "fredag fri")),
    ("sv", "i natt klockan 23", ("i morgon ledig", "fredag ledig")),
    ("nb", "i natt klokken 23", ("i morgen fri", "fredag fri")),
    ("nn", "i natt klokka 23", ("i morgon fri", "fredag fri")),
    ("fr", "cette nuit à 23 heures", ("demain congé", "vendredi congé")),
    ("it", "questa notte alle 23", ("domani libero", "venerdì libero")),
    ("de", "in der nacht um 23 uhr", ("morgen frei", "freitag frei")),
])
def test_a_day_in_the_next_clause_takes_no_night_clock(lang, night, days, day, date, sep):
    text, anchor = night + sep + days[day], datetime(2026, 6, 1, 9)
    tonight = datetime(2026, 6, 1, 23)
    first = extract_timespan(text, lang, anchor)
    # the nights with a name or a word for "this"; the others stay refused
    if lang in ("nl", "fr", "it"):
        assert first.span.start.datetime() == tonight
    else:
        assert first is None
    starts = [m.span.start.datetime() for m in extract_timespans(text, lang, anchor)]
    assert starts[-2:] == [tonight, datetime(2026, 6, date)]
    starts = [c.span.start.datetime() for c in extract_candidates(text, lang, anchor)]
    assert tonight in starts and datetime(2026, 6, date, 23) not in starts


# the night has a day of its own, and ruling 36 refuses only a night with no name
@pytest.mark.parametrize("sep", [", ", " "])
@pytest.mark.parametrize("day,date", [("morgen frei", 2), ("freitag frei", 5)])
def test_tonight_in_front_of_the_day_of_the_next_clause(day, date, sep):
    text, anchor = f"heute nacht um 23 uhr{sep}{day}", datetime(2026, 6, 1, 9)
    tonight = datetime(2026, 6, 1, 23)
    assert extract_timespan(text, "de", anchor).span.start.datetime() == tonight
    starts = [m.span.start.datetime() for m in extract_timespans(text, "de", anchor)]
    assert starts == [tonight, datetime(2026, 6, date)]

@pytest.mark.parametrize("lang,text,start", [
    ("de", "am wochenende nachts um 23 uhr", (6, 6)),
    ("de", "nächste woche nachts um 23 uhr", (6, 8)),
    ("de", "im juli nachts um 23 uhr", (7, 1)),
    ("nl", "in het weekend in de nacht om 23 uur", (6, 6)),
    ("nl", "volgende week in de nacht om 23 uur", (6, 8)),
    ("fr", "ce week-end dans la nuit à 23 heures", (6, 6)),
    ("fr", "la semaine prochaine dans la nuit à 23 heures", (6, 8)),
    ("it", "nel fine settimana di notte alle 23", (6, 6)),
    ("it", "la prossima settimana di notte alle 23", (6, 8)),
    ("da", "i weekenden om natten klokken 23", (6, 6)),
    ("da", "næste uge om natten klokken 23", (6, 8)),
    ("sv", "i helgen på natten klockan 23", (6, 6)),
    ("sv", "nästa vecka på natten klockan 23", (6, 8)),
    ("nb", "i helgen om natten klokken 23", (6, 6)),
    ("nb", "neste uke om natten klokken 23", (6, 8)),
    ("nn", "i helga om natta klokka 23", (6, 6)),
    ("nn", "neste veke om natta klokka 23", (6, 8)),
])
def test_a_night_of_a_longer_span_is_not_named(lang, text, start):
    anchor = datetime(2026, 6, 1, 9)
    assert extract_timespan(text, lang, anchor) is None
    assert extract_timespans(text, lang, anchor)[0].span.start.datetime() == (
        datetime(2026, *start))


@pytest.mark.parametrize("order", ["{0} {1} {2}", "{1} {2} {0}", "{1} {0} {2}"])
@pytest.mark.parametrize("lang,span,night,clock", [
    ("de", "in einer woche", "in der nacht", "um 23 uhr"),
    ("de", "in einem monat", "in der nacht", "um 23 uhr"),
    ("de", "vor zwei tagen", "in der nacht", "um 23 uhr"),
    ("de", "seit einer woche", "in der nacht", "um 23 uhr"),
    ("de", "für zwei wochen", "in der nacht", "um 23 uhr"),
    ("de", "in ein paar tagen", "in der nacht", "um 23 uhr"),
    ("de", "übernächste woche", "in der nacht", "um 23 uhr"),
    ("de", "am 24.", "in der nacht", "um 23 uhr"),
    ("de", "am vierundzwanzigsten", "in der nacht", "um 23 uhr"),
    ("nl", "over een week", "in de nacht", "om 23 uur"),
    ("nl", "sinds een week", "in de nacht", "om 23 uur"),
    ("nl", "op de 24e", "in de nacht", "om 23 uur"),
    ("fr", "dans une semaine", "dans la nuit", "à 23 heures"),
    ("fr", "depuis une semaine", "dans la nuit", "à 23 heures"),
    ("fr", "le 24", "dans la nuit", "à 23 heures"),
    ("it", "fra una settimana", "di notte", "alle 23"),
    ("it", "entro una settimana", "di notte", "alle 23"),
    ("it", "il 24", "di notte", "alle 23"),
    ("da", "om en uge", "om natten", "klokken 23"),
    ("da", "inden for en uge", "om natten", "klokken 23"),
    ("da", "den 24.", "om natten", "klokken 23"),
    ("sv", "om en vecka", "på natten", "klockan 23"),
    ("sv", "inom en vecka", "på natten", "klockan 23"),
    ("sv", "den 24", "på natten", "klockan 23"),
    ("nb", "om en uke", "om natten", "klokken 23"),
    ("nb", "innen en uke", "om natten", "klokken 23"),
    ("nb", "den 24.", "om natten", "klokken 23"),
    ("nn", "om ei veke", "om natta", "klokka 23"),
    ("nn", "innan ei veke", "om natta", "klokka 23"),
    ("nn", "den 24.", "om natta", "klokka 23"),
    ("sv", "för tre dagar sedan", "på natten", "klockan 23"),
    ("de", "am nächsten tag", "in der nacht", "um 23 uhr"),
    ("de", "am nächsten tag", "nachts", "um 23 uhr"),
    ("de", "am letzten tag", "in der nacht", "um 23 uhr"),
    ("nl", "de volgende dag", "in de nacht", "om 23 uur"),
    ("da", "næste dag", "om natten", "klokken 23"),
    ("sv", "nästa dag", "på natten", "klockan 23"),
    ("nb", "neste dag", "om natten", "klokken 23"),
    ("nn", "neste dag", "om natta", "klokka 23"),
    ("fr", "le jour suivant", "dans la nuit", "à 23 heures"),
])
def test_a_night_beside_an_unclear_day_is_not_tonight(lang, span, night, clock, order):
    text, anchor = order.format(span, night, clock), datetime(2026, 6, 1, 9)
    for read in extract_timespan, extract_event:
        found = read(text, lang, anchor)
        assert found is None or found.span.start.datetime() != datetime(2026, 6, 1, 23)


@pytest.mark.parametrize("lang,text", [
    ("de", "in einer woche in der nacht um 23 uhr"),
    ("de", "nachts um 23 uhr seit einer woche"),
    ("sv", "på natten klockan 23 för tre dagar sedan"),
    ("nb", "i natt klokken 23 for tre dager siden"),
])
def test_a_length_beside_a_late_hour_is_no_event(lang, text):
    assert extract_event(text, lang, datetime(2026, 6, 1, 9)) is None


def test_the_night_of_three_days_ago():
    found = extract_event("vor drei tagen nachts um 23 uhr", "de",
                          datetime(2026, 6, 1, 9))
    assert (found.span.start_datetime, found.duration) == (
        datetime(2026, 5, 29, 23), None)


@pytest.mark.parametrize("lang,text", [
    ("de", "nimm 2 tabletten in der nacht um 23 uhr"),
    ("de", "wecker 2 in der nacht um 23 uhr"),
    ("de", "in einer woche in der nacht um 23 uhr"),
    ("de", "alle zwei wochen in der nacht um 23 uhr"),
])
def test_an_unread_number_keeps_the_clock_apart(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 9)) is None


@pytest.mark.parametrize("lang,text", [
    ("de", "stelle einen wecker in der nacht um 23 uhr"),
    ("nl", "zet een wekker in de nacht om 23 uur"),
    ("fr", "mets une alarme dans la nuit à 23 heures"),
    ("fr", "cette nuit à partir de 23 heures"),
    ("it", "metti una sveglia di notte alle 23"),
    ("sv", "ställ ett larm på natten klockan 23"),
    ("da", "sæt en alarm om natten klokken 23"),
    ("nb", "sett en alarm om natten klokken 23"),
    ("nn", "set ein alarm om natta klokka 23"),
])
def test_an_article_is_no_number(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 9))[:2] == _minute(
        datetime(2026, 6, 1, 23))


@pytest.mark.parametrize("lang,text", [
    ("de", "in der nacht des samstags um 23 uhr"),
    ("de", "am 24. in der nacht um 23 uhr"),
    ("de", "am vierundzwanzigsten in der nacht um 23 uhr"),
    ("de", "am ersten in der nacht um 23 uhr"),
    ("de", "am 1. in der nacht um 23 uhr"),
    ("nl", "op de eerste in de nacht om 23 uur"),
    ("nb", "den første om natten klokken 23"),
    ("nl", "op de 24e in de nacht om 23 uur"),
    ("nl", "op de vierentwintigste in de nacht om 23 uur"),
    ("nl", "in de nacht op de 24e om 23 uur"),
    ("fr", "la nuit du 24 à 23h"),
    ("fr", "le 24 dans la nuit à 23h"),
    ("fr", "le vingt-quatre dans la nuit à 23h"),
    ("it", "nella notte del 24 alle 23"),
    ("it", "il 24 di notte alle 23"),
    ("it", "il ventiquattro di notte alle 23"),
    ("sv", "natten den 24 klockan 23"),
    ("nb", "den 24. om natten klokken 23"),
    ("sv", "den 24:e på natten klockan 23"),
    ("ar", "ليلة 24 في 23:00"),
    ("ar", "ليلة رأس السنة في 23:00"),
])
def test_a_night_of_a_day_that_is_not_read(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 9)) is None


@pytest.mark.parametrize("order", ["{0} {1}", "{0} {1} {2}", "{2} {0} {1}"])
@pytest.mark.parametrize("lang,clock,more,nights", [
    ("de", "um 23 uhr", "bitte", (
        "in der nacht vor der hochzeit", "in der nacht davor", "in der nacht danach",
        "in der nacht nach dem fest", "in der nacht des sturms", "vorletzte nacht",
        "in der vorletzten nacht", "in jener nacht", "in der folgenden nacht",
        "in der übernächsten nacht", "in einer anderen nacht", "in der ersten nacht",
        "in der heiligen nacht", "in der letzten nacht der reise",
        "neulich nachts", "eines nachts")),
    ("nl", "om 23 uur", "graag", (
        "in de nacht voor het examen", "de nacht ervoor", "de nacht erna",
        "in die nacht", "de andere nacht", "de volgende nacht", "in de heilige nacht")),
    ("sv", "klockan 23", "tack", (
        "natten innan", "natten före provet", "natten efter", "den andra natten",
        "den natten", "nästa natt")),
    ("da", "klokken 23", "tak", (
        "natten før", "natten før eksamen", "natten efter", "forleden nat", "den nat",
        "den følgende nat", "næste nat", "den hellige nat")),
    ("nb", "klokken 23", "takk", (
        "natten før", "natten før eksamen", "natten etter", "den natten",
        "den følgende natten", "neste natt", "den hellige natten")),
    ("nn", "klokka 23", "takk", (
        "natta før", "natta før julafta", "natta etter", "den natta", "neste natt")),
    ("fr", "à 23 heures", "merci", (
        "la nuit avant l'examen", "la nuit après la fête", "la nuit suivante",
        "la nuit précédente", "la nuit d'avant", "l'autre nuit", "la nuit dernière",
        "la nuit sainte", "la nuit des musées")),
    ("it", "alle 23", "grazie", (
        "la notte prima degli esami", "la notte prima", "la notte precedente",
        "la notte seguente", "la notte dopo", "l'altra notte", "quella notte",
        "la prossima notte", "la notte santa", "la notte bianca")),
])
def test_another_night_is_not_tonight(lang, clock, more, nights, order):
    for night in nights:
        text, anchor = order.format(night, clock, more), datetime(2026, 6, 1, 9)
        for read in extract_timespan, extract_event:
            found = read(text, lang, anchor)
            assert (found is None
                    or found.span.start.datetime() != datetime(2026, 6, 1, 23)), text


# these nights are other nights too, and read as tonight
@_wrong(2511)
@pytest.mark.parametrize("lang,text", [
    ("nb", "her om natten klokken 23"),
    ("fr", "cette nuit-là à 23 heures"),

    ("de", "in den ferien in der nacht um 23 uhr"),
    ("fr", "pendant les vacances dans la nuit à 23 heures"),
    ("nb", "i påsken om natten klokken 23"),
    ("da", "til påske om natten klokken 23"),
])
def test_another_night_that_is_still_tonight(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 9)) is None


def test_a_late_hour_in_the_night_of_a_named_part_of_a_day():
    anchor = datetime(2026, 6, 1, 9)
    # the day is named (ruling 36)
    assert _read("de", "am freitagabend in der nacht um 23 uhr", anchor)[0] == (
        datetime(2026, 6, 5, 23))
    # a morning never holds 23:00 (ruling 20)
    assert extract_timespan("am dienstagmorgen in der nacht um 23 uhr", "de", anchor) is None


@pytest.mark.parametrize("lang,text,when", [
    ("it", "a natale di notte alle 23", (2026, 12, 25, 23)),
    ("it", "a pasqua di notte alle 23", (2027, 3, 28, 23)),
    ("it", "a capodanno di notte alle 23", (2027, 1, 1, 23)),
    ("it", "a ferragosto di notte alle 23", (2026, 8, 15, 23)),
    ("nb", "på julaften i natt klokken 23", (2026, 12, 24, 23)),
    ("nn", "på julaftan i natt klokka 23", (2026, 12, 24, 23)),
    ("sv", "på julafton i natt klockan 23", (2026, 12, 24, 23)),
    ("da", "juleaften i nat klokken 23", (2026, 12, 24, 23)),
    # the evening
    ("it", "a natale di sera alle 21", (2026, 12, 25, 21)),
    ("nb", "på julaften i kveld klokken 21", (2026, 12, 24, 21)),
])
def test_a_feast_in_front_of_the_part_of_the_day(lang, text, when):
    found = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert [m.span.start.datetime() for m in found] == [datetime(*when)]


@_wrong(2559)
@pytest.mark.parametrize("lang,text", [
    ("de", "weck mich nachts um 23 uhr"),
    ("fr", "la nuit à 23 heures"),
    ("it", "svegliami nella notte alle 23"),
])
def test_a_plain_night_that_is_not_read(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 9))[:2] == _minute(
        datetime(2026, 6, 1, 23))


def test_a_plain_night_in_norwegian():
    assert _read("nb", "på natten klokken 23", datetime(2026, 6, 1, 9))[:2] \
        == _minute(datetime(2026, 6, 1, 23))


@pytest.mark.parametrize("lang,text", [
    ("de", "raum 12 heute nacht um 23 uhr"),
    ("nl", "kamer 5 vannacht om 23 uur"),
    ("fr", "bus 12 cette nuit à 23h"),
])
def test_a_number_beside_tonight_is_no_day(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 9))[:2] == _minute(
        datetime(2026, 6, 1, 23))


@pytest.mark.parametrize("lang,text,day", [
    ("fy", "nacht om 23:00", 1),
    ("fy", "freed yn de nacht om 23:00", 5),
    ("hy", "ուրբաթ գիշեր ժամը 23:00", 5),
    ("is", "í nótt klukkan 23:00", 1),
    ("lt", "penktadienio naktį 23:00", 5),
    ("sq", "të premten e natës në 23:00", 5),
])
def test_the_other_nights_that_start_at_midnight(lang, text, day):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[:2] == _minute(
        datetime(2026, 6, day, 23))


# Ben Sedira, Dictionnaire français-arabe (1882), "veille": "leilet elkhemis" is
# the eve of Thursday, and under "nuit" the night of Thursday
@pytest.mark.parametrize("text", ["ليلة الجمعة في 23:00", "ليلة 5 يونيو في 23:00"])
def test_an_arabic_night_of_a_day_can_be_the_one_before_it(text):
    assert extract_timespan(text, "ar", datetime(2026, 6, 1, 14)) is None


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


@pytest.mark.parametrize("lang,text,start", [
    ("nb", "sist natt", datetime(2026, 5, 31)),
    ("nn", "sist natt", datetime(2026, 5, 31)),
    ("nb", "til sist mandag", datetime(2026, 5, 25)),
    ("nb", "til sist mandag klokken 9", datetime(2026, 5, 25, 9)),
])
def test_the_norwegian_word_for_last(lang, text, start):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[0] == start


def test_first_friday_and_last_monday():
    spans = [m.span for m in extract_timespans(
        "først fredag, sist mandag", "nb", datetime(2026, 6, 1, 14))]
    assert [s.start.datetime() for s in spans] == [
        datetime(2026, 6, 5), datetime(2026, 5, 25)]


@ANCHORS
@pytest.mark.parametrize("lang,text,left", [
    ("de", "jede nacht um 23 uhr", "jede"),
    ("nl", "elke nacht om 23 uur", "elke"),
])
def test_the_late_hour_of_every_night(lang, text, left, anchor):
    day = 2 if anchor > datetime(2026, 6, 1, 23) else 1
    assert _read(lang, text, anchor) == (*_minute(datetime(2026, 6, day, 23)), left)


def test_a_range_of_every_night():
    assert _read("de", "jede nacht von 23 uhr bis 5 uhr", datetime(2026, 6, 1, 14)) == (
        datetime(2026, 6, 1, 23), datetime(2026, 6, 2, 5, 1), "jede")


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("ru", "сегодня ночью в 23:00"),
    ("ru", "сегодня ночью в 22:00"),
    ("uk", "сьогодні вночі о 23:00"),
    ("uk", "сьогодні вночі о 22:00"),
])
def test_a_night_named_from_the_day_before_it(lang, text, anchor):
    hour = int(text[-5:-3])
    assert _read(lang, text, anchor)[:2] == _minute(datetime(2026, 6, 1, hour))


@pytest.mark.parametrize("lang,text", [
    ("sv", "på lördagar på natten klockan 23"),
    ("it", "la vigilia di natale di notte alle 23"),
    ("sv", "häromdagen på natten klockan 23"),
    ("de", "samstags in der nacht um 23 uhr"),
    ("nl", "zaterdags in de nacht om 23 uur"),
    ("fr", "tous les vendredis dans la nuit à 23 heures"),
    *(pytest.param(*row, marks=_wrong(2511)) for row in [
    ("fr", "le lendemain dans la nuit à 23 heures"),
    ("fr", "la veille dans la nuit à 23 heures"),
    ("de", "an meinem geburtstag in der nacht um 23 uhr"),
    ("de", "am monatsende in der nacht um 23 uhr"),
    ("de", "am wochenanfang in der nacht um 23 uhr"),
    ("de", "neulich in der nacht um 23 uhr"),
    ("de", "demnächst in der nacht um 23 uhr"),
])])
def test_a_day_word_that_is_not_read_is_not_tonight(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 9)) is None


# "la settimana" is no length here
@_wrong(2511)
@pytest.mark.parametrize("text", ["di notte alle 23 alla fine della settimana",
                                  "di sera alle 21 alla fine della settimana"])
def test_the_end_of_the_week_is_no_length(text):
    assert extract_event(text, "it", datetime(2026, 6, 1, 9)) is None


@_wrong(2511)
@pytest.mark.parametrize("text,day", [
    ("am übernächsten freitag in der nacht um 23 uhr", 12),
    ("am vorletzten freitag in der nacht um 23 uhr", -9),
])
def test_a_friday_that_is_not_the_next_one(text, day):
    assert _read("de", text, datetime(2026, 6, 1, 9))[:2] == _minute(
        datetime(2026, 6, 1, 23) + timedelta(days=day - 1))


@pytest.mark.parametrize("order", ["{0} {1} {2}", "{1} {2} {0}", "{1} {0} {2}"])
@pytest.mark.parametrize("lang,days,night,clock", [
    ("de", ("eines tages", "tags darauf", "des letzten monates", "in jenen jahren"),
     "in der nacht", "um 23 uhr"),
    ("nl", ("daags erna", "na dit etmaal", "in die weekjes", "na twee etmalen"),
     "in de nacht", "om 23 uur"),
    ("da", ("den sidste dag", "den dagen", "dagen før", "dagen efter", "de sidste dage",
            "dagene efter", "ugerne efter", "månederne før", "årene efter", "døgnet efter"),
     "om natten", "klokken 23"),
    ("sv", ("sista dagen", "de närmaste dagarna", "dagen före", "dagen efter",
            "under veckorna", "i slutet av månaderna", "åren efter", "dygnet efter"),
     "på natten", "klockan 23"),
    ("nb", ("siste dagen", "den siste dagen", "de neste dagene", "dagen før",
            "dagen etter", "de siste ukene", "månedene etter", "åra etter", "døgna etter"),
     "om natten", "klokken 23"),
    ("nn", ("siste dagen", "dei neste dagane", "dagen før", "dagen etter",
            "dei siste vekene", "månadane etter", "månadene etter", "åra etter",
            "døgeret etter"), "om natta", "klokka 23"),
    ("fr", ("le dernier jour", "toute la journée", "les semaines suivantes",
            "le mois dernier", "ces années"), "dans la nuit", "à 23 heures"),
    ("it", ("l'ultimo giorno", "tutta la giornata", "quelle settimane", "quel mese",
            "quegli anni"), "di notte", "alle 23"),
    ("is", ("daginn eftir", "síðasta daginn", "dagana á eftir", "vikurnar á eftir",
            "mánuðina á eftir", "árin á eftir", "sólarhringinn á eftir"),
     "um nóttina", "klukkan 23:00"),
    ("fy", ("de lêste dei", "nei de wiken", "nei it moantsje", "yn dy jierren"),
     "yn de nacht", "om 23:00"),
    ("lt", ("paskutinėmis dienomis", "tomis savaitėmis", "tuose mėnesiuose",
            "tuose metuose", "paskutinę parą"), "naktį", "23:00"),
])
def test_no_form_of_a_day_or_longer_is_tonight(lang, days, night, clock, order):
    anchor = datetime(2026, 6, 1, 9)
    for day in days:
        text = order.format(day, night, clock)
        for read in extract_timespan, extract_event:
            found = read(text, lang, anchor)
            assert (found is None
                    or found.span.start.datetime() != datetime(2026, 6, 1, 23)), text


@pytest.mark.parametrize("lang,text", [
    ("hy", "գիշերը ժամը 23:00"), ("ar", "في الليل في 23:00"), ("mk", "ноќе во 23:00"),
    ("sq", "e natës në 23:00"),
])
def test_a_locale_with_no_list_of_those_forms_takes_no_plain_night(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 9)) is None


# the Académie has Father Christmas come "durant la nuit de Noël", which is the
# night from 24 to 25 December (https://dictionnaire-academie.fr/article/A9N0523)
@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("fr", "la nuit de noël à 23h"), ("fr", "la nuit de noël à 23 heures"),
    ("fr", "dans la nuit de noël à 23h"), ("fr", "messe la nuit de noël à 23h"),
    ("fr", "la nuit de pâques à 23h"), ("fr", "la nuit du nouvel an à 23h"),
    ("fr", "la nuit de la saint-sylvestre à 23h"), ("fr", "la nuit d'halloween à 23h"),
    ("fr", "la nuit de la toussaint à 23h"), ("it", "la notte di natale alle 23"),
])
def test_the_night_of_a_feast_can_be_the_one_before_it(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None
    assert extract_event(text, lang, anchor) is None


@pytest.mark.parametrize("lang,text", [
    ("de", "letzte nacht um 23 uhr"),
    ("nl", "afgelopen nacht om 23 uur"),
    ("nb", "sist natt klokken 23"),
    ("nn", "sist natt klokka 23"),
])
def test_the_last_night(lang, text):
    assert _read(lang, text, datetime(2026, 6, 1, 14))[:2] == _minute(
        datetime(2026, 5, 31, 23))


@pytest.mark.parametrize("lang,text,start,days", [
    ("de", "die ersten drei tage im juni", 1, 3),
    ("de", "hotel für 3 tage im mai", None, 3),
    ("de", "kurs drei tage im oktober", None, 3),
    # five working days from a Monday
    ("pt", "os primeiros 5 dias úteis do mês", 1, 5),
    # "for a week", from the small hours of the coming night
    ("da", "i en uge i nat klokken 2", 2, 7),
    ("nb", "i en uke i natt klokken 2", 2, 7),
    ("sv", "i en vecka i natt klockan 2", 2, 7),
    # "for a week" with an evening
    ("sv", "ta medicinen i en vecka på kvällen klockan 21", 1, 7),
    ("sv", "påminn mig i en vecka på kvällen klockan 22 om medicinen", 1, 7),
    ("sv", "i en vecka i kväll klockan 21", 1, 7),
    ("da", "i en uge i aften klokken 21", 1, 7),
    ("nb", "i en uke i kveld klokken 21", 1, 7),
])
def test_a_length_with_no_late_hour_stays_an_event(lang, text, start, days):
    event = extract_event(text, lang, datetime(2026, 6, 1, 9))
    assert event.duration == timedelta(days=days)
    if start:
        assert event.span.start.date() == datetime(2026, 6, start).date()
