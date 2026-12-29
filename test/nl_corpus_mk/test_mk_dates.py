"""The date line, the months and weekdays, the seasons, and ranges.

The date runs day, month, year -- little-endian, and written in digits it is
period-separated with the abbreviation "г." trailing the year, which is what
CLDR states for every one of its date formats.  Month names are borrowed Latin
and take no ending; weekday names are Slavic.
"""
import pytest

from ._corpus import ANCHOR, day, nomatch, parse, remainder, span, start_end

MONTHS = ["јануари", "февруари", "март", "април", "мај", "јуни", "јули",
          "август", "септември", "октомври", "ноември", "декември"]


@pytest.mark.parametrize("n,name", list(enumerate(MONTHS, 1)))
def test_every_month_name(n, name):
    s = span(f"5 {name} 2028")
    assert (s.start.year, s.start.month, s.start.day) == (2028, n, 5)


@pytest.mark.parametrize("n,name", list(enumerate(
    ["јан", "фев", "мар", "апр", "мај", "јун", "јул", "авг", "сеп", "окт",
     "ное", "дек"], 1)))
def test_every_month_abbreviation(n, name):
    s = span(f"5 {name} 2028")
    assert (s.start.year, s.start.month, s.start.day) == (2028, n, 5)


@pytest.mark.parametrize("text,expect", [
    ("5 јуни 2027", (2027, 6, 5)),
    ("5 јуни", (2027, 6, 5)),
    ("1 јануари 2030", (2030, 1, 1)),
    ("25 декември 2020", (2020, 12, 25)),
    ("15 август 2027", (2027, 8, 15)),
    ("29 февруари 2028", (2028, 2, 29)),
])
def test_the_date_runs_day_month_year(text, expect):
    assert start_end(text) == day(*expect)


@pytest.mark.parametrize("text,expect", [
    ("5.6.2027", (2027, 6, 5)),
    ("05.06.2027", (2027, 6, 5)),
    ("25.12.2020", (2020, 12, 25)),
])
def test_the_numeric_date_is_little_endian(text, expect):
    assert start_end(text) == day(*expect)


def test_the_month_is_never_read_first():
    # 5.6 is the fifth of June; a month-first reading would answer the sixth
    # of May, which is a date this locale must never return for that string.
    assert start_end("5.6.2027") == day(2027, 6, 5)


@pytest.mark.parametrize("text,year", [
    ("2027 г", 2027), ("1918 г", 1918), ("2027", 2027), ("1918", 1918),
])
def test_the_year_with_and_without_its_abbreviation(text, year):
    s = span(text)
    assert (s.start.year, s.start.month, s.start.day) == (year, 1, 1)


@pytest.mark.parametrize("text,y,m", [
    ("јуни 2027", 2027, 6), ("декември 2027", 2027, 12),
    ("јануари 2030", 2030, 1),
])
def test_a_bare_month_and_year(text, y, m):
    s = span(text)
    assert (s.start.year, s.start.month, s.start.day) == (y, m, 1)


WEEKDAYS = ["понеделник", "вторник", "среда", "четврток", "петок", "сабота",
            "недела"]


@pytest.mark.parametrize("n,name", list(enumerate(WEEKDAYS)))
def test_every_weekday_name(n, name):
    # The anchor is a Wednesday; следен picks each weekday's next occurrence.
    s = span(f"следниот {name}") if name in ("понеделник", "вторник",
                                             "четврток", "петок") \
        else span(f"следната {name}")
    assert s.start.weekday() == n


@pytest.mark.parametrize("text,expect", [
    ("од 5 јуни до 8 јуни", ((2027, 6, 5), (2027, 6, 9))),
    ("меѓу 5 јуни и 8 јуни", ((2027, 6, 5), (2027, 6, 9))),
    ("од понеделник до петок", ((2027, 5, 17), (2027, 5, 22))),
])
def test_a_closed_range(text, expect):
    assert start_end(text) == (day(*expect[0])[0], day(*expect[1])[0])


def test_until_opens_the_range_at_the_anchor():
    s = span("до 8 јуни")
    assert (s.start.year, s.start.month, s.start.day) == (2027, 5, 12)
    assert (s.end.year, s.end.month, s.end.day) == (2027, 6, 9)


@pytest.mark.parametrize("text,months", [
    ("пролет", (3, 6)), ("лето", (6, 9)), ("есен", (9, 12)),
])
def test_the_seasons(text, months):
    s = span(text)
    assert (s.start.month, s.end.month) == months


def test_winter_crosses_the_year():
    s = span("зима")
    assert (s.start.year, s.start.month) == (2027, 12)
    assert (s.end.year, s.end.month) == (2028, 3)


@pytest.mark.parametrize("text,expect", [
    ("викенд", ((2027, 5, 15), (2027, 5, 17))),
    ("овој викенд", ((2027, 5, 15), (2027, 5, 17))),
    ("следниот викенд", ((2027, 5, 22), (2027, 5, 24))),
])
def test_the_weekend(text, expect):
    assert start_end(text) == (day(*expect[0])[0], day(*expect[1])[0])


# -- a day said as an ordinal -----------------------------------------------
# Tatoeba 4088183 "Курсот по германски почнува на петти октомври." and 4291263
# "Сакам да ги научам сите зборови на списоков пред први јули."

@pytest.mark.parametrize("text,expect", [
    ("петти октомври", day(2027, 10, 5)), ("први јули", day(2027, 7, 1)),
    ("трети јуни", day(2027, 6, 3)), ("дваесет и први мај", day(2027, 5, 21)),
    ("на петти мај 2020", day(2020, 5, 5)),
])
def test_an_ordinal_before_a_month_is_the_day(text, expect):
    assert start_end(text) == expect


# -- a year in words --------------------------------------------------------
# "година" is the singular.  A count of years takes the plural "години", but a
# number that ends in one takes the singular: "дваесет и една година".

@pytest.mark.parametrize("text,expect", [
    ("5 мај две илјади дваесет и пет година", day(2025, 5, 5)),
    ("5 мај две илјади година", day(2000, 5, 5)),
    ("1 јануари две илјади г.", day(2000, 1, 1)),
    ("5 мај две илјади дваесет и една година", day(2021, 5, 5)),
    ("деветти мај илјада деветстотини четириесет и петта година", day(1945, 5, 9)),
])
def test_a_year_in_words_before_the_year_word(text, expect):
    assert start_end(text) == expect


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2432")
@pytest.mark.parametrize("text,year", [
    ("во 2020 година", 2020), ("во две илјади година", 2000),
    ("во илјада деветстотини деведесет и пет година", 1995),
    ("две илјади дваесет и една година", 2021),
])
def test_a_year_in_words_alone(text, year):
    assert start_end(text) == (day(year, 1, 1)[0], day(year + 1, 1, 1)[0])


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2432")
@pytest.mark.parametrize("text", [
    "во мај 1995 година", "во мај илјада деветстотини деведесет и петта година",
])
def test_a_month_before_a_year_in_words(text):
    got = parse(text)
    assert got is not None
    assert start_end(text) == (day(1995, 5, 1)[0], day(1995, 6, 1)[0])


@pytest.mark.parametrize("text,year", [
    # the year the span starts in: 2027 less the count
    ("пред една година", 2026), ("пред дваесет и една година", 2006),
    ("пред сто и една година", 1926), ("пред илјада и една година", 1026),
    ("пред две илјади години", 27),
])
def test_a_count_of_years_is_no_year(text, year):
    s = span(text).start
    assert (s.year, s.month, s.day) == (year, 5, 12)


@pytest.mark.parametrize("text", [
    "една година", "дваесет и една година", "сто и една година",
    "илјада и една година", "по една година", "две илјади години",
])
def test_a_bare_length_of_years_is_no_date(text):
    nomatch(text)


@pytest.mark.parametrize("text,lo,hi", [
    ("втората половина на 2027", (2027, 7, 1), (2028, 1, 1)),
    ("првата половина од 2027", (2027, 1, 1), (2027, 7, 1)),
    ("во втората половина на јуни 2026", (2026, 6, 16), (2026, 7, 1)),
    ("во првата половина на минатата година", (2026, 1, 1), (2026, 7, 1)),
])
def test_the_half_of_a_period(text, lo, hi):
    assert start_end(text) == (day(*lo)[0], day(*hi)[0])
