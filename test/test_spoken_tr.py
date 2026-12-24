"""The spoken form of a Turkish date, clock time and year.

text2spoken has no tr.tsv, so there is no gold file. The expected values are
worked out by hand from the TDK pages, Yılmaz 2014 and the CLDR patterns that
chronologia/locale/tr/spoken.json cites.

The test marked xfail gives the 'geçe' and 'kala' forms of TDK, which need the
hour in the accusative or the dative.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["tr", "tr-TR"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("year,expected", [
    (2026, "iki bin yirmi altı"),
    (1999, "bin dokuz yüz doksan dokuz"),
    (1251, "bin iki yüz elli bir"),
    (2000, "iki bin"),
])
def test_year(year, expected):
    assert spoken_year("tr-TR", year) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(month=5), "Mayıs"),
    (dict(weekday=0), "Pazartesi"),
    (dict(day=1, month=5), "bir Mayıs"),
    (dict(day=29, month=10, year=1923), "yirmi dokuz Ekim bin dokuz yüz yirmi üç"),
    (dict(month=8, year=2026), "Ağustos iki bin yirmi altı"),
    (dict(day=4, month=12, year=2026, weekday=4),
     "dört Aralık iki bin yirmi altı Cuma"),
])
def test_date(fields, expected):
    assert spoken_date("tr", **fields) == expected


@pytest.mark.parametrize("hour,minute,clock,expected", [
    (12, 30, "24h", "on iki otuz"),
    (17, 30, "24h", "on yedi otuz"),
    (11, 0, "24h", "on bir"),
    (9, 45, "24h", "dokuz kırk beş"),
    (23, 59, "24h", "yirmi üç elli dokuz"),
    (17, 30, "12h", "beş otuz"),
])
def test_digits(hour, minute, clock, expected):
    assert spoken_time("tr", hour, minute, clock=clock) == expected


@pytest.mark.xfail(strict=True, reason="'geçe' and 'kala' need the hour in "
                   "the accusative ('dokuzu') or the dative ('yediye'). numtag "
                   "spells no case for tr (TigreGotico/numtag#617). The data "
                   "is a choice too: at these minutes the phrase table writes "
                   "the clock phrase of Yılmaz 2014, which has no case")
@pytest.mark.parametrize("hour,minute,expected", [
    (9, 5, "dokuzu beş geçe"),
    (6, 45, "yediye çeyrek kala"),
    (8, 15, "sekizi çeyrek geçe"),
    (1, 40, "ikiye yirmi kala"),
])
def test_phrase_from_tdk(hour, minute, expected):
    assert spoken_time("tr", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour,minute,period,expected", [
    # Yılmaz 2014 p. 215: 'Saat beş.', 'Saat beş buçuk[tur].',
    # 'Saat beş çeyrek[tir].', 'Saat beş sıfır beş[tir].'
    (5, 0, False, "beş"),
    (5, 30, False, "beş buçuk"),
    (5, 15, False, "beş çeyrek"),
    (5, 5, False, "beş sıfır beş"),
    # p. 221: 'Saat beş yirmi beşte', 'Saat dört kırk beşken'
    (17, 25, False, "beş yirmi beş"),
    (4, 45, False, "dört kırk beş"),
    # Babbel: '8:30 — sekiz buçuk'; Omniglot: 'Saat on iki buçuk',
    # 'Saat bir çeyrek'
    (8, 30, False, "sekiz buçuk"),
    (12, 30, False, "on iki buçuk"),
    (13, 15, False, "bir çeyrek"),
    # elon.io: 'sabah dokuz', 'akşam yedi'
    (9, 0, True, "sabah dokuz"),
    (19, 0, True, "akşam yedi"),
    (6, 30, True, "sabah altı buçuk"),
    (0, 0, True, "gece yarısı"),
    (12, 0, True, "öğle"),
])
def test_phrase(hour, minute, period, expected):
    assert spoken_time("tr", hour, minute, clock="12h", style="phrase",
                       period=period) == expected


@pytest.mark.parametrize("call", [
    lambda: spoken_time("tr", 8, 30, style="phrase"),
    lambda: spoken_time("tr", 8, 30, style="units"),
    lambda: spoken_time("tr", 8, 30, 15),
    lambda: spoken_time("tr", 8, 30, case="dative"),
    lambda: spoken_date("tr", day=1, month=5, case="genitive"),
    lambda: spoken_year("tr", 2026, ordinal=True),
])
def test_refused(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("hour,minute,expected", [
    (0, 0, "sıfır"),
    (0, 5, "sıfır sıfır beş"),
    (0, 30, "sıfır otuz"),
])
def test_hour_zero_on_the_24_hour_clock(hour, minute, expected):
    """No printed source: the pattern of the other hours, and the words that
    ovos-date-parser speaks after 'saat'."""
    assert spoken_time("tr", hour, minute) == expected


def test_midnight_on_the_12_hour_clock():
    assert spoken_time("tr", 0, 30, clock="12h") == "on iki otuz"


def test_day_period_on_the_24_hour_clock():
    with pytest.raises(ValueError):
        spoken_time("tr", 8, 30, period=True)


@pytest.mark.parametrize("hour,minute,clock,expected", [
    (9, 5, "24h", "dokuz sıfır beş"),
    (14, 7, "24h", "on dört sıfır yedi"),
    (17, 1, "24h", "on yedi sıfır bir"),
    (5, 9, "12h", "beş sıfır dokuz"),
])
def test_minutes_one_to_nine(hour, minute, clock, expected):
    """Balyemez 2008 p. 89: 'saat dokuz sıfır beş'."""
    assert spoken_time("tr", hour, minute, clock=clock) == expected


@pytest.mark.parametrize("hour,minute,expected", [
    (6, 30, "sabah altı otuz"),
    (11, 30, "öğleden önce on bir otuz"),
    (18, 30, "akşamüstü altı otuz"),
    (20, 0, "akşam sekiz"),
    (23, 15, "gece on bir on beş"),
    (0, 0, "gece yarısı"),
    (12, 0, "öğle"),
    (0, 30, "gece on iki otuz"),
    (12, 30, "öğleden sonra on iki otuz"),
    (3, 5, "gece üç sıfır beş"),
])
def test_day_period_precedes_the_time(hour, minute, expected):
    """CLDR tr availableFormats Bhm is 'B h:mm': the period comes first."""
    assert spoken_time("tr", hour, minute, clock="12h",
                       period=True) == expected
