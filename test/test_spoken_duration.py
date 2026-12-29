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
    "az": ("iki dəqiqə qırx üç saniyə", "bir dəqiqə",
           "bir gün bir saat bir dəqiqə bir saniyə"),
    "bg": ("две минути четиресет и три секунди", "една минута",
           "един ден един час една минута една секунда"),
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
    "el": ("δύο λεπτά σαράντα τρία δευτερόλεπτα", "ένα λεπτό",
           "μία ημέρα μία ώρα ένα λεπτό ένα δευτερόλεπτο"),
    "es": ("dos minutos cuarenta y tres segundos", "un minuto",
           "un día una hora un minuto un segundo"),
    "et": ("kaks minutit nelikümmend kolm sekundit", "üks minut",
           "üks ööpäev üks tund üks minut üks sekund"),
    "eu": ("bi minutu berrogeita hiru segundo", "minutu bat",
           "egun bat ordu bat minutu bat segundo bat"),
    "fa": ("دو دقیقه و چهل و سه ثانیه", "یک دقیقه",
           "یک روز و یک ساعت و یک دقیقه و یک ثانیه"),
    "fi": ("kaksi minuuttia neljäkymmentäkolme sekuntia", "yksi minuutti",
           "yksi päivä yksi tunti yksi minuutti yksi sekunti"),
    "fr": ("deux minutes quarante-trois secondes", "une minute",
           "un jour une heure une minute une seconde"),
    "fy": ("twa minuten trijeenfjirtich sekonden", "ien minút",
           "ien dei ien oere ien minút ien sekonde"),
    "gl": ("dous minutos corenta e tres segundos", "un minuto",
           "un día unha hora un minuto un segundo"),
    "he": ("שתי דקות ארבעים ושלוש שניות", "דקה אחת",
           "יום אחד שעה אחת דקה אחת שניה אחת"),
    "bs": ("dvije minute četrdeset tri sekunde", "jedna minuta",
           "jedan dan jedan sat jedna minuta jedna sekunda"),
    "hr": ("dvije minute četrdeset tri sekunde", "jedna minuta",
           "jedan dan jedan sat jedna minuta jedna sekunda"),
    "hu": ("két perc negyvenhárom másodperc", "egy perc",
           "egy nap egy óra egy perc egy másodperc"),
    "id": ("dua menit empat puluh tiga detik", "satu menit",
           "satu hari satu jam satu menit satu detik"),
    "it": ("due minuti quarantatré secondi", "un minuto",
           "un giorno un'ora un minuto un secondo"),
    "lb": ("zwou Minutten dräiavéierzeg Sekonnen", "eng Minutt",
           "een Dag eng Stonn eng Minutt eng Sekonn"),
    "ms": ("dua minit empat puluh tiga saat", "satu minit",
           "satu hari satu jam satu minit satu saat"),
    "nb": ("to minutter førtitre sekunder", "ett minutt",
           "en dag en time ett minutt ett sekund"),
    "nl": ("twee minuten drieënveertig seconden", "één minuut",
           "één dag één uur één minuut één seconde"),
    "nn": ("to minutt førtitre sekund", "eitt minutt",
           "ein dag ein time eitt minutt eitt sekund"),
    "pl": ("dwie minuty czterdzieści trzy sekundy", "jedna minuta",
           "jeden dzień jedna godzina jedna minuta jedna sekunda"),
    "pt": ("dois minutos quarenta e três segundos", "um minuto",
           "um dia uma hora um minuto um segundo"),
    "ro": ("două minute patruzeci și trei de secunde", "un minut",
           "o zi o oră un minut o secundă"),
    "ru": ("две минуты сорок три секунды", "одна минута",
           "один день один час одна минута одна секунда"),
    "sk": ("dve minúty štyridsaťtri sekúnd", "jedna minúta",
           "jeden deň jedna hodina jedna minúta jedna sekunda"),
    "sl": ("dve minuti triinštirideset sekund", "ena minuta",
           "en dan ena ura ena minuta ena sekunda"),
    "sv": ("två minuter fyrtiotre sekunder", "en minut",
           "en dag en timme en minut en sekund"),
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


@pytest.mark.parametrize("tag", ["mwl", "xx"])
def test_a_locale_with_no_data_raises(tag):
    for speech in (True, False):
        with pytest.raises(UnsupportedForm):
            spoken_duration(tag, 60, speech=speech)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_no_length(value):
    with pytest.raises(ValueError):
        spoken_duration("en", value)


@pytest.fixture
def occitan_with_no_duration(monkeypatch):
    rules = {key: value for key, value in spoken._rules_for("oc").items()
             if key != "duration"}
    monkeypatch.setattr(spoken, "_rules_for", lambda language: rules)
    spoken._tag_rules.cache_clear()
    yield
    spoken._tag_rules.cache_clear()


def test_writes_does_not_ask_for_a_duration(occitan_with_no_duration):
    with pytest.raises(UnsupportedForm):
        spoken_duration("oc", 60)
    assert spoken.writes("oc")


DAY = 86400

# 3 days; 2 hours (the hour nouns that are feminine show the gender)
PLURALS = {
    "ar": ("ثلاثة أيام", "ساعتان"),
    "ast": ("tres díes", "dos hores"),
    "az": ("üç gün", "iki saat"),
    "bg": ("три дни", "два часа"),
    "ca": ("tres dies", "dues hores"),
    "cs": ("tři dny", "dvě hodiny"),
    "da": ("tre dage", "to timer"),
    "de": ("drei Tage", "zwei Stunden"),
    "en": ("three days", "two hours"),
    "el": ("τρεις ημέρες", "δύο ώρες"),
    "es": ("tres días", "dos horas"),
    "et": ("kolm ööpäeva", "kaks tundi"),
    "eu": ("hiru egun", "bi ordu"),
    "fa": ("سه روز", "دو ساعت"),
    "fi": ("kolme päivää", "kaksi tuntia"),
    "fr": ("trois jours", "deux heures"),
    "fy": ("trije deien", "twa oere"),
    "gl": ("tres días", "dúas horas"),
    "he": ("שלושה ימים", "שעתיים"),
    "bs": ("tri dana", "dva sata"),
    "hr": ("tri dana", "dva sata"),
    "hu": ("három nap", "két óra"),
    "id": ("tiga hari", "dua jam"),
    "it": ("tre giorni", "due ore"),
    "lb": ("dräi Deeg", "zwou Stonnen"),
    "ms": ("tiga hari", "dua jam"),
    "nb": ("tre dager", "to timer"),
    "nl": ("drie dagen", "twee uur"),
    "nn": ("tre dagar", "to timar"),
    "pl": ("trzy dni", "dwie godziny"),
    "pt": ("três dias", "duas horas"),
    "ro": ("trei zile", "două ore"),
    "ru": ("три дня", "два часа"),
    "sk": ("tri dni", "dve hodiny"),
    "sl": ("tri dni", "dve uri"),
    "sv": ("tre dagar", "två timmar"),
    "tr": ("üç gün", "iki saat"),
    "uk": ("три дні", "дві години"),
}


def test_every_language_has_a_plural_row():
    assert sorted(PLURALS) == sorted(GOLD)


@pytest.mark.parametrize("tag", sorted(PLURALS))
def test_plural_day_and_hour(tag):
    got = spoken_duration(tag, 3 * DAY), spoken_duration(tag, 2 * 3600)
    assert got == PLURALS[tag]


@pytest.mark.parametrize("tag,seconds,expected", [
    ("ru", 11 * DAY, "одиннадцать дней"),
    ("ru", 14 * DAY, "четырнадцать дней"),
    ("ru", 21 * DAY, "двадцать один день"),
    ("ru", 22 * DAY, "двадцать два дня"),
    ("ru", 12 * 3600, "двенадцать часов"),
    ("uk", 11 * DAY, "одинадцять днів"),
    ("uk", 14 * DAY, "чотирнадцять днів"),
    ("uk", 21 * DAY, "двадцять один день"),
    ("uk", 22 * DAY, "двадцять два дні"),
    ("uk", 12 * 3600, "дванадцять годин"),
    ("pl", 11 * DAY, "jedenaście dni"),
    ("pl", 14 * DAY, "czternaście dni"),
    ("pl", 21 * DAY, "dwadzieścia jeden dni"),
    ("pl", 22 * DAY, "dwadzieścia dwa dni"),
    ("pl", 12 * 3600, "dwanaście godzin"),
    ("pl", 22 * 3600, "dwadzieścia dwie godziny"),
    ("cs", 11 * DAY, "jedenáct dnů"),
    ("cs", 14 * DAY, "čtrnáct dnů"),
    # Internetová jazyková příručka: "dvacet jeden žák" or "dvacet jedna žáků"; the noun here is "den"
    ("cs", 21 * DAY, "dvacet jedna dnů"),
    ("cs", 22 * DAY, "dvacet dva dnů"),
    ("bg", 21 * DAY, "двайсет и един дни"),
    ("hr", 11 * 3600, "jedanaest sati"),
    ("hr", 21 * 3600, "dvadeset jedan sat"),
    ("hr", 22 * 60, "dvadeset dvije minute"),
    # Morfológia slovenského jazyka (1966): "dvadsaťjeden" for each gender
    ("sk", 21 * 3600, "dvadsaťjeden hodín"),
    ("sk", 52 * 60, "päťdesiatdva minút"),
    ("sk", 5 * DAY, "päť dní"),
    ("sl", 2 * DAY, "dva dneva"),
    ("sl", 4 * DAY, "štiri dni"),
    ("sl", 4 * 3600, "štiri ure"),
    ("sl", 21 * 3600, "enaindvajset ur"),
    ("sl", 101 * DAY, "sto en dan"),
    ("ar", 0, "صفر ثانية"),
    ("ar", 11 * DAY, "أحد عشر يومًا"),
    ("ar", 100 * DAY, "مئة يوم"),
    ("es", 10 ** 6 * DAY, "un millón de días"),
    ("es", 2 * 10 ** 6 * DAY, "dos millones de días"),
    ("fr", 10 ** 6 * DAY, "un million de jours"),
    ("it", 10 ** 6 * DAY, "un milione di giorni"),
    ("pt", 10 ** 6 * DAY, "um milhão de dias"),
    ("ca", 10 ** 6 * DAY, "un milió de dies"),
    ("en", 10 ** 6 * DAY, "one million days"),
])
def test_plural_categories(tag, seconds, expected):
    assert spoken_duration(tag, seconds) == expected


@pytest.mark.parametrize("tag,days", [
    ("ar", 101), ("ar", 102), ("ar", 1001), ("ar", 200), ("ar", 2000),
    ("ar", 2200), ("gl", 10 ** 6),
    ("ast", 2 * 10 ** 6),
])
def test_a_count_with_no_sourced_wording_is_refused(tag, days):
    with pytest.raises(UnsupportedForm):
        spoken_duration(tag, days * DAY)


@pytest.mark.parametrize("tag", sorted(GOLD))
def test_no_count_crashes(tag):
    lengths = [n * DAY for n in (*range(1101), 2000, 10 ** 6)]
    lengths += [n * 3600 for n in range(24)] + [n * 60 for n in range(60)]
    lengths += list(range(60))
    said = 0
    for seconds in lengths:
        try:
            assert spoken_duration(tag, seconds)
            said += 1
        except UnsupportedForm:
            pass
    assert said > 1100
