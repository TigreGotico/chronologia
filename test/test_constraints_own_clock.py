"""The clock of a sentence does not take its hour from the word of another thing."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_timespan, extract_timespans
from chronologia.extract.loader import LOCALE_DIR, load_lang_spec

NOW = datetime(2027, 9, 15, 9)     # a Wednesday


@pytest.mark.parametrize("lang, text, start", [
    # the reminder has its own time, and "tonight" is that of the party
    ("en", "remind me at 2 about the party tonight", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 2 about the party tomorrow night", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 11 about the party tonight", datetime(2027, 9, 15, 11)),
    ("de", "erinnere mich um 2 an die party heute abend", datetime(2027, 9, 15, 14)),
    ("es", "recuérdame a las 2 la fiesta de esta noche", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 8 to call mum tonight", datetime(2027, 9, 15, 20)),
    ("ro", "amintește-mi la 3 de petrecerea de diseară", datetime(2027, 9, 15, 15)),
    ("en", "meeting at 3, dinner at 8 pm", datetime(2027, 9, 15, 15)),
    ("sv", "tandläkare klockan 3, fest ikväll", datetime(2027, 9, 15, 15)),
    ("tr", "saat 3'te dişçi, bu akşam parti", datetime(2027, 9, 15, 15)),
    ("vi", "nha sĩ lúc 3 giờ, tiệc tối nay", datetime(2027, 9, 15, 15)),
    ("nl", "verplaats de vergadering van 10 uur naar vanavond", datetime(2027, 9, 15, 10)),
    # "dagen" is the day, and no form of "eftermiddagen"
    ("sv", "fredag klockan tolv på dagen lunch med anna", datetime(2027, 9, 17, 12)),
    ("sv", "fredag klockan tio på dagen", datetime(2027, 9, 17, 10)),
    # "middag" is noon and also dinner: 20:00 is no form of noon
    ("sv", "klockan 20 på fredag middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("sv", "fredag klockan 20 middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("nb", "middag på fredag klokken 18", datetime(2027, 9, 17, 18)),
    ("da", "klokken 18 på lørdag middag hos mormor", datetime(2027, 9, 18, 18)),
    # the noon is in the name of the thing: "öğle yemeği" is lunch
    ("tr", "yarın öğle yemeği saat 1'de", datetime(2027, 9, 16, 13)),
    ("en", "tomorrow noon and a meeting at 1", datetime(2027, 9, 16, 12)),
    ("nl", "morgen om drie uur in de middag", datetime(2027, 9, 16, 15)),
    # a length is no start of a range and no clock
    ("pt", "amanhã uma reunião de 2 horas às 9", datetime(2027, 9, 16, 9)),
    ("es", "mañana una reunión de dos horas a las 9", datetime(2027, 9, 16, 9)),
    ("ca", "demà una reunió de 2 hores a les 9", datetime(2027, 9, 16, 9)),
    ("gl", "mañá unha reunión de 2 horas ás 9", datetime(2027, 9, 16, 9)),
    ("ro", "mâine o ședință de 2 ore la 9", datetime(2027, 9, 16, 9)),
    ("pl", "jutro spotkanie na 2 godziny o 9", datetime(2027, 9, 16, 9)),
    # "this evening" is another time than the noon of the alarm
    ("en", "cancel the alarm at 12 noon this evening", datetime(2027, 9, 15, 12)),
    ("es", "cancela la alarma del mediodía esta noche", datetime(2027, 9, 15, 12)),
    ("it", "cancella la sveglia di mezzogiorno stasera", datetime(2027, 9, 15, 12)),
    ("nl", "annuleer het alarm van 12 uur 's middags vanavond", datetime(2027, 9, 15, 12)),
    ("en", "10 pm this morning", datetime(2027, 9, 15, 22)),
    # a monday of 2027 is over or to come, and the year says which days
    ("en", "monday in 2027", datetime(2027, 9, 20)),
])
def test_the_clock_is_its_own(lang, text, start):
    assert extract_timespan(text, lang, NOW).span.start_datetime == start


def test_three_at_noon_is_no_clock():
    span = extract_timespan("friday at 3 at noon", "en", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2027, 9, 17), datetime(2027, 9, 18))


@pytest.mark.parametrize("lang, text", [
    ("en", "which day is it on monday 2027"), ("de", "montag 2027"),
    ("ru", "понедельник 2027")])
def test_a_weekday_and_a_later_year_are_two_dates(lang, text):
    first, year = extract_timespans(text, lang, datetime(2026, 10, 17, 9))
    assert first.span.start_datetime == datetime(2026, 10, 19)
    assert year.span.start_datetime == datetime(2027, 1, 1)


@pytest.mark.parametrize("text", [
    "lembra-me em uma hora e meia da festa de sexta",
    "daqui a uma hora e meia da festa de sexta"])
def test_a_length_is_no_clock_of_friday(text):
    span = extract_timespan(text, "pt", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2027, 9, 17), datetime(2027, 9, 18))


def test_a_repeated_word_is_read_once():
    assert extract_timespan("this evening " * 60, "en", NOW).span.start_datetime == \
        datetime(2027, 9, 15, 18)


@pytest.mark.parametrize("lang, text, start", [
    ("cs", "připomeň mi ve 3 večírek dnes večer", datetime(2027, 9, 16, 3)),
    ("en", "remind me at 10 to call mum this afternoon", datetime(2027, 9, 16, 10)),
])
def test_a_part_of_the_day_without_the_hour(lang, text, start):
    """Said at 21:30: 15:00 today is over, and no afternoon has a ten."""
    assert extract_timespan(text, lang, datetime(2027, 9, 15, 21, 30)
                            ).span.start_datetime == start


@pytest.mark.parametrize("lang, text", [
    ("en", "today friday"), ("pt", "hoje sábado"), ("es", "que fecha es hoy lunes"),
    ("ru", "сегодня понедельник не так ли"), ("pt", "amanhã sexta vamos ao cinema")])
def test_today_with_the_weekday_of_another_day_has_no_time(lang, text):
    """Ruling 15, as for "amanhã, segunda-feira"."""
    assert extract_timespan(text, lang, NOW) is None


def test_twelve_with_its_noon_word_has_the_day_behind_it():
    text = "czy możesz ustawić modlitwę o dwunastej w południu w każdy piątek"
    assert extract_timespan(text, "pl", NOW).span.start_datetime == datetime(2027, 9, 17, 12)


@pytest.mark.parametrize("text, start", [
    ("दोपहर से 2 दिन पहले", datetime(2027, 9, 13, 12)),     # two days before noon
    ("दोपहर से 2 दिन बाद", datetime(2027, 9, 17, 12)),      # two days after noon
])
def test_a_from_behind_its_word_opens_no_other_time(text, start):
    result = extract_timespan(text, "hi", NOW)
    assert (result.span.start_datetime, result.remainder) == (start, "")


TUESDAY = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang, text, start", [
    # the hour word between the clock and its part of the day
    ("hr", "danas u dva sata poslijepodne", datetime(2017, 6, 27, 14)),
    ("hr", "u dva sata poslijepodne dolazi majstor", datetime(2017, 6, 27, 14)),
    ("nb", "i dag klokka sju i kveld for å planlegge sommerturen", datetime(2017, 6, 27, 19)),
    ("nn", "flyttar vi til i dag, kvart på tre om ettermiddagen", datetime(2017, 6, 27, 14, 45)),
    ("cs", "do systému jsem zapsal dnešní příchod na půl deváté ráno", datetime(2017, 6, 27, 8, 30)),
    ("gl", "ás 2 en punto da mañá", datetime(2017, 6, 28, 2)),
    # a length beside the clock
    ("nl", "morgen een vergadering van 2 uur om 9 uur", datetime(2017, 6, 28, 9)),
    ("nl", "vrijdag een cursus van 3 uur om 10:00", datetime(2017, 6, 30, 10)),
    ("ru", "завтра встреча на 2 часа в 9", datetime(2017, 6, 28, 9)),
    ("cs", "zítra schůzka na 2 hodiny v 9", datetime(2017, 6, 28, 9)),
    ("fr", "une réunion de 2h vendredi à 9h", datetime(2017, 6, 30, 9)),
    ("fr", "un vol de 8 heures demain à 10h", datetime(2017, 6, 28, 10)),
    ("es", "una reunión de 2h el viernes a las 9", datetime(2017, 6, 30, 9)),
    ("pt", "um voo de 8h no domingo às 10", datetime(2017, 7, 2, 10)),
    # no length, but the clock of another thing
    ("nl", "annuleer de wekker van 7 uur, mijn trein gaat om 8:15", datetime(2017, 6, 27, 19)),
    ("nl", "de trein van 7 uur is weg, de volgende gaat om 8:15", datetime(2017, 6, 27, 19)),
    ("ru", "отмени будильник на 7 часов, поезд в 8:15", datetime(2017, 6, 27, 19)),
    ("es", "cancela la alarma de la una o las dos", datetime(2017, 6, 28, 1)),
    ("gl", "á unha ou ás dúas", datetime(2017, 6, 28, 1)),
    # the evening is that of the other clause
    ("en", "dentist at 3, tonight we party", datetime(2017, 6, 27, 15)),
    ("nl", "tandarts om 3 uur, vanavond feest", datetime(2017, 6, 27, 15)),
    ("fi", "hammaslääkäri kello 4, tänä iltana elokuva", datetime(2017, 6, 27, 16)),
    ("vi", "nha sĩ lúc 4 giờ, tối nay xem phim", datetime(2017, 6, 27, 16)),
    ("en", "call me at 4 about the concert tonight", datetime(2017, 6, 27, 16)),
    ("en", "wake me at 2, tonight", datetime(2017, 6, 28, 2)),
    ("en", "noon meeting tomorrow at 1", datetime(2017, 6, 28, 13)),
    # a sentence with nothing but the day goes on with the one in front
    ("en", "Dentist at 12:30. On friday.", datetime(2017, 6, 30, 12, 30)),
    ("de", "Zahnarzt um 9 Uhr. Am Freitag.", datetime(2017, 6, 30, 9)),
    ("fr", "Dentiste à 9h30. Vendredi.", datetime(2017, 6, 30, 9, 30)),
    ("es", "a las 9 horas. El viernes.", datetime(2017, 6, 30, 9)),
    # a name behind "of" is no misspelt month
    ("pt", "a festa do dia 20 da Maria às 21h", datetime(2017, 7, 20, 21)),
    ("pt", "a festa do dia 20 da Joana às 21h", datetime(2017, 7, 20, 21)),
    # the feminine "one" is no hour
    ("ru", "забронируй билет в одну сторону на завтра в девять утра", datetime(2017, 6, 28, 9)),
    ("pl", "zamów bilet w jedną stronę po dziewiątej rano", datetime(2017, 6, 28, 9)),
    ("uk", "замов квиток в одну сторону на завтра о дев'ятій ранку", datetime(2017, 6, 28, 9)),
    # "for" opens what the alarm is for, and "am" says nothing about an evening
    ("en", "alarm for 5 for 8 am flight", datetime(2017, 6, 28, 5)),
])
def test_the_clock_beside_other_words(lang, text, start):
    assert extract_timespan(text, lang, TUESDAY).span.start == start


@pytest.mark.parametrize("lang, text, day", [
    ("en", "the meeting of yesterday was long, today I rest", 26),
    ("es", "la reunión de ayer la repetimos mañana", 26),
    ("pt", "a chuva de ontem deixou o quintal alagado, e passaram a tarde brincando", 26),
    ("he", "הפגישה של אתמול נמשכה הרבה, ואף אחד לא הספיק לאכול צהריים", 26),
    # "one" counts the thing behind it
    pytest.param("en", "yesterday we looked at one house", 26, marks=pytest.mark.xfail(
        strict=True, reason="#2742: \"at one\" is the clock")),
    pytest.param("an", "ahiere plegamos a un alcuerdo", 26, marks=pytest.mark.xfail(
        strict=True, reason="#2742")),
    ("ca", "ahir vam arribar a un acord", 26),
    ("gl", "onte chegamos a un acordo", 26),
    ("bg", "утре ще ходя в една книжарница", 28),
    ("ru", "вчера он был в одном магазине", 26),
    ("ca", "demà vaig a una festa", 28),
    ("ro", "mâine am o programare la un dentist", 28),
    ("hr", "sutra idemo u jedan restoran", 28),
    pytest.param("sr", "sutra idemo u jedan restoran", 28, marks=pytest.mark.xfail(
        strict=True, reason="#2742")),
    ("ru", "завтра в одну сторону", 28),
    ("uk", "завтра йдемо в один ресторан", 28),
    ("cs", "zítra jsme v jedné restauraci", 28),
    ("sl", "v petek gremo v en muzej", 30),
    ("el", "αύριο πάμε στη μία γιορτή", 28),
])
def test_the_day_stands_alone(lang, text, day):
    span = extract_timespan(text, lang, TUESDAY).span
    assert (span.start, span.end - span.start) == (datetime(2017, 6, day), timedelta(days=1))


@pytest.mark.parametrize("lang, text, start, end", [
    ("es", "el museo va de dos a seis de esta tarde", 14, 18),
    ("oc", "aqueste vèspre de doas oras a cinc oras", 14, 17),
    ("oc", "aqueste aprèp-miègjorn, de tres oras fins a sèt oras", 15, 19),
    ("hi", "आज दोपहर बाद पाँच बजे से सात बजे तक", 17, 19),
])
def test_a_range_beside_this_afternoon(lang, text, start, end):
    span = extract_timespan(text, lang, TUESDAY).span
    assert (span.start, span.end) == (datetime(2017, 6, 27, start), datetime(2017, 6, 27, end, 1))


def test_the_word_of_a_repeated_part_opens_with_a_part_of_the_day():
    """The reader takes "evenings" as a form of "evening" (``_unread_part``)."""
    for path in Path(LOCALE_DIR).glob("*/marker_recur_part_of_day.voc"):
        lang = path.parent.name
        spec = load_lang_spec(lang)
        for word in spec.connectors.get("recur_part_of_day", ()):
            assert any(word.startswith(part) for part in spec.dayparts), (lang, word)
