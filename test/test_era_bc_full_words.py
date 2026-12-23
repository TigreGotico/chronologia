# -*- coding: utf-8 -*-
"""The BC era in full words ("44 before Christ", "44 antes de Cristo").

The era names are those of Unicode CLDR 47, ca-gregorian.json, and the other
forms whose sources stand in ``locale/<lang>/marker_bc.voc``.  There is no year
zero, so N BC is the astronomical year 1 - N: 44 BC is -43.
"""
from datetime import datetime

import pytest

from chronologia import AstroDate, extract_timespan

ANCHOR = datetime(2026, 12, 31, 12)
YEAR_44_BC = (AstroDate(-43, 1, 1), AstroDate(-42, 1, 1))


def read(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None, f"{lang}: {text!r} is not read"
    return (found.span.start, found.span.end), found.remainder


@pytest.mark.parametrize("lang,text", [
    ("en", "the year forty-four before Christ"),
    ("en", "forty-four before Christ"),
    ("en", "44 before Christ"),
    ("en", "in 44 before Christ"),
    ("en", "the year 44 before the common era"),
    ("es", "44 antes de Cristo"),
    ("es", "cuarenta y cuatro antes de Cristo"),
    ("es", "en el año 44 antes de Cristo"),
    ("es", "en el año 44 a. C."),
    ("es", "44 antes de nuestra era"),
    ("es", "44 antes de la era común"),
    ("pt", "44 antes de Cristo"),
    ("pt", "no ano quarenta e quatro antes de Cristo"),
    ("pt", "no ano 44 a.C."),
    ("pt", "44 antes da era comum"),
    ("ca", "44 abans de Crist"),
    ("ca", "l'any 44 abans de Crist"),
    ("ca", "44 abans de l'era cristiana"),
    ("ca", "44 abans de la nostra era"),
    ("gl", "44 antes de Cristo"),
    ("gl", "no ano 44 antes da nosa era"),
    ("eu", "Kristo aurretik 44"),
    ("eu", "Kristo aurretik 44 urtean"),
    ("eu", "gure aroaren aurretik 44"),
    ("id", "44 sebelum Masehi"),
    ("ms", "44 sebelum Masihi"),
    ("ms", "44 S.M."),
    ("ru", "44 год до нашей эры"),
    ("ru", "44 года до н. э."),
    ("uk", "44 року до нашої ери"),
    ("uk", "44 рік до н. е."),
    ("uk", "44 до нової ери"),
    ("tr", "milattan önce 44"),
    ("tr", "milattan önce 44 yılı"),
    ("tr", "İsa'dan önce 44"),
    ("an", "44 antes de Cristo"),
    ("mwl", "44 antes de Cristo"),
    ("ar", "44 قبل الحقبة الحالية"),
    ("ast", "44 enantes de la dómina común"),
    ("az", "eramızdan əvvəl 44"),
    ("az", "44 bizim eradan əvvəl"),
    ("da", "44 før vor tidsregning"),
    ("de", "im Jahr 44 vor unserer Zeitrechnung"),
    ("el", "44 προ Χριστού"),
    ("et", "44 enne meie ajaarvamist"),
    ("fa", "44 قبل از میلاد"),
    ("fi", "44 ennen ajanlaskun alkua"),
    ("fi", "44 ennen Kristuksen syntymää"),
    ("fr", "44 avant l'ère commune"),
    ("fr", "en l'an 44 avant Jésus-Christ"),
    ("fy", "44 foar gewoane jiertelling"),
    ("hu", "Krisztus előtt 44"),
    ("it", "44 avanti Era Volgare"),
    ("nb", "44 før vår tidsregning"),
    ("nn", "44 før vår tidsrekning"),
    ("nl", "in het jaar 44 voor onze jaartelling"),
    ("nl", "44 vóór gewone jaartelling"),
    ("ro", "44 înaintea erei noastre"),
    ("sl", "44 pred Kristusom"),
    ("sv", "44 före vår tideräkning"),
    ("vi", "44 trước Chúa Giáng Sinh"),
])
def test_44_bc(lang, text):
    assert read(text, lang) == (YEAR_44_BC, "")


@pytest.mark.parametrize("lang,text,left", [
    ("ru", "в 44 году до нашей эры", "в"),
    ("ru", "в сорок четвёртом году до нашей эры", "в"),
    ("uk", "у 44 році до нашої ери", "у"),
])
def test_44_bc_after_a_preposition(lang, text, left):
    assert read(text, lang) == (YEAR_44_BC, left)


@pytest.mark.parametrize("lang,text,left", [
    ("en", "Caesar died in the year forty-four before the common era.",
     "Caesar died"),
    ("es", "Julio César murió en el año 44 antes de Cristo.",
     "Julio César murió"),
    ("pt", "Júlio César morreu no ano quarenta e quatro antes de Cristo.",
     "Júlio César morreu"),
    ("ru", "Цезаря убили в сорок четвёртом году до нашей эры.",
     "Цезаря убили в"),
    ("uk", "Цезаря вбили 44 року до нашої ери.", "Цезаря вбили"),
])
def test_44_bc_in_a_sentence(lang, text, left):
    assert read(text, lang) == (YEAR_44_BC, left)


@pytest.mark.parametrize("lang,text", [
    ("es", "el año 40 a. C."), ("es", "el año 40 antes de Cristo"),
    ("pt", "o ano 40 a.C."), ("gl", "o ano 40 antes de Cristo"),
    ("ca", "l'any 40 aC"), ("nl", "het jaar 40 voor Christus"),
])
def test_the_singular_year_word_names_one_year(lang, text):
    assert read(text, lang) == ((AstroDate(-39, 1, 1), AstroDate(-38, 1, 1)),
                                "")


def test_the_plural_year_word_names_a_decade():
    # the BC years 49 to 40
    assert read("los años 40 antes de Cristo", "es") == (
        (AstroDate(-48, 1, 1), AstroDate(-38, 1, 1)), "")


@pytest.mark.parametrize("lang,text", [
    ("en", "the 3rd century before Christ"),
    ("es", "siglo III antes de Cristo"),
    ("es", "siglo III a. C."),
    ("pt", "século III antes de Cristo"),
    ("gl", "século III antes de Cristo"),
    ("ca", "segle III abans de Crist"),
    ("id", "abad ke-3 sebelum Masehi"),
    ("ru", "III век до нашей эры"),
    ("tr", "milattan önce 3. yüzyıl"),
    ("eu", "Kristo aurretik III. mendea"),
])
def test_the_third_century_bc(lang, text):
    # the BC years 300 to 201
    assert read(text, lang) == ((AstroDate(-299, 1, 1), AstroDate(-199, 1, 1)),
                                "")


@pytest.mark.parametrize("text", [
    "15 March 44 before Christ", "March 15th, 44 before Christ"])
def test_an_english_date_takes_the_full_words(text):
    assert read(text, "en") == ((AstroDate(-43, 3, 15), AstroDate(-43, 3, 16)),
                                "")


def test_a_range_of_bc_years():
    assert read("entre 100 y 44 antes de Cristo", "es") == (
        (AstroDate(-99, 1, 1), AstroDate(-42, 1, 1)), "")


def test_two_days_before_christmas():
    assert read("two days before Christmas", "en") == (
        (AstroDate(2027, 12, 23), AstroDate(2027, 12, 24)), "")


@pytest.mark.parametrize("lang,text", [
    ("en", "44 days before"),
    ("en", "3 centuries before Christ"),
    ("es", "2 siglos antes de Cristo"),
    # the century in a case form that is not read must not give the year 3
    ("tr", "milattan önce 3. yüzyılda"),
    ("tr", "MÖ 3. yüzyılda"),
    ("hu", "Krisztus előtt 3. században"),
    ("eu", "Kristo aurretik 3. mendean"),
    ("az", "eramızdan əvvəl 18-ci əsrdə"),
    ("en", "two days before Christ Church"),
    ("en", "44 before Christ's birth"),
    ("es", "antes de Cristina"),
    ("es", "44 antes de Cristina"),
    ("es", "antes de 44"),
    ("ru", "до нашей встречи"),
    ("uk", "до нашої зустрічі"),
])
def test_no_era(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None
