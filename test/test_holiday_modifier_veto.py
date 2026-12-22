"""A holiday name reads as a date only with a time cue next to it.

"the christmas spirit" and "chanson de noël" name no date; "for christmas",
"pour noël" and "am Ostersonntag" do.  A year scope in the same sentence
selects that year's holiday ("quest'anno a natale").

The anchor is Tuesday 2017-06-27.  Christmas 2017 (25 December) and New
Year's Eve 2017 are still ahead of it.  Western Easter 2018 is 1 April, by
the anonymous Gregorian computus below, which does not call the engine.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def gregorian_easter(year):
    """Anonymous Gregorian algorithm (Meeus, Astronomical Algorithms, ch. 8)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


EASTER = gregorian_easter(2018)
CHRISTMAS = date(2017, 12, 25)


def day(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    if got is None:
        return None
    s = got.span.start
    return date(s.year, s.month, s.day)


def test_computus_oracle():
    assert EASTER == date(2018, 4, 1)


@pytest.mark.parametrize("lang,text", [
    ("en", "My grandmother loves the Christmas spirit in her old kitchen."),
    ("fr", "Elle chante une chanson de Noël avec sa grand-mère au salon."),
    ("pt", "Os ovos de Páscoa da avó são os melhores do mundo inteiro."),
    ("it", "Mia nonna dice che lo spirito del Natale si sente nei biscotti."),
])
def test_holiday_modifier_names_no_date(lang, text):
    assert day(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("en", "We will visit grandma for Christmas with the whole family.",
     CHRISTMAS),
    ("fr", "Pour Noël nous irons chez ma grand-mère à la montagne.",
     CHRISTMAS),
    ("nl", "Met Pasen gaan we met de hele familie naar oma.", EASTER),
    ("de", "Zu Weihnachten fahren wir mit der ganzen Familie heim.",
     CHRISTMAS),
    ("de", "Am Ostersonntag suchen wir im Garten bunte Eier.", EASTER),
])
def test_holiday_with_a_time_cue_is_a_date(lang, text, want):
    assert day(text, lang) == want


@pytest.mark.parametrize("lang,text,want", [
    ("it", "Quest'anno a Natale andiamo tutti dalla nonna.", CHRISTMAS),
    ("pt", "Este ano, para a passagem de ano, queremos alugar uma casa.",
     date(2017, 12, 31)),
])
def test_year_scope_selects_the_holiday(lang, text, want):
    assert day(text, lang) == want


def test_consoada_is_christmas_eve():
    assert day("Na próxima Consoada vamos todos jantar a casa da avó.",
               "pt") == date(2017, 12, 24)


@pytest.mark.parametrize("lang,text", [
    ("sk", "Na budúcu Veľkonočnú nedeľu chceme ísť s rodinou na omšu."),
    ("cs", "Na Velikonoční neděli pojedeme s celou rodinou k babičce."),
    ("eu", "Datorren Pazko Igandean familia osoa amonaren etxean bilduko gara."),
    ("sl", "Na velikonočno nedeljo gremo z bratom k teti na Dolenjsko."),
    ("id", "Kami sekeluarga akan ke gereja pada Minggu Paskah nanti."),
    ("ms", "Kami sekeluarga akan ke gereja pada Ahad Paskah nanti."),
])
def test_inflected_easter_sunday_is_easter_not_a_sunday(lang, text):
    assert day(text, lang) == EASTER


def test_hindi_christmas_after_a_postposition_is_a_date():
    assert day("इस बार क्रिसमस पर हम दादी के घर जाएँगे।", "hi") == CHRISTMAS


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="TigreGotico/chronologia#1487: no ast Easter row")
def test_easter_sunday_without_data_is_a_sunday():
    assert day("Pal Domingu de Pascua tengo pensao xuntar la familia.",
               "ast") in (EASTER, None)


@pytest.mark.parametrize("lang,text", [
    ("fr", "Chaque fois que j'entends une chanson de Noël à la radio, je souris."),
    ("fr", "Chez ma grand-mère, la bûche de Noël au chocolat a le goût de l'enfance."),
    ("fr", "Les œufs de Pâques en chocolat avaient un goût de noisette grillée."),
    ("pt-PT", "A minha avó jura que as rabanadas ficam melhores com o espírito do Natal no coração."),
    ("pt-PT", "Sempre que oiço canções de Natal no rádio, lembro-me da minha avó."),
    ("pt-BR", "O cheiro de rabanada traz o espírito do Natal para dentro de casa."),
    ("it", "Mia nonna canta le canzoni di Natale alla radio con mio fratello."),
    ("nl", "De geur van de kerstboom in de kamer doet me aan oma denken."),
])
def test_holiday_after_of_names_no_date_despite_a_later_cue(lang, text):
    assert day(text, lang) is None


@pytest.mark.parametrize("lang,text,want", [
    ("fr", "À Noël nous irons chez ma grand-mère à la montagne.", CHRISTMAS),
    ("fr", "Le jour de Noël nous mangeons chez mamie.", CHRISTMAS),
    ("fr", "Le matin de Noël les enfants ouvrent les cadeaux.", CHRISTMAS),
    ("pt-PT", "No Natal vamos todos a casa da avó.", CHRISTMAS),
    ("pt-PT", "Antes do Natal vamos a casa da avó.", CHRISTMAS),
    ("pt-PT", "Três dias depois do Natal volto ao trabalho.", date(2017, 12, 28)),
    ("pt-BR", "No Natal a família toda se reúne na casa da vovó.", CHRISTMAS),
    ("it", "A Natale andiamo tutti dalla nonna.", CHRISTMAS),
    ("it", "Il giorno di Natale andiamo dalla nonna.", CHRISTMAS),
    ("nl", "Met Kerst gaan we naar oma.", CHRISTMAS),
])
def test_holiday_with_a_cue_still_reads(lang, text, want):
    assert day(text, lang) == want


NEW_YEAR = date(2018, 1, 1)


@pytest.mark.parametrize("lang,text,want", [
    ("fr", "Nous irons à la messe de Noël à minuit avec mamie.", CHRISTMAS),
    ("fr", "Le dîner de Noël à 20 heures chez mamie.", CHRISTMAS),
    ("fr", "Le souper de Noël à la maison sera simple.", CHRISTMAS),
    ("fr", "Le déjeuner de Noël au restaurant est réservé.", CHRISTMAS),
    ("fr", "Le concert de Noël à l'église commence tôt.", CHRISTMAS),
    ("fr", "Le feu d'artifice du Nouvel An à minuit sur la plage.", NEW_YEAR),
    ("fr", "Le plongeon du Nouvel An à Ostende attire du monde.", NEW_YEAR),
    ("pt-PT", "Vamos todos à missa do Natal na igreja da aldeia.", CHRISTMAS),
    ("pt-PT", "O jantar de Natal na casa da avó é sagrado.", CHRISTMAS),
    ("pt-PT", "O almoço de Natal no restaurante já está marcado.", CHRISTMAS),
    ("pt-PT", "A ceia de Natal às 21h na casa da avó.", CHRISTMAS),
    ("pt-PT", "O fogo de artifício do Ano Novo na praia é lindo.", NEW_YEAR),
    ("es", "La cena de Nochebuena a las 9 en casa de la abuela.",
     date(2017, 12, 24)),
    ("it", "Il pranzo di Natale alle 13 dalla nonna.", CHRISTMAS),
    ("bg", "Ще ходим при баба на Коледа.", CHRISTMAS),
    # Orthodox Easter 2018 is 8 April (Julian computus)
    ("bg", "На Великден боядисваме яйца с децата.", date(2018, 4, 8)),
    ("ru", "Мы поедем к бабушке в Новый год.", NEW_YEAR),
    ("sv", "Vi åker till mormor på julafton.", date(2017, 12, 24)),
])
def test_event_or_date_preposition_keeps_the_holiday(lang, text, want):
    assert day(text, lang) == want
