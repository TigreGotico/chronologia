"""The spoken form of a Greek date, clock time and year.

The hour words are written by hand, in the feminine. The forms are those of the
sources in chronologia/locale/el/spoken.json: Triantafyllidis 'μία και / παρά
τέταρτο', 'τρεις και μισή', 'δώδεκα ακριβώς', and 'πρώτη Μαΐου'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS = ("μηδέν", "μία", "δύο", "τρεις", "τέσσερις", "πέντε", "έξι", "επτά",
         "οκτώ", "εννέα", "δέκα", "έντεκα", "δώδεκα", "δεκατρείς",
         "δεκατέσσερις", "δεκαπέντε", "δεκαέξι", "δεκαεπτά", "δεκαοκτώ",
         "δεκαεννέα", "είκοσι", "είκοσι μία", "είκοσι δύο", "είκοσι τρεις")


def on_twelve(hour):
    return HOURS[hour % 12 or 12]


def test_writes():
    assert writes("el") and writes("el-GR") and writes("el-CY")


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS[hour]
    assert [spoken_time("el", hour, m)
            for m in (0, 1, 7, 15, 23, 30, 45, 54)] == [
        word, f"{word} και ένα", f"{word} και επτά", f"{word} και δεκαπέντε",
        f"{word} και είκοσι τρία", f"{word} και τριάντα",
        f"{word} και σαράντα πέντε", f"{word} και πενήντα τέσσερα"]


@pytest.mark.parametrize("hour", range(24))
def test_phrase(hour):
    now, after = on_twelve(hour), on_twelve(hour + 1)
    assert [spoken_time("el", hour, m, clock="12h", style="phrase")
            for m in (0, 5, 15, 18, 30, 35, 45, 50, 57)] == [
        f"{now} ακριβώς", f"{now} και πέντε", f"{now} και τέταρτο",
        f"{now} και δεκαοκτώ", f"{now} και μισή",
        f"{after} παρά είκοσι πέντε", f"{after} παρά τέταρτο",
        f"{after} παρά δέκα", f"{after} παρά τρία"]


@pytest.mark.parametrize("hour,minute,style,expected", [
    (0, 30, "phrase", "δώδεκα και μισή το βράδυ"),
    (1, 0, "digits", "μία το πρωί"),
    (2, 0, "phrase", "δύο το πρωί"),
    (3, 30, "phrase", "τρεις και μισή το πρωί"),
    (6, 0, "phrase", "έξι το πρωί"),
    (13, 15, "phrase", "μία και τέταρτο το μεσημέρι"),
    (14, 59, "digits", "δύο και πενήντα εννέα το μεσημέρι"),
    (15, 0, "digits", "τρεις το απόγευμα"),
    (16, 0, "phrase", "τέσσερις το απόγευμα"),
    (18, 0, "digits", "έξι το απόγευμα"),
    (21, 45, "phrase", "δέκα παρά τέταρτο το βράδυ"),
    (0, 0, "digits", "μεσάνυχτα"),
    (12, 0, "phrase", "μεσημέρι"),
])
def test_period(hour, minute, style, expected):
    assert spoken_time("el", hour, minute, clock="12h", style=style,
                       period=True) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=1), "πρώτη Ιανουαρίου"),
    (dict(day=2, month=2), "δύο Φεβρουαρίου"),
    (dict(day=3, month=3), "τρεις Μαρτίου"),
    (dict(day=4, month=4), "τέσσερις Απριλίου"),
    (dict(day=1, month=5), "πρώτη Μαΐου"),
    (dict(day=13, month=6), "δεκατρείς Ιουνίου"),
    (dict(day=14, month=7), "δεκατέσσερις Ιουλίου"),
    (dict(day=15, month=8), "δεκαπέντε Αυγούστου"),
    (dict(day=21, month=9), "είκοσι μία Σεπτεμβρίου"),
    (dict(day=28, month=10), "είκοσι οκτώ Οκτωβρίου"),
    (dict(day=23, month=11), "είκοσι τρεις Νοεμβρίου"),
    (dict(day=31, month=12), "τριάντα μία Δεκεμβρίου"),
    (dict(month=5), "Μάιος"),
    (dict(weekday=2), "Τετάρτη"),
    (dict(day=24, month=1, year=1999),
     "είκοσι τέσσερις Ιανουαρίου χίλια εννιακόσια ενενήντα εννέα"),
    (dict(day=5, month=5, year=2005, weekday=3, standalone=True),
     "Πέμπτη, πέντε Μαΐου δύο χιλιάδες πέντε"),
])
def test_date(fields, expected):
    assert spoken_date("el", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1984, "χίλια εννιακόσια ογδόντα τέσσερα"),
    (2000, "δύο χιλιάδες"),
    (2005, "δύο χιλιάδες πέντε"),
    (2026, "δύο χιλιάδες είκοσι έξι"),
])
def test_year(year, expected):
    assert spoken_year("el", year) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("el", 5, 30, style="units"),
    lambda: spoken_date("el", day=12, month=6, case="genitive"),
    lambda: spoken_year("el", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()
