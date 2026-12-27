"""An hour that nothing counts is no shift of the day beside it.

"Happy hour friday from the bar" is Friday, and "two days before friday" is
Wednesday.  Monday 1 June 2026, worked out by hand.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

TOMORROW, FRIDAY, SATURDAY, SUNDAY = 2, 5, 6, 7


def day(lang, text, hour):
    span = extract_timespan(text, lang, datetime(2026, 6, 1, hour)).span
    start, end = span.start.datetime(), span.end.datetime()
    assert (end - start).days == 1 and start.month == 6
    return start.day


@pytest.mark.parametrize("lang,text,expected", [
    ("en", "opening hours tomorrow from the shop", TOMORROW),
    ("en", "the hours tomorrow from ten people", TOMORROW),
    ("en", "happy hour friday from the bar", FRIDAY),
    ("en", "happy hour friday after work", FRIDAY),
    ("en", "opening hours saturday from the clinic", SATURDAY),
    ("en", "visiting hours sunday from the clinic", SUNDAY),
    ("en", "friday hours from the shop", FRIDAY),
    ("ar", "ساعات غدا بعد العمل", TOMORROW),
    ("ca", "hores demà després de la feina", TOMORROW),
    ("cs", "hodiny zítra po práci", TOMORROW),
    ("da", "timer i morgen efter arbejde", TOMORROW),
    ("de", "glückliche Stunde Freitag nach der Arbeit", FRIDAY),
    ("de", "Stunde Freitag vor der Schule", FRIDAY),
    ("el", "ώρες αύριο μετά τη δουλειά", TOMORROW),
    ("es", "hora viernes después del trabajo", FRIDAY),
    ("fa", "ساعت فردا بعد از کار", TOMORROW),
    ("fr", "heures vendredi après le travail", FRIDAY),
    ("fr", "heure vendredi avant le travail", FRIDAY),
    ("gl", "horas mañá despois do traballo", TOMORROW),
    ("he", "שעות מחר אחרי העבודה", TOMORROW),
    ("hr", "sati sutra nakon posla", TOMORROW),
    ("id", "jam besok setelah kerja", TOMORROW),
    ("it", "ore domani dopo il lavoro", TOMORROW),
    ("lt", "valandos rytoj po darbo", TOMORROW),
    ("lv", "stundas rīt pēc darba", TOMORROW),
    ("nb", "timer i morgen etter jobb", TOMORROW),
    ("nl", "uur vrijdag voor het eten", FRIDAY),
    ("pl", "godziny jutro po pracy", TOMORROW),
    ("pt", "hora sexta-feira antes do almoço", FRIDAY),
    ("ro", "ore mâine după muncă", TOMORROW),
    ("sl", "ure jutri po službi", TOMORROW),
    ("sq", "orë nesër pas punës", TOMORROW),
    ("sv", "timmar imorgon efter jobbet", TOMORROW),
    ("uk", "години завтра після роботи", TOMORROW),
])
@pytest.mark.parametrize("hour", [9, 14, 22])
def test_an_uncounted_hour_moves_no_day(lang, text, expected, hour):
    assert day(lang, text, hour) == expected


def test_the_weekday_before_a_holiday_keeps_its_place():
    span = extract_timespan("opening hours saturday before christmas", "en",
                            datetime(2026, 6, 1, 9)).span
    assert (span.start.datetime(), span.end.datetime()) == (
        datetime(2026, 12, 19), datetime(2026, 12, 20))


@pytest.mark.parametrize("lang,text,expected", [
    ("en", "two days from friday", 7),
    ("en", "a week from monday", 8),
    ("en", "the day after tomorrow", 3),
    ("en", "a week tomorrow", 9),
    ("cs", "příští týden ve středu vyrazíme po botanické zahradě", 10),
    ("sl", "prihodnji teden v soboto gremo po jagode", 13),
    ("de", "zwei Tage nach Freitag", 7),
    ("eu", "ostirala baino 3 egun lehenago", 2),
    ("fr", "deux jours après vendredi", 7),
    ("hu", "3 nappal péntek előtt", 2),
    ("hu", "egy nappal péntek előtt", 4),
])
def test_a_counted_unit_moves_the_day(lang, text, expected):
    assert day(lang, text, 9) == expected
