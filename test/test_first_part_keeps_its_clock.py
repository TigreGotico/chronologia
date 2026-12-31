"""A sentence with two parts is read at the day and the clock of its first part,
when that part has both: "tomorrow at 9 the dentist, from 11:30 to 1 lunch" is
tomorrow at 9."""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_event, extract_timespan, extract_timespans)

# a Wednesday
DAY = datetime(2026, 6, 3)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def _span(found):
    return found and (found.span.start_datetime, found.span.end_datetime)


def _read(text, lang, hour=9):
    return _span(extract_timespan(text, lang, DAY.replace(hour=hour)))


def _at(day, hour, minute=0):
    start = datetime(2026, 6, day, hour, minute)
    return start, start + timedelta(minutes=1)


def _range(day, start, end):
    return (datetime(2026, 6, day, *start),
            datetime(2026, 6, day, *end) + timedelta(minutes=1))


def _day(day):
    return datetime(2026, 6, day), datetime(2026, 6, day + 1)


# the dentist and lunch; the dentist and the hairdresser; a concert and a meal;
# breakfast, a bus and a class
@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "tomorrow at 9 the dentist, from 11:30 to 1 lunch", _at(4, 9)),
    ("en", "tomorrow at 9 the dentist and at 11:30 the hairdresser", _at(4, 9)),
    ("en", "at 9 tomorrow the dentist, at 11:30 the hairdresser", _at(4, 9)),
    ("en", "on june 10 at 8 in the evening the concert, food from 6:30 to 7:30",
     _at(10, 20)),
    ("en", "tomorrow at 8 breakfast, a bus at 9:30, a class from 10 to 12",
     _at(4, 8)),
    ("de", "morgen um 9 der Zahnarzt und um 11:30 der Friseur", _at(4, 9)),
    ("de", "am Freitag um 10 eine Besprechung und um 14:00 Mittagessen", _at(5, 10)),
    ("es", "mañana a las 9 dentista, de 11:30 a 13:00 comida", _at(4, 9)),
    ("es", "el viernes a las 10 reunión, de 11:30 a 13:00 comida", _at(5, 10)),
    ("fr", "demain à 9h le dentiste, de 11h30 à 13h déjeuner", _at(4, 9)),
    ("fr", "demain à 9h le dentiste et à 11h30 le coiffeur", _at(4, 9)),
    ("fr", "le 10 juin à 20h le concert, repas de 18h30 à 19h30", _at(10, 20)),
    ("it", "domani alle 9 il dentista, dalle 11:30 alle 13 pranzo", _at(4, 9)),
    ("it", "domani alle 9 il dentista e alle 11:30 il parrucchiere", _at(4, 9)),
    ("pt", "amanhã às 9 o dentista, das 11:30 às 13 almoço", _at(4, 9)),
    ("pt", "amanhã às 9 o dentista e às 11:30 o cabeleireiro", _at(4, 9)),
    ("nl", "morgen om 9 uur de tandarts en om 11:30 de kapper", _at(4, 9)),
    ("sv", "imorgon klockan 9 tandläkaren, från 11:30 till 13 lunch", _at(4, 9)),
    ("cs", "zítra v 9 zubař, od 11:30 do 13 oběd", _at(4, 9)),
    ("cs", "zítra v 9 zubař a v 11:30 kadeřník", _at(4, 9)),
    ("cs", "10. června ve 20:00 koncert, jídlo od 18:30 do 19:30", _at(10, 20)),
    ("tr", "yarın saat 9'da dişçi ve saat 11:30'da kuaför", _at(4, 9)),
    ("tr", "cuma günü saat 10'da toplantı, saat 14:00'te öğle yemeği", _at(5, 10)),
    ("pl", "jutro o 9 dentysta, od 11:30 do 13 obiad", _at(4, 9)),
    ("pl", "w piątek o 10 rano zebranie, od 11:30 do 13 obiad", _at(5, 10)),
    ("ru", "завтра в 9 утра врач, с 11:30 до 13:00 обед", _at(4, 9)),
    # words between the day and its clock
    ("en", "tomorrow wake up at 7 am, the bus after 7:30", _at(4, 7)),
    ("en", "on saturday a match at 6 pm, gates open from 5:30", _at(6, 18)),
    ("de", "am Samstag ein Spiel um 18 Uhr, Einlass ab 5:30", _at(6, 18)),
    ("es", "el sábado un partido a las 18:00, puertas abiertas desde las 5:30",
     _at(6, 18)),
    ("ru", "в субботу матч в 18:00, ворота открыты с 5:30", _at(6, 18)),
    # one appointment and the time of its doors
    ("en", "concert tomorrow at 9, doors open from 8 to 10", _at(4, 9)),
    ("en", "tomorrow at 9, so from 9 to 11", _at(4, 9)),
])
def test_the_first_part_with_a_day_and_a_clock_is_read(lang, text, expected, hour):
    assert _read(text, lang, hour) == expected
    assert _span(extract_event(text, lang, DAY.replace(hour=hour))) == expected
    assert expected in [_span(m) for m in extract_timespans(
        text, lang, DAY.replace(hour=hour))]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,expected", [
    ("yesterday at 9 the dentist, from 11:30 to 1 lunch",
     _range(3, (11, 30), (13, 0))),
    ("the meeting yesterday at 9 was bad, book a room from 10 to 12",
     _range(3, (10, 0), (12, 0))),
])
def test_a_past_part_leaves_the_range(text, expected, hour):
    found = _read(text, "en", hour)
    # said at 14:00 or later, the range is on the next day or in the evening
    assert found[0].date() != datetime(2026, 6, 2).date()
    if hour == 9:
        assert found == expected


def test_the_other_part_stays_in_the_remainder():
    found = extract_timespan("tomorrow at 9 the dentist, from 11:30 to 1 lunch",
                             "en", DAY.replace(hour=9))
    assert found.remainder == "the dentist, from 11:30 to 1 lunch"


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    # the second clock corrects the first
    ("en", "tomorrow at 7, no, at 8"),
    ("en", "dentist tomorrow at 7, sorry, at 8"),
    ("en", "dentist tomorrow at 7, I mean at 8"),
    ("de", "zahnarzt morgen um 7, nein, um 8"),
    ("nl", "tandarts morgen om 7 uur, nee, om 8 uur"),
    ("sv", "tandläkare imorgon klockan 7, nej, klockan 8"),
    ("fr", "le dentiste demain à 7h, non, à 8h"),
    ("es", "dentista mañana a las 7, no, a las 8"),
    ("pl", "dentysta jutro o 7, nie, o 8"),
    ("ru", "врач завтра в 7, нет, в 8"),
    # a word stands between the clock and the correction
    ("en", "wake me up tomorrow at 7 please, no, at 8"),
    ("en", "wake me up tomorrow at 7, oh no, at 8"),
    ("nl", "maak me morgen om 7 uur wakker, nee, om 8 uur"),
    ("tr", "beni yarın saat 7'de uyandır, hayır, saat 8'de"),
    ("fr", "réveille-moi demain à 7h, euh non, à 8h"),
    ("de", "weck mich morgen um 7, ach nein, doch um 8"),
    # other words of a correction
    ("it", "svegliami domani alle 7, anzi alle 8"),
    ("it", "svegliami domani alle 7, scusa, alle 8"),
    ("es", "despiértame mañana a las 7, mejor a las 8"),
    ("es", "despiértame mañana a las 7, perdón, a las 8"),
    ("fr", "réveille-moi demain à 7h, plutôt à 8h"),
    ("fr", "réveille-moi demain à 7h, pardon, à 8h"),
    ("de", "weck mich morgen um 7, besser um 8"),
    ("de", "weck mich morgen um 7, lieber um 8"),
    ("de", "weck mich morgen um 7, ich meine um 8"),
    ("pt", "acorda-me amanhã às 7, ou melhor, às 8"),
    ("pt", "acorda-me amanhã às 7, desculpa, às 8"),
    ("nl", "maak me morgen om 7 uur wakker, sorry, om 8 uur"),
    ("nl", "maak me morgen om 7 uur wakker, liever om 8 uur"),
    ("sv", "väck mig imorgon klockan 7, förlåt, klockan 8"),
    ("sv", "väck mig imorgon klockan 7, jag menar klockan 8"),
    ("da", "væk mig i morgen klokken 7, undskyld, klokken 8"),
    ("nb", "vekk meg i morgen klokken 7, unnskyld, klokken 8"),
    ("pl", "obudź mnie jutro o 7, przepraszam, o 8"),
    ("pl", "obudź mnie jutro o 7, a raczej o 8"),
    ("ru", "разбуди меня завтра в 7, точнее в 8"),
    ("ru", "разбуди меня завтра в 7, вернее в 8"),
    ("ru", "разбуди меня завтра в 7, лучше в 8"),
    ("cs", "vzbuď mě zítra v 7, vlastně v 8"),
    ("uk", "розбуди мене завтра о 7, вибач, о 8"),
    # a language with no list of these words
    ("hr", "sutra u 7, ne, u 8"),
    ("sr", "сутра у 7, не, у 8"),
    ("mk", "утре во 7, не, во 8"),
    ("et", "homme kell 7, ei, kell 8"),
    ("ar", "غدا الساعة 7، لا، الساعة 8"),
    ("id", "besok jam 7, tidak, jam 8"),
    ("he", "מחר בשעה 7, לא, בשעה 8"),
    ("eo", "morgaŭ je la 7, ne, je la 8"),
    ("fy", "moarn om 7 oere, nee, om 8 oere"),
    ("sr", "сутра у 7 или у 8"),
    ("mk", "утре во 7 или во 8"),
    ("id", "besok jam 7 atau jam 8"),
    # a choice or a list of clocks
    ("en", "call me tomorrow at 9, or at 10"),
    ("en", "tomorrow at 9 and at 11"),
    ("en", "take the pill tomorrow at 9, at 11 and at 1"),
    ("de", "morgen um 9 oder um 10"),
    ("pl", "jutro o 9 lub o 10"),
    ("ru", "завтра в 9 или в 10"),
])
def test_clocks_with_no_second_part_leave_the_day(lang, text, hour):
    assert _read(text, lang, hour) == _day(4)


# an errand with its own clock today, then a later day
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "remind me at 5, the exam is tomorrow at 9", _at(3, 17)),
    ("en", "wake me at 7, the flight is tomorrow at 10", _at(3, 19)),
    ("en", "the train leaves at 10:15, the meeting is on friday at 3 pm",
     _at(3, 10, 15)),
    ("en", "lunch at 1 and tomorrow at 9 the dentist", _at(3, 13)),
    ("es", "recuérdame a las 17:00, el examen es mañana a las 9", _at(3, 17)),
    ("de", "erinnere mich um 17 Uhr, die Prüfung ist morgen um 9",
     _at(3, 17)),
    ("pt", "lembra-me às 17:00, o exame é amanhã às 9", _at(3, 17)),
    ("nl", "herinner me om 17:00, het examen is morgen om 9 uur", _at(3, 17)),
    ("pl", "przypomnij mi o 17:00, egzamin jest jutro o 9", _at(3, 17)),
    # the day behind the comma is the day of the second part
    ("en", "a call at 9:30, tomorrow from 11:30 to 12:30", _at(3, 9, 30)),
    ("fr", "un appel à 9h30, demain de 20h30 à 22h", _at(3, 9, 30)),
    ("fr", "un appel à 9h30, le 12 juin le magasin est ouvert de 20h30 à 22h",
     _at(3, 9, 30)),
    ("es", "una llamada a las 9:30, el 12 de junio nos vemos de 8:30 a 10:00",
     _at(3, 9, 30)),
    ("pt", "uma chamada às 9:30, na sexta-feira encontramo-nos das 8:30 às "
     "10:00", _at(3, 9, 30)),
    # the day word stands behind a verb or a noun of the second part
    ("pt", "estou ocupado até às 14:30, liga-me amanhã às 9", _at(3, 14, 30)),
    ("es", "no llames hasta las 8:30, reunión el viernes a las 10 de la mañana",
     _at(4, 8, 30)),
])
def test_a_clock_in_front_of_the_day_is_the_first_part(lang, text, expected):
    assert _read(text, lang) == expected


def test_a_range_in_front_of_the_day_keeps_its_start():
    # the end of the range is not read
    text = "comida de 11:30 a 13:00, dentista mañana a las 9"
    assert _read(text, "es")[0] == datetime(2026, 6, 3, 11, 30)


def test_the_next_morning_alarm_stays():
    text = "wake me at 7, the flight is tomorrow at 10"
    assert _read(text, "en", 22) == _at(4, 7)


@pytest.mark.parametrize("text,expected", [
    # the day is excluded
    ("not tomorrow at 9, from 10 to 12", _range(3, (10, 0), (12, 0))),
    ("any day but tomorrow at 9, a call from 10 to 12",
     _range(3, (10, 0), (12, 0))),
    # one appointment, corrected
    ("tomorrow at 9 the dentist, no, from 10 to 12",
     _range(3, (10, 0), (12, 0))),
    # the day has no clock
    ("call mom tomorrow, the shop is open from 9 am to 5 pm",
     _range(3, (9, 0), (17, 0))),
])
def test_the_range_stays(text, expected):
    assert _read(text, "en") == expected


def test_a_range_in_the_first_part_stays():
    text = "de winkel is open van 9:00 tot 17:00, het diner is morgen om 20:00"
    assert _read(text, "nl") == _range(3, (9, 0), (17, 0))


def test_a_half_behind_and_is_part_of_the_clock():
    # Maltese "sagħtejn u nofs" is half past two
    text = "il-laqgħa għal illum fis-sagħtejn u nofs ta' wara nofsinhar"
    assert _read(text, "mt") == _day(3)


def test_an_evening_apart_from_its_day():
    text = "tomorrow we meet in the evening at 8, from 11 to 12 I sleep"
    assert _read(text, "en") == _at(4, 20)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2148")
@pytest.mark.parametrize("lang,text,expected", [
    # the range reaches into the other part
    ("en", "the shop is open from 9 to 5, dinner is tomorrow at 8 in the evening",
     _range(3, (9, 0), (17, 0))),
    ("sv", "butiken är öppen från 9 till 17, middagen är imorgon klockan 20",
     _range(3, (9, 0), (17, 0))),
    ("de", "am Freitag um 10 Uhr Besprechung, von 11:30 bis 13 Uhr Mittagessen",
     _at(5, 10)),
    ("de", "morgen um 8 Frühstück, von 9:30 bis 12 Arbeit", _at(4, 8)),
    ("nl", "morgen om 9 uur de tandarts, van 11:30 tot 13:00 lunch", _at(4, 9)),
    ("tr", "yarın saat 9'da dişçi, 11:30'dan 13:00'e kadar öğle yemeği",
     _at(4, 9)),
    ("en", "today at 6 pm dinner, and tomorrow from 8:30 to 11 the doctor",
     _at(3, 18)),
])
def test_known_gaps(lang, text, expected):
    assert _read(text, lang) == expected


# "I am busy until 2:30, call me tomorrow at 9": the first clock is an end
@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2506")
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "I am busy until 2:30, call me tomorrow at 9", _at(4, 9)),
    ("fr", "je suis occupé jusqu'à 14h30, appelle-moi demain à 9h", _at(4, 9)),
    ("it", "sono occupato fino alle 14:30, chiamami domani alle 9", _at(4, 9)),
    ("pt", "estou ocupado até às 14:30, liga-me amanhã às 9", _at(4, 9)),
    ("nl", "ik ben bezet tot 14:30, bel me morgen om 9 uur", _at(4, 9)),
    ("sv", "jag är upptagen till 14:30, ring mig imorgon klockan 9", _at(4, 9)),
    ("ru", "не звони до 8:30, совещание в пятницу в 10 утра", _at(5, 10)),
])
def test_a_day_behind_the_end_of_another_part(lang, text, expected):
    assert _read(text, lang) == expected
