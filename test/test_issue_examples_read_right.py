"""The stated examples of issues: start, end and remainder of each.

Each start is typed from the issue text or worked out by hand from the anchor.
A clock is one minute wide.  A word that the reading uses leaves the
remainder; every other word stays.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

URL = "https://github.com/TigreGotico/chronologia/issues/"
MINUTE = timedelta(minutes=1)

TUE = datetime(2017, 6, 27, 13, 4)
TUE_0904 = datetime(2017, 6, 27, 9, 4)
TUE_0559 = datetime(2017, 6, 27, 5, 59)
FRI = datetime(2026, 9, 25, 12, 0)
SAT = datetime(2026, 10, 17, 12, 0)
THU = datetime(2026, 11, 26, 12, 0)

# issue, lang, text, anchor, start, remainder
CLOCKS = [
    (1051, "en", "good evenings, set an alarm at 7", FRI, datetime(2026, 9, 25, 19), "good evenings, set an alarm"),
    (1234, "it", "stasera dieci meno un quarto", SAT, datetime(2026, 10, 17, 21, 45), ""),
    (1234, "it", "dieci meno un quarto", SAT, datetime(2026, 10, 17, 21, 45), ""),
    (1234, "it", "stasera alle dieci meno un quarto", SAT, datetime(2026, 10, 17, 21, 45), ""),
    (1234, "it", "stasera dieci meno cinque", SAT, datetime(2026, 10, 17, 21, 55), ""),
    (1420, "es", "a las 2 esta noche", TUE_0559, datetime(2017, 6, 28, 2), ""),
    (1420, "pt", "às 5 esta noite", TUE_0559, datetime(2017, 6, 28, 5), ""),
    (1560, "it", "il campo da tennis per questa sera alle nove", TUE, datetime(2017, 6, 27, 21), "il campo da tennis per"),
    (1560, "it", "il campo da tennis per la sera alle nove", TUE, datetime(2017, 6, 27, 21), "il campo da tennis per"),
    (1560, "it", "il campo da tennis per stasera alle nove", TUE, datetime(2017, 6, 27, 21), "il campo da tennis per"),
    (1560, "it", "il campo da tennis per domani alle nove", TUE, datetime(2017, 6, 28, 9), "il campo da tennis per"),
    (1713, "fr", "ce jour à quatre heures et quart de l'après-midi", TUE, datetime(2017, 6, 27, 16, 15), ""),
    (1717, "de", "heute Nacht um 12 Uhr", TUE, datetime(2017, 6, 28), ""),
    (1729, "en", "at 3 at night", TUE, datetime(2017, 6, 28, 3), ""),
    (1729, "en", "at 1 at night", TUE, datetime(2017, 6, 28, 1), ""),
    (1729, "en", "at 5 at night", TUE, datetime(2017, 6, 28, 5), ""),
    (1729, "en", "at 3 in the night", TUE, datetime(2017, 6, 28, 3), ""),
    (1729, "en", "at 9 at night", TUE, datetime(2017, 6, 27, 21), ""),
    (1729, "en", "at 7 in the evening", TUE, datetime(2017, 6, 27, 19), ""),
    (1772, "nl", "om drie uur dertig 's nachts", TUE_0904, datetime(2017, 6, 28, 3, 30), ""),
    (1772, "nl", "om zeven uur vijf 's ochtends", TUE_0904, datetime(2017, 6, 28, 7, 5), ""),
    (1772, "nl", "om tien uur dertig 's avonds", TUE_0904, datetime(2017, 6, 27, 22, 30), ""),
    (1772, "nl", "twee uur dertig 's middags", TUE_0904, datetime(2017, 6, 27, 14, 30), ""),
]


def _read(lang, text, anchor):
    found = extract_timespan(text, lang, anchor)
    return found.span.start.datetime(), found.span.end.datetime(), found.remainder


@pytest.mark.parametrize("lang,text,anchor,start,remainder", [
    pytest.param(*row, id=f"{issue}-{row[1]}") for issue, *row in CLOCKS])
def test_clock_example(lang, text, anchor, start, remainder):
    assert _read(lang, text, anchor) == (start, start + MINUTE, remainder)


# A greeting names no part of the day: its words stay in the remainder, and a
# lone 7 takes its next twelve-hour reading (ruling 17).
@pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "1051")
@pytest.mark.parametrize("greeting", ["good evening", "good night"])
@pytest.mark.parametrize("anchor,start", [
    (FRI, datetime(2026, 9, 25, 19)),
    (datetime(2026, 9, 25, 5), datetime(2026, 9, 25, 7)),
    (datetime(2026, 9, 25, 22), datetime(2026, 9, 26, 7)),
])
def test_greeting_names_no_part_of_the_day(greeting, anchor, start):
    assert _read("en", f"{greeting}, set an alarm at 7", anchor) == (
        start, start + MINUTE, f"{greeting}, set an alarm")


# The es morning band is 06:00 to 12:00.
@pytest.mark.parametrize("text,remainder", [
    ("salió de mañana", "salió"),
    ("muy de mañana", "muy"),
    ("se levanta de mañana", "se levanta"),
    ("llegamos de mañana temprano", "llegamos"),
])
def test_de_manana_after_a_verb_is_the_morning_1469(text, remainder):
    assert _read("es", text, THU) == (
        datetime(2026, 11, 26, 6), datetime(2026, 11, 26, 12), remainder)


def test_de_manana_after_a_noun_is_tomorrow_1469():
    assert _read("es", "la fiesta de mañana", THU) == (
        datetime(2026, 11, 27), datetime(2026, 11, 28), "la fiesta de")
