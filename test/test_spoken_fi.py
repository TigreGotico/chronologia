"""The spoken form of a Finnish date, clock time and year.

The hour words are written by hand. The forms are those of the sources in
chronologia/locale/fi/spoken.json: Itkonen 'neljäs kesäkuuta', Kotus
'kaksikymmentä vaille kaksi' and the Wikipedia table 'kuusi nolla viisi'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS = ("nolla yksi kaksi kolme neljä viisi kuusi seitsemän kahdeksan yhdeksän "
         "kymmenen yksitoista kaksitoista kolmetoista neljätoista viisitoista "
         "kuusitoista seitsemäntoista kahdeksantoista yhdeksäntoista "
         "kaksikymmentä kaksikymmentäyksi kaksikymmentäkaksi "
         "kaksikymmentäkolme").split()


def on_twelve(hour):
    return HOURS[hour % 12 or 12]


def test_writes():
    assert writes("fi") and writes("fi-FI")


@pytest.mark.parametrize("hour", range(24))
def test_digits(hour):
    word = HOURS[hour]
    assert [spoken_time("fi", hour, m) for m in (0, 7, 15, 22, 30, 45, 59)] \
        == [word, f"{word} nolla seitsemän", f"{word} viisitoista",
            f"{word} kaksikymmentäkaksi", f"{word} kolmekymmentä",
            f"{word} neljäkymmentäviisi", f"{word} viisikymmentäyhdeksän"]


@pytest.mark.parametrize("hour", range(24))
def test_phrase(hour):
    now, after = on_twelve(hour), on_twelve(hour + 1)
    assert [spoken_time("fi", hour, m, clock="12h", style="phrase")
            for m in (0, 5, 15, 29, 30, 40, 45, 59)] == [
        now, f"viisi yli {now}", f"varttia yli {now}",
        f"kaksikymmentäyhdeksän yli {now}", f"puoli {after}",
        f"kaksikymmentä vaille {after}", f"varttia vaille {after}",
        f"yksi vaille {after}"]


@pytest.mark.parametrize("hour,minute,style,expected", [
    (4, 30, "digits", "neljä kolmekymmentä yöllä"),
    (5, 0, "digits", "viisi aamulla"),
    (9, 45, "phrase", "varttia vaille kymmenen aamulla"),
    (10, 0, "phrase", "kymmenen aamupäivällä"),
    (17, 30, "phrase", "puoli kuusi iltapäivällä"),
    (18, 5, "phrase", "viisi yli kuusi illalla"),
    (23, 0, "phrase", "yksitoista yöllä"),
    (0, 0, "digits", "keskiyö"),
    (12, 0, "phrase", "keskipäivä"),
])
def test_period(hour, minute, style, expected):
    assert spoken_time("fi", hour, minute, clock="12h", style=style,
                       period=True) == expected


def test_standalone_time():
    assert spoken_time("fi", 5, 0, standalone=True) == "kello viisi"
    assert spoken_time("fi", 0, 0, clock="12h", period=True,
                       standalone=True) == "keskiyö"


@pytest.mark.parametrize("fields,expected", [
    (dict(day=4, month=6), "neljäs kesäkuuta"),
    (dict(day=1, month=1), "ensimmäinen tammikuuta"),
    (dict(day=2, month=2), "toinen helmikuuta"),
    (dict(day=3, month=3), "kolmas maaliskuuta"),
    (dict(day=21, month=4), "kahdeskymmenesensimmäinen huhtikuuta"),
    (dict(day=31, month=5), "kolmaskymmenesensimmäinen toukokuuta"),
    (dict(day=12, month=7), "kahdestoista heinäkuuta"),
    (dict(day=1, month=8), "ensimmäinen elokuuta"),
    (dict(day=21, month=9), "kahdeskymmenesensimmäinen syyskuuta"),
    (dict(day=31, month=10), "kolmaskymmenesensimmäinen lokakuuta"),
    (dict(day=2, month=11), "toinen marraskuuta"),
    (dict(day=24, month=12), "kahdeskymmenesneljäs joulukuuta"),
    (dict(month=5), "toukokuu"),
    (dict(weekday=2), "keskiviikko"),
    (dict(day=5, month=5, year=2005, weekday=3),
     "torstai viides toukokuuta kaksituhatta viisi"),
])
def test_date(fields, expected):
    assert spoken_date("fi", **fields) == expected


@pytest.mark.parametrize("year,expected", [
    (1984, "tuhat yhdeksänsataakahdeksankymmentäneljä"),
    (2000, "kaksituhatta"),
    (2005, "kaksituhatta viisi"),
    (2026, "kaksituhatta kaksikymmentäkuusi"),
])
def test_year(year, expected):
    assert spoken_year("fi", year) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("fi", 5, 30, style="units"),
    lambda: spoken_time("fi", 5, 30, case="ablative"),
    lambda: spoken_date("fi", day=1, month=5, case="zzz"),
    lambda: spoken_year("fi", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()
