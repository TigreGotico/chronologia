"""``spoken_time(at=True)``: the text that says when something happens.

The expected texts are written by hand from the sources that the "at:" line of
each chronologia/locale/<lang>/spoken.json quotes.
"""
import glob
import json
import os
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.spoken import UnsupportedForm, spoken_time

_LOCALE = os.path.join(os.path.dirname(__file__), "..", "chronologia",
                       "locale")
ANCHOR = datetime(2026, 6, 1)
HALF_DAY = {"clock": "12h", "period": True}
SHORT = {"clock": "12h", "style": "phrase"}
PHRASE = {**SHORT, "period": True}


def _rules() -> dict:
    found = {}
    for path in glob.glob(os.path.join(_LOCALE, "*", "spoken.json")):
        with open(path, encoding="utf-8") as fh:
            found[os.path.basename(os.path.dirname(path))] = json.load(fh)
    return found


RULES = _rules()

# The 24-hour clock at 01:00, 09:00, 12:00, 00:00 and 18:30.
CLOCK = {
    "pt-PT": ["à uma hora", "às nove horas", "às doze horas",
              "às zero horas", "às dezoito e trinta"],
    "pt-BR": ["à uma hora", "às nove horas", "às doze horas",
              "à zero hora", "às dezoito e trinta"],
    "it": ["all'una", "alle nove", "alle dodici", "alle zero",
           "alle diciotto e trenta"],
    "es": ["a la una", "a las nueve horas", "a las doce horas",
           "a las cero horas", "a las dieciocho treinta"],
    "ca": ["a la una hora", "a les nou hores", "a les dotze hores",
           "a les zero hores", "a les divuit hores i trenta"],
    "gl": ["á unha", "ás nove horas", "ás doce horas", "ás cero horas",
           "ás dezaoito trinta"],
    "fr": ["à une heure", "à neuf heures", "à midi", "à minuit",
           "à dix-huit heures trente"],
    "de": ["um ein Uhr", "um neun Uhr", "um zwölf Uhr", "um null Uhr",
           "um achtzehn Uhr dreißig"],
    "nl": ["om één uur", "om negen uur", "om twaalf uur", "om nul uur",
           "om achttien uur dertig"],
    "en": ["at zero one hundred", "at zero nine hundred", "at twelve hundred",
           "at zero zero hundred", "at eighteen thirty"],
    "da": ["klokken et", "klokken ni", "klokken tolv", "klokken nul",
           "klokken atten tredive"],
    "nb": ["klokka ett", "klokka ni", "klokka tolv", "klokka null",
           "klokka atten tretti"],
    "nn": ["klokka eitt", "klokka ni", "klokka tolv", "klokka null",
           "klokka atten tretti"],
    "sv": ["klockan ett", "klockan nio", "klockan tolv", "klockan noll",
           "klockan arton trettio"],
    "fi": ["kello yksi", "kello yhdeksän", "kello kaksitoista", "kello nolla",
           "kello kahdeksantoista kolmekymmentä"],
    "cs": ["v jednu", "v devět", "ve dvanáct", None, "v osmnáct třicet"],
    "pl": ["o pierwszej", "o dziewiątej", "o dwunastej", "o zerowej",
           "o osiemnastej trzydzieści"],
    "ru": ["в один ноль-ноль", "в девять ноль-ноль",
           "в двенадцать ноль-ноль", "в ноль ноль-ноль",
           "в восемнадцать тридцать"],
    "hu": ["egy órakor", "kilenc órakor", "tizenkét órakor", "nulla órakor",
           "tizennyolc óra harminc perckor"],
    "eu": ["ordu batean", "bederatzietan", "hamabietan", "zero orduan",
           "hemezortziak eta hogeita hamarrean"],
    "fa": ["ساعت یک", "ساعت نه", "ساعت دوازده", "ساعت صفر",
           "ساعت هجده و سی دقیقه"],
    "kab": ["ɣef lweḥda", "ɣef ttesɛa", "ɣef ttnac", None, None],
}


def _at(tag, hour, minute=0, **options):
    try:
        return spoken_time(tag, hour, minute, at=True, **options)
    except UnsupportedForm:
        return None


@pytest.mark.parametrize("tag", CLOCK)
def test_the_24_hour_clock(tag):
    times = ((1, 0), (9, 0), (12, 0), (0, 0), (18, 30))
    expected = CLOCK[tag]
    if tag == "kab":  # the source shows the hours 1, 9 and 12
        times, expected = times[:3], expected[:3]
    assert [_at(tag, *time) for time in times] == expected


@pytest.mark.parametrize("tag,hour,minute,options,expected", [
    ("pt-PT", 12, 0, HALF_DAY, "ao meio-dia"),
    ("pt-PT", 0, 0, HALF_DAY, "à meia-noite"),
    ("pt-PT", 1, 0, PHRASE, "à uma da madrugada"),
    ("pt-PT", 12, 30, PHRASE, "ao meio-dia e meia"),
    ("it", 13, 0, HALF_DAY, "all'una del pomeriggio"),
    ("it", 12, 0, HALF_DAY, "a mezzogiorno"),
    ("it", 0, 30, PHRASE, "a mezzanotte e mezza"),
    ("it", 8, 0, HALF_DAY, "alle otto di mattina"),
    ("es", 13, 0, HALF_DAY, "a la una de la tarde"),
    ("es", 9, 0, HALF_DAY, "a las nueve de la mañana"),
    ("es-MX", 5, 45, PHRASE, "a un cuarto para las seis de la mañana"),
    ("es-MX", 5, 50, PHRASE, "a diez para las seis de la mañana"),
    ("ca", 14, 45, PHRASE, "a tres quarts de tres de la tarda"),
    ("ca", 14, 0, PHRASE, "a les dues del migdia"),
    ("gl", 1, 0, HALF_DAY, "á unha da madrugada"),
    ("gl", 10, 0, HALF_DAY, "ás dez da mañá"),
    ("fr", 0, 30, PHRASE, "à minuit et demi"),
    ("fr", 8, 45, PHRASE, "à neuf heures moins le quart du matin"),
    ("de", 0, 0, HALF_DAY, "um Mitternacht"),
    ("de", 19, 30, PHRASE, "um halb acht abends"),
    ("de", 3, 10, PHRASE, "um zehn nach drei nachts"),
    ("nl", 7, 15, PHRASE, "om kwart over zeven 's ochtends"),
    ("nl", 14, 30, PHRASE, "om halfdrie 's middags"),
    ("nl", 0, 0, HALF_DAY, "om middernacht"),
    ("en", 9, 30, PHRASE, "at half past nine in the morning"),
    ("en", 0, 0, HALF_DAY, "at midnight"),
    ("en", 12, 0, HALF_DAY, "at noon"),
    ("da", 7, 30, PHRASE, "klokken halv otte om morgenen"),
    ("da", 12, 0, HALF_DAY, "klokken tolv middag"),
    ("nb", 1, 15, PHRASE, "klokka kvart over ett på natten"),
    ("nb", 0, 0, HALF_DAY, "ved midnatt"),
    ("nn", 1, 15, PHRASE, "klokka kvart over eitt på natta"),
    ("nn", 0, 0, HALF_DAY, "ved midnatt"),
    ("sv", 7, 30, PHRASE, "klockan halv åtta på morgonen"),
    ("sv", 15, 15, PHRASE, "kvart över tre på eftermiddagen"),
    ("sv", 16, 45, PHRASE, "kvart i fem på eftermiddagen"),
    ("sv", 0, 0, HALF_DAY, "vid midnatt"),
    ("fi", 0, 0, HALF_DAY, "keskiyöllä"),
    ("fi", 12, 0, HALF_DAY, "keskipäivällä"),
    ("cs", 20, 15, {}, "ve dvacet patnáct"),
    ("cs", 1, 30, {}, "v jednu třicet"),
    ("cs", 21, 0, {}, "ve dvacet jedna"),
    ("cs", 21, 30, {}, "ve dvacet jedna třicet"),
    ("cs", 5, 1, {}, "v pět nula jedna"),
    ("cs", 4, 1, {}, "ve čtyři nula jedna"),
    ("cs", 1, 1, {}, "v jednu nula jedna"),
    ("cs", 8, 21, {}, "v osm dvacet jedna"),
    ("cs", 9, 21, PHRASE, "v devět dvacet jedna dopoledne"),
    ("cs", 17, 31, {}, "v sedmnáct třicet jedna"),
    ("cs", 20, 41, {}, "ve dvacet čtyřicet jedna"),
    ("cs", 21, 51, HALF_DAY, "v devět padesát jedna večer"),
    ("cs", 7, 15, PHRASE, "ve čtvrt na osm ráno"),
    ("cs", 7, 45, PHRASE, "ve tři čtvrtě na osm ráno"),
    ("cs", 9, 30, PHRASE, "v půl desáté dopoledne"),
    ("cs", 0, 15, SHORT, "ve čtvrt na jednu"),
    ("cs", 0, 45, SHORT, "ve tři čtvrtě na jednu"),
    ("cs", 12, 15, SHORT, "ve čtvrt na jednu"),
    ("cs", 12, 30, SHORT, "v půl jedné"),
    ("cs", 12, 45, SHORT, "ve tři čtvrtě na jednu"),
    ("cs", 12, 0, HALF_DAY, "v poledne"),
    ("cs", 0, 0, HALF_DAY, "o půlnoci"),
    ("pl", 15, 30, PHRASE, "o wpół do czwartej po południu"),
    ("pl", 8, 0, PHRASE, "o ósmej rano"),
    ("ru", 9, 0, PHRASE, "в девять утра"),
    ("ru", 1, 0, PHRASE, "в час ночи"),
    ("ru", 10, 15, PHRASE, "в четверть одиннадцатого утра"),
    ("ru", 20, 30, PHRASE, "в половине девятого вечера"),
    ("ru", 18, 50, PHRASE, "без десяти минут семь вечера"),
    ("ru", 0, 45, SHORT, "без четверти час"),
    ("ru", 12, 45, PHRASE, "без четверти час дня"),
    ("ru", 12, 55, SHORT, "без пяти минут час"),
    ("ru", 12, 58, SHORT, "без двух минут час"),
    ("ru", 12, 0, HALF_DAY, "в полдень"),
    ("ru", 16, 1, {}, "в шестнадцать ноль одну"),
    ("ru", 6, 1, HALF_DAY, "в шесть ноль одну утра"),
    ("ru", 9, 21, HALF_DAY, "в девять двадцать одну утра"),
    ("ru", 5, 31, {}, "в пять тридцать одну"),
    ("ru", 21, 41, {}, "в двадцать один сорок одну"),
    ("ru", 0, 51, {}, "в ноль пятьдесят одну"),
    ("ru", 9, 2, {}, "в девять ноль две"),
    ("ru", 9, 22, {}, "в девять двадцать две"),
    ("hu", 0, 0, HALF_DAY, "éjfélkor"),
    ("hu", 12, 0, HALF_DAY, "délben"),
    ("hu", 8, 15, PHRASE, "reggel negyed kilenckor"),
    ("hu", 10, 25, {}, "tíz óra huszonöt perckor"),
    ("hu", 4, 0, HALF_DAY, "hajnali négy órakor"),
    ("eu", 13, 0, {}, "hamahiruetan"),
    ("eu", 21, 0, {}, "hogeita batetan"),
    ("eu", 23, 0, {}, "hogeita hiruetan"),
    ("eu", 21, 0, HALF_DAY, "gaueko bederatzietan"),
    ("eu", 15, 0, HALF_DAY, "arratsaldeko hiruretan"),
    ("eu", 15, 5, HALF_DAY, "arratsaldeko hirurak eta bostean"),
    ("eu", 15, 15, PHRASE, "arratsaldeko hirurak eta laurdenetan"),
    ("eu", 15, 30, PHRASE, "arratsaldeko hiru eta erdietan"),
    ("eu", 16, 45, PHRASE, "arratsaldeko bostak laurden gutxitan"),
    ("fa", 8, 0, {}, "ساعت هشت"),
    ("kab", 1, 0, PHRASE, "ɣef lweḥda n tṣebḥit"),
    ("kab", 16, 30, PHRASE, "ɣef ṛṛebɛa d wezgen n tmeddit"),
])
def test_the_forms_of_the_sources(tag, hour, minute, options, expected):
    assert _at(tag, hour, minute, **options) == expected


@pytest.mark.parametrize("tag,hour,minute,options", [
    ("cs", 0, 0, {}), ("cs", 0, 15, {}),
    ("pl", 15, 15, PHRASE), ("pl", 15, 45, PHRASE), ("pl", 15, 10, PHRASE),
    ("pl", 15, 55, PHRASE),
    ("fi", 9, 30, PHRASE), ("fi", 9, 5, PHRASE),
    ("ru", 9, 5, PHRASE),
    ("sv", 9, 5, PHRASE), ("sv", 9, 40, PHRASE),
    ("fa", 8, 45, PHRASE), ("fa", 12, 0, HALF_DAY),
])
def test_a_form_with_no_source(tag, hour, minute, options):
    spoken_time(tag, hour, minute, **options)
    with pytest.raises(UnsupportedForm):
        spoken_time(tag, hour, minute, at=True, **options)


@pytest.mark.parametrize("tag", sorted(
    language for language, rules in RULES.items() if "at_form" not in rules))
def test_a_language_with_no_source(tag):
    with pytest.raises(UnsupportedForm, match="at=True"):
        spoken_time(tag, 9, at=True)


@pytest.mark.parametrize("options", [{"standalone": True},
                                     {"case": "accusative"}])
def test_at_excludes_the_article_and_the_case(options):
    with pytest.raises(ValueError, match="at takes no"):
        spoken_time("ru", 9, at=True, **options)


def test_the_refusal_of_a_phrase_names_the_time():
    with pytest.raises(UnsupportedForm, match="15:45, which no source shows"):
        spoken_time("pl", 15, 45, at=True, **PHRASE)
