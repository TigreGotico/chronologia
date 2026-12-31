"""The spoken form of a Hungarian date, clock time and year.

The hour words are written by hand. The forms are those of the sources in
chronologia/locale/hu/spoken.json: AkH 12 '10 óra 25 perckor', 'negyed
kilenckor', 'kétezertizennégy májusában', and 'két' before a noun.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date,
                                spoken_duration, spoken_time, spoken_year,
                                writes)

# The hour before "óra": 2, 12 and 22 end in "két".
HOURS = ("nulla egy két három négy öt hat hét nyolc kilenc tíz tizenegy "
         "tizenkét tizenhárom tizennégy tizenöt tizenhat tizenhét tizennyolc "
         "tizenkilenc húsz huszonegy huszonkét huszonhárom").split()
# The hour after "negyed", "fél" and "háromnegyed".
NEXT = ("egy kettő három négy öt hat hét nyolc kilenc tíz tizenegy "
        "tizenkettő").split()


def test_writes():
    assert writes("hu") and writes("hu-HU")


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS[hour]
    assert [spoken_time("hu", hour, m)
            for m in (0, 2, 7, 15, 22, 30, 45, 59)] == [
        f"{word} óra", f"{word} óra két perc", f"{word} óra hét perc",
        f"{word} óra tizenöt perc", f"{word} óra huszonkét perc",
        f"{word} óra harminc perc", f"{word} óra negyvenöt perc",
        f"{word} óra ötvenkilenc perc"]


@pytest.mark.parametrize("hour", range(24))
def test_phrase(hour):
    now, after = HOURS[hour % 12 or 12], NEXT[hour % 12]
    assert [spoken_time("hu", hour, m, clock="12h", style="phrase")
            for m in (0, 10, 15, 30, 42, 45)] == [
        f"{now} óra", f"{now} óra tíz perc", f"negyed {after}",
        f"fél {after}", f"{now} óra negyvenkét perc", f"háromnegyed {after}"]


@pytest.mark.parametrize("hour,minute,style,expected", [
    (0, 30, "phrase", "éjjel fél egy"),
    (1, 0, "digits", "hajnali egy óra"),
    (3, 30, "phrase", "hajnali fél négy"),
    (5, 45, "phrase", "hajnali háromnegyed hat"),
    (6, 0, "digits", "reggel hat óra"),
    (8, 0, "digits", "reggel nyolc óra"),
    (9, 45, "phrase", "reggel háromnegyed tíz"),
    (10, 0, "digits", "délelőtt tíz óra"),
    (11, 45, "phrase", "délelőtt háromnegyed tizenkettő"),
    (14, 5, "digits", "délután két óra öt perc"),
    (17, 15, "phrase", "délután negyed hat"),
    (20, 0, "phrase", "este nyolc óra"),
    (21, 0, "phrase", "este kilenc óra"),
    (22, 0, "digits", "este tíz óra"),
    (22, 45, "phrase", "este háromnegyed tizenegy"),
    (23, 0, "phrase", "éjjel tizenegy óra"),
    (0, 0, "digits", "éjfél"),
    (12, 0, "phrase", "dél"),
])
def test_period(hour, minute, style, expected):
    assert spoken_time("hu", hour, minute, clock="12h", style=style,
                       period=True) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=1), "január elseje"),
    (dict(day=2, month=2), "február másodika"),
    (dict(day=3, month=3), "március harmadika"),
    (dict(day=21, month=4), "április huszonegyedike"),
    (dict(day=31, month=5), "május harmincegyedike"),
    (dict(day=5, month=6), "június ötödike"),
    (dict(day=6, month=7), "július hatodika"),
    (dict(day=20, month=8), "augusztus huszadika"),
    (dict(day=22, month=9), "szeptember huszonkettedike"),
    (dict(day=23, month=10), "október huszonharmadika"),
    (dict(day=30, month=11), "november harmincadika"),
    (dict(day=18, month=12), "december tizennyolcadika"),
    (dict(month=5), "május"),
    (dict(weekday=2), "szerda"),
    (dict(month=5, year=2014), "kétezertizennégy május"),
    (dict(day=5, month=5, year=2005, weekday=3),
     "kétezeröt május ötödike csütörtök"),
])
def test_date(fields, expected):
    assert spoken_date("hu", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1984, "ezerkilencszáznyolcvannégy"),
    (2000, "kétezer"),
    (2005, "kétezeröt"),
    (2014, "kétezertizennégy"),
    (2026, "kétezerhuszonhat"),
])
def test_year(year, expected):
    assert spoken_year("hu", year) == expected


# Singer 1882: a noun after a numeral is singular (p. 8, "két ember"), and 2 is
# "két" before a noun (p. 29).
@pytest.mark.parametrize("seconds,expected", [
    (300, "öt perc"),
    (7200, "két óra"),
    (2 * 86400, "két nap"),
    (12 * 3600 + 2 * 60 + 22, "tizenkét óra két perc huszonkét másodperc"),
])
def test_duration(seconds, expected):
    assert spoken_duration("hu", seconds) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("hu", 5, 30, style="units"),
    lambda: spoken_date("hu", day=12, month=6, case="superessive"),
    lambda: spoken_year("hu", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()
