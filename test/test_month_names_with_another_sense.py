"""Month names whose frequent sense is another word: ro "mai" (more), da "Maj"
and "August" (first names), uk "лютий" (fierce), bg "май" (probably), oc "mai"
(more).  Short forms that are a function word: ro "noi" (we), ca "mai" (never),
hr "svi" (all), sq "nën" (under).

Both readers need a time cue beside such a word.  A short form needs a date or
another month.  The anchor is 1 June 2026, so the next May is May 2027, the next
August is August 2026 and the next February is February 2027.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)


def month(year, n):
    return datetime(year, n, 1), datetime(year + n // 12, n % 12 + 1, 1)


MAY, AUGUST, FEBRUARY = month(2027, 5), month(2026, 8), month(2027, 2)
TOMORROW = datetime(2026, 6, 2), datetime(2026, 6, 3)


def _spans(lang, text, hour):
    """The span of extract_timespan in a list, and those of extract_timespans."""
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return ([(got.span.start_datetime, got.span.end_datetime)
             for got in ([one] if one else [])],
            [(m.span.start_datetime, m.span.end_datetime)
             for m in extract_timespans(text, lang, anchor)])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("ro", "nu mai avem nimic"),
    ("ro", "Vecinul meu mai are o bicicletă."),
    ("ro", "mai târziu"),
    ("ro", "mai mult sau mai puțin"),
    ("ro", "cel mai bun"),
    ("ro", "cea mai bună tavă de plăcintă"),
    ("ro", "a mai rămas o felie"),
    ("ro", "n-o mai auzisem"),
    ("ro", "nu-l mai văd"),
    ("ro", "nu le mai citise"),
    ("ro", "grădina e mai frumoasă"),
    ("da", "Maj har malet hele køkkenet grønt."),
    ("da", "Min nabo August har bygget et fuglehus."),
    ("ro", "spre mai bine"),
    ("ro", "prin mai multe sate"),
    ("ro", "atenție: mai avem doi pași"),
    ("da", "husk: Maj har fødselsdag"),
    ("da", "ferien er slut, August kommer hjem"),
    ("da", "det handler omkring August"),
    ("uk", "увага: лютий пес"),
    ("uk", "лютий мороз"),
    ("uk", "Лютий вітер з моря зірвав сіті."),
    ("uk", "Він глянув на мене лютим поглядом."),
])
def test_the_other_word_is_no_month(lang, text, hour):
    assert _spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("ro", "nu mai vin mâine"),
    ("ro", "cea mai bună zi e mâine"),
    ("da", "Maj og Peter kommer i morgen"),
    ("uk", "лютий пес прийде завтра"),
])
def test_the_date_beside_it_stays(lang, text, hour):
    assert _spans(lang, text, hour) == ([TOMORROW], [TOMORROW])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("ro", "în mai avem concediu", MAY),
    ("ro", "luna mai", MAY),
    ("ro", "mai viitor", MAY),
    ("ro", "mai 2027", MAY),
    ("ro", "3 mai", (datetime(2027, 5, 3), datetime(2027, 5, 4))),
    ("da", "i maj", MAY),
    ("da", "næste maj", MAY),
    ("da", "hele maj", MAY),
    ("da", "maj måned", MAY),
    ("da", "maj 2027", MAY),
    ("da", "den 5. maj", (datetime(2027, 5, 5), datetime(2027, 5, 6))),
    ("da", "i august", AUGUST),
    ("da", "inden august", AUGUST),
    ("da", "omkring maj", MAY),
    ("da", "cirka august", AUGUST),
    ("da", "senest maj", MAY),
    ("da", "SENEST MAJ", MAY),
    ("da", "tidligt maj", MAY),
    ("da", "sent august", AUGUST),
    ("da", "medio maj", MAY),
    ("da", "primo august", AUGUST),
    ("da", "ultimo maj", MAY),
    ("da", "start maj", MAY),
    ("da", "slut august", AUGUST),
    ("da", "frist: maj", MAY),
    ("ro", "livrare: mai", MAY),
    ("uk", "термін: лютий", FEBRUARY),
    ("uk", "термін: лютий, потім відпустка", FEBRUARY),
    ("uk", "весь лютий", FEBRUARY),
    ("uk", "увесь лютий", FEBRUARY),
    ("uk", "цілий лютий", FEBRUARY),
    ("uk", "у лютому", FEBRUARY),
    ("uk", "місяць лютий", FEBRUARY),
    ("uk", "наступний лютий", FEBRUARY),
    ("uk", "лютий 2027", FEBRUARY),
    ("uk", "лютий був холодним", FEBRUARY),
    ("uk", "5 лютого", (datetime(2027, 2, 5), datetime(2027, 2, 6))),
    ("ro", "din mai până în august", (month(2026, 5)[0], AUGUST[1])),
    ("da", "maj til august", (month(2026, 5)[0], AUGUST[1])),
    ("uk", "лютий - березень", (FEBRUARY[0], month(2027, 3)[1])),
])
def test_the_month_with_a_cue_stays(lang, text, expected, hour):
    assert _spans(lang, text, hour) == ([expected], [expected])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,first,second", [
    ("ro", "aprilie sau mai", month(2027, 4), MAY),
    ("ro", "mai sau iunie", MAY, month(2026, 6)),
    ("ro", "mai și iulie", MAY, month(2026, 7)),
    ("da", "maj eller juni", MAY, month(2026, 6)),
    ("da", "april eller maj", month(2027, 4), MAY),
    ("da", "august eller september", AUGUST, month(2026, 9)),
    ("uk", "січень або лютий", month(2027, 1), FEBRUARY),
    ("uk", "лютий або березень", FEBRUARY, month(2027, 3)),
    ("uk", "лютий і березень", FEBRUARY, month(2027, 3)),
])
def test_a_month_beside_a_month_stays(lang, text, first, second, hour):
    assert _spans(lang, text, hour) == ([first], [first, second])


def test_three_months():
    assert _spans("ro", "aprilie, mai și iunie", 9)[1] \
        == [month(2027, 4), MAY, month(2026, 6)]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", ["es ist August", "kommenden August",
                                  "August war heiß"])
def test_german_august_alone_is_a_mention(text, hour):
    assert _spans("de", text, hour)[1] == [AUGUST]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("bg", "май съм забравил ключовете"),
    ("bg", "Ключовете май останаха на масата"),
    ("bg", "той май е болен"),
    ("bg", "15-годишният май е болен"),
    ("da", "min 5-årige Maj"),
    ("uk", "надворі 20-градусний лютий мороз"),
    ("ro", "top 10-uri mai bune"),
    ("oc", "las frutas mai rojas"),
    ("oc", "es mai longa e mai penosa"),
    ("oc", "un pauc mai"),
    ("ca", "no tornarà mai"),
    ("ca", "ningú no ha aconseguit mai el trofeu"),
    ("ca", "mai més"),
    ("ro", "noi suntem gata"),
    ("ro", "noi mai avem timp"),
    ("ro", "haine noi"),
    ("ro", "la noi"),
    ("ro", "cu noi"),
    ("ro", "până la noi"),
    ("ro", "unul din noi"),
    ("ro", "înainte de noi"),
    ("hr", "molim da svi budu spremni"),
    ("hr", "to je za svi narod"),
    ("hr", "svi osim petka"),
    ("sq", "nën stivën e druve"),
    ("sq", "nga nën shtrati"),
    ("sq", "15 gradë nën zero"),
])
def test_a_function_word_is_no_month(lang, text, hour):
    assert _spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("bg", "той май ще дойде утре"),
    ("ca", "més que mai demà"),
    ("ro", "noi plecăm mâine"),
    ("ro", "vino la noi mâine"),
    ("hr", "svi dolaze sutra"),
    ("sq", "flinte nën shtrat nesër"),
])
def test_the_date_beside_a_function_word_stays(lang, text, hour):
    assert _spans(lang, text, hour) == ([TOMORROW], [TOMORROW])


NOVEMBER = month(2026, 11)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("bg", "през май ще пътуваме", MAY),
    ("bg", "15 май", (datetime(2027, 5, 15), datetime(2027, 5, 16))),
    ("bg", "май 2027", MAY),
    ("bg", "месец май", MAY),
    ("bg", "следващия май", MAY),
    ("bg", "целия май", MAY),
    ("bg", "около май", MAY),
    ("bg", "към май", MAY),
    ("bg", "май", MAY),
    ("bg", "идния май", MAY),
    ("bg", "другия май", MAY),
    ("bg", "24-ти май", MAY),
    ("bg", "на 1-ви май", (datetime(2027, 5, 1), datetime(2027, 5, 2))),
    ("bg", "от май до юли", (month(2026, 5)[0], month(2026, 7)[1])),
    ("oc", "en mai", MAY),
    ("oc", "vèrs mai", MAY),
    ("oc", "après mai", MAY),
    ("oc", "15 mai", (datetime(2027, 5, 15), datetime(2027, 5, 16))),
    ("oc", "mai 2027", MAY),
    ("ca", "al maig", MAY),
    ("ca", "15 mai", (datetime(2027, 5, 15), datetime(2027, 5, 16))),
    ("ca", "mai 2027", MAY),
    ("ro", "15 noi", (datetime(2026, 11, 15), datetime(2026, 11, 16))),
    ("ro", "noi 2026", NOVEMBER),
    ("ro", "noi", NOVEMBER),
    ("ro", "în noiembrie", NOVEMBER),
    ("ro", "oct - noi", (datetime(2026, 10, 1), NOVEMBER[1])),
    ("ro", "mai - noi", (datetime(2026, 5, 1), NOVEMBER[1])),
    ("ro", "Program mai - noi", (datetime(2026, 5, 1), NOVEMBER[1])),
    ("ro", "mai - noi 2027", (MAY[0], datetime(2027, 12, 1))),
    ("hr", "15. svi", (datetime(2027, 5, 15), datetime(2027, 5, 16))),
    ("hr", "svi 2027", MAY),
    ("hr", "u svibnju", MAY),
    ("sq", "15 nën", (datetime(2026, 11, 15), datetime(2026, 11, 16))),
    ("sq", "nën 2026", NOVEMBER),
    ("sq", "në nëntor", NOVEMBER),
    ("sq", "tet - nën", (datetime(2026, 10, 1), NOVEMBER[1])),
])
def test_the_month_of_a_function_word_stays(lang, text, expected, hour):
    assert _spans(lang, text, hour) == ([expected], [expected])


@pytest.mark.parametrize("lang,text", [("ro", "până la noi 2026"),
                                       ("ro", "până la 30 noi")])
def test_an_open_range_to_a_short_form_with_its_date(lang, text):
    assert _spans(lang, text, 9)[0] == [(datetime(2026, 6, 1, 9), NOVEMBER[1])]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,first,second", [
    ("bg", "април или май", month(2027, 4), MAY),
    ("bg", "май или юни", MAY, month(2026, 6)),
    ("bg", "май и юни", MAY, month(2026, 6)),
    ("oc", "mai o junh", MAY, month(2026, 6)),
    ("ca", "abr o mai", month(2027, 4), MAY),
    ("ro", "oct sau noi", month(2026, 10), NOVEMBER),
    ("ro", "mai-noi", MAY, NOVEMBER),
    ("ro", "mai/noi", MAY, NOVEMBER),
    ("hr", "svi ili lip", MAY, month(2026, 6)),
    ("sq", "tet ose nën", month(2026, 10), NOVEMBER),
])
def test_a_function_word_beside_a_month_is_the_month(lang, text, first, second,
                                                     hour):
    assert _spans(lang, text, hour) == ([first], [first, second])


def test_a_catalan_open_range_to_a_short_form_with_its_year():
    assert _spans("ca", "fins a mai de 2027", 9)[0] == [
        (datetime(2026, 6, 1, 9), MAY[1])]
    assert _spans("ca", "des de mai de 2025", 9)[0] == [
        (datetime(2025, 5, 1), datetime(2026, 6, 1, 9))]


@pytest.mark.parametrize("lang,text", [
    ("en", "until"), ("en", "since"), ("de", "bis"), ("ro", "până la"),
    ("ca", "fins a")])
def test_a_range_word_alone_is_no_range(lang, text):
    assert _spans(lang, text, 9) == ([], [])


def test_a_quarter_of_an_hour_behind_a_range_word():
    assert _spans("it", "fra un quarto d'ora", 9)[0][0][0] == datetime(2026, 6, 1, 9, 15)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", [
    "al 2-lea mai mare oraș din România",
    "orașul Cluj, al 2-lea mai mare din România",
    "al 2 lea mai mare oras",
    "al doilea mai mare oraș din România",
    "al 21-lea mai mare",
    "al 32-lea mai mare",
    "a 3-a mai bună echipă",
    "este a treia mai bună echipă",
    "a noua mai mare economie",
    "clasa a 2-a mai merge la mare",
    "primul mai bun",
    "prima mai bună opțiune",
    "cele 3 mai mari orașe",
    "toate cele trei mai mari orașe",
    "cei 2 mai mari frați",
    "primele 10 mai bune filme",
    "primii doi mai buni",
    "locuitorii celor 3 mai mari orașe",
    "lista primilor 3 mai buni elevi",
    "cifra de afaceri a primelor 10 mai mari firme",
    "ultimii 2 mai slabi elevi",
    "ultimele 3 mai mari orașe",
    "scorul ultimilor 2 mai slabi elevi",
    "valoarea ultimelor 3 mai mici firme",
    "acești 2 mai mari rivali",
    "aceste două mai mari probleme",
    "rolul acestor 2 mai mari orașe",
    "alți 3 mai buni jucători",
    "alte 2 mai mari orașe",
    "numele altor 2 mai mari orașe",
])
def test_a_romanian_rank_or_count_before_mai_is_no_day(text, hour):
    assert _spans("ro", text, hour) == ([], [])


MAY_2, MAY_3, MAY_5 = ((datetime(2027, 5, d), datetime(2027, 5, d + 1))
                       for d in (2, 3, 5))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,expected", [
    ("pe 5 mai vizităm al 2-lea mai mare oraș", MAY_5),
    ("al 2-lea mai mare oraș vizitat pe 5 mai", MAY_5),
    ("pe 5 mai vin cei 5 mai buni", MAY_5),
    ("cei 5 mai buni sunt aici pe 5 mai", MAY_5),
    ("mâine vizităm al 2-lea mai mare oraș", TOMORROW),
    ("al 2-lea mai mare oraș e aici mâine", TOMORROW),
    ("al 5-lea mai mare producător din lume în 2026",
     (datetime(2026, 1, 1), datetime(2027, 1, 1))),
    ("în 2026, primele 10 mai bune filme",
     (datetime(2026, 1, 1), datetime(2027, 1, 1))),
    ("al 3-lea mai popular nume în mai 2025", month(2025, 5)),
    ("în mai 2027 al 2-lea mai mare târg", MAY),
    ("cele 3 mai mari orașe din mai 2027", MAY),
])
def test_the_date_beside_a_romanian_rank_or_count_stays(text, expected, hour):
    assert _spans("ro", text, hour) == ([expected], [expected])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,expected", [
    ("cele 3 mai", MAY_3),
    ("am văzut cele 3 mai.", MAY_3),
    ("programul celor 3 mai 2027", MAY_3),
    ("programul primelor zile, 3 mai mergem", MAY_3),
    ("aceste zile, pe 3 mai mergem la mare", MAY_3),
    ("ultimele știri din 2 mai seara", (datetime(2027, 5, 2, 18), datetime(2027, 5, 2, 22))),
    ("cele 3 mai 2027", MAY_3),
    ("al 2-lea mai", MAY_2),
    ("al 2-lea mai 2027", MAY_2),
    ("al 2-lea 2 mai liber", MAY_2),
    ("al 2-lea meci e pe 3 mai", MAY_3),
    ("primele 2 mai, vineri", MAY_2),
    ("primele: 3 mai mergem la mare", MAY_3),
    ("cele - 3 mai mergem la mare", MAY_3),
    ("cele – trei mai mergem la mare", MAY_3),
    ("primele: trei mai mergem la mare", MAY_3),
    ("cele 5 zile, 5 mai mergem", MAY_5),
    ("primii pe 3 mai mergem", MAY_3),
    ("cele din 2 mai sunt bune", MAY_2),
    ("pe 2 mai mari probleme", MAY_2),
    ("a 2-a zi de mai", MAY_2),
])
def test_a_romanian_day_of_may_beside_a_rank_or_count_stays(text, expected,
                                                            hour):
    assert _spans("ro", text, hour) == ([expected], [expected])


@pytest.mark.xfail(strict=True, reason="chronologia#2424")
def test_prima_mai_before_another_word_is_the_first_of_may():
    assert _spans("ro", "pe prima mai mergem la mare", 9)[0] == [
        (datetime(2027, 5, 1), datetime(2027, 5, 2))]
