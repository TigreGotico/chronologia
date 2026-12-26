"""The spoken form of an Estonian date, clock time and year.

The hour words are written by hand. The forms are those of the sources in
chronologia/locale/et/spoken.json: EKSS 'Kell null kolmkümmend', 'kaheksa ja
kolm minutit', 'kolm minutit kaheksa läbi' and ÕS 'veerand viis ( 4.15 )'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS = ("null", "üks", "kaks", "kolm", "neli", "viis", "kuus", "seitse",
         "kaheksa", "üheksa", "kümme", "üksteist", "kaksteist", "kolmteist",
         "neliteist", "viisteist", "kuusteist", "seitseteist", "kaheksateist",
         "üheksateist", "kakskümmend", "kakskümmend üks", "kakskümmend kaks",
         "kakskümmend kolm")


def on_twelve(hour):
    return HOURS[hour % 12 or 12]


def test_writes():
    assert writes("et") and writes("et-EE")


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS[hour]
    assert [spoken_time("et", hour, m)
            for m in (0, 1, 7, 15, 22, 30, 45, 59)] == [
        word, f"{word} ja üks minut", f"{word} ja seitse minutit",
        f"{word} viisteist", f"{word} kakskümmend kaks",
        f"{word} kolmkümmend", f"{word} nelikümmend viis",
        f"{word} viiskümmend üheksa"]


@pytest.mark.parametrize("hour", range(24))
def test_phrase(hour):
    now, after = on_twelve(hour), on_twelve(hour + 1)
    assert [spoken_time("et", hour, m, clock="12h", style="phrase")
            for m in (0, 1, 3, 15, 20, 30, 40, 45)] == [
        now, f"üks minut {now} läbi", f"kolm minutit {now} läbi",
        f"veerand {after}", f"kakskümmend minutit {now} läbi",
        f"pool {after}", f"{now} nelikümmend", f"kolmveerand {after}"]


@pytest.mark.parametrize("hour,minute,style,expected", [
    (0, 45, "phrase", "kolmveerand üks öösel"),
    (0, 30, "phrase", "pool üks öösel"),
    (5, 0, "digits", "viis hommikul"),
    (13, 30, "phrase", "pool kaks pärastlõunal"),
    (18, 5, "digits", "kuus ja viis minutit õhtul"),
    (23, 0, "phrase", "üksteist öösel"),
    (0, 0, "digits", "kesköö"),
    (12, 0, "phrase", "keskpäev"),
])
def test_period(hour, minute, style, expected):
    assert spoken_time("et", hour, minute, clock="12h", style=style,
                       period=True) == expected


def test_standalone():
    assert spoken_time("et", 14, 0, standalone=True) == "kell neliteist"
    assert spoken_time("et", 12, 0, clock="12h", period=True,
                       standalone=True) == "keskpäev"
    assert spoken_date("et", day=1, month=6, weekday=0, standalone=True) \
        == "esmaspäev, esimene juuni"


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=1), "esimene jaanuar"),
    (dict(day=2, month=2), "teine veebruar"),
    (dict(day=3, month=3), "kolmas märts"),
    (dict(day=21, month=4), "kahekümne esimene aprill"),
    (dict(day=31, month=5), "kolmekümne esimene mai"),
    (dict(day=12, month=6), "kaheteistkümnes juuni"),
    (dict(day=1, month=7), "esimene juuli"),
    (dict(day=21, month=8), "kahekümne esimene august"),
    (dict(day=3, month=9), "kolmas september"),
    (dict(day=31, month=10), "kolmekümne esimene oktoober"),
    (dict(day=2, month=11), "teine november"),
    (dict(day=5, month=12), "viies detsember"),
    (dict(month=5), "mai"),
    (dict(weekday=6), "pühapäev"),
    (dict(day=5, month=5, year=2005, weekday=3),
     "neljapäev viies mai kaks tuhat viis"),
])
def test_date(fields, expected):
    assert spoken_date("et", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1984, "tuhat üheksasada kaheksakümmend neli"),
    (2000, "kaks tuhat"),
    (2005, "kaks tuhat viis"),
    (2015, "kaks tuhat viisteist"),
    (2026, "kaks tuhat kakskümmend kuus"),
])
def test_year(year, expected):
    assert spoken_year("et", year) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("et", 5, 30, style="units"),
    lambda: spoken_date("et", day=12, month=6, case="adessive"),
    lambda: spoken_year("et", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()
