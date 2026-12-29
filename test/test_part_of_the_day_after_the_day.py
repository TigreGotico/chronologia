"""A clock, a day, and a word for the evening or the night.

The word gives the clock its half of the day.  Macedonian says one word, "во",
before the hour and before the day.  Each time is said on Tuesday 27 June 2017
at 13:04.  The Greek sentence "Κανόνισα να βρεθούμε" is from the chronologia
benchmark; the others are written for this test.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

NOON = datetime(2017, 6, 27, 13, 4)


def read(lang, text):
    found = extract_timespan(text, lang, NOON)
    assert found.span.end.datetime() - found.span.start.datetime() == timedelta(minutes=1)
    return found.span.start.datetime(), found.remainder


@pytest.mark.parametrize("lang,text,day,hour,left", [
    ("en", "at 7 at night tomorrow", 28, 19, ""),
    ("mk", "Концертот е во 11 ноќе во петок.", 30, 23, "Концертот е"),
    ("mk", "Концертот е во 9 вечер во петок.", 30, 21, "Концертот е"),
    ("mk", "Возот доаѓа во 1 ноќе во петок.", 30, 1, "Возот доаѓа"),
    # the word for tonight behind a day
    ("ca", "Truca'm a les 9 demà nit.", 28, 21, "Truca'm"),
    ("ca", "El sopar és a les 10 demà nit", 28, 22, "El sopar és"),
    ("en", "The game is at 8 today this evening.", 27, 20, "The game is"),
    ("nl", "Het concert is om 9 uur dinsdag vanavond.", 27, 21,
     "Het concert is"),
    ("fr", "Rendez-vous à 8 heures mardi ce soir", 27, 20, "Rendez-vous"),
    ("it", "Ci vediamo alle 8 martedì stasera", 27, 20, "Ci vediamo"),
    ("es", "La cena es a las 9 hoy esta noche.", 27, 21, "La cena es"),
    ("pt", "O jantar é às 8 hoje esta noite", 27, 20, "O jantar é"),
    ("sv", "Filmen börjar klockan 8 i dag i kväll.", 27, 20, "Filmen börjar"),
    ("da", "Filmen begynder klokken 8 i dag i aften.", 27, 20,
     "Filmen begynder"),
    ("nb", "Vi sees klokka 8 tirsdag i kveld", 27, 20, "Vi sees"),
])
def test_the_word_gives_the_half_of_the_day(lang, text, day, hour, left):
    assert read(lang, text) == (datetime(2017, 6, day, hour), left)


@pytest.mark.parametrize("lang,text,day,hour,left", [
    ("en", "Call me at 10 on Friday evening.", 30, 22, "Call me"),
    ("en", "at 7 tomorrow at night", 28, 19, ""),
    ("es", "La cena es a las 7 el viernes por la noche.", 30, 19, "La cena es"),
    ("pt", "A festa começa às 6 amanhã à noite.", 28, 18, "A festa começa"),
    ("gl", "A cea é ás 8 o venres de noite.", 30, 20, "A cea é"),
    ("ca", "El sopar és a les 10 divendres al vespre.", 30, 22, "El sopar és"),
    ("ro", "Ne vedem la 10 mâine seară.", 28, 22, "Ne vedem"),
    ("pl", "Przyjdę o 9 jutro wieczorem.", 28, 21, "Przyjdę"),
    ("cs", "Sejdeme se v 10 zítra večer.", 28, 22, "Sejdeme se"),
    ("sk", "Stretneme sa o 10 zajtra večer.", 28, 22, "Stretneme sa"),
    ("bg", "Ще се видим в 10 утре вечер.", 28, 22, "Ще се видим"),
    ("hr", "Vidimo se u 10 sutra navečer.", 28, 22, "Vidimo se"),
    ("hr", "u 7 u petak noću", 30, 19, ""),
    ("sr", "Vidimo se u 10 sutra uveče.", 28, 22, "Vidimo se"),
    ("sl", "Dobimo se ob 10 jutri zvečer.", 28, 22, "Dobimo se"),
    ("et", "Kohtume kell 11 homme õhtul.", 28, 23, "Kohtume"),
    ("el", "Το τρένο φτάνει στις 11 την Παρασκευή το βράδυ.", 30, 23,
     "Το τρένο φτάνει"),
    ("el", "Κανόνισα να βρεθούμε με τη Μαρία στο καφέ της πλατείας στις οκτώ "
     "σήμερα το βράδυ.", 27, 20,
     "Κανόνισα να βρεθούμε με τη Μαρία στο καφέ της πλατείας"),
])
def test_the_word_after_the_day_gives_the_half_of_the_day(lang, text, day, hour, left):
    assert read(lang, text) == (datetime(2017, 6, day, hour), left)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2186")
@pytest.mark.parametrize("lang,text,day,hour,left", [
    ("de", "Der Zug kommt um 11 Uhr am Freitag nachts an.", 30, 23,
     "Der Zug kommt an"),
    ("nl", "De trein komt om 11 uur op vrijdag in de nacht.", 30, 23,
     "De trein komt"),
    ("fr", "Le train arrive à 11 heures vendredi la nuit.", 30, 23,
     "Le train arrive"),
    ("it", "Il treno arriva alle 11 domani di notte.", 28, 23,
     "Il treno arriva"),
    ("sv", "Tåget kommer klockan 11 på fredag på natten.", 30, 23,
     "Tåget kommer"),
    ("da", "Toget kommer klokken 11 på fredag om natten.", 30, 23,
     "Toget kommer"),
    ("nb", "Toget kommer klokka 11 på fredag om natten.", 30, 23,
     "Toget kommer"),
    ("nn", "Toget kjem klokka 11 på fredag om natta.", 30, 23, "Toget kjem"),
    ("mk", "Концертот е во 11 во петок ноќе.", 30, 23, "Концертот е"),
])
def test_a_night_word_that_opens_at_midnight_after_the_day(lang, text, day, hour, left):
    assert read(lang, text) == (datetime(2017, 6, day, hour), left)


# tr "yarın akşam hariç", except tomorrow evening: such a word stands behind
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2186")
@pytest.mark.parametrize("lang,text,day,hour,left", [
    ("tr", "Saat 10 yarın akşam buluşalım.", 28, 22, "buluşalım"),
    ("hu", "10 órakor holnap este találkozunk.", 28, 22, "találkozunk"),
    ("fi", "Nähdään kello 11 huomenna illalla.", 28, 23, "Nähdään"),
])
def test_an_evening_in_a_language_with_postpositions(lang, text, day, hour, left):
    assert read(lang, text) == (datetime(2017, 6, day, hour), left)


@pytest.mark.parametrize("lang,text,left", [
    ("en", "Lunch is at 11 on Friday and at night we travel.",
     "Lunch is and at night we travel"),
    ("en", "Meet me at 11 on Friday. Tonight I sleep.",
     "Meet me Tonight I sleep"),
    ("de", "Um 11 am Freitag, abends schlafe ich.", "abends schlafe ich"),
    ("cs", "přijď v 11 v pátek, v noci nespím", "přijď v noci nespím"),
    ("cs", "oběd v 11 v pátek a v noci vlak", "oběd a v noci vlak"),
    ("sk", "príď o 11 v piatok, v noci nespím", "príď v noci nespím"),
    ("bg", "обяд в 11 в петък и през нощта влак", "обяд и през нощта влак"),
    ("hr", "ručak u 11 u petak i u noći vlak", "ručak i u noći vlak"),
    ("el", "έλα στις 11 την Παρασκευή, το βράδυ θα βρέξει",
     "έλα το βράδυ θα βρέξει"),
])
def test_the_night_of_the_next_clause_stays_out(lang, text, left):
    assert read(lang, text) == (datetime(2017, 6, 30, 11), left)


# No punctuation, as speech recognition gives it: the night belongs to the next
# clause and has a day of its own.
@pytest.mark.parametrize("lang,text,day,hour", [
    ("en", "call me at 7 tomorrow tonight I'm busy", 28, 7),
    ("en", "wake me up at 7 tomorrow last night I overslept", 28, 7),
    ("en", "call me at 10 on Friday this evening I'm busy", 30, 10),
    ("de", "weck mich um 9 Uhr am Freitag letzte Nacht war schlecht", 30, 9),
    ("nl", "wek me om 9 uur morgen vannacht slaap ik slecht", 28, 9),
    ("fr", "réveille-moi à 9 heures demain cette nuit je travaille", 28, 9),
    ("fr", "réveille-moi à 9 heures demain la nuit dernière j'ai mal dormi",
     28, 9),
    ("it", "svegliami alle 9 venerdì questa notte lavoro", 30, 9),
    ("it", "svegliami alle 9 domani la notte scorsa ho dormito male", 28, 9),
    ("es", "despiértame a las 7 mañana esta noche salgo", 28, 7),
    ("ro", "trezește-mă la ora 7 vineri noaptea trecută am dormit prost",
     30, 7),
    ("sv", "väck mig klockan 9 i morgon i natt jobbar jag", 28, 9),
    ("da", "væk mig klokken 9 i morgen i nat arbejder jeg", 28, 9),
    ("nb", "vekk meg klokka 9 i morgen i natt jobber jeg", 28, 9),
    ("nn", "vekk meg klokka 9 i morgon i natt jobbar eg", 28, 9),
    ("en", "wake me up at 7 tomorrow good night", 28, 7),
    ("ro", "trezește-mă la ora 7 mâine noapte bună", 28, 7),
    ("ro", "ne vedem la ora 10 mâine seară bună", 28, 10),
    ("fa", "ساعت 6 فردا شب بخیر", 28, 6),
])
def test_a_night_with_a_day_of_its_own_stays_out(lang, text, day, hour):
    start = datetime(2017, 6, day, hour)
    assert read(lang, text)[0] == start
    assert extract_timespans(text, lang, NOON)[0].span.start.datetime() == start


@pytest.mark.parametrize("lang,text", [
    ("ro", "noapte bună"), ("ro", "seară bună"), ("fa", "شب بخیر")])
def test_a_greeting_alone_names_no_time(lang, text):
    assert extract_timespan(text, lang, NOON) is None
    assert extract_timespans(text, lang, NOON) == []
