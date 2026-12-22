"""``spoken_duration``.  Each gold is composed by hand: the unit noun of the
CLDR 47 plural category beside the standard numeral of the language.
"""
from datetime import timedelta

import pytest

from chronologia import spoken
from chronologia.spoken import UnsupportedForm, spoken_duration

# 2 minutes 43 seconds; 1 minute; 1 day 1 hour 1 minute 1 second
GOLD = {
    "ar": ("دقيقتان وثلاث وأربعون ثانية", "دقيقة", "يوم وساعة ودقيقة وثانية"),
    "ast": ("dos minutos cuarenta y tres segundos", "un minutu",
            "un día una hora un minutu un segundu"),
    "ca": ("dos minuts quaranta-tres segons", "un minut",
           "un dia una hora un minut un segon"),
    "cs": ("dvě minuty čtyřicet tři sekund", "jedna minuta",
           "jeden den jedna hodina jedna minuta jedna sekunda"),
    "da": ("to minutter treogfyrre sekunder", "et minut",
           "en dag en time et minut et sekund"),
    "de": ("zwei Minuten dreiundvierzig Sekunden", "eine Minute",
           "ein Tag eine Stunde eine Minute eine Sekunde"),
    "en": ("two minutes forty-three seconds", "one minute",
           "one day one hour one minute one second"),
    "es": ("dos minutos cuarenta y tres segundos", "un minuto",
           "un día una hora un minuto un segundo"),
    "eu": ("bi minutu berrogeita hiru segundo", "minutu bat",
           "egun bat ordu bat minutu bat segundo bat"),
    "fr": ("deux minutes quarante-trois secondes", "une minute",
           "un jour une heure une minute une seconde"),
    "gl": ("dous minutos corenta e tres segundos", "un minuto",
           "un día unha hora un minuto un segundo"),
    "id": ("dua menit empat puluh tiga detik", "satu menit",
           "satu hari satu jam satu menit satu detik"),
    "it": ("due minuti quarantatré secondi", "un minuto",
           "un giorno un'ora un minuto un secondo"),
    "ms": ("dua minit empat puluh tiga saat", "satu minit",
           "satu hari satu jam satu minit satu saat"),
    "nb": ("to minutter førtitre sekunder", "ett minutt",
           "ett døgn en time ett minutt ett sekund"),
    "nl": ("twee minuten drieënveertig seconden", "één minuut",
           "één dag één uur één minuut één seconde"),
    "nn": ("to minutt førtitre sekund", "eitt minutt",
           "eitt døgn ein time eitt minutt eitt sekund"),
    "pl": ("dwie minuty czterdzieści trzy sekundy", "jedna minuta",
           "jeden dzień jedna godzina jedna minuta jedna sekunda"),
    "pt": ("dois minutos quarenta e três segundos", "um minuto",
           "um dia uma hora um minuto um segundo"),
    "ro": ("două minute patruzeci și trei de secunde", "un minut",
           "o zi o oră un minut o secundă"),
    "ru": ("две минуты сорок три секунды", "одна минута",
           "один день один час одна минута одна секунда"),
    "sv": ("två minuter fyrtiotre sekunder", "en minut",
           "ett dygn en timme en minut en sekund"),
    "tr": ("iki dakika kırk üç saniye", "bir dakika",
           "bir gün bir saat bir dakika bir saniye"),
    "uk": ("дві хвилини сорок три секунди", "одна хвилина",
           "один день одна година одна хвилина одна секунда"),
}


@pytest.mark.parametrize("tag", sorted(GOLD))
def test_spoken(tag):
    got = tuple(spoken_duration(tag, s) for s in (163, 60, 90061))
    assert got == GOLD[tag]


@pytest.mark.parametrize("tag,seconds,expected", [
    # the plural category follows the whole count
    ("ru", 5 * 3600 + 21 * 60, "пять часов двадцать одна минута"),
    ("pl", 5 * 3600 + 21 * 60, "pięć godzin dwadzieścia jeden minut"),
    ("ro", 21 * 60, "douăzeci și unu de minute"),
    ("ar", 3 * 3600 + 11 * 60, "ثلاث ساعات وإحدى عشرة دقيقة"),
    ("cs", 3 * 60, "tři minuty"),
    ("es", 21 * 3600, "veintiuna horas"),
    ("fr", 0, "zéro seconde"),
    ("en", 0, "zero seconds"),
    # rounding: half up, and truncation where the data says so
    ("en", 59.5, "one minute"),
    ("ru", 59.9, "пятьдесят девять секунд"),
    ("en", -120, "two minutes"),
    ("en-GB", timedelta(minutes=1), "one minute"),
])
def test_counts(tag, seconds, expected):
    assert spoken_duration(tag, seconds) == expected


@pytest.mark.parametrize("seconds,expected", [
    (163, "2:43"), (3600, "1:00:00"), (90061, "1d 1:01:01"),
    (-163, "-2:43"), (0, "0:00"), (timedelta(seconds=605), "10:05"),
])
def test_display(seconds, expected):
    assert spoken_duration("en", seconds, speech=False) == expected


@pytest.mark.parametrize("tag", ["an", "kab", "mwl", "oc", "xx"])
def test_a_locale_with_no_data_raises(tag):
    for speech in (True, False):
        with pytest.raises(UnsupportedForm):
            spoken_duration(tag, 60, speech=speech)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_no_length(value):
    with pytest.raises(ValueError):
        spoken_duration("en", value)


def test_writes_does_not_ask_for_a_duration():
    assert spoken.writes("oc")
