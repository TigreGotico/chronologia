"""``spoken_duration`` in Occitan.  Each gold is typed by hand from the sources
in chronologia/locale/oc/spoken.json: the plural nouns of CLDR 47, the singular
nouns and the genders of the Diccionari General de la Lenga Occitana, beside
the numeral ("una ora", "doas oras", "tres jorns").
"""
from datetime import timedelta

import pytest

from chronologia import extract_duration
from chronologia.spoken import UnsupportedForm, spoken_duration

MINUTE, HOUR, DAY = 60, 3600, 86400

GOLD = [
    (0, "zèro segondas"),
    (1, "una segonda"),
    (2, "doas segondas"),
    (3, "tres segondas"),
    (5, "cinc segondas"),
    (11, "onze segondas"),
    (21, "vint e una segondas"),
    (MINUTE, "una minuta"),
    (2 * MINUTE, "doas minutas"),
    (3 * MINUTE, "tres minutas"),
    (5 * MINUTE, "cinc minutas"),
    (11 * MINUTE, "onze minutas"),
    (21 * MINUTE, "vint e una minutas"),
    (HOUR, "una ora"),
    (2 * HOUR, "doas oras"),
    (3 * HOUR, "tres oras"),
    (5 * HOUR, "cinc oras"),
    (11 * HOUR, "onze oras"),
    (21 * HOUR, "vint e una oras"),
    (DAY, "un jorn"),
    (2 * DAY, "dos jorns"),
    (3 * DAY, "tres jorns"),
    (5 * DAY, "cinc jorns"),
    (11 * DAY, "onze jorns"),
    (21 * DAY, "vint e un jorns"),
    (100 * DAY, "cent jorns"),
    # two parts and more; 100 seconds, 100 minutes and 100 hours carry over
    (100, "una minuta quaranta segondas"),
    (100 * MINUTE, "una ora quaranta minutas"),
    (100 * HOUR, "quatre jorns quatre oras"),
    (163, "doas minutas quaranta tres segondas"),
    (2 * HOUR + 5 * MINUTE, "doas oras cinc minutas"),
    (DAY + 2 * HOUR, "un jorn doas oras"),
    (DAY + HOUR + MINUTE + 1, "un jorn una ora una minuta una segonda"),
]


@pytest.mark.parametrize("seconds,expected", GOLD)
def test_words(seconds, expected):
    assert spoken_duration("oc", seconds) == expected
    assert spoken_duration("oc-FR", timedelta(seconds=seconds)) == expected


@pytest.mark.parametrize("seconds,expected", [
    (59.5, "una minuta"), (0.4, "zèro segondas"), (-2 * HOUR, "doas oras"),
])
def test_rounding_and_sign(seconds, expected):
    assert spoken_duration("oc", seconds) == expected


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"), (163, "2:43"), (HOUR, "1:00:00"), (DAY + HOUR + MINUTE + 1, "1d 1:01:01"),
    (-163, "-2:43"),
])
def test_display(seconds, expected):
    assert spoken_duration("oc", seconds, speech=False) == expected


@pytest.mark.parametrize("days", [10 ** 6, 2 * 10 ** 6])
def test_millions_of_days_have_no_sourced_wording(days):
    with pytest.raises(UnsupportedForm):
        spoken_duration("oc", days * DAY)
    assert spoken_duration("oc", days * DAY, speech=False) == f"{days}d 0:00:00"


def test_no_other_count_is_refused():
    lengths = [n * DAY for n in (*range(1101), 2000)]
    lengths += [n * HOUR for n in range(24)] + [n * MINUTE for n in range(60)]
    lengths += list(range(60))
    assert all(spoken_duration("oc", seconds) for seconds in lengths)


@pytest.mark.parametrize("seconds,text", GOLD)
def test_round_trip(seconds, text):
    result = extract_duration(text, "oc")
    assert result is not None
    assert (result.duration, result.remainder) == (timedelta(seconds=seconds), "")
