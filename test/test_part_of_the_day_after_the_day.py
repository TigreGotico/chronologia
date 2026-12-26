"""A clock, a day, and then the word for the evening or the night.

"At 7 tomorrow at night" reads as "at 7 at night tomorrow" does: the word gives
the clock its half of the day in both orders.  Each time is said on Tuesday 27
June 2017 at 13:04.  The Greek sentence "Κανόνισα να βρεθούμε" is from the
chronologia benchmark; the others are written for this test.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

NOON = datetime(2017, 6, 27, 13, 4)


def read(lang, text):
    found = extract_timespan(text, lang, NOON)
    assert found.span.end.datetime() - found.span.start.datetime() == timedelta(minutes=1)
    return found.span.start.datetime(), found.remainder


@pytest.mark.parametrize("lang,text,day,hour,left", [
    ("en", "Call me at 10 on Friday evening.", 30, 22, "Call me"),
    ("en", "at 7 tomorrow at night", 28, 19, ""),
    ("en", "at 7 at night tomorrow", 28, 19, ""),
    ("de", "Der Zug kommt um 11 Uhr am Freitag nachts an.", 30, 23,
     "Der Zug kommt an"),
    ("nl", "De trein komt om 11 uur op vrijdag in de nacht.", 30, 23,
     "De trein komt"),
    ("es", "La cena es a las 7 el viernes por la noche.", 30, 19, "La cena es"),
    ("fr", "Le train arrive à 11 heures vendredi la nuit.", 30, 23,
     "Le train arrive"),
    ("it", "Il treno arriva alle 11 domani di notte.", 28, 23,
     "Il treno arriva"),
    ("pt", "A festa começa às 6 amanhã à noite.", 28, 18, "A festa começa"),
    ("gl", "A cea é ás 8 o venres de noite.", 30, 20, "A cea é"),
    ("ca", "El sopar és a les 10 divendres al vespre.", 30, 22, "El sopar és"),
    ("ro", "Ne vedem la 10 mâine seară.", 28, 22, "Ne vedem"),
    ("sv", "Tåget kommer klockan 11 på fredag på natten.", 30, 23,
     "Tåget kommer"),
    ("da", "Toget kommer klokken 11 på fredag om natten.", 30, 23,
     "Toget kommer"),
    ("nb", "Toget kommer klokka 11 på fredag om natten.", 30, 23,
     "Toget kommer"),
    ("nn", "Toget kjem klokka 11 på fredag om natta.", 30, 23, "Toget kjem"),
    ("pl", "Przyjdę o 9 jutro wieczorem.", 28, 21, "Przyjdę"),
    ("cs", "Sejdeme se v 10 zítra večer.", 28, 22, "Sejdeme se"),
    ("sk", "Stretneme sa o 10 zajtra večer.", 28, 22, "Stretneme sa"),
    ("bg", "Ще се видим в 10 утре вечер.", 28, 22, "Ще се видим"),
    ("hr", "Vidimo se u 10 sutra navečer.", 28, 22, "Vidimo se"),
    ("hr", "u 7 u petak noću", 30, 19, ""),
    ("sr", "Vidimo se u 10 sutra uveče.", 28, 22, "Vidimo se"),
    ("mk", "Концертот е во 11 ноќе во петок.", 30, 23, "Концертот е"),
    ("mk", "Концертот е во 11 во петок ноќе.", 30, 23, "Концертот е"),
    ("sl", "Dobimo se ob 10 jutri zvečer.", 28, 22, "Dobimo se"),
    ("et", "Kohtume kell 11 homme õhtul.", 28, 23, "Kohtume"),
    ("fi", "Nähdään kello 11 huomenna illalla.", 28, 23, "Nähdään"),
    ("el", "Το τρένο φτάνει στις 11 την Παρασκευή το βράδυ.", 30, 23,
     "Το τρένο φτάνει"),
    ("el", "Κανόνισα να βρεθούμε με τη Μαρία στο καφέ της πλατείας στις οκτώ "
     "σήμερα το βράδυ.", 27, 20,
     "Κανόνισα να βρεθούμε με τη Μαρία στο καφέ της πλατείας"),
    ("tr", "Saat 10 yarın akşam buluşalım.", 28, 22, "buluşalım"),
    ("hu", "10 órakor holnap este találkozunk.", 28, 22, "találkozunk"),
])
def test_the_word_after_the_day_gives_the_half_of_the_day(lang, text, day, hour, left):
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
