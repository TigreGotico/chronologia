"""``spoken_duration`` in Kabyle.  Each gold is typed by hand from the sources
in chronologia/locale/kab/spoken.json: the numeral, "n" and the annexed noun
("yiwen n wass", "tlata n wussan", "snat n sswayeɛ", "ɛecrin n wussan" are the
native speaker's), with the numerals as he writes them.
"""
from datetime import timedelta

import pytest

from chronologia import extract_duration
from chronologia.spoken import spoken_duration

MINUTE, HOUR, DAY = 60, 3600, 86400

GOLD = [
    (0, "ilem n tsint"),
    (1, "yiwet n tsint"),
    (2, "snat n tsinin"),
    (3, "tlata n tsinin"),
    (5, "xemsa n tsinin"),
    (11, "ḥḍac n tsinin"),
    (21, "waḥed u ɛecrin n tsinin"),
    (MINUTE, "yiwet n ddqiqa"),
    (2 * MINUTE, "snat n ddqayeq"),
    (3 * MINUTE, "tlata n ddqayeq"),
    (5 * MINUTE, "xemsa n ddqayeq"),
    (11 * MINUTE, "ḥḍac n ddqayeq"),
    (21 * MINUTE, "waḥed u ɛecrin n ddqayeq"),
    (HOUR, "yiwet n ssaɛa"),
    (2 * HOUR, "snat n sswayeɛ"),
    (3 * HOUR, "tlata n sswayeɛ"),
    (5 * HOUR, "xemsa n sswayeɛ"),
    (11 * HOUR, "ḥḍac n sswayeɛ"),
    (21 * HOUR, "waḥed u ɛecrin n sswayeɛ"),
    (DAY, "yiwen n wass"),
    (2 * DAY, "sin n wussan"),
    (3 * DAY, "tlata n wussan"),
    (4 * DAY, "ṛebɛa n wussan"),
    (5 * DAY, "xemsa n wussan"),
    (11 * DAY, "ḥḍac n wussan"),
    (20 * DAY, "ɛecrin n wussan"),
    (21 * DAY, "waḥed u ɛecrin n wussan"),
    (100 * DAY, "mya n wussan"),
    # two parts and more; 100 seconds, 100 minutes and 100 hours carry over
    (100, "yiwet n ddqiqa ṛebɛin n tsinin"),
    (100 * MINUTE, "yiwet n ssaɛa ṛebɛin n ddqayeq"),
    (100 * HOUR, "ṛebɛa n wussan ṛebɛa n sswayeɛ"),
    (163, "snat n ddqayeq tlata u ṛebɛin n tsinin"),
    (2 * HOUR + 5 * MINUTE, "snat n sswayeɛ xemsa n ddqayeq"),
    (DAY + 2 * HOUR, "yiwen n wass snat n sswayeɛ"),
    (DAY + HOUR + MINUTE + 1, "yiwen n wass yiwet n ssaɛa yiwet n ddqiqa yiwet n tsint"),
]


@pytest.mark.parametrize("seconds,expected", GOLD)
def test_words(seconds, expected):
    assert spoken_duration("kab", seconds) == expected
    assert spoken_duration("kab-DZ", timedelta(seconds=seconds)) == expected


@pytest.mark.parametrize("seconds,expected", [
    (59.5, "yiwet n ddqiqa"), (0.4, "ilem n tsint"), (-2 * HOUR, "snat n sswayeɛ"),
])
def test_rounding_and_sign(seconds, expected):
    assert spoken_duration("kab", seconds) == expected


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"), (163, "2:43"), (HOUR, "1:00:00"), (DAY + HOUR + MINUTE + 1, "1d 1:01:01"),
    (-163, "-2:43"),
])
def test_display(seconds, expected):
    assert spoken_duration("kab", seconds, speech=False) == expected


def test_no_count_is_refused():
    lengths = [n * DAY for n in (*range(1101), 2000, 10 ** 6)]
    lengths += [n * HOUR for n in range(24)] + [n * MINUTE for n in range(60)]
    lengths += list(range(60))
    assert all(spoken_duration("kab", seconds) for seconds in lengths)


#: the reader has no plural «ddqayeq»: TigreGotico/chronologia#2004
UNREAD = {2 * MINUTE, 3 * MINUTE, 5 * MINUTE, 11 * MINUTE, 21 * MINUTE,
          100 * MINUTE, 163, 2 * HOUR + 5 * MINUTE}


@pytest.mark.parametrize("seconds,text", [
    pytest.param(seconds, text, marks=pytest.mark.xfail(
        strict=True, reason="TigreGotico/chronologia#2004: «ddqayeq» is not read"))
    if seconds in UNREAD else (seconds, text) for seconds, text in GOLD])
def test_round_trip(seconds, text):
    result = extract_duration(text, "kab")
    assert result is not None
    assert (result.duration, result.remainder) == (timedelta(seconds=seconds), "")
