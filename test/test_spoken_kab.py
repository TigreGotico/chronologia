"""The spoken form of a Kabyle date, clock time and year.

text2spoken has no Kabyle date, time or year row, so every expected value is
worked out by hand from the sources in chronologia/locale/kab/spoken.json: the
answers of the native speaker athmanemokraoui (clock answers 3 to 14), the
Tatoeba clock sentences, Dallet 1982 and CLDR kab.
"""
import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date, spoken_time,
                                spoken_year, writes)


@pytest.mark.parametrize("tag", ["kab", "kab-DZ", "kab-DZ-x-bgayet"])
def test_writes(tag):
    assert writes(tag)


@pytest.mark.parametrize("tag", ["kab-MA", "kab-FR", "zgh"])
def test_an_unlisted_region_reads_the_language(tag):
    # A region tag falls back to the language; a language with no data does not.
    assert writes(tag) is ("-" in tag)


@pytest.mark.parametrize("hour,expected", [
    (1, "lweḥda"), (2, "ssaɛtin"), (3, "tlata"), (4, "ṛṛebɛa"),
    (5, "lxemsa"), (6, "ssetta"), (7, "ssebɛa"), (8, "ttmanya"),
    (9, "ttesɛa"), (10, "lɛecṛa"), (11, "leḥdac"), (12, "ttnac")])
def test_hour_names(hour, expected):
    assert spoken_time("kab", hour, 0, clock="12h", style="phrase") \
        == expected
    assert spoken_time("kab", hour, 0, clock="12h") == expected


@pytest.mark.parametrize("clock,expected", [
    ((10, 15), "lɛecṛa u ṛbeɛ"),
    ((1, 30), "lweḥda d wezgen"),
    ((7, 45), "ttmanya ɣir ṛṛbeɛ"),
    ((9, 55), "lɛecṛa ɣir xemsa"),
    ((7, 50), "ttmanya ɣir ɛecṛa"),
    ((9, 40), "lɛecṛa ɣir ɛecrin"),
    ((9, 20), "ttesɛa u ɛecrin n ddqayeq"),
    ((5, 50), "ssetta ɣir ɛecṛa"),
    ((9, 15), "ttesɛa u ṛbeɛ"),
    ((9, 30), "ttesɛa d wezgen"),
    ((12, 15), "ttnac u ṛbeɛ"),
    ((11, 45), "ttnac ɣir ṛṛbeɛ"),
    ((0, 30), "ttnac d wezgen"),
    ((8, 7), "ttmanya u sebɛa n ddqayeq"),
    ((8, 20), "ttmanya u ɛecrin n ddqayeq"),
    ((8, 25), "ttmanya u xemsa u ɛecrin n ddqayeq"),
    ((8, 1), "ttmanya u yiwet n ddqayeq"),
    ((8, 2), "ttmanya u snat n ddqayeq"),
    ((8, 57), "ttmanya u sebɛa u xemsin n ddqayeq"),
])
def test_phrase(clock, expected):
    assert spoken_time("kab", *clock, clock="12h", style="phrase") == expected


@pytest.mark.parametrize("clock,expected", [
    ((10, 0), "lɛecṛa n tṣebḥit"),
    ((14, 30), "ssaɛtin d wezgen n tmeddit"),
    ((17, 45), "ssetta ɣir ṛṛbeɛ n tmeddit"),
    ((12, 0), "ttnac n uzal"),
    ((0, 0), "ttnac n yiḍ"),
    ((12, 15), "ttnac u ṛbeɛ n tmeddit"),
    ((0, 15), "ttnac u ṛbeɛ n tṣebḥit"),
    ((11, 59), "leḥdac u tesɛa u xemsin n ddqayeq n tṣebḥit"),
])
def test_phrase_with_period(clock, expected):
    assert spoken_time("kab", *clock, clock="12h", style="phrase",
                       period=True) == expected


@pytest.mark.parametrize("clock,options,expected", [
    ((10, 0), dict(clock="12h"), "lɛecṛa"),
    ((15, 7), dict(clock="12h"), "tlata u sebɛa n ddqayeq"),
    ((10, 20), {}, "lɛecṛa u ɛecrin n ddqayeq"),
    ((10, 0), dict(clock="12h", period=True), "lɛecṛa n tṣebḥit"),
    ((12, 0), dict(clock="12h", period=True), "ttnac n uzal"),
])
def test_digits(clock, options, expected):
    assert spoken_time("kab", *clock, **options) == expected


@pytest.mark.parametrize("fields,expected", [
    (dict(day=12, month=11), "tnac nunembeṛ"),
    (dict(day=8, month=1, year=2026), "tmanya yennayer alfin u setta u ɛecrin"),
    (dict(day=20, month=12, year=1999),
     "ɛecrin duǧembeṛ alef u tesɛ-mya u tesɛa u tesɛin"),
    (dict(day=1, month=5), "yiwen mayyu"),
    (dict(day=3, month=2, year=2000, weekday=3),
     "lexmis tlata fuṛar alfin"),
    (dict(month=3), "meɣres"),
    (dict(month=8), "ɣuct"),
    (dict(weekday=0), "letnayen"),
    (dict(weekday=1), "ttlata"),
    (dict(weekday=2), "laṛebɛa"),
    (dict(weekday=3), "lexmis"),
    (dict(weekday=4), "lǧemɛa"),
    (dict(weekday=5), "ssebt"),
    (dict(weekday=6), "lḥedd"),
    (dict(day=7), "sebɛa"),
])
def test_dates(fields, expected):
    assert spoken_date("kab", **fields) == expected


def test_months():
    assert [spoken_date("kab", month=m) for m in range(1, 13)] == [
        "yennayer", "fuṛar", "meɣres", "yebrir", "mayyu", "yunyu", "yulyu",
        "ɣuct", "ctembeṛ", "tubeṛ", "nunembeṛ", "duǧembeṛ"]


@pytest.mark.parametrize("year,expected", [
    (2026, "alfin u setta u ɛecrin"), (2000, "alfin"), (1, "yiwen"),
    (1999, "alef u tesɛ-mya u tesɛa u tesɛin")])
def test_years(year, expected):
    assert spoken_year("kab", year) == expected


def test_regions_read_the_same():
    assert spoken_time("kab-DZ", 7, 45, clock="12h", style="phrase") \
        == "ttmanya ɣir ṛṛbeɛ"
    assert spoken_date("kab-DZ", day=8, month=1) == "tmanya yennayer"


@pytest.mark.parametrize("call", [
    lambda: spoken_time("kab", 14, 30, style="units"),
    lambda: spoken_time("kab", 14, 30, 5),
    lambda: spoken_time("kab", 14, 30, style="phrase"),
    lambda: spoken_time("kab", 14, 30, case="genitive"),
    lambda: spoken_year("kab", 2024, ordinal=True),
    lambda: spoken_year("kab", 2024, case="genitive"),
    lambda: spoken_date("kab", day=1, month=5, case="genitive"),
    lambda: spoken_date("kab", day=1, month=5, declension="strong"),
])
def test_unsupported(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("fields", [
    dict(day=31, month=4), dict(day=29, month=2, year=2023), {}])
def test_impossible_dates(fields):
    with pytest.raises(ValueError):
        spoken_date("kab", **fields)


@pytest.mark.parametrize("text,expected", [
    ("ttnac u xemsa n ddqayeq n tmeddit", (12, 5)),
    ("ttesɛa u ɛecrin n ddqayeq n tṣebḥit", (9, 20)),
    ("ɣef lxemsa u xemsin n ddqayeq", (17, 50)),
])
def test_the_reader_takes_the_minute_noun(text, expected):
    # The last text is the kab.wikipedia line (Tafsut n Yimaziɣen, revision
    # 116328); with no day period the reader takes the next 5:50 after the anchor
    # 13:04, which is 17:50.
    from datetime import datetime
    from chronologia import extract_timespan
    result = extract_timespan(text, "kab", datetime(2017, 6, 27, 13, 4))
    assert (result.span.start_datetime.hour,
            result.span.start_datetime.minute) == expected
    assert result.remainder == ""
