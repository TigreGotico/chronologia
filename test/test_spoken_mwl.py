"""The spoken form of a Mirandese date, clock time and year.

The expected values are worked out by hand from the sources quoted in
chronologia/locale/mwl/spoken.json: the month and weekday lists of the
Convenção Ortográfica (1999), the numeral lessons and the article lesson of
Ferreira's Gramática mirandesa, and the clock times of the Froles Mirandesas
blog. No native speaker has checked the rows.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["mwl", "mwl-PT", "mwl-PT-x-sendin"])
def test_date_reads_for_each_tag(tag):
    assert spoken_date(tag, day=17, month=9, year=2014) == \
        "dezassiete de setembre de dous mil i catorze"


def test_no_24_hour_clock_so_no_full_writer():
    # writes() asks for 13:30 on the 24-hour clock, which no source reads.
    assert not writes("mwl")


@pytest.mark.parametrize("fields,expected", [
    # Ferreira, numarales: «l purmeiro de dezembre»
    (dict(day=1, month=12), "purmeiro de dezembre"),
    (dict(day=1), "purmeiro"),
    # Froles Mirandesas 2014: «Die 17 de setembre de 2014»
    (dict(day=17, month=9, year=2014),
     "dezassiete de setembre de dous mil i catorze"),
    (dict(day=18, month=6, year=2019),
     "dezuito de junho de dous mil i dezanuobe"),
    # Convenção 1999: «21 - Bint'i un»
    (dict(day=21, month=1), "bint'i un de janeiro"),
    (dict(day=13, month=4, year=1937),
     "treze de abril de mil nuobecientos i trinta i siete"),
    (dict(month=10, year=1914), "outubre de mil nuobecientos i catorze"),
])
def test_dates(fields, expected):
    assert spoken_date("mwl", **fields) == expected


@pytest.mark.parametrize("month,expected", list(enumerate([
    "janeiro", "febreiro", "márcio", "abril", "maio", "junho", "julho",
    "agosto", "setembre", "outubre", "nobembre", "dezembre"], 1)))
def test_months(month, expected):
    assert spoken_date("mwl", month=month) == expected


@pytest.mark.parametrize("weekday,expected", list(enumerate([
    "segunda", "terça", "quarta", "quinta", "sesta", "sábado", "demingo"])))
def test_weekdays(weekday, expected):
    assert spoken_date("mwl", weekday=weekday) == expected


def test_a_weekday_with_a_date_is_refused():
    with pytest.raises(UnsupportedForm):
        spoken_date("mwl", day=5, month=6, year=2027, weekday=5)


@pytest.mark.parametrize("fields", [
    dict(day=1),
    dict(day=1, month=12),
    dict(day=17, month=9, year=2014),
    dict(month=3),
    dict(month=10, year=1914),
])
def test_a_standalone_date_is_refused(fields):
    # No source gives one word before a date that stands alone: Ferreira
    # writes «l purmeiro de dezembre», Froles «Die 17 de setembre de 2014».
    with pytest.raises(UnsupportedForm):
        spoken_date("mwl", **fields, standalone=True)


def test_a_standalone_weekday_reads():
    # Ferreira, the article: «dixo-me que benien demingo»
    assert spoken_date("mwl", weekday=6, standalone=True) == "demingo"


@pytest.mark.parametrize("year,expected", [
    (2000, "dous mil"),
    (2026, "dous mil i bint'i seis"),
    (1999, "mil nuobecientos i nobenta i nuobe"),
    # Ferreira, numarales: «mil duzientos i trinta i trés»
    (1233, "mil duzientos i trinta i trés"),
    # TigreGotico/numtag#930: a numtag without that fix writes 'mil duzientos' and
    # 'uitocientos', so these two rows follow the installed numtag
    pytest.param(1200, "mil i duzientos", marks=pytest.mark.xfail(
        strict=False, reason="numtag#930; Ferreira, numarales: "
        "«mil i duzientos»")),
    pytest.param(1892, "mil uitecientos i nobenta i dous",
                 marks=pytest.mark.xfail(
                     strict=False, reason="numtag#930; Ferreira, numarales: "
                     "«uitecientos / uito cientos»")),
])
def test_years(year, expected):
    assert spoken_year("mwl", year) == expected


@pytest.mark.parametrize("args,options,expected", [
    # Froles Mirandesas: «a las seis i meia de la tarde»
    ((18, 30), dict(clock="12h"), "seis i meia"),
    # Froles Mirandesas: «a las nuobe i meia de la nuite»
    ((21, 30), dict(clock="12h"), "nuobe i meia"),
    # Froles Mirandesas: «a las nuobe de la manhana», «a meidie i binte»
    ((9, 0), {}, "nuobe"),
    ((12, 20), {}, "meidie i binte"),
    ((12, 20), dict(clock="12h", style="phrase"), "meidie i binte"),
    # Ferreira, the article: «era meidie», «nun era meia nuite»
    ((12, 0), {}, "meidie"),
    ((0, 0), {}, "meia nuite"),
    ((0, 0), dict(clock="12h", style="phrase"), "meia nuite"),
    # Ferreira, the article: «la ua», «las cinco», «las dieç»;
    # Convenção 1999: «1 - Un, Ũa»
    ((1, 0), {}, "ũa"),
    ((17, 0), dict(clock="12h"), "cinco"),
    ((10, 0), dict(clock="12h", style="phrase"), "dieç"),
    # Ferreira, the article: «Son las dues menos un quarto»
    ((13, 45), dict(clock="12h", style="phrase"), "dues menos un quarto"),
    ((1, 45), dict(clock="12h", style="phrase"), "dues menos un quarto"),
    ((11, 20), {}, "onze i binte"),
])
def test_times(args, options, expected):
    assert spoken_time("mwl", *args, **options) == expected


@pytest.mark.parametrize("args,options,expected", [
    # Froles Mirandesas: «a las seis i meia de la tarde»
    ((18, 30), dict(clock="12h", standalone=True), "las seis i meia"),
    # Froles Mirandesas: «a las nuobe i meia de la nuite»
    ((21, 30), dict(clock="12h", standalone=True), "las nuobe i meia"),
    # Ferreira, the article: «l reloijo yá dou la ua»;
    # Convenção 1999: «1 - Un, Ũa»
    ((13, 0), dict(clock="12h", standalone=True), "la ũa"),
    ((1, 0), dict(standalone=True), "la ũa"),
    # Froles Mirandesas: «a las nuobe de la manhana»
    ((9, 0), dict(standalone=True), "las nuobe"),
    # Ferreira, the article: «quando dir las dieç»
    ((10, 0), dict(clock="12h", style="phrase", standalone=True), "las dieç"),
    # Ferreira, the article: «Son las dues menos un quarto»
    ((13, 45), dict(clock="12h", style="phrase", standalone=True),
     "las dues menos un quarto"),
    # Ferreira, the article: «nun s'usa l artigo culas spressones meidie
    # i meia nuite»; Froles Mirandesas: «a meidie i binte»
    ((12, 0), dict(standalone=True), "meidie"),
    ((12, 20), dict(standalone=True), "meidie i binte"),
    ((12, 0), dict(clock="12h", style="phrase", standalone=True), "meidie"),
    ((0, 0), dict(standalone=True), "meia nuite"),
    ((0, 0), dict(clock="12h", style="phrase", standalone=True), "meia nuite"),
])
def test_standalone_times(args, options, expected):
    assert spoken_time("mwl", *args, **options) == expected


@pytest.mark.parametrize("args,options", [
    ((13, 30), {}),
    ((23, 0), {}),
    ((0, 20), {}),
    ((0, 30), dict(clock="12h", style="phrase")),
    ((9, 15), {}),
    ((9, 15), dict(clock="12h", style="phrase")),
    ((9, 45), {}),
    ((11, 45), dict(clock="12h", style="phrase")),
    ((12, 45), dict(clock="12h", style="phrase")),
    ((18, 30), dict(clock="12h", period=True)),
    ((9, 30), dict(style="units")),
])
def test_unsourced_times_are_refused(args, options):
    with pytest.raises(UnsupportedForm):
        spoken_time("mwl", *args, **options)
