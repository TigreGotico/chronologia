"""The spoken form of a Basque date, clock time and year.

text2spoken has no eu.tsv, so there is no gold file. The expected values are
worked out by hand from Euskaltzaindia 35. and 37. arauak, the EBE entry
'orduak nola esan' and the CLDR patterns that
chronologia/locale/eu/spoken.json cites.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["eu", "eu-ES"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (2026, "bi mila eta hogeita sei"),
    (1983, "mila bederatziehun eta laurogeita hiru"),
    (2000, "bi mila"),
])
def test_year(year, expected):
    assert spoken_year("eu-ES", year) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=3), "martxoa"),
    (dict(weekday=3), "osteguna"),
    (dict(day=20, month=1), "urtarrilaren hogeia"),
    # open question: '1a' reads 'bata' or 'lehena'; no saved source decides
    (dict(day=1, month=5), "maiatzaren bata"),
    (dict(day=7, month=3, year=1983),
     "mila bederatziehun eta laurogeita hiruko martxoaren zazpia"),
    (dict(month=5, year=2026), "bi mila eta hogeita seiko maiatza"),
    (dict(day=7, month=3, year=1983, weekday=0),
     "mila bederatziehun eta laurogeita hiruko martxoaren zazpia astelehena"),
])
def test_date(fields, expected):
    assert spoken_date("eu", **fields) == expected


@pytest.mark.parametrize("fields,case,expected", [
    (dict(day=14, month=2), "inessive", "otsailaren hamalauan"),
    (dict(day=28, month=7, year=1995), "inessive",
     "mila bederatziehun eta laurogeita hamabosteko uztailaren hogeita "
     "zortzian"),
    (dict(day=5, month=1, year=1994), "ablative",
     "mila bederatziehun eta laurogeita hamalauko urtarrilaren bostetik"),
])
def test_date_in_a_case(fields, case, expected):
    assert spoken_date("eu", case=case, **fields) == expected


@pytest.mark.parametrize("hour,minute,clock,expected", [
    (1, 0, "24h", "ordu bata"),
    (1, 1, "24h", "ordu bata eta bat"),
    (1, 2, "24h", "ordu bata eta bi"),
    (2, 0, "24h", "biak"),
    (3, 0, "24h", "hirurak"),
    (4, 0, "24h", "laurak"),
    (8, 0, "24h", "zortziak"),
    (15, 5, "24h", "hamabostak eta bost"),
    (15, 0, "12h", "hirurak"),
    (13, 20, "12h", "ordu bata eta hogei"),
    # 35. araua, 5 c: 'Zero orduan', 'Zero ordua eta hogeita hamarrean'
    (0, 0, "24h", "zero ordua"),
    (0, 30, "24h", "zero ordua eta hogeita hamar"),
])
def test_digits(hour, minute, clock, expected):
    assert spoken_time("eu", hour, minute, clock=clock) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    # 35. araua, decision 1
    (1, 0, "ordu bata"),
    (14, 0, "ordu biak"),
    (3, 0, "hirurak"),
    (4, 0, "laurak"),
    (17, 0, "bostak"),
    (6, 0, "seiak"),
    (7, 0, "zazpiak"),
    # decision 2
    (1, 30, "ordu bat eta erdiak"),
    (2, 30, "ordu bi eta erdiak"),
    (3, 30, "hiru eta erdiak"),
    (5, 30, "bost eta erdiak"),
    # decision 3
    (13, 15, "ordu bata eta laurden"),
    (2, 15, "ordu biak eta laurden"),
    (3, 15, "hirurak eta laurden"),
    (4, 45, "bostak laurden gutxi"),
    # decision 4: 'hamarrak hamar gutxi', 'seiak eta bostean',
    # 'laurak eta hogeian', 'hirurak eta hemezortzian'
    (9, 50, "hamarrak hamar gutxi"),
    (6, 5, "seiak eta bost"),
    (4, 20, "laurak eta hogei"),
    (3, 18, "hirurak eta hemezortzi"),
    # p. 182: 'Bederatziak hogoita-bortz guti'
    (8, 35, "bederatziak hogeita bost gutxi"),
    # EBE: 'ordu bata eta (minutu) bat dira'
    (1, 1, "ordu bata eta bat"),
])
def test_phrase(hour, minute, expected):
    assert spoken_time("eu", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour,minute,style,expected", [
    # 35. araua p. 184: '00:00, gaueko nahiz gauerdiko hamabiak',
    # '00:30, gauerdiko edo gaueko hamabi eta erdietan'
    (0, 0, "phrase", "gaueko hamabiak"),
    (0, 30, "phrase", "gaueko hamabi eta erdiak"),
    # 'Arratsaldeko hiruretan', 'Arratsaldeko hirurak eta bostean'
    (15, 0, "phrase", "arratsaldeko hirurak"),
    (15, 5, "phrase", "arratsaldeko hirurak eta bost"),
    (15, 5, "digits", "arratsaldeko hirurak eta bost"),
    # 'Goizeko 10etan', 'Arratsaldeko 5etan', 'Iluntzeko 8etatik'
    (10, 0, "digits", "goizeko hamarrak"),
    (17, 0, "phrase", "arratsaldeko bostak"),
    (20, 0, "phrase", "iluntzeko zortziak"),
    # EBE: '01:00 = goiz(ald)eko ordu bata'
    (1, 0, "phrase", "goizaldeko ordu bata"),
    # p. 182: 'Eguardiko amabiak laurden gutxitan'
    (11, 45, "phrase", "eguerdiko hamabiak laurden gutxi"),
    (23, 45, "phrase", "gaueko hamabiak laurden gutxi"),
])
def test_day_period_precedes_the_time(hour, minute, style, expected):
    assert spoken_time("eu", hour, minute, clock="12h", style=style,
                       period=True) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("eu", 5, 30, style="phrase"),
    lambda: spoken_time("eu", 5, 30, style="units"),
    lambda: spoken_time("eu", 5, 30, 15),
    lambda: spoken_time("eu", 5, 30, case="inessive"),
    lambda: spoken_date("eu", day=1, month=5, case="dative"),
    lambda: spoken_year("eu", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()
