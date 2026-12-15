"""Every public entry point accepts any spelling of a language tag.

Gold values come from the calendar (4 March 2026), not from the code under test.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate, DateSpan
from chronologia.civil_holidays import CivilHoliday
from chronologia.dayparts import lookup
from chronologia.extract import extract_duration, extract_timespans
from chronologia.langtag import resolve_tag
from chronologia.spoken import UnsupportedForm, spoken_date, spoken_year, writes

ANCHOR = datetime(2026, 1, 15, 12)
MARCH_4 = (2026, 3, 4)
APRIL_3 = (2026, 4, 3)


def day(text, tag):
    start = extract_timespan(text, tag, anchor=ANCHOR).span.start
    return (start.year, start.month, start.day)


# (tags, one native sentence for 4 March 2026)
NATIVE = [
    (("en", "en-US", "en_us", "EN-us", "en-Latn-US", "en_Latn_US"),
     "March 4, 2026"),
    (("pt", "pt-BR", "pt-PT", "pt_PT", "PT-pt", "pt_BR", "pt-Latn-BR"),
     "4 de março de 2026"),
    (("gl-ES", "gl_es", "GL"), "4 de marzo de 2026"),
    (("ca-ES-valencia", "ca", "ca_ES"), "4 de març de 2026"),
    (("zh-Hant-TW", "zh", "zh-CN", "cmn", "zh_Hant_TW"), "2026年3月4日"),
    (("he", "iw", "he-IL"), "4 במרץ 2026"),
    (("nb", "nb-NO", "NB_no", "no", "no-NO"), "4. mars 2026"),
    (("fil", "tl", "fil-PH"), "Marso 4, 2026"),
    (("id", "in", "id-ID"), "4 Maret 2026"),
]


@pytest.mark.parametrize("tags,text", NATIVE, ids=[t[0][0] for t in NATIVE])
def test_every_spelling_reads_the_same_date(tags, text):
    assert [day(text, tag) for tag in tags] == [MARCH_4] * len(tags)


@pytest.mark.parametrize("tag", ["en", "en-US", "en_us", "EN-us", "en-Latn-US",
                                 "en_Latn_US"])
def test_us_spellings_read_numeric_dates_month_first(tag):
    assert day("03/04/2026", tag) == MARCH_4


@pytest.mark.parametrize("tag", ["en-GB", "en_GB", "EN-gb", "en-Latn-GB",
                                 "en_Latn_GB", "en-gb"])
def test_gb_spellings_read_numeric_dates_day_first(tag):
    assert day("03/04/2026", tag) == APRIL_3


@pytest.mark.parametrize("tag,expected", [
    ("pt-BR", "pt-br"), ("pt_BR", "pt-br"), ("PT-br", "pt-br"),
    ("pt-Latn-BR", "pt-br"), ("pt_PT", "pt-pt"), ("en-Latn-GB", "en-gb"),
    ("zh-Hant-TW", "zh-tw"), ("ca-ES-valencia", "ca-es"), ("iw", "he"),
    ("tl", "fil"), ("in", "id"), ("cmn", "zh"), ("no_NO", "nb-no"), ("en", "en"),
    ("EN", "en"),
])
def test_resolve_tag(tag, expected):
    assert resolve_tag(tag) == expected


def test_region_tables_still_see_the_region():
    # pt-BR counts the short scale, pt-PT the long one
    text = "há dois biliões de anos"
    br = extract_timespan(text, "pt_BR", anchor=ANCHOR).span.start.year
    pt = extract_timespan(text, "PT-pt", anchor=ANCHOR).span.start.year
    assert br == extract_timespan(text, "pt-BR", anchor=ANCHOR).span.start.year
    assert pt == extract_timespan(text, "pt-PT", anchor=ANCHOR).span.start.year
    assert br != pt


def test_unshipped_language_is_still_refused():
    with pytest.raises(NotImplementedError):
        extract_timespan("tomorrow", "xx", anchor=ANCHOR)
    with pytest.raises(NotImplementedError):
        extract_timespan("tomorrow", "xx-YY", anchor=ANCHOR)


def test_other_extractors_take_the_same_spellings():
    assert extract_duration("two hours", "EN_us").duration == \
        extract_duration("two hours", "en").duration
    assert [m.text for m in extract_timespans("on March 4, 2026", "en_Latn_US",
                                              anchor=ANCHOR)] == \
        [m.text for m in extract_timespans("on March 4, 2026", "en",
                                           anchor=ANCHOR)]
    assert extract_duration("duas horas", "pt_PT") is not None


@pytest.mark.parametrize("tag", ["pt_PT", "PT-pt", "pt_BR", "pt-Latn-PT"])
def test_spoken_date_reads_any_spelling(tag):
    assert writes(tag)
    assert spoken_date(tag, day=4, month=3, year=2026) == \
        "quatro de março de dois mil e vinte e seis"


def test_spoken_region_is_kept():
    assert spoken_date("en_GB", day=4, month=3, year=2026) == \
        spoken_date("en-GB", day=4, month=3, year=2026)
    assert spoken_date("EN-gb", day=4, month=3, year=2026) != \
        spoken_date("en-US", day=4, month=3, year=2026)


def test_spoken_unshipped_language_is_refused():
    assert not writes("xx")
    with pytest.raises(UnsupportedForm):
        spoken_date("xx", day=4, month=3, year=2026)


def test_display_name_and_dayparts_take_the_same_spellings():
    d = AstroDate(2024, 1, 1)
    h = CivilHoliday("Carnaval", DateSpan(d, d, "exact"), "XX", None,
                     frozenset({"public"}), "exact",
                     translations={"en": "Carnival", "he": "קרנבל"})
    assert h.display_name("en_GB") == "Carnival"
    assert h.display_name("EN-Latn-GB") == "Carnival"
    assert h.display_name("iw") == "קרנבל"
    assert lookup("afternoon", "tl") == lookup("afternoon", "fil")
    assert lookup("afternoon", "fil_PH") == lookup("afternoon", "fil")


@pytest.mark.parametrize("tag", ["", "  ", "!!"])
def test_malformed_tag_is_unsupported_not_a_new_error(tag):
    with pytest.raises(NotImplementedError):
        extract_timespan("tomorrow", tag, anchor=ANCHOR)
    assert not writes(tag)


def test_a_dialect_does_not_borrow_its_parent_locale():
    assert resolve_tag("arz") == "arz"
    assert resolve_tag("arz", "spoken.json") == "arz"


@pytest.mark.parametrize("tag,text", [
    ("ar-arz", "4 مارس 2026"),
    ("zh-yue-HK", "2026年3月4日"),
    ("hy-arevmda", "4 մարտի 2026"),
    ("ms-zlm", "4 Mac 2026"),
])
def test_a_written_language_subtag_keeps_its_locale(tag, text):
    assert day(text, tag) == MARCH_4


@pytest.mark.parametrize("tag,expected", [
    ("en-GB-SoniaNeural", "en-gb"), ("es-MX-DaliaNeural", "es-mx"),
    ("fr-CH-x", "fr-ch"), ("pt-BR-x", "pt-br"), ("en_GB.UTF-8", "en-gb"),
])
def test_a_malformed_tail_keeps_the_region(tag, expected):
    assert resolve_tag(tag) == expected


def test_a_malformed_tail_keeps_the_regional_words():
    assert spoken_year("fr-CH-x", 1970) == spoken_year("fr-CH", 1970)
    assert spoken_date("es-MX-DaliaNeural", day=1, month=3) == \
        spoken_date("es-MX", day=1, month=3)


def test_a_macrolanguage_locale_serves_only_its_default_member():
    # mwr is a macrolanguage; its default member is rwr (Marwari of India)
    assert resolve_tag("rwr") == "mwr"
    assert resolve_tag("dhd") == "dhd"


def test_no_writes_bokmal():
    assert spoken_date("no", day=4, month=3, year=2026) == \
        spoken_date("nb", day=4, month=3, year=2026)
