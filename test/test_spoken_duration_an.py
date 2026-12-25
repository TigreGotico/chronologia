"""``spoken_duration`` in Aragonese.  Each gold is typed by hand from the
sources in chronologia/locale/an/spoken.json: "hora" and "día" of the
Ortografía de l'aragonés, "minuto" and "segundo" of an.wikipedia.org, beside
the numeral ("un día", "una hora", "cinco minutos").
"""
from datetime import timedelta

import pytest

from chronologia import extract_duration
from chronologia.spoken import UnsupportedForm, spoken_duration

MINUTE, HOUR, DAY = 60, 3600, 86400

GOLD = [
    (0, "zero segundos"),
    (1, "un segundo"),
    (2, "dos segundos"),
    (3, "tres segundos"),
    (5, "cinco segundos"),
    (11, "once segundos"),
    (21, "vintiun segundos"),
    (MINUTE, "un minuto"),
    (2 * MINUTE, "dos minutos"),
    (3 * MINUTE, "tres minutos"),
    (5 * MINUTE, "cinco minutos"),
    (11 * MINUTE, "once minutos"),
    (21 * MINUTE, "vintiun minutos"),
    (HOUR, "una hora"),
    (2 * HOUR, "dos horas"),
    (3 * HOUR, "tres horas"),
    (5 * HOUR, "cinco horas"),
    (11 * HOUR, "once horas"),
    (21 * HOUR, "vintiuna horas"),
    (DAY, "un día"),
    (2 * DAY, "dos días"),
    (3 * DAY, "tres días"),
    (5 * DAY, "cinco días"),
    (11 * DAY, "once días"),
    (21 * DAY, "vintiun días"),
    (100 * DAY, "cient días"),
    # two parts and more; 100 seconds, 100 minutes and 100 hours carry over
    (100, "un minuto cuaranta segundos"),
    (100 * MINUTE, "una hora cuaranta minutos"),
    (100 * HOUR, "cuatro días cuatro horas"),
    (163, "dos minutos cuaranta y tres segundos"),
    (2 * HOUR + 5 * MINUTE, "dos horas cinco minutos"),
    (DAY + 2 * HOUR, "un día dos horas"),
    (DAY + HOUR + MINUTE + 1, "un día una hora un minuto un segundo"),
]


@pytest.mark.parametrize("seconds,expected", GOLD)
def test_words(seconds, expected):
    assert spoken_duration("an", seconds) == expected
    assert spoken_duration("an-ES", timedelta(seconds=seconds)) == expected


@pytest.mark.parametrize("seconds,expected", [
    (59.5, "un minuto"), (0.4, "zero segundos"), (-2 * HOUR, "dos horas"),
])
def test_rounding_and_sign(seconds, expected):
    assert spoken_duration("an", seconds) == expected


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"), (163, "2:43"), (HOUR, "1:00:00"), (DAY + HOUR + MINUTE + 1, "1d 1:01:01"),
    (-163, "-2:43"),
])
def test_display(seconds, expected):
    assert spoken_duration("an", seconds, speech=False) == expected


@pytest.mark.parametrize("days", [10 ** 6, 2 * 10 ** 6])
def test_millions_of_days_have_no_sourced_wording(days):
    with pytest.raises(UnsupportedForm):
        spoken_duration("an", days * DAY)
    assert spoken_duration("an", days * DAY, speech=False) == f"{days}d 0:00:00"


def test_no_other_count_is_refused():
    lengths = [n * DAY for n in (*range(1101), 2000)]
    lengths += [n * HOUR for n in range(24)] + [n * MINUTE for n in range(60)]
    lengths += list(range(60))
    assert all(spoken_duration("an", seconds) for seconds in lengths)


#: the reader has no «segundo»: TigreGotico/chronologia#2004
UNREAD = {0, 1, 2, 3, 5, 11, 21, 100, 163, DAY + HOUR + MINUTE + 1}


@pytest.mark.parametrize("seconds,text", [
    pytest.param(seconds, text, marks=pytest.mark.xfail(
        strict=True, reason="TigreGotico/chronologia#2004: «segundo» is not read"))
    if seconds in UNREAD else (seconds, text) for seconds, text in GOLD])
def test_round_trip(seconds, text):
    result = extract_duration(text, "an")
    assert result is not None
    assert (result.duration, result.remainder) == (timedelta(seconds=seconds), "")
