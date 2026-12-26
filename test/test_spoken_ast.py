"""The spoken form of an Asturian date, clock time and year.

text2spoken has no ast.tsv, so there is no gold file. The expected values are
worked out by hand: the date rows 6 January and 8 September are the examples of
the Academia de la Llingua Asturiana grammar, and the clock rows are the
sentences of the Asturian Wikipedia articles listed in
chronologia/locale/ast/spoken.json.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["ast", "ast-ES", "ast-ES-x-cangues"])
def test_writes(tag):
    assert writes(tag)


def test_an_unlisted_region_reads_the_language():
    assert writes("ast-FR")


@pytest.mark.parametrize("fields,expected", [
    (dict(day=1, month=5, year=2026), "un de mayu de dos mil ventiséis"),
    (dict(day=1, month=4), "un d'abril"),
    (dict(day=6, month=1), "seis de xineru"),
    (dict(day=8, month=9), "ocho de setiembre"),
    (dict(day=21, month=12, year=800), "ventiún d'avientu d'ochocientos"),
    (dict(day=2, month=1, year=2026, weekday=4),
     "vienres dos de xineru de dos mil ventiséis"),
    (dict(day=9, month=9, year=2023, weekday=5),
     "sábadu nueve de setiembre de dos mil ventitrés"),
    (dict(day=31, month=10), "trenta y un d'ochobre"),
    (dict(day=2), "dos"),
    (dict(month=2), "febreru"),
    (dict(month=3, year=2024), "marzu de dos mil venticuatro"),
    (dict(weekday=0), "llunes"),
    (dict(weekday=2), "miércoles"),
])
def test_dates(fields, expected):
    assert spoken_date("ast", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "xineru", "febreru", "marzu", "abril", "mayu", "xunu", "xunetu", "agostu",
    "setiembre", "ochobre", "payares", "avientu"], 1)))
def test_months(month, expected):
    assert spoken_date("ast", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "llunes", "martes", "miércoles", "xueves", "vienres", "sábadu",
    "domingu"])))
def test_weekdays(weekday, expected):
    assert spoken_date("ast", weekday=weekday) == expected


@pytest.mark.parametrize("year,expected", [
    (2026, "dos mil ventiséis"), (2000, "dos mil"),
    (1914, "mil novecientos catorce"), (1100, "mil cien"), (1, "un")])
def test_years(year, expected):
    assert spoken_year("ast-ES", year) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "catorce hores"), ((1, 0), "una"), ((0, 0), "cero hores"),
    ((14, 5), "catorce cero cinco"), ((14, 30), "catorce trenta"),
    ((23, 59), "ventitrés cincuenta y nueve")])
def test_digits_24h(clock, expected):
    assert spoken_time("ast", *clock) == expected


@pytest.mark.parametrize("clock,expected", [
    ((14, 0), "dos"), ((13, 0), "una"), ((9, 30), "nueve trenta")])
def test_digits_12h(clock, expected):
    assert spoken_time("ast", *clock, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((7, 0), "siete"), ((1, 0), "una"), ((2, 0), "dos"),
    ((2, 15), "dos y cuartu"), ((13, 15), "una y cuartu"),
    ((8, 30), "ocho y media"), ((0, 30), "doce y media"),
    ((11, 45), "doce menos cuartu"), ((12, 45), "una menos cuartu"),
    ((6, 45), "siete menos cuartu"),
    ((2, 10), "dos diez"), ((5, 8), "cinco cero ocho"),
    ((5, 20), "cinco venti"), ((8, 40), "ocho cuarenta"),
    ((9, 59), "nueve cincuenta y nueve"),
])
def test_phrase(clock, expected):
    assert spoken_time("ast", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((17, 0), "cinco de la tarde"), ((19, 0), "siete de la tarde"),
    ((5, 0), "cinco de la madrugada"), ((11, 0), "once de la mañana"),
    ((2, 0), "dos de la madrugada"), ((23, 45), "doce menos cuartu de la nueche"),
    ((14, 15), "dos y cuartu de la tarde"),
    ((8, 30), "ocho y media de la mañana"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("ast", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("clock,fields,expected", [
    # ALLA grammar: "son les siete", "son les dos", "a les seis de la tarde"
    ((7, 0), dict(clock="12h", style="phrase"), "les siete"),
    ((2, 0), dict(clock="12h", style="phrase"), "les dos"),
    ((18, 0), dict(clock="12h", style="phrase", period=True),
     "les seis de la tarde"),
    # Asturian Wikipedia: "Les dos y cuartu", "A les ocho y media",
    # "ye la una menos cuartu", "a les doce menos cuartu de la nueche"
    ((2, 15), dict(clock="12h", style="phrase"), "les dos y cuartu"),
    ((8, 30), dict(clock="12h", style="phrase"), "les ocho y media"),
    ((12, 45), dict(clock="12h", style="phrase"), "la una menos cuartu"),
    ((23, 45), dict(clock="12h", style="phrase", period=True),
     "les doce menos cuartu de la nueche"),
    ((17, 0), {}, "les diecisiete hores"),
    # the rule of the article on the other readings
    ((1, 45), dict(clock="12h", style="phrase"), "les dos menos cuartu"),
    ((13, 0), dict(clock="12h"), "la una"), ((1, 0), {}, "la una"),
    ((13, 5), {}, "les trece cero cinco"), ((0, 0), {}, "les cero hores"),
])
def test_standalone(clock, fields, expected):
    assert spoken_time("ast", *clock, standalone=True, **fields) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("ast", 14, 30, style="units"),
    lambda: spoken_time("ast", 14, 30, style="phrase"),
    lambda: spoken_year("ast", 2024, ordinal=True),
    lambda: spoken_date("ast", day=1, month=5, case="genitive"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("ast", **fields)
