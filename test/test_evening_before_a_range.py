"""An afternoon or an evening, some words, and a range or an end with no half of
the day: "tomorrow evening dinner from 7 to 9".

The range is no morning.  The part of the day is read, and an end behind it is
in the same half: "tomorrow evening i am home until 7:30" ends at 19:30.

"now" is Wednesday 4 March 2026, 9:00.  Each value is worked out by hand from
the hours of the part of the day in the language: the English evening is 18:00
to 21:00, the German one 18:00 to 24:00.  An end holds its last minute."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

NOW = datetime(2026, 3, 4, 9)


def read(text, lang):
    span = extract_timespan(text, lang, NOW).span
    return tuple((at.day, at.hour, at.minute) for at in (span.start_datetime, span.end_datetime))


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "tomorrow evening dinner from 7 to 9", (5, 18, 0), (5, 21, 0)),
    ("en", "tomorrow evening dinner from 7:30 to 9", (5, 18, 0), (5, 21, 0)),
    ("en", "this evening we eat from 7 to 9", (4, 18, 0), (4, 21, 0)),
    ("en", "this afternoon a meeting between 2 and 4", (4, 12, 0), (4, 18, 0)),
    ("en", "yesterday afternoon we worked from 1 to 3", (3, 12, 0), (3, 18, 0)),
    ("en", "on friday afternoon class from 1 to 3", (6, 12, 0), (6, 18, 0)),
    ("de", "morgen Abend Essen von halb acht bis neun", (5, 18, 0), (6, 0, 0)),
    ("nl", "morgen avond eten van half acht tot negen", (5, 18, 0), (6, 0, 0)),
    ("fr", "demain soir dîner de 7h à 9h", (5, 18, 0), (6, 0, 0)),
    ("it", "domani sera cena dalle 7 alle 9", (5, 18, 0), (6, 0, 0)),
    ("da", "i aften møde fra 7 til 9", (4, 18, 0), (5, 0, 0)),
    ("sv", "i morgon kväll möte från 7 till 9", (5, 18, 0), (6, 0, 0)),
    ("nb", "i morgen kveld møte fra 7 til 9", (5, 18, 0), (6, 0, 0)),
    ("pl", "jutro wieczorem spotkanie od 5 do 8", (5, 18, 0), (5, 21, 0)),
    ("pl", "jutro wieczorem spotkanie od wpół do ósmej do 9", (5, 18, 0), (5, 21, 0)),
    ("pl", "jutro po południu warsztaty od wpół do trzeciej do 5", (5, 12, 0), (5, 18, 0)),
    ("cs", "zítra večer schůzka od 7 do 9", (5, 18, 0), (5, 22, 0)),
    ("uk", "завтра ввечері зустріч з 7:30 до 9", (5, 18, 0), (6, 0, 0)),
    ("ru", "сегодня вечером встреча с половины восьмого до девяти", (4, 18, 0), (5, 0, 0)),
    ("ru", "завтра днём встреча с половины третьего до четырёх", (5, 12, 0), (5, 18, 0)),
    ("ru", "в пятницу вечером работаем с половины восьмого", (6, 18, 0), (7, 0, 0)),
])
def test_the_part_of_the_day_stays(lang, text, start, end):
    assert read(text, lang) == (start, end)


@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "tomorrow evening i am home until 7:30", (5, 18, 0), (5, 19, 31)),
    ("en", "this afternoon the shop is open until 5:30", (4, 12, 0), (4, 17, 31)),
    ("de", "morgen Abend bin ich bis halb acht da", (5, 18, 0), (5, 19, 31)),
    ("nl", "morgenavond ben ik tot half acht thuis", (5, 18, 0), (5, 19, 31)),
    ("pl", "jutro wieczorem będę w domu do wpół do ósmej", (5, 18, 0), (5, 19, 31)),
    ("ru", "завтра вечером буду дома до половины восьмого", (5, 18, 0), (5, 19, 31)),
    ("ru", "сегодня вечером буду дома до 7:30", (4, 18, 0), (4, 19, 31)),
    # an hour before the start is on the next day
    ("en", "tomorrow evening i am out until 2:30", (5, 18, 0), (6, 2, 31)),
])
def test_the_end_is_in_the_half_of_the_part_of_the_day(lang, text, start, end):
    assert read(text, lang) == (start, end)


@pytest.mark.parametrize("lang, text, start, end", [
    # the hours name their half
    ("en", "this evening the flight from 7 am to 9 am", (5, 7, 0), (5, 9, 1)),
    ("en", "tomorrow evening dinner from 07:30 to 09:00", (5, 7, 30), (5, 9, 1)),
    ("de", "heute Nachmittag Treffen von 9 bis 17 Uhr", (4, 13, 0), (4, 17, 1)),
    # another clause
    ("en", "this evening is free, the shop is open from 9 to 5", (4, 9, 0), (4, 17, 1)),
    # a night has small hours, and a morning is no evening
    ("en", "tonight work from 2 to 5", (5, 2, 0), (5, 5, 1)),
    ("en", "this morning a meeting from 9 to 11", (4, 9, 0), (4, 11, 1)),
    ("ru", "завтра утром встреча с половины восьмого до девяти", (5, 7, 30), (5, 9, 1)),
    ("pl", "jutro rano spotkanie od wpół do ósmej do 9", (5, 7, 30), (5, 9, 1)),
    # beside the part of the day
    ("en", "this evening from 7 to 9", (4, 19, 0), (4, 21, 1)),
    ("ru", "завтра вечером с половины восьмого до девяти", (5, 19, 30), (5, 21, 1)),
])
def test_other_ranges(lang, text, start, end):
    assert read(text, lang) == (start, end)


@pytest.mark.parametrize("text, start, end", [
    ("tomorrow evening dinner, 7:30 is too early", (5, 18, 0), (5, 21, 0)),
    ("tomorrow afternoon we meet, not at 9", (5, 12, 0), (5, 18, 0)),
    ("call me at 9 not tomorrow evening", (4, 9, 0), (4, 9, 1)),
])
def test_a_clock_apart_from_the_part_of_the_day(text, start, end):
    assert read(text, "en") == (start, end)
