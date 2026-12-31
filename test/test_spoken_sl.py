"""The spoken form of a Slovenian date, clock time and year.

The expected values are written by hand from the sources that
chronologia/locale/sl/spoken.json quotes: 'prvega oktobra', 'sedem nič pet',
'četrt čez šest', 'pol osmih', 'pol enih', 'četrt do petih', 'pet minut do pol
desetih'.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)

HOURS_24 = [
    "nič", "ena", "dve", "tri", "štiri", "pet", "šest", "sedem", "osem",
    "devet", "deset", "enajst", "dvanajst", "trinajst", "štirinajst",
    "petnajst", "šestnajst", "sedemnajst", "osemnajst", "devetnajst",
    "dvajset", "enaindvajset", "dvaindvajset", "triindvajset"]


@pytest.mark.parametrize("tag", ["sl", "sl-SI"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (1984, "tisoč devetsto štiriinosemdeset"),
    (2000, "dva tisoč"),
    (2002, "dva tisoč dve"),
    (2005, "dva tisoč pet"),
    (2026, "dva tisoč šestindvajset"),
])
def test_year(year, expected):
    assert spoken_year("sl", year) == expected


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "prvega januarja"),
    (2, 2, "drugega februarja"),
    (3, 3, "tretjega marca"),
    (21, 4, "enaindvajsetega aprila"),
    (31, 5, "enaintridesetega maja"),
    (1, 6, "prvega junija"),
    (2, 7, "drugega julija"),
    (3, 8, "tretjega avgusta"),
    (21, 9, "enaindvajsetega septembra"),
    (31, 10, "enaintridesetega oktobra"),
    (1, 11, "prvega novembra"),
    (2, 12, "drugega decembra"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("sl", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "maj"),
    (dict(weekday=6), "nedelja"),
    (dict(day=4, month=12, year=2026, weekday=4),
     "petek četrtega decembra dva tisoč šestindvajset"),
])
def test_date(fields, expected):
    assert spoken_date("sl", **fields) == expected


@pytest.mark.parametrize("hour", range(1, 24))
def test_digits(hour):
    word = HOURS_24[hour]
    assert [spoken_time("sl", hour, m) for m in (0, 15, 30, 45)] == [
        word, word + " petnajst", word + " trideset",
        word + " petinštirideset"]


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "nič nič"),
    (0, 5, "nič nič pet"),
    (0, 30, "nič trideset"),
    (7, 5, "sedem nič pet"),
    (13, 1, "trinajst nič ena"),
    (18, 42, "osemnajst dvainštirideset"),
])
def test_odd_minutes(hour, minute, expected):
    assert spoken_time("sl", hour, minute) == expected


@pytest.mark.parametrize("hour,quarter,half,to", [
    (1, "četrt čez eno", "pol dveh", "četrt do dveh"),
    (2, "četrt čez dve", "pol treh", "četrt do treh"),
    (3, "četrt čez tri", "pol štirih", "četrt do štirih"),
    (4, "četrt čez štiri", "pol petih", "četrt do petih"),
    (5, "četrt čez pet", "pol šestih", "četrt do šestih"),
    (6, "četrt čez šest", "pol sedmih", "četrt do sedmih"),
    (7, "četrt čez sedem", "pol osmih", "četrt do osmih"),
    (8, "četrt čez osem", "pol devetih", "četrt do devetih"),
    (9, "četrt čez devet", "pol desetih", "četrt do desetih"),
    (10, "četrt čez deset", "pol enajstih", "četrt do enajstih"),
    (11, "četrt čez enajst", "pol dvanajstih", "četrt do dvanajstih"),
    (12, "četrt čez dvanajst", "pol enih", "četrt do enih"),
])
def test_phrase_quarters(hour, quarter, half, to):
    assert [spoken_time("sl", hour, m, clock="12h", style="phrase")
            for m in (15, 30, 45)] == [quarter, half, to]


@pytest.mark.parametrize("hour,minute,expected", [
    (1, 5, "pet čez eno"),
    (4, 20, "dvajset čez štiri"),
    (9, 25, "pet do pol desetih"),
    (7, 40, "dvajset do osmih"),
    (10, 55, "pet do enajstih"),
    (7, 35, "sedem petintrideset"),
])
def test_phrase_minutes(hour, minute, expected):
    assert spoken_time("sl", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "polnoč"),
    (12, 0, "poldne"),
    (2, 0, "dve ponoči"),
    (4, 0, "štiri zjutraj"),
    (11, 0, "enajst dopoldne"),
    (14, 0, "dve popoldne"),
    (22, 0, "deset zvečer"),
])
def test_day_period(hour, minute, expected):
    assert spoken_time("sl", hour, minute, clock="12h",
                       period=True) == expected


def test_no_units_style():
    with pytest.raises(UnsupportedForm):
        spoken_time("sl", 8, 5, style="units")
