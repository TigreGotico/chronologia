"""The spoken form of a Persian date, clock time, year and length of time.

The expected values are worked out by hand from Mace 2003 pp. 176-180, the
University of Texas page on the time and the CLDR 47 names that
chronologia/locale/fa/spoken.json cites.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_duration,
                                spoken_time, spoken_year, writes)

HOURS = ["صفر", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه",
         "ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده",
         "هفده", "هجده", "نوزده", "بیست", "بیست و یک", "بیست و دو",
         "بیست و سه"]
TWELVE = [HOURS[12], *HOURS[1:12]] * 2
PERIODS = ["نیمه‌شب"] + ["بامداد"] * 3 + ["صبح"] * 8 + ["بعدازظهر"] * 5 \
    + ["عصر"] * 2 + ["شب"] * 5


@pytest.mark.parametrize("tag", ["fa", "fa-IR"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("hour", range(24))
def test_digits_every_hour(hour):
    word = HOURS[hour]
    got = [spoken_time("fa", hour, m) for m in (0, 15, 30, 45, 5, 21, 59)]
    assert got == [word, f"{word} و پانزده دقیقه", f"{word} و سی دقیقه",
                   f"{word} و چهل و پنج دقیقه", f"{word} و پنج دقیقه",
                   f"{word} و بیست و یک دقیقه", f"{word} و پنجاه و نه دقیقه"]


@pytest.mark.parametrize("hour", range(24))
def test_phrase_every_hour(hour):
    word, following = TWELVE[hour], TWELVE[(hour + 1) % 24]
    got = [spoken_time("fa", hour, m, clock="12h", style="phrase")
           for m in (0, 15, 30, 45, 10, 40, 59)]
    assert got == [word, f"{word} و ربع", f"{word} و نیم",
                   f"یک ربع به {following}", f"{word} و ده دقیقه",
                   f"بیست دقیقه به {following}", f"یک دقیقه به {following}"]


@pytest.mark.parametrize("hour,minute,expected", [
    (3, 30, "سه و نیم"),
    (4, 15, "چهار و ربع"),
    (5, 10, "پنج و ده دقیقه"),
    (6, 12, "شش و دوازده دقیقه"),
    (6, 45, "یک ربع به هفت"),
    (7, 40, "بیست دقیقه به هشت"),
])
def test_phrase_of_mace(hour, minute, expected):
    """The examples of Mace 2003 p. 177, without the optional «ساعت»."""
    assert spoken_time("fa", hour, minute, clock="12h",
                       style="phrase") == expected


@pytest.mark.parametrize("hour", range(24))
def test_day_period(hour):
    assert spoken_time("fa", hour, 30, clock="12h", style="phrase",
                       period=True) == f"{TWELVE[hour]} و نیم {PERIODS[hour]}"


@pytest.mark.parametrize("hour,minute,style,expected", [
    (0, 0, "phrase", "نیمه‌شب"),
    (12, 0, "digits", "ظهر"),
    (16, 0, "digits", "چهار بعدازظهر"),
    (6, 0, "phrase", "شش صبح"),
    (20, 20, "digits", "هشت و بیست دقیقه شب"),
])
def test_day_period_forms(hour, minute, style, expected):
    assert spoken_time("fa", hour, minute, clock="12h", style=style,
                       period=True) == expected


@pytest.mark.parametrize("day,month,expected", [
    (1, 1, "اول ژانویه"), (2, 2, "دوم فوریه"), (3, 3, "سوم مارس"),
    (10, 4, "دهم آوریل"), (31, 5, "سی و یکم مه"), (21, 6, "بیست و یکم ژوئن"),
    (1, 7, "اول ژوئیه"), (2, 8, "دوم اوت"), (3, 9, "سوم سپتامبر"),
    (21, 10, "بیست و یکم اکتبر"), (30, 11, "سی‌ام نوامبر"),
    (31, 12, "سی و یکم دسامبر"),
])
def test_day_and_month(day, month, expected):
    assert spoken_date("fa", day=day, month=month) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=31, month=12, year=1999, weekday=4),
     "جمعه سی و یکم دسامبر هزار و نهصد و نود و نه"),
    # CLDR writes the ezafe of a month that ends in a vowel before the year
    (dict(day=1, month=1, year=2026), "اول ژانویهٔ دو هزار و بیست و شش"),
    (dict(month=5, year=2005), "مهٔ دو هزار و پنج"),
    (dict(month=2), "فوریه"),
    (dict(day=1), "اول"),
])
def test_date(fields, expected):
    assert spoken_date("fa", **fields) == expected


def test_weekdays():
    assert [spoken_date("fa", weekday=n) for n in range(7)] == [
        "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]


@pytest.mark.parametrize("year,expected", [
    (1984, "هزار و نهصد و هشتاد و چهار"), (2000, "دو هزار"),
    (2005, "دو هزار و پنج"), (2026, "دو هزار و بیست و شش"),
])
def test_year(year, expected):
    assert spoken_year("fa", year) == expected


def test_duration():
    assert spoken_duration("fa", 9 * 3600 + 23 * 60 + 4) \
        == "نه ساعت و بیست و سه دقیقه و چهار ثانیه"


def test_units_style_refused():
    with pytest.raises(UnsupportedForm):
        spoken_time("fa", 8, 30, style="units")
