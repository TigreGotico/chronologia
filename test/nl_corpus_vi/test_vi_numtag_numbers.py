"""The spelled numbers of Vietnamese inside a date phrase.

numtag reads the numbers.  A date phrase holds the words that a number also
holds: "năm" is five and "year", "thứ hai" is Monday and "second", "ba" is
three and "father", and "ngày" and "tháng" count and also open a date.  Every
expected value is worked out by hand from the anchor, Tuesday 27 June 2017,
13:04.

Sources: Wikipedia, "Vietnamese numerals"; vtudien.com, "ba" ("Cha.": father)
and "tôi"; Vietnamese Wiktionary, "năm" and "thứ".
"""
import pytest

from ._corpus import parse, remainder, span, start


def first(text):
    s = start(text)
    return s.year, s.month, s.day


@pytest.mark.parametrize("text,date", [
    ("ngày ba mươi tháng tư năm một nghìn chín trăm bảy mươi lăm", (1975, 4, 30)),
    ("ngày hai tháng chín năm một nghìn chín trăm bốn mươi lăm", (1945, 9, 2)),
    ("ngày năm tháng năm năm hai nghìn không trăm hai mươi lăm", (2025, 5, 5)),
    ("ngày hai mươi mốt tháng mười hai năm hai nghìn không trăm mười chín", (2019, 12, 21)),
    ("tháng mười năm hai nghìn", (2000, 10, 1)),
    ("tháng năm năm hai nghìn không trăm hai mươi", (2020, 5, 1)),
    ("tháng ba năm hai nghìn không trăm mười", (2010, 3, 1)),
    ("năm một nghìn chín trăm bảy lăm", (1975, 1, 1)),
    ("năm hai nghìn không trăm linh năm", (2005, 1, 1)),
    ("năm hai ngàn không trăm lẻ một", (2001, 1, 1)),
])
def test_a_spelled_year_closes_the_date(text, date):
    assert first(text) == date
    assert remainder(text) == ""


@pytest.mark.parametrize("text,date", [
    ("năm năm trước", (2012, 6, 27)),
    ("mười năm trước", (2007, 6, 27)),
    ("mười lăm năm trước", (2002, 6, 27)),
    ("một trăm năm trước", (1917, 6, 27)),
    ("một nghìn năm trước", (1017, 6, 27)),
    ("năm ngày trước", (2017, 6, 22)),
    ("năm 2026", (2026, 1, 1)),
    ("thứ năm", (2017, 6, 29)),
    ("tháng năm", (2018, 5, 1)),
    ("tháng năm năm 2020", (2020, 5, 1)),
])
def test_nam_is_five_before_a_unit_and_the_year_elsewhere(text, date):
    assert first(text) == date


@pytest.mark.parametrize("text,centuries", [
    ("thế kỷ thứ hai", 2), ("thế kỷ thứ năm", 5), ("thế kỷ thứ mười chín", 19), ("thế kỷ hai mươi", 20),
])
def test_an_ordinal_after_the_century_word_is_no_weekday(text, centuries):
    s = span(text)
    assert (s.start.year, s.end.year) == ((centuries - 1) * 100, centuries * 100)
    assert remainder(text) == ""


def test_the_same_words_alone_name_the_weekday():
    assert first("thứ hai") == (2017, 7, 3)
    assert first("thứ hai ngày ba tháng bảy") == (2017, 7, 3)


@pytest.mark.parametrize("text,date,rest", [
    ("trả hai triệu ngày mai", (2017, 6, 28), "trả hai triệu"),
    ("trả hai triệu lúc ba giờ chiều", (2017, 6, 27), "trả hai triệu"),
    ("trả hai triệu thứ hai", (2017, 7, 3), "trả hai triệu"),
    ("lương tám triệu rưỡi tháng ba", (2018, 3, 1), "lương tám triệu rưỡi"),
    ("giá hai mươi nghìn hôm nay", (2017, 6, 27), "giá hai mươi nghìn"),
    ("hai mươi nghìn đồng ngày mai", (2017, 6, 28), "hai mươi nghìn đồng"),
    ("bán năm mươi nghìn tháng tư", (2018, 4, 1), "bán năm mươi nghìn"),
    ("có hai nghìn người ngày mai", (2017, 6, 28), "có hai nghìn người"),
])
def test_an_amount_beside_a_date_stays_in_the_remainder(text, date, rest):
    assert first(text) == date
    assert remainder(text) == rest


@pytest.mark.parametrize("text", ["một triệu năm trước", "sáu mươi sáu triệu năm trước", "một tỷ năm trước"])
def test_a_million_years_ago_is_not_last_year(text):
    assert parse(text) is None


@pytest.mark.parametrize("text,date,hour", [
    ("ba tôi về lúc ba giờ chiều", (2017, 6, 27), 15),
    ("ba em về lúc tám giờ tối", (2017, 6, 27), 20),
    ("ngày mai ba tôi đi làm lúc tám giờ sáng", (2017, 6, 28), 8),
])
def test_the_word_father_changes_no_clock_time(text, date, hour):
    assert first(text) == date
    assert start(text).hour == hour


@pytest.mark.parametrize("text,date", [
    ("ba em sinh ngày 5 tháng 3", (2018, 3, 5)),
    ("ba tôi sinh năm 1960", (1960, 1, 1)),
    ("ba ngày trước ba tôi về", (2017, 6, 24)),
])
def test_the_word_father_changes_no_date(text, date):
    assert first(text) == date


def test_not_is_no_number():
    assert first("tôi không đi ngày mai") == (2017, 6, 28)
    assert remainder("tôi không đi ngày mai") == "tôi không đi"
    assert parse("không") is None
