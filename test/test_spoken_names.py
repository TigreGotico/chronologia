"""Weekday, month and day names of the spoken writers.

Gold for weekdays and months: Unicode CLDR 47, cldr-json ca-gregorian
<lang>.json, ``days`` and ``months`` > ``format`` and ``stand-alone`` > wide
(Papers: Reference/Calendars/cldr47_ca_gregorian/<lang>.json). The tables
below are copied from those files, Monday first for weekdays. pt-BR uses the
pt names. The Catalan CLDR format months carry the preposition ("de gener",
"d'abril"), which the date joiner writes, so ca checks the stand-alone names
only. Gold for the day alone: the ordinal or cardinal of the language
("first", "premier", "primo"), written by hand.
"""
import datetime

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_day, spoken_month,
                                spoken_weekday)

WEEKDAYS = {
    'pt': ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo'],
    'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
    'es': ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'],
    'fr': ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'],
    'de': ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'],
    'it': ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica'],
    'nl': ['maandag', 'dinsdag', 'woensdag', 'donderdag', 'vrijdag', 'zaterdag', 'zondag'],
    'uk': ['понеділок', 'вівторок', 'середа', 'четвер', 'пʼятниця', 'субота', 'неділя'],
    'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'],
    'pl': ['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela'],
    'ca': ['dilluns', 'dimarts', 'dimecres', 'dijous', 'divendres', 'dissabte', 'diumenge'],
}
MONTHS_FORMAT = {
    'pt': ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'],
    'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    'es': ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'],
    'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
    'de': ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'],
    'it': ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'],
    'nl': ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december'],
    'uk': ['січня', 'лютого', 'березня', 'квітня', 'травня', 'червня', 'липня', 'серпня', 'вересня', 'жовтня', 'листопада', 'грудня'],
    'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
    'pl': ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia'],
}
MONTHS_STANDALONE = {
    'pt': ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'],
    'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    'es': ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'],
    'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
    'de': ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'],
    'it': ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'],
    'nl': ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december'],
    'uk': ['січень', 'лютий', 'березень', 'квітень', 'травень', 'червень', 'липень', 'серпень', 'вересень', 'жовтень', 'листопад', 'грудень'],
    'ru': ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'],
    'pl': ['styczeń', 'luty', 'marzec', 'kwiecień', 'maj', 'czerwiec', 'lipiec', 'sierpień', 'wrzesień', 'październik', 'listopad', 'grudzień'],
    'ca': ['gener', 'febrer', 'març', 'abril', 'maig', 'juny', 'juliol', 'agost', 'setembre', 'octubre', 'novembre', 'desembre'],
}

# day 1 and day 4 by the day reading of each language
DAYS = {
    "pt": ("primeiro", "quatro"), "pt-BR": ("primeiro", "quatro"),
    "en": ("first", "fourth"), "es": ("uno", "cuatro"),
    "fr": ("premier", "quatre"), "de": ("erste", "vierte"),
    "it": ("primo", "quattro"), "nl": ("één", "vier"),
    "uk": ("перше", "четверте"), "ru": ("первое", "четвёртое"),
    "pl": ("pierwszego", "czwartego"), "ca": ("un", "quatre"),
}
TAGS = list(DAYS)


def _lang(tag):
    return tag.split("-")[0]


@pytest.mark.parametrize("tag", TAGS)
@pytest.mark.parametrize("weekday", range(7))
def test_weekday_number(tag, weekday):
    assert spoken_weekday(tag, weekday) == WEEKDAYS[_lang(tag)][weekday]


@pytest.mark.parametrize("tag", TAGS)
def test_weekday_of_date(tag):
    friday = datetime.date(2024, 3, 15)
    assert spoken_weekday(tag, friday) == WEEKDAYS[_lang(tag)][4]
    stamp = datetime.datetime(2024, 3, 17, 8, 30)
    assert spoken_weekday(tag, stamp, standalone=True) \
        == WEEKDAYS[_lang(tag)][6]


@pytest.mark.parametrize("tag", TAGS)
@pytest.mark.parametrize("month", range(1, 13))
def test_month_standalone(tag, month):
    expected = MONTHS_STANDALONE[_lang(tag)][month - 1]
    assert spoken_month(tag, month, standalone=True) == expected


@pytest.mark.parametrize("tag", [t for t in TAGS if _lang(t) != "ca"])
@pytest.mark.parametrize("month", range(1, 13))
def test_month_format(tag, month):
    assert spoken_month(tag, month) == MONTHS_FORMAT[_lang(tag)][month - 1]


@pytest.mark.parametrize("tag", TAGS)
def test_day(tag):
    first, fourth = DAYS[tag]
    assert spoken_day(tag, 1) == first
    assert spoken_day(tag, 4) == fourth


def test_day_standalone_declension():
    assert spoken_day("de", 4, standalone=True) == "vierter"


@pytest.mark.parametrize("call", [
    lambda: spoken_weekday("zz", 0),
    lambda: spoken_month("zz", 1),
    lambda: spoken_day("zz", 1),
])
def test_unsupported_language(call):
    with pytest.raises(UnsupportedForm):
        call()


@pytest.mark.parametrize("call", [
    lambda: spoken_weekday("en", 7),
    lambda: spoken_weekday("en", -1),
    lambda: spoken_month("en", 0),
    lambda: spoken_month("en", 13),
    lambda: spoken_day("en", 0),
    lambda: spoken_day("en", 32),
])
def test_out_of_range(call):
    with pytest.raises(ValueError):
        call()
