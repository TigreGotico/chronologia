"""A clock and a day that stand in two clauses, or in one."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)      # a Wednesday


def start_of(text, lang):
    return extract_timespan(text, lang, NOW).span.start


def spans(text, lang):
    return [(mention.span.start, mention.span.end) for mention in extract_timespans(text, lang, NOW)]


@pytest.mark.parametrize("lang, text", [
    ("en", "remind me at one that the exam is on friday"),
    ("de", "erinnere mich um eins dass die prüfung am freitag ist"),
    ("es", "avísame a la una que el examen es el viernes"),
    ("pt", "lembra-me à uma que o exame é na sexta"),
    ("it", "ricordami all'una che l'esame è venerdì"),
    ("fi", "muistuta minua kello yksi että koe on perjantaina"),
    ("nl", "herinner me om één dat het examen vrijdag is"),
    ("sv", "påminn mig klockan ett att provet är på fredag"),
    ("pl", "przypomnij mi o pierwszej że egzamin jest w piątek"),
    ("cs", "připomeň mi v jednu že zkouška je v pátek"),
    ("ro", "amintește-mi la unu că examenul este vineri"),
    ("ca", "recorda'm a la una que l'examen és divendres"),
    ("gl", "lémbrame á unha que o exame é o venres"),
    ("hu", "emlékeztess egykor hogy pénteken vizsga van"),
    ("tr", "saat birde annemi ara cuma sınavım var"),
    ("el", "θύμισέ μου στη μία ότι η εξέταση είναι την παρασκευή"),
    ("hr", "podsjeti me u jedan da je ispit u petak"),
])
def test_one_behind_a_clock_word_is_a_clock(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 13)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "tomorrow we leave at one sharp", datetime(2026, 6, 11, 1)),
    ("de", "morgen holst du mich um eins ab", datetime(2026, 6, 11, 1)),
    ("en", "call one friend at 5 tomorrow", datetime(2026, 6, 11, 5)),
])
def test_one_beside_a_day(lang, text, start):
    assert start_of(text, lang) == start


OF = pytest.mark.xfail(strict=True, reason="#2765: the day behind \"of\" joins the clock")
TOPICS = [
    ("en", "email the team at 4 pm about the trip on friday"),
    ("en", "meet me at 4 pm about the contract due on friday"),
    ("en", "team call at 4 pm regarding the release on friday"),
    ("de", "maile dem team um 16 uhr wegen der reise am freitag"),
    ("de", "um 16 uhr sprechen wir über die reise am freitag"),
    ("nl", "mail het team om 16 uur over de reis op vrijdag"),
    ("fr", "écris à l'équipe à 16h à propos du voyage vendredi"),
    pytest.param("fr", "écris à 16h pour le rapport de vendredi", marks=OF),
    ("es", "escribe al equipo a las 16:00 sobre el viaje el viernes"),
    ("pt", "escreve à equipa às 16h sobre a viagem na sexta"),
    ("it", "scrivi al team alle 16 riguardo al viaggio venerdì"),
    pytest.param("it", "scrivi alle 16 per il rapporto di venerdì", marks=OF),
    ("sv", "mejla teamet klockan 16 om resan på fredag"),
    ("sv", "mejla teamet klockan 16 angående resan på fredag"),
    ("da", "skriv til holdet klokken 16 om rejsen på fredag"),
    ("nb", "skriv til teamet klokken 16 om turen på fredag"),
    ("pl", "napisz do zespołu o 16 w sprawie wyjazdu w piątek"),
    ("pl", "o 16 rozmawiamy o podróży w piątek"),
    ("cs", "napiš týmu v 16 hodin o cestě v pátek"),
    ("ru", "напиши команде в 16:00 о поездке в пятницу"),
    ("ca", "escriu a l'equip a les 16h sobre el viatge divendres"),
    ("gl", "escribe ao equipo ás 16:00 sobre a viaxe o venres"),
    ("ro", "scrie echipei la 16 despre excursia de vineri"),
]


@pytest.mark.parametrize("lang, text", TOPICS)
def test_the_day_behind_about_is_of_the_thing(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 16)


# it "alle 16 riguardo al viaggio venerdì" gives a range in the list
@pytest.mark.parametrize("lang, text", [
    row for row in TOPICS if "riguardo" not in str(row)])
def test_the_list_has_the_clock_and_the_day_of_the_thing(lang, text):
    friday = datetime(2026, 6, 12)
    assert spans(text, lang) == [(datetime(2026, 6, 10, 16), datetime(2026, 6, 10, 16, 1)),
                                 (friday, friday + timedelta(days=1))]


# a day behind "of" is the day of the clock, except in a reminder
@pytest.mark.parametrize("lang, text, start", [
    ("es", "nos vemos a las 19:00 en la reunión del viernes", datetime(2026, 6, 12, 19)),
    ("es", "a las 15:00 reunión del lunes", datetime(2026, 6, 15, 15)),
    ("pt", "põe um alarme às 7h para a reunião de sexta", datetime(2026, 6, 12, 7)),
    ("pt", "marca às 15h a reunião de sexta", datetime(2026, 6, 12, 15)),
    ("it", "ci vediamo alle 19:00 al concerto di domani", datetime(2026, 6, 11, 19)),
    ("it", "alle 20 il concerto di sabato", datetime(2026, 6, 13, 20)),
    ("gl", "vémonos ás 19:00 na reunión do venres", datetime(2026, 6, 12, 19)),
    ("fr", "on se voit à 19h à la réunion de vendredi", datetime(2026, 6, 12, 19)),
    ("fr", "rappelle-moi à 19h le rapport de vendredi", datetime(2026, 6, 10, 19)),
    ("pt", "lembra-me às 19h do relatório de sexta", datetime(2026, 6, 10, 19)),
    ("pt", "lembra-me às 10h da festa de sexta à noite", datetime(2026, 6, 10, 10)),
])
def test_the_day_behind_of(lang, text, start):
    assert start_of(text, lang) == start


@pytest.mark.parametrize("lang, text", [
    ("it", "ricordami all'una prendere i biglietti per venerdì"),
    ("ro", "amintește-mi la unu cumpăr bilete pentru vineri"),
    ("cs", "připomeň mi v jednu koupit lístky na pátek"),
    ("hr", "podsjeti me u jedan kupiti karte za petak"),
    ("el", "θύμισέ μου στη μία αγορά εισιτηρίων για την παρασκευή"),
])
def test_one_behind_the_word_of_a_clock_in_a_reminder(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 13)


@pytest.mark.parametrize("lang, text", [
    ("it", "all'una partiamo domani"),
    ("ro", "la unu mâncăm mâine"),
    ("el", "στη μία τρώμε αύριο"),
])
def test_one_with_a_verb_in_front_of_the_day(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 11, 1)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "on friday we talk about the trip at 4 pm", datetime(2026, 6, 12, 16)),
    ("en", "on friday at 4 pm we talk about the trip", datetime(2026, 6, 12, 16)),
    ("en", "talk about the budget at 4 on friday", datetime(2026, 6, 12, 4)),
    ("de", "am freitag um 16 uhr sprechen wir über die reise", datetime(2026, 6, 12, 16)),
    ("nl", "vrijdag om vijf over acht", datetime(2026, 6, 12, 8, 5)),
    ("nl", "vijf over acht op vrijdag", datetime(2026, 6, 12, 8, 5)),
    ("nl", "bel me om 10 uur over twee dagen", datetime(2026, 6, 12, 10)),
    ("nl", "over twee dagen om 9 uur", datetime(2026, 6, 12, 9)),
    ("nl", "vrijdag praten we over de reis om 16 uur", datetime(2026, 6, 12, 16)),
    ("da", "møde klokken 16 om 2 dage", datetime(2026, 6, 12, 16)),
    ("da", "ring til mig klokken 10 om formiddagen på fredag", datetime(2026, 6, 12, 10)),
    ("nb", "ring meg klokka 10 om formiddagen på fredag", datetime(2026, 6, 12, 10)),
    ("nn", "ring meg klokka 10 om formiddagen på fredag", datetime(2026, 6, 12, 10)),
    ("sv", "ring mig klockan 10 om två dagar", datetime(2026, 6, 12, 10)),
    ("sv", "möte på fredag klockan 9 om morgonen", datetime(2026, 6, 12, 9)),
    ("pl", "spotkanie o ósmej w piątek", datetime(2026, 6, 12, 8)),
    ("pl", "w piątek rozmawiamy o podróży o 16", datetime(2026, 6, 12, 16)),
    ("cs", "schůzka v pátek o půl deváté", datetime(2026, 6, 12, 8, 30)),
    ("es", "sobre las 8 el viernes", datetime(2026, 6, 12, 8)),
    ("ca", "divendres sobre les 8", datetime(2026, 6, 12, 8)),
    ("ca", "el tren de les 10 que surt divendres", datetime(2026, 6, 12, 10)),
    ("gl", "o venres sobre as 8", datetime(2026, 6, 12, 8)),
    ("sr", "у 10 треба да дођеш у петак", datetime(2026, 6, 12, 10)),
])
def test_the_other_sense_of_a_topic_word_keeps_the_day(lang, text, start):
    assert start_of(text, lang) == start


@pytest.mark.parametrize("lang, text", [
    ("sv", "påminn mig klockan två att provet är på fredag"),
    ("nb", "minn meg klokken to på at prøven er på fredag"),
    ("pl", "przypomnij mi o drugiej że egzamin jest w piątek"),
    ("cs", "připomeň mi ve dvě že zkouška je v pátek"),
    ("ru", "напомни мне в два что экзамен в пятницу"),
    ("uk", "нагадай мені о другій що іспит у п'ятницю"),
    ("hr", "podsjeti me u dva da je ispit u petak"),
    ("sr", "подсети ме у два да је испит у петак"),
    ("sl", "opomni me ob dveh da je izpit v petek"),
    ("bg", "напомни ми в два че изпитът е в петък"),
    ("fi", "muistuta minua kello kaksi että koe on perjantaina"),
    ("el", "θύμισέ μου στις δύο ότι η εξέταση είναι την παρασκευή"),
    ("ca", "recorda'm a les dues que l'examen és divendres"),
    ("gl", "lémbrame ás dúas que o exame é o venres"),
])
def test_the_day_of_a_told_clause_is_not_of_the_reminder(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 14)


@pytest.mark.parametrize("lang, text, first", [
    ("en", "last month i was sick and on friday at 10 am i have a checkup", datetime(2026, 5, 1)),
    ("en", "last month i was sick, on friday at 10 am i have a checkup", datetime(2026, 5, 1)),
    ("en", "my holiday is in august and the dentist is on friday at 10 am", datetime(2026, 8, 1)),
])
def test_a_period_in_front_leaves_the_day_of_another_clause(lang, text, first):
    friday = datetime(2026, 6, 12, 10)
    assert start_of(text, lang) == friday
    got = spans(text, lang)
    assert [span[0] for span in got] == [first, friday]


def test_a_period_beside_its_weekday_stays_one_phrase():
    for text in ("friday at 8 pm in october", "in october on friday at 8 pm"):
        assert spans(text, "en") == [(datetime(2026, 10, 1), datetime(2026, 11, 1))]


@pytest.mark.parametrize("text, start", [
    ("wake me tomorrow at 7 this evening i have guests", datetime(2026, 6, 11, 7)),
    ("i start tomorrow at 9 this evening i cook", datetime(2026, 6, 11, 9)),
])
def test_this_evening_is_not_tomorrow(text, start):
    assert start_of(text, "en") == start


@pytest.mark.parametrize("text", [
    "Сегодня понедельник. Встреча состоится в среду. Крайний срок в пятницу.",
    "Сегодня понедельник. Встреча состоится в среду."])
def test_a_contradiction_does_not_hide_the_next_sentence(text):
    """Said on a Tuesday: today is no Monday (ruling 20)."""
    got = extract_timespan(text, "ru", datetime(2017, 6, 27, 13, 4))
    assert got.span.start == datetime(2017, 6, 28)


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "remind me at one i have an exam tomorrow", 13),
    ("en", "remind me at 5 i have an exam tomorrow", 17),
    ("en", "remind me at 5 pm call mom on friday", 17),
    ("es", "recuérdame a la una comprar pan para mañana", 13),
    ("es", "recuérdame a las 5 tengo examen mañana", 17),
    ("pt", "lembra-me às 5 tenho exame amanhã", 17),
    ("fr", "rappelle-moi à 17h j'ai un examen demain", 17),
    ("it", "ricordami alle 17 ho un esame domani", 17),
    ("de", "erinnere mich um 5 ich habe morgen prüfung", 17),
    ("nl", "herinner me om 5 uur ik heb morgen examen", 17),
    ("sv", "påminn mig klockan 17 jag har prov i morgon", 17),
    ("pl", "przypomnij mi o 17 mam jutro egzamin", 17),
    ("ru", "напомни в 17:00 позвонить маме завтра", 17),
])
def test_the_content_of_a_reminder_keeps_its_day(lang, text, hour):
    day = datetime(2026, 6, 12 if "friday" in text else 11)
    assert start_of(text, lang) == datetime(2026, 6, 10, hour)
    assert [span[0] for span in spans(text, lang)] == [datetime(2026, 6, 10, hour), day]


@pytest.mark.parametrize("text, start", [
    ("remind me at 5 to call mom tomorrow", datetime(2026, 6, 11, 5)),
    ("remind me tomorrow at 5 i have an exam", datetime(2026, 6, 11, 5)),
    ("remind me at 5 tomorrow i have an exam", datetime(2026, 6, 11, 5)),
    ("remind me at 5 pm please tomorrow", datetime(2026, 6, 11, 17)),
    ("at 5 pm i have a meeting tomorrow", datetime(2026, 6, 11, 17)),
])
def test_the_day_of_a_reminder_is_its_own(text, start):
    assert start_of(text, "en") == start


@pytest.mark.xfail(strict=True, reason="#2741: no mark and no word opens the second clause")
@pytest.mark.parametrize("lang, text", [
    ("en", "alarm at 5 pm grandma arrives tomorrow"),
    ("en", "the 5 pm news said it will rain on thursday"),
    ("it", "avvisami alle 5 paolo arriva domani"),
])
def test_a_clause_that_nothing_opens(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 17)
