"""A range that starts before the part of the day it is on and ends in it: da
"fra 9 til 11 i morgen formiddag", where "formiddag" opens at 10:00.

Said on Tuesday 27 June 2017.
"""
from datetime import date, datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def read(text, lang, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 4))
    return got.span.start_datetime, got.span.end_datetime, got.remainder


@pytest.mark.parametrize("hour", (8, 14, 22))
@pytest.mark.parametrize("lang, text, start, end, rest", [
    ("da", "fra 8 til 10 i morgen formiddag", 8, 10, ""),
    ("da", "mellem 9 og 11 i morgen formiddag", 9, 11, ""),
    ("da", "møde fra 9 til 11 i morgen formiddag", 9, 11, "møde"),
    ("nb", "fra 9 til 11 i morgen formiddag", 9, 11, ""),
    ("sv", "från 8 till 10 i morgon förmiddag", 8, 10, ""),
    ("sv", "möte mellan 9 och 11 i morgon förmiddag", 9, 11, "möte"),
    ("de", "von 8 bis 10 morgen Vormittag", 8, 10, ""),
    ("de", "von 9 bis 11 morgen Vormittag", 9, 11, ""),
    ("en", "from 4 to 6 tomorrow morning", 4, 6, ""),
    ("en", "from 11 to 1 tomorrow afternoon", 11, 13, ""),
    # a range that starts inside its band
    ("da", "fra 10 til 11 i morgen formiddag", 10, 11, ""),
    ("da", "fra 2 til 4 i morgen eftermiddag", 14, 16, ""),
    ("en", "from 8 to 10 tomorrow morning", 8, 10, ""),
    # the day in front of the range, and its part of the day behind it
    ("nb", "i morgen fra 9 til 11 om formiddagen", 9, 11, "om"),
    ("nb", "i morgen fra 11 til 1 om ettermiddagen", 11, 13, "om"),
    ("nb", "i morgen fra 5 til 7 om kvelden", 17, 19, "om"),
])
def test_hours_of_tomorrow(lang, text, start, end, rest, hour):
    day = datetime(2017, 6, 28)
    assert read(text, lang, hour) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1),
        rest)


@pytest.mark.parametrize("hour", (8, 14, 22))
@pytest.mark.parametrize("lang, text, day, start, end", [
    ("nb", "på fredag fra 9 til 11 om formiddagen", (6, 30), 9, 11),
    ("nb", "5. juli fra 9 til 11 om formiddagen", (7, 5), 9, 11),
    ("sv", "på fredag från 9 till 11 på förmiddagen", (6, 30), 9, 11),
    ("de", "am 5. Juli von 9 bis 11 am Vormittag", (7, 5), 9, 11),
    ("de", "morgen Treffen von 9 bis 11 am Vormittag", (6, 28), 9, 11),
])
def test_a_date_in_front(lang, text, day, start, end, hour):
    midnight = datetime(2017, *day)
    assert read(text, lang, hour)[:2] == (
        midnight + timedelta(hours=start),
        midnight + timedelta(hours=end, minutes=1))


@pytest.mark.parametrize("hour", (8, 14, 22))
@pytest.mark.parametrize("lang, text", [
    ("de", "am 5. Juli Vormittag von 9 bis 11"),
    ("de", "am 5. Juli abends von 5 bis 7"),
    ("es", "el 5 de julio por la noche de 7 a 9"),
    ("fr", "le 5 juillet au soir de 17 heures à 19 heures"),
    ("pt", "5 de julho à noite das 5 às 7"),
])
def test_a_date_and_a_part_of_the_day_in_front_stay_on_the_date(
        lang, text, hour):
    assert read(text, lang, hour)[0].date() == date(2017, 7, 5)


@pytest.mark.parametrize("lang, text, day, start, end", [
    ("pl", "od 9 rano do 3 po południu", 28, 9, 15),
    ("en", "from 11 to 3 in the afternoon", 27, 11, 15),
])
def test_a_range_that_runs_keeps_its_day(lang, text, day, start, end):
    """The day of a range that runs at the anchor is open: #2229."""
    day = datetime(2017, 6, day)
    assert read(text, lang, 13) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1), "")


def test_tonight_is_today_when_it_is_over():
    assert read("from 7 to 9 tonight", "en", 22) == (
        datetime(2017, 6, 27, 19), datetime(2017, 6, 27, 21, 1), "")


@pytest.mark.parametrize("hour", (8, 14))
def test_a_range_that_is_ahead_is_today(hour):
    assert read("de las 7 a las 9 de la noche", "es", hour) == (
        datetime(2017, 6, 27, 19), datetime(2017, 6, 27, 21, 1), "")


@pytest.mark.parametrize("lang, text, start, end", [
    ("da", "fra 9 til 11 om formiddagen", 9, 11),
    ("sv", "från 9 till 11 på förmiddagen", 9, 11),
    ("en", "from 11 to 1 in the afternoon", 11, 13),
])
def test_a_range_that_is_over_is_of_the_next_day(lang, text, start, end):
    day = datetime(2017, 6, 28)
    assert read(text, lang, 14) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1), "")


@pytest.mark.xfail(strict=True, reason=ISSUE + "2249")
@pytest.mark.parametrize("lang, text, start, end", [
    ("sv", "mellan 8 och 10 i morgon", 8, 10),
    ("sv", "mellan 2 och 4 i morgon", 2, 4),
])
def test_two_bare_hours_behind_between(lang, text, start, end):
    day = datetime(2017, 6, 28)
    assert read(text, lang, 14) == (
        day + timedelta(hours=start), day + timedelta(hours=end, minutes=1), "")


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text, day, start, end", [
    # "i aften" is this evening, also when it is over
    ("da", "fra 5 til 7 i aften", 27, 17, 19),
    ("da", "fra 5 til 7 i aftes", 26, 17, 19),
    ("da", "fra 9 til 11 i formiddag", 27, 9, 11),
    ("nb", "fra 5 til 7 i kveld", 27, 17, 19),
    ("nb", "fra 11 til 1 i ettermiddag", 27, 11, 13),
    # a length behind the range
    ("en", "from 11 am to 1 in the afternoon in 3 days", 30, 11, 13),
    ("en", "from 2 to 4 in the afternoon in 3 days", 30, 14, 16),
    ("de", "von 9 bis 11 am Vormittag in 3 Tagen", 30, 9, 11),
    ("da", "fra 9 til 11 om formiddagen om 3 dage", 30, 9, 11),
    ("es", "de 11 a 1 de la tarde en 3 días", 30, 11, 13),
    ("it", "dalle 5 alle 7 di sera tra 3 giorni", 30, 17, 19),
])
def test_a_part_of_today_and_a_length(lang, text, day, start, end, hour):
    midnight = datetime(2017, 6, day)
    assert read(text, lang, hour)[:2] == (
        midnight + timedelta(hours=start),
        midnight + timedelta(hours=end, minutes=1))


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text", [
    ("en", "from 11 am to 1 in the afternoon every friday"),
    ("en", "from 11 am to 1 in the afternoon each friday"),
    ("en", "from 11 am to 1 in the afternoon, on friday"),
    ("es", "de 7 a 9 de la noche todos los viernes"),
    ("es", "de 11 a 1 de la tarde cada viernes"),
    ("it", "dalle 5 alle 7 di sera ogni venerdì"),
    ("da", "fra 9 til 11 om formiddagen hver fredag"),
    ("sv", "från 9 till 11 på förmiddagen varje fredag"),
])
def test_a_weekday_behind_the_range(lang, text, hour):
    assert read(text, lang, hour)[0].date() == date(2017, 6, 30)


def june(day, start, end):
    midnight = datetime(2017, 6, 1) + timedelta(days=day - 1)
    return (midnight + timedelta(hours=start),
            midnight + timedelta(hours=end, minutes=1))


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text, first, second", [
    ("es", "el viernes de 9 de la mañana a 6 de la tarde, "
           "el sábado de 10 de la mañana a 3 de la tarde",
     june(30, 9, 18), june(31, 10, 15)),
    ("es", "el viernes de 9 de la mañana a 6 de la tarde "
           "el sábado de 10 de la mañana a 3 de la tarde",
     june(30, 9, 18), june(31, 10, 15)),
    ("es", "mañana de 9 de la mañana a 6 de la tarde, "
           "el viernes de 10 de la mañana a 2 de la tarde",
     june(28, 9, 18), june(30, 10, 14)),
    ("es", "abierto el viernes de 10:00 a 18:00 y "
           "el sábado de 10:00 a 2 de la tarde",
     june(30, 10, 18), june(31, 10, 14)),
    ("es", "el viernes de 9 de la mañana a 6 de la tarde, "
           "el sábado de 10:00 a 18:00",
     june(30, 9, 18), june(31, 10, 18)),
    ("es", "el viernes de 9 de la mañana a 6 de la tarde "
           "el sábado de 10 de la mañana a 18:00",
     june(30, 9, 18), june(31, 10, 18)),
    ("es", "el viernes de 9 de la mañana a 9 de la noche, "
           "el sábado de 10:00 a 21:00",
     june(30, 9, 21), june(31, 10, 21)),
    ("pt", "amanhã das 10:00 às 18:00, sexta das 10 da manhã às 2 da tarde",
     june(28, 10, 18), june(30, 10, 14)),
    ("pt", "amanhã das 10:00 às 18:00 sexta das 10 da manhã às 2 da tarde",
     june(28, 10, 18), june(30, 10, 14)),
    ("pt", "sexta das 9 da manhã às 6 da tarde "
           "sábado das 10 da manhã às 3 da tarde",
     june(30, 9, 18), june(31, 10, 15)),
    ("ca", "divendres de 9 del matí a 6 de la tarda, "
           "dissabte de 10 del matí a 3 de la tarda",
     june(30, 9, 18), june(31, 10, 15)),
    ("ca", "divendres de 9 del matí a 6 de la tarda "
           "dissabte de 10 del matí a 3 de la tarda",
     june(30, 9, 18), june(31, 10, 15)),
    ("de", "am freitag von 9 uhr morgens bis 6 uhr abends, "
           "von 10 uhr morgens bis 3 uhr nachmittags am samstag",
     june(30, 9, 18), june(31, 10, 15)),
    ("de", "am freitag von 9 uhr morgens bis 6 uhr abends "
           "von 10 uhr morgens bis 3 uhr nachmittags am samstag",
     june(30, 9, 18), june(31, 10, 15)),
    ("de", "am freitag von 9 uhr morgens bis 6 uhr abends "
           "am samstag von 10 uhr morgens bis 3 uhr nachmittags",
     june(30, 9, 18), june(31, 10, 15)),
])
def test_opening_times_of_two_days(lang, text, first, second, hour):
    anchor = datetime(2017, 6, 27, hour)
    got = extract_timespan(text, lang, anchor).span
    assert (got.start_datetime, got.end_datetime) == first
    assert [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, lang, anchor)] == [first, second]


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text, start, end", [
    ("es", "el viernes de 9 de la mañana a 9 de la noche", 9, 21),
    ("ca", "divendres de 9 del matí a 9 del vespre", 9, 21),
    ("ca", "de 8 del matí a 10 de la nit el divendres", 8, 22),
    ("en", "on friday from 7 in the morning to 9 in the evening", 7, 21),
])
def test_a_long_day(lang, text, start, end, hour):
    anchor = datetime(2017, 6, 27, hour)
    for found in ([extract_timespan(text, lang, anchor)],
                  extract_timespans(text, lang, anchor)):
        assert [(m.span.start_datetime, m.span.end_datetime)
                for m in found] == [june(30, start, end)]


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text, day, start, end", [
    ("es", "de 9 a 6 de la tarde el viernes de la semana que viene", 7, 9, 18),
    ("es", "de 2 a 6 de la tarde el viernes de la semana que viene", 7, 14, 18),
    ("es", "de 9 de la mañana a 6 de la tarde el viernes 7 de julio", 7, 9, 18),
    ("es", "de 9 de la mañana a 6 de la tarde el viernes 7 de julio de 2017", 7, 9, 18),
    ("es", "de 11 a 1 de la tarde el jueves 6 de julio", 6, 11, 13),
    ("pt", "das 10 da manhã às 3 da tarde na sexta 7 de julho", 7, 10, 15),
    ("pt", "das 10 da manhã às 3 da tarde na sexta-feira, 7 de julho", 7, 10, 15),
    ("pt", "das 10 da manhã às 3 da tarde na sexta da semana que vem", 7, 10, 15),
    ("ca", "de 9 del matí a 6 de la tarda el divendres 7 de juliol", 7, 9, 18),
    ("ca", "de 9 del matí a 6 de la tarda divendres de la setmana que ve", 7, 9, 18),
    ("en", "from 11 to 1 in the afternoon on friday the 7th of july", 7, 11, 13),
    ("en", "from 11 am to 1 in the afternoon on friday the 7th of july", 7, 11, 13),
    ("en", "from 11 to 1 in the afternoon on friday of next week", 7, 11, 13),
    ("en", "from 9 to 11 in the morning on friday of next week", 7, 9, 11),
    ("da", "fra 9 til 11 om formiddagen på fredag i næste uge", 7, 9, 11),
    ("de", "von 9 bis 11 uhr vormittags am freitag den 7. juli 2017", 7, 9, 11),
    ("de", "von 9 bis 11 uhr vormittags am freitag, dem 7. juli", 7, 9, 11),
    ("pl", "od 5 do 7 wieczorem w piątek w przyszłym tygodniu", 7, 17, 19),
    ("pl", "od 5 do 7 wieczorem w piątek przyszłego tygodnia", 7, 17, 19),
    ("pl", "od 9 rano do 6 po południu w piątek w przyszłym tygodniu", 7, 9, 18),
    ("pl", "od 9 rano do 6 po południu w piątek przyszłego tygodnia", 7, 9, 18),
    ("pl", "od 9 do 11 rano w piątek w przyszłym tygodniu", 7, 9, 11),
    ("pl", "od 2 do 6 po południu w piątek w przyszłym tygodniu", 7, 14, 18),
    ("sl", "od 5 do 7 zvečer v petek naslednji teden", 7, 17, 19),
])
def test_the_whole_date_behind_the_range(lang, text, day, start, end, hour):
    anchor = datetime(2017, 6, 27, hour)
    for found in ([extract_timespan(text, lang, anchor)],
                  extract_timespans(text, lang, anchor)):
        assert [(m.span.start_datetime, m.span.end_datetime)
                for m in found] == [june(30 + day, start, end)]


@pytest.mark.parametrize("hour", (9, 14, 22))
@pytest.mark.parametrize("lang, text", [
    ("es", "de 9:00 a 18:00 el viernes, de 10 de la mañana a 3 de la tarde el sábado"),
    ("es", "de 9:00 a 18:00 el viernes de 10 de la mañana a 3 de la tarde el sábado"),
    ("es", "de 9:00 a 18:00 el viernes, de 10 a 3 de la tarde el sábado"),
    ("pt", "das 9:00 às 18:00 sexta, das 10 da manhã às 3 da tarde sábado"),
    ("ca", "de 9:00 a 18:00 divendres, de 10 del matí a 3 de la tarda dissabte"),
    ("gl", "de 9:00 a 18:00 venres, de 10 da mañá a 3 da tarde sábado"),
    ("gl", "das 9 da mañá ás 6 da tarde venres, das 10 da mañá ás 3 da tarde sábado"),
    ("ro", "de la 9:00 la 18:00 vineri, de la 10 la 3 după-amiaza sâmbătă"),
])
def test_the_first_of_two_ranges_with_its_day_behind(lang, text, hour):
    assert read(text, lang, hour)[:2] == june(30, 9, 18)


@pytest.mark.parametrize("hour", (9, 14, 22))
def test_a_date_with_its_year_is_no_second_range(hour):
    assert read("de 2 a 6 de la tarde el 30 de junio de 2017", "es", hour) == (
        *june(30, 14, 18), "")


@pytest.mark.parametrize("lang, text", [
    ("es", "de 9 de la mañana a 1 de la tarde y "
           "de 2 de la tarde a 6 de la tarde el viernes"),
    ("pt", "das 9 da manhã à 1 da tarde e das 2 da tarde às 6 da tarde na sexta"),
])
def test_two_ranges_before_one_day_are_two_mentions(lang, text):
    found = extract_timespans(text, lang, datetime(2017, 6, 27, 9))
    assert [(m.span.start_datetime, m.span.end_datetime) for m in found] == [
        june(27, 9, 13), june(30, 14, 18)]
