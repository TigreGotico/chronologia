# SPDX-License-Identifier: Apache-2.0
"""A day right before or after a range of two clocks dates both clocks (#1943).

The end of a range takes in its last minute: "from 2 to 4" ends at 16:01.
"""
from datetime import datetime as dt

import pytest

from chronologia import extract_timespan
from chronologia.events import extract_event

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


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1777")
@pytest.mark.parametrize("lang, text", [
    ("pt", "segunda da uma às três da tarde"),
    ("it", "lunedì dall'una alle tre del pomeriggio"),
])
def test_monday_from_one_to_three(lang, text):
    assert _read(lang, text) == (dt(2017, 7, 3, 13), dt(2017, 7, 3, 15, 1), "")


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1964")
@pytest.mark.parametrize("lang, text", [
    ("nl", "vannacht om 12:30"),
    ("sv", "i natt klockan 12:30"),
    ("da", "i nat klokken 12:30"),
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


@pytest.mark.xfail(raises=AssertionError, strict=True,
    reason="https://github.com/TigreGotico/chronologia/issues/1969")
@pytest.mark.parametrize("lang, text", [
    ("es", "la tarde del viernes de 4 a 6"),
    ("pt", "a tarde de sexta das 4 às 6"),
    ("gl", "a tarde do venres das 4 ás 6"),
])
def test_the_afternoon_of_friday_from_four_to_six(lang, text):
    assert _read(lang, text) == (dt(2017, 6, 30, 16), dt(2017, 6, 30, 18, 1), "")
