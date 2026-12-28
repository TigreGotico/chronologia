"""A part of the day further on in the clause names the half of the day of the
clock before it: "see you at 8 in the cinema tonight" is 20:00.

Anchors are Monday 1 June 2026 at 07:00, 09:00, 14:00 and 22:00.  Tuesday is
the 2nd and Friday the 5th.  "tonight" is the evening of the 1st at each
anchor.  Issue: https://github.com/TigreGotico/chronologia/issues/2391
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

HOURS = pytest.mark.parametrize("anchor", [7, 9, 14, 22])


def _read(lang, text, anchor):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, anchor))
    return got and (got.span.start.datetime(), got.span.end.datetime(),
                    got.remainder)


def _minute(day, hour, minute=0):
    start = datetime(2026, 6, day, hour, minute)
    return start, start + timedelta(minutes=1)


# lang, text, day, hour, minute, remainder
TODAY = [
    ("en", "see you at 8 in the cinema tonight", 20, 0, "see you in the cinema"),
    ("en", "see you at 9 in the cinema tonight", 21, 0, "see you in the cinema"),
    ("en", "see you at 11 in the cinema tonight", 23, 0, "see you in the cinema"),
    ("en", "see you at 8:30 in the cinema tonight", 20, 30, "see you in the cinema"),
    ("en", "see you at 9 at anna's place this evening", 21, 0, "see you at anna's place"),
    ("en", "dinner at 8 with anna tonight", 20, 0, "dinner with anna"),
    ("en", "book a table at 8 for two people tonight", 20, 0, "book a table for two people"),
    ("en", "see you at 8 in the cinema tonight with anna", 20, 0, "see you in the cinema with anna"),
    ("en", "remind me at 9 about the concert tonight", 21, 0, "remind me about the concert"),
    ("en", "at 8 i need the tickets for tonight", 20, 0, "i need the tickets for"),
    ("en", "meet me at 4 in the park this afternoon", 16, 0, "meet me in the park"),
    ("en", "meet me at 9 in the park this morning", 9, 0, "meet me in the park"),
    ("en", "let's move the team huddle to five o'clock this afternoon so everyone can make it",
     17, 0, "let's move the team huddle to so everyone can make it"),
    ("en", "eight o'clock this evening", 20, 0, ""),
    ("de", "wir sehen uns um 8 im kino heute abend", 20, 0, "wir sehen uns im kino"),
    ("de", "wir sehen uns um 9 uhr im kino heute abend", 21, 0, "wir sehen uns im kino"),
    ("de", "erinnere mich um 11 an die wäsche heute abend", 23, 0, "erinnere mich an die wäsche"),
    ("de", "reservier einen tisch um 8 für zwei personen heute abend", 20, 0,
     "reservier einen tisch für zwei personen"),
    ("de", "treffen um 4 im park heute nachmittag", 16, 0, "treffen im park"),
    ("fr", "on se voit à 8 heures au cinéma ce soir", 20, 0, "on se voit au cinéma"),
    ("fr", "rappelle-moi à 9 heures d'appeler maman ce soir", 21, 0, "rappelle-moi d'appeler maman"),
    ("fr", "réserve une table à 8 heures pour deux personnes ce soir", 20, 0,
     "réserve une table pour deux personnes"),
    ("es", "nos vemos a las 8 en el cine esta noche", 20, 0, "nos vemos en el cine"),
    ("es", "recuérdame a las 9 llamar a mamá esta noche", 21, 0, "recuérdame llamar a mamá"),
    ("es", "quedamos a las tres de esta tarde", 15, 0, "quedamos"),
    ("pt", "lembra-me às 9 de ligar à mãe esta noite", 21, 0, "lembra-me de ligar à mãe"),
    ("it", "cena alle 8 con anna stasera", 20, 0, "cena con anna"),
    ("nl", "we zien elkaar om 8 uur in de bioscoop vanavond", 20, 0, "we zien elkaar in de bioscoop"),
    ("nl", "herinner me om 9 uur om mama te bellen vanavond", 21, 0, "herinner me om mama te bellen"),
    ("nl", "reserveer een tafel om 8 uur voor twee vanavond", 20, 0, "reserveer een tafel voor twee"),
    ("sv", "vi ses klockan 8 på bion ikväll", 20, 0, "vi ses på bion"),
    ("pl", "widzimy się o 8 w kinie dziś wieczorem", 20, 0, "widzimy się w kinie"),
    ("ru", "встречаемся в 8 в кино сегодня вечером", 20, 0, "встречаемся в кино"),
    ("uk", "зустрічаємося о 8 в кіно сьогодні ввечері", 20, 0, "зустрічаємося в кіно"),
    ("cs", "sejdeme se v 9 v kině dnes večer", 21, 0, "sejdeme se v kině"),
    ("sk", "stretneme sa o 8 v kine dnes večer", 20, 0, "stretneme sa v kine"),
    ("bg", "ще се видим в седем часа тази вечер пред театъра", 19, 0, "ще се видим пред театъра"),
    ("ca", "ens veiem a les 8 al cinema aquesta nit", 20, 0, "ens veiem al cinema"),
    ("gl", "vémonos ás 8 no cine esta noite", 20, 0, "vémonos no cine"),
    ("hu", "találkozunk 8-kor a moziban ma este", 20, 0, "találkozunk a moziban"),
    ("tr", "saat 8'de sinemada görüşürüz bu akşam", 20, 0, "sinemada görüşürüz"),
]


@HOURS
@pytest.mark.parametrize("lang,text,hour,minute,rest", TODAY)
def test_a_part_of_today_behind_the_clock(lang, text, hour, minute, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(1, hour, minute), rest)


@HOURS
@pytest.mark.parametrize("lang,text,day,hour,rest", [
    ("en", "see you at 8 in the cinema tomorrow night", 2, 20, "see you in the cinema"),
    ("en", "see you at 11 in the cinema tomorrow night", 2, 23, "see you in the cinema"),
    ("en", "at 8 tomorrow night", 2, 20, ""),
    ("en", "we meet at 9 in the pub on friday evening", 5, 21, "we meet in the pub"),
    ("en", "we meet at 8 in the pub friday night", 5, 20, "we meet in the pub"),
    ("de", "wir sehen uns um 8 im kino morgen abend", 2, 20, "wir sehen uns im kino"),
    ("fr", "on se voit à 8 heures au cinéma demain soir", 2, 20, "on se voit au cinéma"),
    ("es", "nos vemos a las 8 en el cine mañana por la noche", 2, 20, "nos vemos en el cine"),
    ("en", "see you at 3 in the club tonight", 2, 3, "see you in the club"),
    ("en", "see you at 12 in the club tonight", 2, 0, "see you in the club"),
])
def test_a_part_of_another_day_behind_the_clock(lang, text, day, hour, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(day, hour), rest)


@pytest.mark.parametrize("anchor,day", [(7, 1), (9, 1), (14, 1), (22, 2)])
@pytest.mark.parametrize("lang,text,rest", [
    ("en", "see you at 8 in the cinema in the evening", "see you in the cinema"),
    ("hr", "vidimo se u 8 u kinu navečer", "vidimo se u kinu"),
    ("nb", "vi ses klokka 8 på kinoen i kveld", "vi ses på kinoen"),
])
def test_a_plain_evening_is_the_next_one(lang, text, rest, anchor, day):
    assert _read(lang, text, anchor) == (*_minute(day, 20), rest)


@HOURS
@pytest.mark.parametrize("text,hour,rest", [
    ("remind me at 8 to call mum tonight", 20, "remind me to call mum"),
    ("remind me at 9 to take the bins out tonight please", 21,
     "remind me to take the bins out please"),
    ("remind me at 11 to lock the door this evening", 23, "remind me to lock the door"),
    ("remind me at 9 to feed the cat this morning", 9, "remind me to feed the cat"),
])
def test_the_to_of_a_verb_is_no_range(text, hour, rest, anchor):
    assert _read("en", text, anchor) == (*_minute(1, hour), rest)


def test_the_to_of_a_verb_between_two_days_is_no_range():
    assert _read("en", "remind me tomorrow to call mum on friday", 9)[:2] == (
        datetime(2026, 6, 2), datetime(2026, 6, 3))


@pytest.mark.parametrize("text,end", [
    ("monday to friday", datetime(2026, 6, 6)),
    ("monday to and including friday", datetime(2026, 6, 6)),
    ("9 to about 5 pm", datetime(2026, 6, 1, 17, 1)),
    ("9 to roughly 5 pm", datetime(2026, 6, 1, 17, 1)),
    ("june 1 to maybe june 10", datetime(2026, 6, 11)),
])
def test_an_adverb_before_the_end_keeps_the_range(text, end):
    assert _read("en", text, 7)[1] == end


# the part of the day belongs to another clause, to a noun or to another hour
@pytest.mark.parametrize("lang,text,anchor,day,hour", [
    ("en", "wake me at 8 and we leave tonight", 14, 2, 8),
    ("en", "at 8 i call you, tonight i cook", 14, 2, 8),
    ("en", "i get up at 7 because i work tonight", 14, 2, 7),
    ("en", "he said at 9 that he leaves tonight", 7, 1, 9),
    ("en", "see you at 8 am in the cinema tonight", 14, 2, 8),
    ("en", "maria fixed the faucet at 9 am, so the morning coffee tasted sweeter", 14, 2, 9),
    ("en", "at 15:30 we talk about the party tonight", 9, 1, 15),
    ("en", "remind me at 9, i cook tonight", 7, 1, 9),
    ("en", "call me at 7 tomorrow tonight i'm busy", 9, 2, 7),
    ("fr", "réunion à 9 heures, pense aux maquettes avant de partir ce soir", 7, 1, 9),
    ("fr", "le facteur repasse à quinze heures pour le colis ce matin", 9, 1, 15),
])
def test_a_part_of_the_day_of_something_else(lang, text, anchor, day, hour):
    start = _read(lang, text, anchor)[0]
    assert (start.day, start.hour) == (day, hour)


@HOURS
@pytest.mark.xfail(strict=True, reason="#2391: nothing in the clause says that the trip is tonight and the clock is not")
def test_the_evening_of_the_trip_is_not_the_hour_of_the_alarm(anchor):
    day = 1 if anchor == 7 else 2
    assert _read("en", "wake me at 8 to pack for the trip tonight", anchor)[:2] == _minute(day, 8)
