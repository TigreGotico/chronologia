# SPDX-License-Identifier: Apache-2.0
"""A part of the day and its clock belong to the one day in front of them in the
clause: "tomorrow we meet in the evening at 8" (#2545).

Said on Monday 1 June 2026.  Each expected date is from the calendar: tomorrow
is 2 June, Friday is 5 June, and in two days is 3 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 14, 22)
DATES = (2, 5, 9, 3)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def june(day, *time):
    return datetime(2026, 6, day, *time)


YESTERDAY = datetime(2026, 5, 31, 20)
TODAY = june(1, 20)

#: The days of DATES; "we meet"; "we have"; "a meeting"; "in the evening";
#: "at 8"; "at 8 in the evening"; "at 20:00".
WORDS = {
    "en": (("tomorrow", "on friday", "on 9 june", "in two days"),
           "we meet", "we have", "a meeting", "in the evening", "at 8",
           "at 8 in the evening", "at 20:00"),
    "de": (("morgen", "am freitag", "am 9. juni", "in zwei tagen"),
           "treffen wir uns", "haben wir", "ein treffen", "am abend", "um 8",
           "um 8 uhr abends", "um 20 uhr"),
    "pt": (("amanhã", "na sexta-feira", "no dia 9 de junho",
            "daqui a dois dias"),
           "encontramo-nos", "temos", "uma reunião", "à noite", "às 8",
           "às 8 da noite", "às 20h00"),
    "es": (("mañana", "el viernes", "el 9 de junio", "en dos días"),
           "nos vemos", "tenemos", "una reunión", "por la noche", "a las 8",
           "a las 8 de la noche", "a las 20:00"),
    "it": (("domani", "venerdì", "il 9 giugno", "tra due giorni"),
           "ci vediamo", "abbiamo", "una riunione", "la sera", "alle 8",
           "alle 8 di sera", "alle 20:00"),
    "pl": (("jutro", "w piątek", "9 czerwca", "za dwa dni"),
           "spotykamy się", "mamy", "spotkanie", "wieczorem", "o 8",
           "o 8 wieczorem", "o 20:00"),
    "cs": (("zítra", "v pátek", "9. června", "za dva dny"),
           "se sejdeme", "máme", "schůzku", "večer", "v 8", "v 8 večer",
           "ve 20:00"),
    "sk": (("zajtra", "v piatok", "9. júna", "o dva dni"),
           "sa stretneme", "máme", "stretnutie", "večer", "o 8", "o 8 večer",
           "o 20:00"),
    "hr": (("sutra", "u petak", "9. lipnja", "za dva dana"),
           "se nalazimo", "imamo", "sastanak", "navečer", "u 8", "u 8 navečer",
           "u 20:00"),
    "sr": (("sutra", "u petak", "9. juna", "za dva dana"),
           "se nalazimo", "imamo", "sastanak", "uveče", "u 8", "u 8 uveče",
           "u 20:00"),
    "sl": (("jutri", "v petek", "9. junija", "čez dva dni"),
           "se dobimo", "imamo", "sestanek", "zvečer", "ob 8", "ob 8 zvečer",
           "ob 20:00"),
    "bg": (("утре", "в петък", "на 9 юни", "след два дни"),
           "се срещаме", "имаме", "среща", "вечерта", "в 8", "в 8 вечерта",
           "в 20:00"),
    "fr": (("demain", "vendredi", "le 9 juin", "dans deux jours"),
           "on se voit", "nous avons", "une réunion", "le soir", "à 8 heures",
           "à 8 heures du soir", "à 20h00"),
    "nl": (("morgen", "vrijdag", "op 9 juni", "over twee dagen"),
           "zien we elkaar", "hebben we", "een vergadering", "'s avonds",
           "om 8 uur", "om 8 uur 's avonds", "om 20:00"),
}


def _sentences(lang):
    """The sentences of ``lang`` with a clock at 20:00, each with its day."""
    days, meet, have, meeting, evening, at, at_evening, at_20 = WORDS[lang]
    for name, day in zip(days, DATES):
        for words in (meet, f"{have} {meeting}"):
            for when in (f"{evening} {at}", at_evening, at_20):
                yield f"{name} {words} {when}", day
        yield f"{name} {have} {evening} {meeting} {at}", day


SENTENCES = [
    pytest.param(lang, text, june(day, 20), id=f"{lang}-{text}",
                 marks=[pytest.mark.xfail(strict=True, reason=ISSUE + "2554")]
                 if "'s avonds een" in text else [])
    for lang in WORDS for text, day in _sentences(lang)]


def starts(text, lang, anchor):
    """The start that each reader gives; ``extract_timespans`` gives a list."""
    span = extract_timespan(text, lang, anchor)
    event = extract_event(text, lang, anchor)
    options = extract_candidates(text, lang, anchor)
    return (span and span.span.start_datetime,
            [m.span.start_datetime
             for m in extract_timespans(text, lang, anchor)],
            event and event.span.start_datetime,
            options and options[0].span.start_datetime)


def agree(when):
    return when, [when], when, when


@pytest.mark.parametrize("lang,text,expected", SENTENCES)
def test_the_clock_is_on_the_day_in_front_of_it(lang, text, expected):
    for hour in HOURS:
        assert starts(text, lang, june(1, hour)) == agree(expected), hour
        assert extract_recurrence(text, lang, june(1, hour)) is None


@pytest.mark.parametrize("lang", WORDS)
def test_a_part_of_the_day_with_no_clock_leaves_the_day(lang):
    days, meet, _have, _meeting, evening, *_ = WORDS[lang]
    for name, day in zip(days, DATES):
        for hour in HOURS:
            got = extract_timespan(f"{name} {meet} {evening}", lang,
                                   june(1, hour))
            assert got.span.start_datetime.date() == june(day).date()


@pytest.mark.parametrize("lang,text,expected", [
    # the day is not the first word, or a comma follows it
    ("en", "we meet tomorrow at the cinema in the evening at 8", june(2, 20)),
    ("de", "wir treffen uns morgen im kino am abend um 8", june(2, 20)),
    ("es", "nos vemos mañana en el cine por la noche a las 8", june(2, 20)),
    ("sk", "stretneme sa zajtra v kine večer o 8", june(2, 20)),
    ("en", "tomorrow, we meet in the evening at 8", june(2, 20)),
    ("pl", "w piątek, spotykamy się wieczorem o 8", june(5, 20)),
    ("es", "el viernes, nos vemos por la noche a las 8", june(5, 20)),
    # another part of the day
    ("en", "tomorrow we meet in the morning at 8", june(2, 8)),
    ("en", "tomorrow we meet in the afternoon at 3", june(2, 15)),
    ("es", "mañana nos vemos por la mañana a las 9", june(2, 9)),
    ("es", "mañana salimos de madrugada a las 3", june(2, 3)),
    ("pt", "amanhã encontramo-nos à tarde às 3", june(2, 15)),
    # a past day, today, and a holiday
    ("en", "yesterday we met in the evening at 8", YESTERDAY),
    ("en", "today we meet in the evening at 8", TODAY),
    ("en", "christmas day we eat in the evening at 8",
     datetime(2026, 12, 25, 20)),
    # the first date of a weekly rule
    ("en", "every friday we meet in the evening at 8", june(5, 20)),
    # other languages
    ("ru", "завтра мы встречаемся вечером в 8", june(2, 20)),
    ("uk", "завтра ми зустрічаємось увечері о 8", june(2, 20)),
    ("sv", "i morgon träffas vi på kvällen klockan 8", june(2, 20)),
    ("ca", "demà ens veiem al vespre a les 8", june(2, 20)),
    ("ro", "mâine ne vedem seara la 8", june(2, 20)),
])
def test_other_sentences_with_one_day_in_front(lang, text, expected):
    for hour in HOURS:
        assert starts(text, lang, june(1, hour)) == agree(expected), hour


#: The night of a day goes on into the next: "tomorrow at night at 2".
@pytest.mark.parametrize("time", [(0, 30), (3,), (9,), (14,), (22,)])
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "tomorrow at night at 2", june(3, 2)),
    ("en", "tomorrow we meet at night at 2", june(3, 2)),
    ("en", "tomorrow we have at night a call at 2", june(3, 2)),
    ("en", "on friday we meet at night at 2", june(6, 2)),
    ("en", "tomorrow we meet at night at 11", june(2, 23)),
    ("en", "tomorrow we meet at night at 12", june(3)),
    ("de", "morgen fahren wir in der nacht um 2", june(3, 2)),
    ("it", "domani partiamo di notte alle 2", june(3, 2)),
    ("fr", "demain nous partons la nuit à 2 heures", june(3, 2)),
    ("pl", "jutro jedziemy w nocy o 2", june(3, 2)),
    ("cs", "zítra jedeme v noci ve 2", june(3, 2)),
    ("sk", "zajtra ideme v noci o 2", june(3, 2)),
    ("hr", "sutra idemo noću u 2", june(3, 2)),
    ("sr", "sutra idemo noću u 2", june(3, 2)),
    ("sl", "jutri gremo ponoči ob 2", june(3, 2)),
    ("bg", "утре тръгваме през нощта в 2", june(3, 2)),
])
def test_the_night_of_the_day_in_front(lang, text, expected, time):
    assert starts(text, lang, june(1, *time)) == agree(expected)


@pytest.mark.parametrize("lang,text,rule", [
    ("en", "every friday we meet in the evening at 8",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=20"),
    ("en", "every day we meet in the evening at 8", "FREQ=DAILY;BYHOUR=20"),
    ("en", "every monday and friday we meet in the evening at 8",
     "FREQ=WEEKLY;BYDAY=MO,FR;BYHOUR=20"),
    ("de", "jeden freitag treffen wir uns am abend um 8",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=20"),
    ("pl", "codziennie jemy wieczorem o 8", "FREQ=DAILY;BYHOUR=20"),
    ("bg", "всеки петък се срещаме вечерта в 8",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=20"),
])
def test_a_weekly_rule_keeps_its_hour(lang, text, rule):
    for hour in HOURS:
        got = extract_recurrence(text, lang, june(1, hour))
        assert got.recurrence.to_string() == rule


#: "|" is the comma of the written sentence.  Speech recognition writes none.
#: The day is the one that the sentence with no comma gives.
APART = [
    ("en", "tomorrow i am off| call me in the evening at 8", june(2, 20)),
    ("en", "i got a letter yesterday| the bar opens in the evening at 8",
     YESTERDAY),
    ("en", "the exam is on friday| call me in the evening at 8", june(5, 20)),
    ("en", "yesterday i was ill| we eat in the evening at 8", YESTERDAY),
    ("de", "gestern kam ein brief| die bar öffnet am abend um 8", YESTERDAY),
    ("de", "gestern war ich krank| wir essen am abend um 8", YESTERDAY),
    ("pt", "amanhã estou de folga| liga-me à noite às 8", june(2, 20)),
    ("pt", "ontem recebi uma carta| o bar abre à noite às 8", YESTERDAY),
    ("pt", "ontem estive doente| jantamos à noite às 8", YESTERDAY),
    ("es", "mañana estoy libre| llámame por la noche a las 8", june(2, 20)),
    ("es",
     "ayer recibí una carta| el bar abre por la noche a las 8",
     YESTERDAY),
    ("es",
     "el examen es el viernes| llámame por la noche a las 8",
     june(5, 20)),
    ("es", "ayer estuve enfermo| cenamos por la noche a las 8", YESTERDAY),
    ("it", "domani sono libero| chiamami la sera alle 8", june(2, 20)),
    ("it",
     "ieri ho ricevuto una lettera| il bar apre la sera alle 8",
     YESTERDAY),
    ("it", "l'esame è venerdì| chiamami la sera alle 8", june(5, 20)),
    ("it", "ieri ero malato| ceniamo la sera alle 8", YESTERDAY),
    ("pl", "jutro mam wolne| zadzwoń wieczorem o 8", june(2, 20)),
    ("pl", "wczoraj dostałem list| bar otwiera się wieczorem o 8", YESTERDAY),
    ("pl", "egzamin jest w piątek| zadzwoń wieczorem o 8", june(5, 20)),
    ("pl", "wczoraj byłem chory| jemy wieczorem o 8", YESTERDAY),
    ("cs", "zítra mám volno| zavolej mi večer v 8", june(2, 20)),
    ("cs", "včera přišel dopis| bar otevírá večer v 8", YESTERDAY),
    ("cs", "zkouška je v pátek| zavolej mi večer v 8", june(5, 20)),
    ("cs", "včera jsem byl nemocný| jíme večer v 8", YESTERDAY),
    ("sk", "zajtra mám voľno| zavolaj mi večer o 8", june(2, 20)),
    ("sk", "včera prišiel list| bar otvára večer o 8", YESTERDAY),
    ("sk", "skúška je v piatok| zavolaj mi večer o 8", june(5, 20)),
    ("sk", "včera som bol chorý| jeme večer o 8", YESTERDAY),
    ("hr", "sutra sam slobodan| nazovi me navečer u 8", june(2, 20)),
    ("hr", "jučer je stiglo pismo| bar se otvara navečer u 8", YESTERDAY),
    ("hr", "ispit je u petak| nazovi me navečer u 8", june(5, 20)),
    ("hr", "jučer sam bio bolestan| jedemo navečer u 8", YESTERDAY),
    ("sr", "sutra sam slobodan| pozovi me uveče u 8", june(2, 20)),
    ("sr", "juče je stiglo pismo| bar se otvara uveče u 8", YESTERDAY),
    ("sr", "ispit je u petak| pozovi me uveče u 8", june(5, 20)),
    ("sr", "juče sam bio bolestan| jedemo uveče u 8", YESTERDAY),
    ("sl", "jutri sem prost| pokliči me zvečer ob 8", june(2, 20)),
    ("sl", "včeraj je prišlo pismo| bar se odpre zvečer ob 8", YESTERDAY),
    ("sl", "izpit je v petek| pokliči me zvečer ob 8", june(5, 20)),
    ("sl", "včeraj sem bil bolan| jemo zvečer ob 8", YESTERDAY),
    ("bg", "утре съм свободен| обади ми се вечерта в 8", june(2, 20)),
    ("bg", "вчера дойде писмо| барът отваря вечерта в 8", YESTERDAY),
    ("bg", "изпитът е в петък| обади ми се вечерта в 8", june(5, 20)),
    ("bg", "вчера бях болен| ядем вечерта в 8", YESTERDAY),
]


@pytest.mark.parametrize("lang,text,_day", APART)
def test_a_comma_keeps_the_evening_apart_from_the_day(lang, text, _day):
    for hour in HOURS:
        # the next evening at 8
        evening = TODAY + timedelta(days=hour > 20)
        got = starts(text.replace("|", ","), lang, june(1, hour))
        assert (got[0], *got[2:]) == (evening,) * 3, hour
        assert len(got[1]) == 2 and got[1][1] == evening, hour


@pytest.mark.parametrize("lang,text,day", APART)
def test_with_no_comma_the_evening_is_on_the_day(lang, text, day):
    for hour in HOURS:
        assert starts(text.replace("|", ""), lang, june(1, hour)) \
            == agree(day), hour


#: The words that leave the day out or make it a bound; the evening is today's.
GOVERNED = [
    ("en", "except friday we eat in the evening at 8"),
    ("en", "except on friday we eat in the evening at 8"),
    ("de", "außer freitag essen wir am abend um 8"),
    ("pt", "exceto sexta-feira jantamos à noite às 8"),
    ("es", "salvo el viernes cenamos por la noche a las 8"),
    ("fr", "sauf vendredi nous mangeons le soir à 8 heures"),
    ("it", "tranne venerdì ceniamo la sera alle 8"),
    ("pl", "oprócz piątku jemy wieczorem o 8"),
    ("cs", "kromě pátku jíme večer v 8"),
    ("sk", "okrem piatku jeme večer o 8"),
    ("hr", "osim petka jedemo navečer u 8"),
    ("sr", "osim petka jedemo uveče u 8"),
    ("sl", "razen petka jemo zvečer ob 8"),
    ("bg", "освен петък ядем вечерта в 8"),
    ("ru", "кроме пятницы мы ужинаем вечером в 8"),
    ("uk", "крім п'ятниці ми вечеряємо увечері о 8"),
    ("en", "instead of tomorrow we meet in the evening at 8"),
    ("en", "instead of the 5th we meet in the evening at 8"),
    ("de", "statt morgen essen wir am abend um 8"),
    ("pt", "em vez de amanhã jantamos à noite às 8"),
    ("it", "invece di domani ceniamo la sera alle 8"),
    ("ro", "în loc de mâine luăm cina seara la 8"),
    ("sv", "i stället för fredag äter vi på kvällen klockan 8"),
    ("pl", "zamiast jutro jemy wieczorem o 8"),
    ("hr", "umjesto sutra jedemo navečer u 8"),
    ("sr", "umesto sutra jedemo uveče u 8"),
    ("bg", "вместо утре ядем вечерта в 8"),
    ("ru", "вместо завтра мы ужинаем вечером в 8"),
    ("uk", "замість завтра ми вечеряємо увечері о 8"),
    ("en", "before friday we meet in the evening at 8"),
    ("en", "by friday i need the report call me in the evening at 8"),
    ("en", "from tomorrow we eat in the evening at 8"),
]


@pytest.mark.parametrize("lang,text", GOVERNED)
def test_a_day_that_a_word_governs_does_not_take_the_evening(lang, text):
    for hour in HOURS:
        evening = TODAY + timedelta(days=hour > 20)
        got = starts(text, lang, june(1, hour))
        assert (got[0], got[1][-1], *got[2:]) == (evening,) * 4, hour


def test_but_opens_a_clause():
    text = "we stay home but on friday we eat out in the evening at 8"
    for hour in HOURS:
        assert starts(text, "en", june(1, hour)) == agree(june(5, 20))


#: The word of a rule that governs the day leaves the rule its hour.
RULES = [
    ("en", "every day but tomorrow we eat in the evening at 8"),
    ("en", "every day except friday we eat in the evening at 8"),
    ("en", "every day before friday we eat in the evening at 8"),
    ("en", "every day until friday take the pills in the evening at 8"),
    ("de", "jeden tag bis freitag nimm die tabletten am abend um 8"),
    ("pt", "todos os dias até sexta-feira toma os comprimidos à noite às 8"),
    ("es", "todos los días hasta el viernes toma las pastillas por la noche"
           " a las 8"),
    ("fr", "tous les jours jusqu'à vendredi prends les médicaments le soir à"
           " 8 heures"),
    ("it", "ogni giorno fino a venerdì prendi le pillole la sera alle 8"),
    ("pl", "codziennie do piątku bierz tabletki wieczorem o 8"),
    ("cs", "každý den do pátku ber léky večer v 8"),
    ("sk", "každý deň do piatku ber lieky večer o 8"),
    ("hr", "svaki dan do petka uzimaj lijekove navečer u 8"),
    ("sr", "svaki dan do petka uzimaj lekove uveče u 8"),
    ("sl", "vsak dan do petka jemlji zdravila zvečer ob 8"),
    ("bg", "всеки ден до петък взимай лекарствата вечерта в 8"),
    ("ru", "каждый день до пятницы принимай лекарства вечером в 8"),
    ("uk", "кожен день до п'ятниці приймай ліки увечері о 8"),
]


@pytest.mark.parametrize("lang,text", RULES)
def test_a_rule_with_a_governed_day_keeps_its_hour(lang, text):
    for hour in HOURS:
        evening = TODAY + timedelta(days=hour > 20)
        got = starts(text, lang, june(1, hour))
        # the rule has its first date on the day of the anchor
        assert (got[0], got[1][-1], got[2]) == (evening, evening, TODAY), hour
        rule = extract_recurrence(text, lang, june(1, hour)).recurrence
        assert (rule.freq, rule.byhour) == ("DAILY", (20,)), hour


def test_a_weekly_rule_with_an_end_keeps_its_hour():
    text = "every monday until 30 june we train in the evening at 7"
    for hour in HOURS:
        rule = extract_recurrence(text, "en", june(1, hour)).recurrence
        assert (rule.byday, rule.byhour) == (((None, 0),), (19,))


@pytest.mark.parametrize("lang,text,day", [
    # a comma behind a day that does not open the text
    ("en", "dentist tomorrow, dinner in the evening at 8", june(2)),
    # the day has a part of its own
    ("en", "tomorrow morning we work we eat in the evening at 8",
     june(2, 6)),
    ("en", "tomorrow in the morning we work we eat in the evening at 8",
     june(2, 6)),
])
def test_two_mentions_at_each_hour(lang, text, day):
    for hour in HOURS:
        assert [m.span.start_datetime
                for m in extract_timespans(text, lang, june(1, hour))] \
            == [day, TODAY + timedelta(days=hour > 20)], hour


def test_a_clock_of_the_next_sentence_leaves_the_evening():
    text = "tomorrow i work, in the evening i rest. the bus leaves at 8"
    for hour in HOURS:
        mentions = extract_timespans(text, "en", june(1, hour))
        assert len(mentions) == 3, hour
        assert mentions[1].span.start_datetime == june(1, 18), hour


@pytest.mark.parametrize("comma", ["", ","])
@pytest.mark.parametrize("lang,text", [
    ("en", "friday i leave| this evening at 8"),
    ("en", "the exam is tomorrow| so tonight at 8 i study"),
    ("en", "tomorrow i am off| call me tonight at 8"),
    ("en", "the exam is on friday| we meet this evening at 8"),
    ("de", "die prüfung ist morgen| also lerne ich heute abend um 8"),
    ("de", "morgen habe ich frei| ruf mich heute abend um 8 an"),
    ("de", "die prüfung ist am freitag| wir treffen uns heute abend um 8"),
    ("pt", "o exame é amanhã| por isso hoje à noite às 8 estudo"),
    ("pt", "amanhã estou de folga| liga-me hoje à noite às 8"),
    ("pt", "o exame é na sexta-feira| encontramo-nos esta noite às 8"),
    ("es", "el examen es mañana| así que esta noche a las 8 estudio"),
    ("es", "mañana estoy libre| llámame esta noche a las 8"),
    ("es", "el examen es el viernes| nos vemos esta noche a las 8"),
    ("it", "l'esame è domani| quindi stasera alle 8 studio"),
    ("it", "domani sono libero| chiamami stasera alle 8"),
    ("it", "l'esame è venerdì| ci vediamo questa sera alle 8"),
    ("pl", "egzamin jest jutro| więc dziś wieczorem o 8 się uczę"),
    ("pl", "jutro mam wolne| zadzwoń dziś wieczorem o 8"),
    ("pl", "egzamin jest w piątek| spotykamy się dziś wieczorem o 8"),
    ("cs", "zkouška je zítra| tak se dnes večer v 8 učím"),
    ("cs", "zítra mám volno| zavolej mi dnes večer v 8"),
    ("cs", "zkouška je v pátek| sejdeme se dnes večer v 8"),
    ("sk", "skúška je zajtra| tak sa dnes večer o 8 učím"),
    ("sk", "zajtra mám voľno| zavolaj mi dnes večer o 8"),
    ("sk", "skúška je v piatok| stretneme sa dnes večer o 8"),
    ("sl", "izpit je v petek| dobimo se danes zvečer ob 8"),
    ("bg", "изпитът е утре| затова тази вечер в 8 уча"),
    ("bg", "утре съм свободен| обади ми се тази вечер в 8"),
])
def test_tonight_has_a_day_of_its_own(lang, text, comma):
    for hour in (9, 14):
        got = starts(text.replace("|", comma), lang, june(1, hour))
        assert (got[0], *got[2:]) == (TODAY,) * 3, hour
        assert got[1][-1] == TODAY


@pytest.mark.parametrize("lang,text,expected", [
    # the word that joins two references, two days, a longer period
    ("en", "the bar opens on friday and in the evening at 8 we eat", TODAY),
    ("en", "tomorrow and on friday we meet in the evening at 8", TODAY),
    ("en", "next week we meet in the evening at 8", TODAY),
    ("en", "in june we meet in the evening at 8", TODAY),
    # a clock that does not close the clause, and a past night
    ("en", "tomorrow he said in the evening at 8 he left", TODAY),
    ("en", "tomorrow i send what you wrote last night at 8", TODAY),
    ("en", "tomorrow, not in the evening at 8", None),
    ("en", "yesterday i was ill and in the evening we have a meeting at 8",
     TODAY),
])
def test_no_day_takes_the_clock(lang, text, expected):
    got = extract_timespan(text, lang, june(1, 9))
    assert (got and got.span.start_datetime) == expected


@pytest.mark.parametrize("text", [
    "in june we meet in the evening at 8",
    "in two weeks we meet in the evening at 8",
])
def test_a_longer_period_does_not_take_the_evening(text):
    for hour in HOURS:
        got = extract_timespan(text, "en", june(1, hour))
        assert got.span.start_datetime == TODAY + timedelta(days=hour > 20)


@pytest.mark.xfail(strict=True, reason=ISSUE + "2554")
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "tomorrow we meet in the evening at 8 at the cinema", june(2, 20)),
    ("es", "mañana nos vemos por la noche a las 8 en el cine", june(2, 20)),
    ("bg", "утре се срещаме вечерта в 8 пред киното", june(2, 20)),
    ("en", "on friday, 5 june, we meet in the evening at 8", june(5, 20)),
    ("it", "ci vediamo domani al cinema la sera alle 8", june(2, 20)),
    ("it", "ci vediamo domani al cinema alle 20:00", june(2, 20)),
])
def test_the_clock_that_still_loses_its_day(lang, text, expected):
    assert starts(text, lang, june(1, 9)) == agree(expected)


@pytest.mark.xfail(strict=True, reason=ISSUE + "2001")
def test_the_end_of_a_rule_takes_its_clock():
    rule = extract_recurrence("every day until friday take the pills at 20:00",
                              "en", june(1, 9)).recurrence
    assert rule.byhour == (20,)


@pytest.mark.xfail(strict=True, reason=ISSUE + "2571")
@pytest.mark.parametrize("lang,text", [
    ("en", "the friday report is late call me in the evening at 8"),
    ("en", "call robinson about the friday meeting in the evening at 8"),
    ("en", "play the film tomorrow never dies in the evening at 8"),
    # "instead of tomorrow"
    ("cs", "místo zítra jíme večer v 8"),
    ("sk", "namiesto zajtra jeme večer o 8"),
    ("sl", "namesto jutri jemo zvečer ob 8"),
])
def test_a_day_that_names_something_else(lang, text):
    got = extract_timespan(text, lang, june(1, 9))
    assert got.span.start_datetime == TODAY
