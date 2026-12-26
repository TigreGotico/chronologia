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
    ("tr", "milattan önce 44 yıl"),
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
    ("el", "σαράντα τέσσερα προ Χριστού"),
    ("fi", "neljäkymmentäneljä ennen Kristuksen syntymää"),
    ("hu", "Krisztus előtt negyvennégy"),
    ("et", "nelikümmend neli enne Kristust"),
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
    ("sl", "štiriinštirideset pred Kristusom"),
    ("bg", "четиресет и четвърта година преди Христа"),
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
    ("es", "César murió en el año 44 antes de Cristo.",
     "César murió"),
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


@pytest.mark.parametrize("lang,text,left", [
    ("es", "los años 40 antes de Cristo", ""),
    ("es", "en los años 40 a. C.", ""),
    ("es", "en los años cuarenta a. C.", ""),
    ("es", "en los años 40 antes de Cristo", ""),
    ("es", "en años 40 a.C.", ""),
    ("pt", "nos anos 40 a.C.", ""),
    ("pt", "em anos 40 a.C.", ""),
    ("pt", "nos anos 40 antes de Cristo", ""),
    ("gl", "en anos 40 a.C.", ""),
    ("gl", "nos anos 40 antes de Cristo", ""),
    ("ca", "en els anys 40 aC", ""),
    ("ca", "en els anys 40 abans de Crist", ""),
    ("nl", "in de jaren 40 v.Chr.", ""),
    ("nl", "in de jaren 40 voor Christus", ""),
    ("it", "gli anni 40 a.C.", ""),
    ("it", "negli anni 40 avanti Cristo", "negli"),
    ("fr", "les années 40 av. J.-C.", ""),
    ("fr", "dans les années 40 avant Jésus-Christ", ""),
])
def test_the_plural_year_word_names_a_decade(lang, text, left):
    # the BC years 49 to 40
    assert read(text, lang) == (
        (AstroDate(-48, 1, 1), AstroDate(-38, 1, 1)), left)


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
    ("tr", "MÖ III. yüzyıl"),
    ("az", "eramızdan əvvəl III əsr"),
    ("hu", "Krisztus előtt 3. század"),
    ("uk", "3 століття до н. е."),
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


@pytest.mark.parametrize("lang,text", [
    ("es", "entre 100 y 44 antes de Cristo"),
    ("es", "entre el año 100 y el año 44 antes de Cristo"),
    ("ru", "с 100 по 44 год до нашей эры"),
    ("ru", "с 100 года по 44 год до н. э."),
    ("ru", "с 100 года до н. э. по 44 год до н. э."),
    ("uk", "з 100 року по 44 рік до н. е."),
    ("es", "desde el año 100 hasta el año 44 a. C."),
    ("es", "del año 100 a. C. al año 44 a. C."),
    ("pt", "desde o ano 100 até o ano 44 a.C."),
    ("gl", "desde o ano 100 ata o ano 44 a.C."),
])
def test_a_range_of_bc_years(lang, text):
    assert read(text, lang) == (
        (AstroDate(-99, 1, 1), AstroDate(-42, 1, 1)), "")


@pytest.mark.parametrize("text,first,last,left", [
    # the Nth century BC runs from 1 - 100 N to 1 - 100 (N - 1)
    ("between the 5th and 3rd centuries BC", -499, -199, ""),
    ("from the 6th to the 4th centuries BC", -599, -299, ""),
    ("from the 3rd to the 1st millennia BC", -2999, 1, ""),
    ("the 5th and 4th centuries BC", -399, -299, "the 5th and"),
])
def test_an_ordinal_before_a_plural_century(text, first, last, left):
    assert read(text, "en") == (
        (AstroDate(first, 1, 1), AstroDate(last, 1, 1)), left)


@pytest.mark.parametrize("lang,text", [
    ("ru", "с 27 года до н. э. по 14 год н. э."),
    ("ru", "с III по I век до н. э."),
    ("ru", "со 100 года по 44 год до н. э."),
    ("uk", "з 27 року до н. е. по 14 рік н. е."),
    ("nl", "sinds het jaar 100 tot het jaar 44 v.Chr."),
])
def test_a_closed_range_never_runs_to_the_anchor(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is None or found.span.end != AstroDate.from_datetime(ANCHOR)


@pytest.mark.parametrize("lang,text,start,left", [
    ("en", "since 44 before Christ", -43, ""),
    ("en", "since 2019 through thick and thin", 2019,
     "through thick and thin"),
    ("en", "since 2019 until I left", 2019, "until I left"),
    ("en", "since 2015 until 3 of them left", 2015, "until 3 of them left"),
])
def test_an_open_range_stays_open(lang, text, start, left):
    assert read(text, lang) == (
        (AstroDate(start, 1, 1), AstroDate.from_datetime(ANCHOR)), left)


def _year(number):
    return AstroDate(number, 1, 1), AstroDate(number + 1, 1, 1)


@pytest.mark.parametrize("lang,text,year,left", [
    ("en", "In 2019, before Christ Church Cathedral reopened, we visited "
           "Dublin", 2019,
     "before Christ Church Cathedral reopened, we visited Dublin"),
    ("en", "Construction began in 1922, before Christ the Redeemer was "
           "finished", 1922,
     "Construction began before Christ the Redeemer was finished"),
    ("en", "He was ordained in 1998 before Christ Church closed", 1998,
     "He was ordained before Christ Church closed"),
    ("en", "in 1931 before Christ the Redeemer opened", 1931,
     "before Christ the Redeemer opened"),
    ("es", "En 1926, antes de Cristo Rey, la fiesta no existía", 1926,
     "antes de Cristo Rey, la fiesta no existía"),
    ("es", "en 1931 antes de Cristo Redentor", 1931,
     "antes de Cristo Redentor"),
    ("pt", "em 1931 antes de Cristo Redentor ser inaugurado", 1931,
     "antes de Cristo Redentor ser inaugurado"),
    ("fr", "En 1922, avant l'ère commune", 1922, "avant l'ère commune"),
    ("it", "Nel 1922, avanti era volgare", 1922, "avanti era volgare"),
    ("ca", "el 1931 abans de Crist Rei", 1931, "abans de Crist Rei"),
    ("gl", "en 1931 antes de Cristo Rei", 1931, "antes de Cristo Rei"),
])
def test_a_name_that_starts_with_christ_is_no_era(lang, text, year, left):
    assert read(text, lang) == (_year(year), left)


@pytest.mark.parametrize("lang,text,hour,left", [
    ("en", "meet me at 5 before Christ Church", 17,
     "meet me before Christ Church"),
    ("en", "call me at 5 before Christ comes home", 17,
     "call me before Christ comes home"),
    ("es", "nos vemos a las 5 antes de Cristo Rey", 17,
     "nos vemos antes de Cristo Rey"),
    ("es", "a las 3 antes de Cristo", 15, "antes de Cristo"),
    ("pt", "vemo-nos às 5 antes de Cristo Rei", 17,
     "vemo-nos antes de Cristo Rei"),
])
def test_a_clock_hour_is_no_year(lang, text, hour, left):
    # the next 5 o'clock after noon is 17:00
    found = extract_timespan(text, lang, ANCHOR)
    assert found.span.start_datetime == datetime(2026, 12, 31, hour)
    assert found.remainder == left


def test_a_day_before_a_name_that_starts_with_christ():
    assert read("on June 5 before Christ Church opens", "en") == (
        (AstroDate(2027, 6, 5), AstroDate(2027, 6, 6)),
        "before Christ Church opens")


def test_a_new_sentence_after_the_era_name():
    assert read("in 44 before Christ. Rome mourned", "en") == (
        YEAR_44_BC, "Rome mourned")


def test_capitals_throughout_show_no_name():
    assert read("IN 44 BEFORE CHRIST ROME WEPT", "en") == (
        YEAR_44_BC, "ROME WEPT")


@pytest.mark.xfail(strict=True, reason="chronologia#2023")
def test_a_clause_about_christ_is_no_era():
    assert read("we have until 2030 before Christ returns", "en")[0] == (
        _year(2030))


@pytest.mark.xfail(strict=True, reason="chronologia#2023")
@pytest.mark.parametrize("lang,text", [
    ("en", "page 44 before Christ appears"),
    ("en", "There were 12 before Christ chose them"),
    ("es", "eran 12 antes de Cristo"),
    ("tr", "İsa'dan önce 12 kişi"),
    ("tr", "İsa'dan önce 3 ay"),
    ("hu", "Krisztus előtt 12 ember"),
])
def test_a_count_beside_the_era_name_is_no_year(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.xfail(strict=True, reason="chronologia#2042")
def test_a_range_from_bc_to_ad():
    assert read("с 27 года до н. э. по 14 год н. э.", "ru") == (
        (AstroDate(-26, 1, 1), AstroDate(15, 1, 1)), "")


@pytest.mark.xfail(strict=True, reason="chronologia#2038")
def test_a_weekday_of_a_month_of_this_year():
    # 1 May 2026 is a Friday, so the first Monday is 4 May
    assert read("перший понеділок травня в цьому році", "uk") == (
        (AstroDate(2026, 5, 4), AstroDate(2026, 5, 5)), "")


@pytest.mark.xfail(strict=True, reason="chronologia#2022")
def test_a_first_name_that_is_a_month():
    assert read("Julio César murió en el año 44 antes de Cristo", "es") == (
        YEAR_44_BC, "Julio César murió")


@pytest.mark.parametrize("lang,text,year,left", [
    ("eu", "K.a. 27an Mendebaldeko Erromatar Inperioa", -26,
     "Mendebaldeko Erromatar Inperioa"),
    ("eu", "K.a. 753 mendeku bat", -752, "mendeku bat"),
    ("hu", "Kr. e. 44 százados", -43, "százados"),
    ("tr", "MÖ 44 yüzyıllık", -43, "yüzyıllık"),
    ("hu", "Krisztus előtt 44 évvel", -43, "évvel"),
    ("eu", "Julio Zesar K.a. 44an hil zen", -43, "Julio Zesar hil zen"),
    ("eu", "K.a. 323an hil zen Alexandro Handia", -322,
     "hil zen Alexandro Handia"),
    ("et", "eKr 44 sajandivahetus", -43, "sajandivahetus"),
    ("fi", "eKr. 44 vuosisatainen", -43, "vuosisatainen"),
])
def test_a_word_that_only_starts_like_a_century(lang, text, year, left):
    assert read(text, lang) == (_year(year), left)


def test_two_days_before_christmas():
    assert read("two days before Christmas", "en") == (
        (AstroDate(2027, 12, 23), AstroDate(2027, 12, 24)), "")


@pytest.mark.parametrize("lang,text", [
    ("en", "44 days before"),
    ("en", "3 centuries before Christ"),
    ("en", "3 centuries BC"),
    ("en", "2 millennia before Christ"),
    ("tr", "İsa'dan önce 3 gün"),
    ("tr", "milattan önce 3 hafta"),
    ("hu", "Krisztus előtt 3 nappal"),
    ("hu", "Krisztus előtt 3 órával"),
    ("eu", "Kristo aurretik 3 egun"),
    ("az", "eramızdan əvvəl 3 gün"),
    ("es", "2 siglos antes de Cristo"),
    ("uk", "три століття до нашої ери"),
    ("tr", "milattan önce 3 yüzyıl"),
    ("az", "eramızdan əvvəl 3 əsr"),
    # the century in a case form that is not read must not give the year 3
    ("tr", "milattan önce 3. yüzyılda"),
    ("tr", "MÖ 3. yüzyılda"),
    ("hu", "Krisztus előtt 3. században"),
    ("eu", "Kristo aurretik 3. mendean"),
    ("az", "eramızdan əvvəl 18-ci əsrdə"),
    ("en", "two days before Christ Church"),
    ("en", "44 before Christ's birth"),
    ("en", "He scored 44. Before Christ came on, the game was dull"),
    ("es", "antes de Cristina"),
    ("es", "44 antes de Cristina"),
    ("es", "antes de 44"),
    ("ru", "до нашей встречи"),
    ("uk", "до нашої зустрічі"),
])
def test_no_era(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None
