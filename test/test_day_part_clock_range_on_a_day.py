# SPDX-License-Identifier: Apache-2.0
"""A day right before or after a range of two clocks dates both clocks (#1943).

The end of a range takes in its last minute: "from 2 to 4" ends at 16:01.
"""
from datetime import datetime as dt
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.events import extract_event
from chronologia.extract import timespan
from chronologia.extract.loader import LOCALE_DIR, load_lang_spec
from chronologia.extract.matcher import ConstructionMatcher

#: Tuesday 27 June 2017, 13:04
TUESDAY = dt(2017, 6, 27, 13, 4)


def _read(lang, text, anchor=TUESDAY):
    got = extract_timespan(text, lang, anchor)
    return got.span.start.datetime(), got.span.end.datetime(), got.remainder


@pytest.mark.parametrize("lang, text", [
    ("en", "tomorrow from 2 to 4 in the afternoon"),
    ("en", "tomorrow between 2 and 4 in the afternoon"),
    ("es", "mañana de las 2 a las 4 de la tarde"),
    ("es", "mañana de 2 a 4 de la tarde"),
    ("es", "mañana de las 14:00 a las 16:00"),
    ("ca", "demà de les 2 a les 4 de la tarda"),
    ("ca", "demà de 2 a 4 de la tarda"),
    ("pt", "amanhã das 2 às 4 da tarde"),
    ("pt", "amanhã das 14h às 16h"),
    ("pt", "amanhã das 14:00 às 16:00"),
    ("it", "domani dalle 2 alle 4 del pomeriggio"),
    ("fr", "demain de 14h à 16h"),
    ("fr", "demain de 2 à 4 heures de l'après-midi"),
    ("de", "morgen von 14 bis 16 Uhr"),
    ("de", "morgen von 2 bis 4 Uhr nachmittags"),
    ("nl", "morgen van 2 tot 4 uur 's middags"),
    ("nl", "morgen van 14 tot 16 uur"),
    ("gl", "mañá das 2 ás 4 da tarde"),
    ("gl", "mañá das 14:00 ás 16:00"),
    ("ast", "mañana de les 2 a les 4 de la tarde"),
    ("fy", "moarn fan 2 oant 4 oere middeis"),
    ("da", "i morgen fra 2 til 4 om eftermiddagen"),
    ("sv", "i morgon från 2 till 4 på eftermiddagen"),
    ("ro", "mâine de la 2 la 4 după-amiaza"),
    ("pl", "jutro od 2 do 4 po południu"),
    ("cs", "zítra od 2 do 4 odpoledne"),
    ("sk", "zajtra od 2 do 4 popoludní"),
    ("hr", "sutra od 2 do 4 popodne"),
    ("bg", "утре от 2 до 4 следобед"),
])
def test_tomorrow_from_two_to_four(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "")


@pytest.mark.parametrize("lang, text", [
    ("en", "on friday from 10 to 12 at night"),
    ("en", "from 10 to 12 at night on friday"),
    ("es", "el viernes de 10 a 12 de la noche"),
    ("es", "de 10 a 12 de la noche el viernes"),
    ("ca", "divendres de 10 a 12 de la nit"),
    ("pt", "sexta das 10 às 12 da noite"),
    ("it", "venerdì dalle 10 alle 12 di sera"),
    ("de", "am Freitag von 10 bis 12 Uhr abends"),
    ("de", "von 10 bis 12 Uhr abends am Freitag"),
    ("nl", "vrijdag van 10 tot 12 uur 's avonds"),
    ("gl", "venres das 10 ás 12 da noite"),
    ("ro", "vineri de la 10 la 12 noaptea"),
])
def test_friday_from_ten_to_the_midnight_that_ends_it(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 30, 22), dt(2017, 7, 1, 0, 1), "")


@pytest.mark.parametrize("lang, text, start, end, remainder", [
    # a title stays, the day does not
    ("en", "dentist on friday from 10 to 11 in the morning",
     dt(2017, 6, 30, 10), dt(2017, 6, 30, 11, 1), "dentist"),
    ("pt", "reunião amanhã das 2 às 4 da tarde",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "reunião"),
    ("fr", "réunion demain de 14h à 16h",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "réunion"),
    # the range ends on the day after the named one
    ("fr", "demain de 22h à 2h",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1), ""),
    ("es", "mañana de 10 de la noche a 2 de la madrugada",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1), ""),
    # the "de" of the date is no start of a range
    ("es", "el 5 de julio de 2 a 4 de la tarde",
     dt(2017, 7, 5, 14), dt(2017, 7, 5, 16, 1), ""),
    ("en", "from 2 to 4 in the afternoon on july 5",
     dt(2017, 7, 5, 14), dt(2017, 7, 5, 16, 1), ""),
    ("es", "ayer de 3 a 5 de la tarde",
     dt(2017, 6, 26, 15), dt(2017, 6, 26, 17, 1), ""),
    # "de la mañana" is a part of the day, not tomorrow
    ("es", "el lunes de 8 de la mañana a 2 de la tarde",
     dt(2017, 7, 3, 8), dt(2017, 7, 3, 14, 1), ""),
    # two written clocks between "das" and "às"
    ("pt", "das 14h às 16h",
     dt(2017, 6, 27, 14), dt(2017, 6, 27, 16, 1), ""),
    ("gl", "das 9 ás 11 da noite",
     dt(2017, 6, 27, 21), dt(2017, 6, 27, 23, 1), ""),
])
def test_the_day_and_the_range(lang, text, start, end, remainder):
    assert _read(lang, text) == (start, end, remainder)


@pytest.mark.parametrize("lang, text", [
    ("en", "from 2pm to 4pm tomorrow"),
    ("en", "between 2pm and 4pm tomorrow"),
    ("en", "from 2 to 4 in the afternoon tomorrow"),
    ("fr", "de 14h à 16h demain"),
    ("de", "von 14 Uhr bis 16 Uhr morgen"),
    ("nl", "van 14:00 tot 16:00 morgen"),
    ("it", "dalle 14:00 alle 16:00 domani"),
    ("es", "de las 2 de la tarde a las 4 de la tarde mañana"),
    ("ca", "de les 14:00 a les 16:00 demà"),
    ("pt", "das 14h às 16h de amanhã"),
    ("sv", "från 14:00 till 16:00 i morgon"),
    ("da", "fra 14:00 til 16:00 i morgen"),
    ("no", "fra 14:00 til 16:00 i morgen"),
    ("pl", "od 14:00 do 16:00 jutro"),
    ("cs", "od 14:00 do 16:00 zítra"),
    ("ru", "с 14:00 до 16:00 завтра"),
    ("uk", "з 14:00 до 16:00 завтра"),
    ("ro", "de la 14:00 la 16:00 mâine"),
    ("hr", "od 14:00 do 16:00 sutra"),
    ("fi", "klo 14:00 - 16:00 huomenna"),
    ("el", "από τις 14:00 μέχρι τις 16:00 αύριο"),
    ("es", "de 2 a 4 de la tarde de mañana"),
    ("pt", "das 2 às 4 da tarde de amanhã"),
    ("it", "dalle 2 alle 4 del pomeriggio di domani"),
    ("da", "fra 2 til 4 om eftermiddagen i morgen"),
    ("en", "meeting 2pm to 4pm tomorrow"),
])
def test_from_two_to_four_tomorrow(lang, text):
    start, end, _ = _read(lang, text)
    assert (start, end) == (dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1))


@pytest.mark.parametrize("lang, text, start, end", [
    # the start clock is before the end clock: one day
    ("en", "from 2pm to 4pm today", dt(2017, 6, 27, 14), dt(2017, 6, 27, 16, 1)),
    ("en", "from 2pm to 4pm yesterday",
     dt(2017, 6, 26, 14), dt(2017, 6, 26, 16, 1)),
    ("en", "from 2pm to 4pm the day after tomorrow",
     dt(2017, 6, 29, 14), dt(2017, 6, 29, 16, 1)),
    ("en", "from 2pm to 4pm on friday",
     dt(2017, 6, 30, 14), dt(2017, 6, 30, 16, 1)),
    ("en", "from 2pm to 4pm on july 5",
     dt(2017, 7, 5, 14), dt(2017, 7, 5, 16, 1)),
    # it is not: the end is on the day after the named one
    ("en", "from 10pm to 2am on friday",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1)),
    ("es", "de 22:00 a 2:00 el viernes",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1)),
    ("en", "from 10pm to 2am on july 5",
     dt(2017, 7, 5, 22), dt(2017, 7, 6, 2, 1)),
    ("en", "from 22:00 to 2:00 on the 5th",
     dt(2017, 7, 5, 22), dt(2017, 7, 6, 2, 1)),
    ("en", "from 10pm to midnight on friday",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 0, 1)),
    # "tomorrow" is then the day of the end, and "today" is not
    ("en", "from 10pm to 2am tomorrow",
     dt(2017, 6, 27, 22), dt(2017, 6, 28, 2, 1)),
    ("fr", "de 22h à 2h demain", dt(2017, 6, 27, 22), dt(2017, 6, 28, 2, 1)),
    ("pt", "das 22h às 2h de amanhã",
     dt(2017, 6, 27, 22), dt(2017, 6, 28, 2, 1)),
    ("en", "from 10pm to midnight tomorrow",
     dt(2017, 6, 27, 22), dt(2017, 6, 28, 0, 1)),
    ("en", "from 10pm to 2am today",
     dt(2017, 6, 27, 22), dt(2017, 6, 28, 2, 1)),
    # a night word beside the clocks
    ("en", "from 10 to 2 at night tomorrow",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1)),
    ("en", "from 10 to 2 at night on friday",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1)),
    ("de", "von 10 bis 2 Uhr nachts am Freitag",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1)),
    ("es", "de 10 a 2 de la noche el viernes",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1)),
    ("de", "von 9 Uhr abends bis 23 Uhr morgen",
     dt(2017, 6, 28, 21), dt(2017, 6, 28, 23, 1)),
    # "tomorrow night" is the night that starts tomorrow
    ("en", "from 10 to 2 tomorrow night",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1)),
    ("es", "de 10 a 2 de la noche mañana",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1)),
    ("nl", "van 10 tot 2 uur 's nachts morgen",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 2, 1)),
    # two parts of the day
    ("en", "from morning to evening tomorrow",
     dt(2017, 6, 28, 6), dt(2017, 6, 28, 21)),
    ("en", "from morning to evening on friday",
     dt(2017, 6, 30, 6), dt(2017, 6, 30, 21)),
    # the start has a day, or no clock
    ("en", "from today at 2pm to 4pm tomorrow",
     dt(2017, 6, 27, 14), dt(2017, 6, 28, 16, 1)),
    ("de", "von heute 14 Uhr bis 16 Uhr morgen",
     dt(2017, 6, 27, 14), dt(2017, 6, 28, 16, 1)),
    ("en", "from tonight at 8 to 10am tomorrow",
     dt(2017, 6, 27, 20), dt(2017, 6, 28, 10, 1)),
    ("en", "from now until 4pm tomorrow", TUESDAY, dt(2017, 6, 28, 16, 1)),
    # the end is a day, not a clock
    ("en", "from 9am to friday", dt(2017, 6, 28, 9), dt(2017, 7, 1)),
    # the day is before the end clock
    ("en", "from 2pm until friday at 4pm",
     dt(2017, 6, 27, 14), dt(2017, 6, 30, 16, 1)),
    # a comma before the day: a the range is still on it
    ("en", "from 2 to 4 in the afternoon, tomorrow we go to the beach",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1)),
])
def test_a_range_with_a_day_after_it(lang, text, start, end):
    assert _read(lang, text)[:2] == (start, end)


@pytest.mark.parametrize("lang, text, start, end, remainder", [
    # two facts: the day belongs to the first one
    ("en", "closed on sunday, open from 9 to 5",
     dt(2017, 6, 28, 9), dt(2017, 6, 28, 17, 1), "closed on sunday, open"),
    ("it", "chiuso domenica, aperto dalle 9 alle 5",
     dt(2017, 6, 28, 9), dt(2017, 6, 28, 17, 1), "chiuso domenica, aperto"),
    # an end with a day of its own keeps it
    ("en", "tomorrow from 9 to 5 on friday",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 17, 1), "tomorrow"),
    ("de", "am Freitag von 9 Uhr bis Samstag 12 Uhr",
     dt(2017, 6, 30, 9), dt(2017, 7, 1, 12, 1), ""),
    ("en", "yesterday from 2 to 4 this afternoon",
     dt(2017, 6, 27, 14), dt(2017, 6, 27, 16, 1), "yesterday"),
])
def test_a_day_that_does_not_date_the_range(lang, text, start, end, remainder):
    assert _read(lang, text) == (start, end, remainder)


@pytest.mark.parametrize("lang, text, remainder", [
    # two bare numbers after "de" count what follows them
    ("es", "mañana de 3 a 5 personas", "de 3 a 5 personas"),
    ("pt", "amanhã de 3 a 5 pessoas", "de 3 a 5 pessoas"),
    ("fr", "demain de 3 à 5 personnes", "de 3 à 5 personnes"),
    ("ca", "demà de 3 a 5 persones", "de 3 a 5 persones"),
    ("gl", "mañá de 3 a 5 persoas", "de 3 a 5 persoas"),
    # a second range: neither is dropped
    ("pt", "amanhã das 9 às 12 e das 14 às 18", "das 9 às 12 e das 14 às 18"),
])
def test_the_whole_day_stays(lang, text, remainder):
    assert _read(lang, text) == (dt(2017, 6, 28), dt(2017, 6, 29), remainder)


@pytest.mark.parametrize("lang, text", [
    ("es", "mañana vamos a la playa a las 10"),
    ("pt", "amanhã vamos à praia às 10"),
    ("fr", "demain on va à la plage à 10h"),
    ("gl", "mañá imos á praia ás 10"),
])
def test_the_word_before_a_place_starts_no_range(lang, text):
    assert _read(lang, text)[:2] == (dt(2017, 6, 28, 10), dt(2017, 6, 28, 10, 1))


@pytest.mark.parametrize("lang, text, summary", [
    ("en", "dentist tomorrow from 2 to 4 in the afternoon", "dentist"),
    ("fr", "dentiste demain de 14h à 16h", "dentiste"),
    ("nl", "tandarts morgen van 2 tot 4 uur 's middags", "tandarts"),
])
def test_an_event_takes_the_day_and_both_clocks(lang, text, summary):
    event = extract_event(text, lang, TUESDAY)
    assert (event.span.start.datetime(), event.span.end.datetime()) == (
        dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1))
    assert event.summary == summary


@pytest.mark.parametrize("lang, text", [
    ("pt", "segunda da uma às três da tarde"),
    pytest.param("it", "lunedì dall'una alle tre del pomeriggio", marks=pytest.mark.xfail(
        raises=AssertionError, strict=True,
        reason="https://github.com/TigreGotico/chronologia/issues/1777")),
])
def test_monday_from_one_to_three(lang, text):
    assert _read(lang, text) == (dt(2017, 7, 3, 13), dt(2017, 7, 3, 15, 1), "")


@pytest.mark.parametrize("lang, text", [
    pytest.param("sv", "i natt klockan 12:30", marks=pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1964")),
    pytest.param("da", "i nat klokken 12:30", marks=pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1964")),
    ("nl", "vannacht om 12:30"),
])
def test_tonight_at_half_past_twelve_is_the_coming_night(lang, text):
    start, _, _ = _read(lang, text, dt(2017, 6, 27, 0, 20))
    assert start == dt(2017, 6, 28, 0, 30)


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1965")
@pytest.mark.parametrize("lang, text, title", [
    ("es", "de las 19 a las 21 de la tarde reunión", "reunión"),
    ("ca", "de les 19 a les 21 de la tarda reunió", "reunió"),
])
def test_a_title_after_the_range_stays(lang, text, title):
    assert _read(lang, text) == (
        dt(2017, 6, 27, 19), dt(2017, 6, 27, 21, 1), title)


@pytest.mark.parametrize("lang, text", [
    ("es", "la tarde del viernes de 4 a 6"),
    ("es", "el viernes por la tarde de 4 a 6"),
    ("pt", "a tarde de sexta das 4 às 6"),
    ("gl", "a tarde do venres das 4 ás 6"),
    ("gl", "o venres pola tarde das 4 ás 6"),
    ("en", "friday afternoon from 4 to 6"),
    ("en", "the afternoon of friday from 4 to 6"),
    ("de", "Freitag Nachmittag von 4 bis 6 Uhr"),
])
def test_the_afternoon_of_friday_from_four_to_six(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 30, 16), dt(2017, 6, 30, 18, 1), "")


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "from 10 to 2 at night",
     dt(2017, 6, 27, 22), dt(2017, 6, 28, 2, 1)),
    ("es", "de 8 de la mañana a 2 de la tarde",
     dt(2017, 6, 28, 8), dt(2017, 6, 28, 14, 1)),
])
def test_the_half_of_the_day_of_each_clock(lang, text, start, end):
    assert _read(lang, text) == (start, end, "")


def test_sv_ikvall_is_this_evening():
    assert _read("sv", "möte ikväll från 7 till 9") == (
        dt(2017, 6, 27, 19), dt(2017, 6, 27, 21, 1), "möte")


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "from 6pm tonight until 9am on friday",
     dt(2017, 6, 27, 18), dt(2017, 6, 30, 9, 1)),
    ("en", "from 9am sharp to 5pm on friday",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 17, 1)),
])
def test_a_time_word_beside_the_start_clock(lang, text, start, end):
    assert _read(lang, text)[:2] == (start, end)


@pytest.mark.xfail(raises=(AssertionError, AttributeError), strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/2006")
@pytest.mark.parametrize("lang, text", [
    ("es", "de las 14:00 a las 16:00 mañana"),
    ("gl", "das 14h ás 16h mañá"),
])
def test_a_24_hour_clock_before_manana(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "")


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/2012")
def test_a_day_before_a_range_that_ends_on_a_second_day():
    assert _read("en", "on friday from 10pm until saturday at 2am") == (
        dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1), "")


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/2013")
def test_one_in_the_morning_is_not_13():
    assert _read("en", "from 10 to 1 in the morning tomorrow") == (
        dt(2017, 6, 27, 22), dt(2017, 6, 28, 1, 1), "")


@pytest.mark.parametrize("lang, text, end", [
    ("en", "friday from june 5 to june 12", dt(2026, 6, 13)),
    ("es", "viernes del 5 al 12 de junio", dt(2026, 6, 13)),
])
def test_a_weekday_before_a_range_of_dates(lang, text, end):
    assert _read(lang, text, dt(2026, 6, 1)) == (dt(2026, 6, 5), end, "")


@pytest.mark.parametrize("lang, text", [
    ("en", "from 14:00 to 16 on friday"),
    ("it", "dalle 14:00 alle 16 venerdì"),
])
def test_a_bare_end_hour_leaves_the_start_on_its_day(lang, text):
    start, _, _ = _read(lang, text)
    assert start == dt(2017, 6, 30, 14)


def test_an_end_in_the_past_dates_the_start():
    assert _read("en", "from 9am until last friday at 5pm") == (
        dt(2017, 6, 23, 9), dt(2017, 6, 23, 17, 1), "")


@pytest.mark.parametrize("lang, text, start", [
    ("en", "from tomorrow 9am to friday 5pm", dt(2017, 6, 28, 9)),
    ("en", "from today 9am to friday 5pm", dt(2017, 6, 27, 9)),
    pytest.param(
        "da", "fra i morgen kl. 9 til fredag kl. 17", dt(2017, 6, 28, 9),
        marks=pytest.mark.xfail(
            raises=AssertionError, strict=True,
            reason="https://github.com/TigreGotico/chronologia/issues/1970")),
])
def test_a_day_word_and_a_weekday_each_with_a_clock(lang, text, start):
    assert _read(lang, text) == (start, dt(2017, 6, 30, 17, 1), "")


@pytest.mark.parametrize("lang, text", [
    ("en", "from 10pm to 2am 5 july"),
    ("en", "from 22:00 to 2:00 july 5"),
    ("pl", "od 22:00 do 2:00 5 lipca"),
    ("ru", "с 22:00 до 2:00 5 июля"),
    ("uk", "з 22:00 до 2:00 5 липня"),
    ("fr", "de 22:00 à 2:00 5 juillet"),
    ("es", "de 22:00 a 2:00 5 de julio"),
    ("it", "dalle 22:00 alle 2:00 5 luglio"),
    ("ro", "de la 22:00 la 2:00 5 iulie"),
    ("nl", "van 22:00 tot 2:00 5 juli"),
    ("sv", "från 22:00 till 2:00 5 juli"),
    ("ca", "de les 22:00 a les 2:00 5 de juliol"),
    ("tr", "22:00 - 2:00 5 temmuz"),
])
def test_a_date_with_no_preposition_after_a_night_range(lang, text):
    assert _read(lang, text) == (dt(2017, 7, 5, 22), dt(2017, 7, 6, 2, 1), "")


def test_a_date_with_no_preposition_after_a_range_inside_a_day():
    assert _read("tr", "14:00 - 16:00 5 temmuz") == (
        dt(2017, 7, 5, 14), dt(2017, 7, 5, 16, 1), "")


@pytest.mark.parametrize("lang, text", [
    ("fr", "de 14:00 à 16:00 le 5 juillet"),
    ("fr", "entre 14:00 et 16:00 le 5 juillet"),
    ("ca", "de les 14:00 a les 16 el 5 de juliol"),
])
def test_a_start_is_on_the_day_beside_an_unread_end_hour(lang, text):
    assert _read(lang, text)[0] == dt(2017, 7, 5, 14)


@pytest.mark.parametrize("lang, text", [
    ("gl", "o luns pola mañá das 9 ás 11"),
    ("gl", "a mañá do luns das 9 ás 11"),
])
def test_monday_morning_from_nine_to_eleven(lang, text):
    assert _read(lang, text) == (dt(2017, 7, 3, 9), dt(2017, 7, 3, 11, 1), "")


@pytest.mark.parametrize("anchor", [
    dt(2017, 6, 27), dt(2017, 6, 27, 2, 10), TUESDAY])
@pytest.mark.parametrize("text, day", [
    ("tomorrow from half past two to quarter to four", 28),
    ("friday from half past two to quarter to four", 30),
])
def test_a_day_before_two_spoken_clocks(text, day, anchor):
    assert _read("en", text, anchor) == (
        dt(2017, 6, day, 2, 30), dt(2017, 6, day, 3, 46), "")


@pytest.mark.parametrize("lang, text, title", [
    ("nb", "toget går fra 14:00 til 16:00", "toget går"),
    ("nn", "toget går frå 14:00 til 16:00", "toget går"),
])
def test_the_verb_gaar_is_not_yesterday(lang, text, title):
    assert _read(lang, text) == (
        dt(2017, 6, 27, 14), dt(2017, 6, 27, 16, 1), title)


@pytest.mark.parametrize("lang, text, remainder", [
    ("nb", "i går", ""),
    ("nb", "i hele går", ""),
    ("nn", "eg låg i heile går", "eg låg"),
])
def test_yesterday_with_its_preposition(lang, text, remainder):
    assert _read(lang, text) == (dt(2017, 6, 26), dt(2017, 6, 27), remainder)


@pytest.mark.parametrize("lang, text, start", [
    ("gl", "de comer imos dar unha volta e ás cinco da tarde collemos o bus", 17),
    ("pt", "depois de comer as duas maçãs e às cinco da tarde vamos", 17),
])
def test_a_clock_far_from_a_common_word_ends_no_range(lang, text, start):
    assert _read(lang, text) == (
        dt(2017, 6, 27, start), dt(2017, 6, 27, start, 1),
        text.replace(" ás cinco da tarde", "").replace(" às cinco da tarde", ""))


@pytest.mark.parametrize("hour", [6, 7, 8])
def test_nl_vannacht_is_not_in_the_past(hour):
    assert _read("nl", f"vannacht om {hour} uur")[0] == dt(2017, 6, 28, hour)


def test_nl_vannacht_at_eleven_is_in_the_night():
    assert _read("nl", "vannacht om 11 uur")[0] == dt(2017, 6, 27, 23)


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "tomorrow from 22:00 to 24:00",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 0, 1)),
    ("de", "morgen von 20 bis 24 Uhr",
     dt(2017, 6, 28, 20), dt(2017, 6, 29, 0, 1)),
    ("fr", "demain de 20h à 24h", dt(2017, 6, 28, 20), dt(2017, 6, 29, 0, 1)),
    ("es", "el viernes de 20:00 a 24:00",
     dt(2017, 6, 30, 20), dt(2017, 7, 1, 0, 1)),
    ("en", "from 22:00 to 24:00 tomorrow",
     dt(2017, 6, 28, 22), dt(2017, 6, 29, 0, 1)),
    ("de", "von 20 bis 24 Uhr morgen",
     dt(2017, 6, 28, 20), dt(2017, 6, 29, 0, 1)),
    ("en", "from 22:00 to 24:00 on friday",
     dt(2017, 6, 30, 22), dt(2017, 7, 1, 0, 1)),
    ("en", "from 22:00 to 24:00 5 july",
     dt(2017, 7, 5, 22), dt(2017, 7, 6, 0, 1)),
    ("de", "von 20:00 bis 24:00 am 5. Juli",
     dt(2017, 7, 5, 20), dt(2017, 7, 6, 0, 1)),
    ("en", "tomorrow from 24:00 to 2:00",
     dt(2017, 6, 29), dt(2017, 6, 29, 2, 1)),
    ("en", "from 24:00 to 2:00 on friday",
     dt(2017, 7, 1), dt(2017, 7, 1, 2, 1)),
])
def test_hour_24_with_a_day_before_or_after(lang, text, start, end):
    assert _read(lang, text) == (start, end, "")


@pytest.mark.parametrize("lang, pair", [
    ("es", "el viernes de 9 a 11 y el sábado de 10 a 12 "),
    ("en", "friday from 9 to 11 and saturday from 10 to 12 "),
])
def test_the_work_grows_with_the_length_of_the_text(lang, pair, monkeypatch):
    # #2014: the words before each range are not read again and again
    resolve, words = timespan._resolve_core, []

    def counted(tokens, *args, **kwargs):
        words.append(len(tokens))
        return resolve(tokens, *args, **kwargs)

    monkeypatch.setattr(timespan, "_resolve_core", counted)
    work = []
    for pairs in (6, 24):
        words.clear()
        _read(lang, pair * pairs)
        work.append(sum(words))
    assert work[1] < 5 * work[0]


@pytest.mark.parametrize("lang, joint, clause", [
    ("es", " y ", "reunión el {} de junio a las 9"),
    ("es", " y ", "el viernes {} de junio de 9 a 11"),
    ("ca", " i ", "reunió el {} de juny a les 9"),
    ("pt", " e ", "reunião no dia {} de junho às 9"),
])
def test_the_matcher_passes_grow_with_the_number_of_clauses(
        lang, joint, clause, monkeypatch):
    find, passes = ConstructionMatcher._candidates, []

    def counted(self, tokens):
        passes.append(len(tokens))
        return find(self, tokens)

    monkeypatch.setattr(ConstructionMatcher, "_candidates", counted)
    counts = []
    for clauses in (5, 20):
        passes.clear()
        _read(lang, joint.join(clause.format(day + 1)
                               for day in range(clauses)))
        counts.append(len(passes))
    assert counts[1] < 5 * counts[0]


def test_the_words_far_after_a_range_stay():
    rest = "we meet, " * 15 + "then we go home; all of us."
    assert _read("de", "am Freitag von 14 bis 16 Uhr, " + rest) == (
        dt(2017, 6, 30, 14), dt(2017, 6, 30, 16, 1), rest[:-1])


@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "de 14:00 à 16:00 le 14 juillet",
     dt(2017, 7, 14, 14), dt(2017, 7, 14, 16, 1)),
    ("fr", "de 14:00 à 16:00 le 8 mai",
     dt(2018, 5, 8, 14), dt(2018, 5, 8, 16, 1)),
    ("fr", "de 22h à 2h le 14 juillet",
     dt(2017, 7, 14, 22), dt(2017, 7, 15, 2, 1)),
    ("es", "de las 14:00 a las 16:00 el 1 de mayo",
     dt(2018, 5, 1, 14), dt(2018, 5, 1, 16, 1)),
    ("nb", "fra 14:00 til 16:00 17. mai",
     dt(2018, 5, 17, 14), dt(2018, 5, 17, 16, 1)),
    ("el", "από τις 14:00 μέχρι τις 16:00 στις 25 Μαρτίου",
     dt(2018, 3, 25, 14), dt(2018, 3, 25, 16, 1)),
    ("pt", "das 14:00 às 16:00 no 25 de abril",
     dt(2018, 4, 25, 14), dt(2018, 4, 25, 16, 1)),
])
def test_a_clock_range_before_a_date_that_is_a_holiday(lang, text, start, end):
    assert _read(lang, text)[:2] == (start, end)


def _holidays_with_a_month():
    """The lead and the joint of a range, and each holiday whose name holds a
    month, for the locales that have all three."""
    for lang in sorted(p.parent.name for p in Path(LOCALE_DIR).glob("*/lang.json")):
        spec = load_lang_spec(lang)
        leads, joints = (sorted(spec.connectors.get(k, ()))
                         for k in ("from", "to"))
        for name in sorted(spec.holidays):
            if leads and joints and any(w in spec.months
                                        for w in name.split()):
                yield pytest.param(lang, leads[0], joints[0], name,
                                   id=f"{lang}-{name}")


@pytest.mark.parametrize("lang, lead, joint, name", _holidays_with_a_month())
def test_a_clock_range_on_each_holiday_named_by_its_date(lang, lead, joint,
                                                         name):
    day = _read(lang, name)[0]
    assert day.hour == 0
    assert _read(lang, f"{lead} 14:00 {joint} 16:00 {name}")[:2] == (
        day.replace(hour=14), day.replace(hour=16, minute=1))


@pytest.mark.parametrize("lang, text, start, end", [
    # tonight at 2 is on wednesday
    ("nl", "van 2 uur vannacht tot 9:00 met Kerstmis",
     dt(2017, 6, 28, 2), dt(2017, 12, 25, 9, 1)),
    ("nl", "van 8 uur vannacht tot 9:00 op vrijdag",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("en", "from 8 tonight until 9am on friday",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("en", "from 8 this evening until 9am on december 14",
     dt(2017, 6, 27, 20), dt(2017, 12, 14, 9, 1)),
    ("de", "von 8 Uhr heute Abend bis 9 Uhr am Freitag",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("fr", "de 8 heures ce soir à 9h vendredi",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("es", "de las 8 esta noche a las 9 del viernes",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("pt", "das 8 esta noite às 9:00 de sexta-feira",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
    ("sv", "från 8 i kväll till 9:00 på julafton",
     dt(2017, 6, 27, 20), dt(2017, 12, 24, 9, 1)),
    ("da", "fra klokken 8 i aften til 9:00 juleaften",
     dt(2017, 6, 27, 20), dt(2017, 12, 24, 9, 1)),
    ("nb", "fra klokka 8 i kveld til 9:00 på fredag",
     dt(2017, 6, 27, 20), dt(2017, 6, 30, 9, 1)),
])
def test_a_range_from_a_part_of_today_to_a_later_day(lang, text, start, end):
    assert _read(lang, text) == (start, end, "")


def test_an_unread_night_beside_the_start_keeps_the_day_of_the_end():
    assert _read("en", "from 2 at night until 9:00 on christmas")[:2] == (
        dt(2017, 12, 25, 2), dt(2017, 12, 25, 9, 1))


@pytest.mark.parametrize("text, start, end", [
    ("tomorrow from 9 o'clock to 11 o'clock at night",
     dt(2017, 6, 28, 21), dt(2017, 6, 28, 23, 1)),
    ("friday from 9 o'clock to 12 o'clock at night",
     dt(2017, 6, 30, 21), dt(2017, 7, 1, 0, 1)),
])
def test_a_day_before_an_evening_range_in_oclock(text, start, end):
    assert _read("en", text) == (start, end, "")


@pytest.mark.parametrize("lang, text, start, end, remainder", [
    # each "de" of the date can open a range, and the date grows at the next
    ("es", "el 5 de julio de 2018 de 9 a 11",
     dt(2018, 7, 5, 9), dt(2018, 7, 5, 11, 1), ""),
    # the clocks after the second lead are not on the first day
    ("en", "friday we rest and we go from 9 to 11",
     dt(2017, 6, 28, 9), dt(2017, 6, 28, 11, 1), "friday we rest and we go"),
    # the range ends before a clause mark and before the next lead
    ("en", "friday from 9 to 11, from the bar we walk, all of us",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 11, 1),
     "from the bar we walk, all of us"),
    ("en", "friday from 9 to 11 from the bar, all of us",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 11, 1),
     "from the bar, all of us"),
    ("en", "friday from 9 to 11 in the bar, all of us",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 11, 1), "in the bar, all of us"),
    # the end that is not read is left over once
    pytest.param("da", "fredag fra 22 til 2", dt(2017, 6, 30, 22), dt(2017, 7, 1),
                 "2", marks=pytest.mark.xfail(raises=AssertionError, strict=True,
                                              reason="TODO-text-53")),
])
def test_where_the_words_of_a_day_and_its_range_end(lang, text, start, end,
                                                    remainder):
    assert _read(lang, text) == (start, end, remainder)


@pytest.mark.parametrize("lang, text", [
    ("en", "friday from 10 pm to 2 am"),
    ("en", "friday from 22:00 to 02:00"),
    ("da", "fredag fra klokken 22 til 2"),
    ("de", "freitag von 22 bis 2 uhr"),
    ("nl", "vrijdag van 22 tot 2 uur"),
    ("pt", "sexta-feira das 22h às 2h"),
    ("es", "el viernes de las 22 a las 2"),
    ("fr", "vendredi de 22h à 2h"),
    *(pytest.param(*row, marks=pytest.mark.xfail(
        raises=AssertionError, strict=True, reason="TODO-text-53"))
      for row in (
        ("en", "friday from 22 to 2"),
        ("da", "fredag fra 22 til 2"),
        ("de", "freitag von 22 bis 2"),
        ("nl", "vrijdag van 22 tot 2"),
        ("pt", "sexta das 22 às 2"),
        ("fr", "vendredi de 22 à 2"),
        ("sv", "fredag från 22 till 2"),
        ("nb", "fredag fra 22 til 2"),
        ("it", "venerdì dalle 22 alle 2"))),
])
def test_a_range_over_the_midnight_behind_its_day(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 30, 22), dt(2017, 7, 1, 2, 1), "")


@pytest.mark.parametrize("lang, text, start, end, remainder", [
    ("en", "tomorrow from 14:00 to 16:00 friday from 9 to 11",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "friday from 9 to 11"),
    ("en", "friday from 9 to 11 tomorrow from 14:00 to 16:00",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 11, 1),
     "tomorrow from 14:00 to 16:00"),
    ("en", "monday from 10:00 to 12:00 friday from 9 to 11 tomorrow between "
           "2 and 4 pm",
     dt(2017, 7, 3, 10), dt(2017, 7, 3, 12, 1),
     "friday from 9 to 11 tomorrow between 2 and 4 pm"),
    ("en", "meeting monday from 2pm to 4pm tuesday from 9am to 11am",
     dt(2017, 7, 3, 14), dt(2017, 7, 3, 16, 1),
     "meeting tuesday from 9am to 11am"),
    ("it", "domani dalle 14:00 alle 16:00 venerdì dalle 9 alle 11",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "venerdì dalle 9 alle 11"),
    ("it", "domani dalle 14:00 alle 16:00 e domani dalle 14:00 alle 16:00",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1),
     "e domani dalle 14:00 alle 16:00"),
    ("pl", "w piątek od 9 do 11. jutro od 14:00 do 16:00",
     dt(2017, 6, 30, 9), dt(2017, 6, 30, 11, 1), "jutro od 14:00 do 16:00"),
    ("pl", "jutro od 14:00 do 16:00 jutro od 14:00 do 16:00",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "jutro od 14:00 do 16:00"),
    ("de", "montag von 9 bis 17 uhr dienstag von 10 bis 16 uhr",
     dt(2017, 7, 3, 9), dt(2017, 7, 3, 17, 1), "dienstag von 10 bis 16 uhr"),
    ("sv", "på måndag från 10:00 till 12:00 på fredag från 9:00 till 11:00",
     dt(2017, 7, 3, 10), dt(2017, 7, 3, 12, 1),
     "på fredag från 9:00 till 11:00"),
    ("nb", "i morgen fra 14:00 til 16:00 i morgen fra 14:00 til 16:00",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1),
     "i morgen fra 14:00 til 16:00"),
    ("nn", "i morgon frå 14:00 til 16:00 i morgon frå 14:00 til 16:00",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1),
     "i morgon frå 14:00 til 16:00"),
    ("ru", "завтра с 14:00 до 16:00 завтра с 14:00 до 16:00",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "завтра с 14:00 до 16:00"),
    ("da", "i morgen fra 10:00 til 12:00 på fredag fra 9 til 11. xyz",
     dt(2017, 6, 28, 10), dt(2017, 6, 28, 12, 1), "på fredag fra 9 til 11. xyz"),
    ("de", "am freitag zwischen 14:00 und 16:00 morgen von 9 bis 11",
     dt(2017, 6, 30, 14), dt(2017, 6, 30, 16, 1), "morgen von 9 bis 11"),
    ("de", "morgen zwischen 10:00 und 12:00 montag von 2 bis 4 am freitag von "
           "14:00 bis 16:00", dt(2017, 6, 28, 10), dt(2017, 6, 28, 12, 1),
     "montag von 2 bis 4 am freitag von 14:00 bis 16:00"),
    ("fr", "demain entre 10:00 et 12:00 lundi de 2 à 4, xyz zyx abc",
     dt(2017, 6, 28, 10), dt(2017, 6, 28, 12, 1),
     "lundi de 2 à 4, xyz zyx abc"),
    ("es", "mañana de 9 a 11 de la mañana. mañana de 3 a 5",
     dt(2017, 6, 28, 9), dt(2017, 6, 28, 11, 1), "mañana de 3 a 5"),
    ("es", "el viernes de 9 a 11 de la noche. mañana de 3 a 5",
     dt(2017, 6, 30, 21), dt(2017, 6, 30, 23, 1), "mañana de 3 a 5"),
    ("en", "tomorrow between 2 and 4 pm and friday from 9 to 11",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "and friday from 9 to 11"),
    ("en", "I am free tomorrow from 2 to 4 pm and friday from 9 to 11",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1),
     "I am free and friday from 9 to 11"),
    ("en", "the plumber comes tomorrow between 2 and 4 pm and I am at home",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1),
     "the plumber comes and I am at home"),
    ("en", "from 2 to 4 pm and at 6 pm we eat",
     dt(2017, 6, 27, 14), dt(2017, 6, 27, 16, 1), "and at 6 pm we eat"),
    ("it", "domani dalle 2 alle 4 del pomeriggio e venerdì dalle 9 alle 11",
     dt(2017, 6, 28, 14), dt(2017, 6, 28, 16, 1), "e venerdì dalle 9 alle 11"),
    # a word stands between the second day and its range
    ("gl", "sábado desde as 2:00 ata as 5:30 o mércores e desde as 4:00 ata "
           "as 4:30",
     dt(2017, 7, 1, 2), dt(2017, 7, 1, 5, 31),
     "o mércores e desde as 4:00 ata as 4:30"),
])
def test_a_second_day_with_a_range_does_not_take_the_first(
        lang, text, start, end, remainder):
    assert _read(lang, text) == (start, end, remainder)


@pytest.mark.parametrize("lang, text, day", [
    ("es", "domingo de ramos de 9 a 11", dt(2018, 3, 25)),
    ("es", "domingo de ramos de 9:00 a 11:00", dt(2018, 3, 25)),
    ("es", "el domingo de resurrección de las 9 a las 11", dt(2018, 4, 1)),
    ("es", "miércoles de ceniza de 9 a 11", dt(2018, 2, 14)),
    ("es", "tercer jueves de cada mes de 9:00 a 11:00", dt(2017, 7, 20)),
    ("ca", "el diumenge de rams de les 9 a les 11", dt(2018, 3, 25)),
    ("pt", "domingo de ramos de 9:00 a 11:00", dt(2018, 3, 25)),
    ("gl", "domingo de ramos de 9:00 a 11:00", dt(2018, 3, 25)),
])
def test_a_day_whose_name_holds_the_lead_word(lang, text, day):
    assert _read(lang, text) == (
        day.replace(hour=9), day.replace(hour=11, minute=1), "")


#: the lead and the joint of a range with an article before each clock
ARTICLE_RANGES = {"es": ("de las", "a las"), "ca": ("de les", "a les"),
                  "pt": ("das", "às"), "gl": ("das", "ás")}


def _holidays_with_a_lead_word():
    """Each holiday whose name holds a word that opens a range, with the
    shapes of a range after it."""
    for lang in sorted(p.parent.name
                       for p in Path(LOCALE_DIR).glob("*/lang.json")):
        spec = load_lang_spec(lang)
        leads = spec.connectors.get("from", ())
        joints = sorted(spec.connectors.get("to", ()), key=lambda w: (len(w), w))
        for name in sorted(spec.holidays):
            lead = next((w for w in name.split() if w in leads), None)
            if lead is None or not joints:
                continue
            shapes = [f"{lead} 9 {joints[0]} 11",
                      f"{lead} 9:00 {joints[0]} 11:00"]
            if lang in ARTICLE_RANGES:
                shapes.append("{} 9 {} 11".format(*ARTICLE_RANGES[lang]))
            yield pytest.param(lang, name, shapes, id=f"{lang}-{name}")


@pytest.mark.parametrize("lang, name, shapes", _holidays_with_a_lead_word())
def test_a_clock_range_after_each_holiday_with_a_lead_word(lang, name, shapes):
    day = _read(lang, name)[0]
    assert day.hour == 0
    want = day.replace(hour=9), day.replace(hour=11, minute=1), ""
    assert {shape: _read(lang, f"{name} {shape}") for shape in shapes} \
        == dict.fromkeys(shapes, want)
