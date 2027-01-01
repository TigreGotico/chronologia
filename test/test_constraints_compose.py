"""read_event() on real sentences: which event a text gives, and which words it takes."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan
from chronologia.extract import timespan
from chronologia.extract.constraints.read import read_event

TUESDAY = datetime(2017, 6, 27, 13, 4)
WEDNESDAY = datetime(2027, 2, 10, 9)


@pytest.fixture
def read(monkeypatch):
    def with_core(resolved, engine, tokens, anchor=None, text=None, *args, **kwargs):
        return read_event(resolved, engine.spec, tokens, anchor, text,
                       timespan._is_night_of_clock)

    monkeypatch.setattr(timespan, "_compose", with_core)

    def read(text, lang, anchor=TUESDAY):
        got = extract_timespan(text, lang, anchor)
        return got and (f"{got.span.start.datetime():%Y-%m-%d %H:%M}", got.remainder)
    return read


@pytest.mark.parametrize("lang, text, start, remainder", [
    ("en", "tomorrow at 8 in the evening", "2017-06-28 20:00", ""),
    # ruling 40: the word belongs to the day, or to the clock
    ("en", "at 2 friday night", "2017-07-01 02:00", ""),
    ("en", "friday at 2 at night", "2017-06-30 02:00", ""),
    # the worked example of the design: two events, and the exam is the first
    ("en", "exam tomorrow at 9, in the evening we celebrate",
     "2017-06-28 09:00", "exam in the evening we celebrate"),
    # the ordinal that no match reads is taken with its weekday
    ("en", "lunch on the second monday in may", "2018-05-14 00:00", "lunch"),
    ("de", "im Mai am zweiten Montag", "2018-05-14 00:00", ""),
    ("en", "first monday in summer", "2017-06-01 00:00", "first monday"),
    # an event with a clock comes before one without
    # a count of weeks reaches a week for a weekday, and a day alone
    ("en", "friday at 9 in two weeks", "2017-07-14 09:00", ""),
    ("en", "in two weeks on friday at 9", "2017-07-14 09:00", ""),
    ("en", "friday in a week", "2017-07-07 00:00", ""),
    ("en", "in two weeks at 8", "2017-07-11 08:00", ""),
    ("en", "in two weeks", "2017-07-11 13:04", ""),
    ("en", "friday at 10 two weeks ago", "2017-06-16 10:00", ""),
    ("de", "Freitag in einem Monat", "2017-07-28 00:00", ""),
    ("de", "in zwei Monaten abends", "2017-08-27 18:00", ""),
    # noon has one time, and a morning accepts it
    ("en", "tomorrow morning at 12", "2017-06-28 12:00", ""),
    ("en", "friday morning at noon", "2017-06-30 12:00", ""),
    ("pt", "amanhã de manhã ao meio-dia", "2017-06-28 12:00", ""),
    # a clock of four digits
    ("en", "friday at 0900", "2017-06-30 09:00", ""),
    # the weekday belongs to its date, also where it does not fit
    ("en", "remind me next friday, july 7 to call mom", "2017-07-07 00:00",
     "remind me to call mom"),
    ("de", "am Freitag, den 13. Juli", "2017-07-13 00:00", ""),
    # the evening does not take the flight of the morning, and stays in the text
    ("en", "remind me in the evening about the flight at 5 am", "2017-06-28 05:00",
     "remind me in the evening about the flight"),
    ("de", "erinnere mich am Abend an den Flug um 5 Uhr morgens", "2017-06-28 05:00",
     "erinnere mich am Abend an den Flug"),
    # a part of the day with no clock yields to another event
    ("en", "I am busy this evening, let's meet tomorrow at 9",
     "2017-06-28 09:00", "I am busy this evening, let's meet"),
    ("en", "in two days. at 3 pm we meet", "2017-06-29 13:04", "at 3 pm we meet"),
    # a weekday that is not the one of its date does not part the date and its clock
    ("en", "friday, july 13 at 9 we eat", "2017-07-13 09:00", "we eat"),
    ("en", "we eat at 9 on friday, july 13", "2017-07-13 09:00", "we eat"),
    # "every" joins a clock to its weekday
    ("en", "please set dinner plans at seven p. m. for every friday in april",
     "2018-04-06 19:00", "please set dinner plans"),
    ("de", "kannst du bitte das gebet für zwölf uhr mittags jeden freitag einplanen",
     "2017-06-30 12:00", "kannst du bitte das gebet für einplanen"),
    # a month yields to a day with a clock, and a count back to each other event
    ("de", "erinnere jan, wir treffen uns heute abend um acht", "2017-06-27 20:00",
     "erinnere jan, wir treffen uns"),
    ("de", "erinnere mich zwei stunden vor meinem termin am dienstag um zehn uhr morgens",
     "2017-07-04 10:00", "erinnere mich zwei stunden vor meinem termin"),
    ("en", "remind me an hour before the meeting tomorrow morning",
     "2017-06-28 06:00", "remind me an hour before the meeting"),
    ("en", "tell me in two hours that my class is at 9 pm", "2017-06-27 15:04",
     "tell me that my class is at 9 pm"),
    ("en", "in the following week repeat this event at ten am every day",
     "2017-07-03 00:00", "in repeat this event at ten am every day"),
    # the clock is in the week that is running, and on the first day of a month
    ("en", "wake me up at five am this week", "2017-06-28 05:00",
     "wake me up this week"),
    ("en", "at five am in july", "2017-07-01 05:00", ""),
    ("en", "remind me on friday that the shop opens at 8 am", "2017-06-30 00:00",
     "remind me that the shop opens at 8 am"),
    ("en", "remind me at 5, the exam is tomorrow at 9",
     "2017-06-27 17:00", "remind me the exam is tomorrow at 9"),
])
def test_the_main_event(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "friday evening july 13 at 8", "2017-07-13 20:00"),
    ("en", "friday afternoon, july 13 at 3", "2017-07-13 15:00"),
    ("en", "at 9 am on friday, july 13", "2017-07-13 09:00"),
    ("en", "9 pm, friday july 13", "2017-07-13 21:00"),
    ("en", "friday evening, july 13", "2017-07-13 18:00"),
    ("de", "Freitag Abend, den 13. Juli um 8 Uhr", "2017-07-13 20:00"),
    ("de", "um 9 Uhr am Freitag, den 13. Juli", "2017-07-13 09:00"),
    ("pt", "sexta à tarde, 13 de julho, às 3", "2017-07-13 15:00"),
    ("pt", "às 9 na sexta, 13 de julho", "2017-07-13 09:00"),
    ("ru", "в пятницу вечером 13 июля в 8", "2017-07-13 20:00"),
])
def test_a_date_with_another_weekday_keeps_its_clock(read, lang, text, start):
    """July 13 is a thursday, and the date wins."""
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text", [
    ("en", "send the invoices of last month on friday at 9 am"),
    ("en", "the invoices of last week on friday at 9 am"),
    ("de", "der Bericht vom letzten Monat ist am Freitag um 9 fällig"),
    ("pt", "o relatório do mês passado é para sexta às 9"),
])
def test_a_past_period_of_a_thing_is_not_the_time(read, lang, text):
    assert read(text, lang)[0] == "2017-06-30 09:00"


@pytest.mark.parametrize("lang, text, start", [
    # the reminder has its own time, and the clock is that of the thing
    ("en", "remind me on saturday afternoon about the train at 6 am", "2027-02-13 12:00"),
    ("en", "remind me sunday evening about school at 8 am", "2027-02-14 18:00"),
    ("de", "erinnere mich am Sonntagabend an die Schule um 8 Uhr morgens", "2027-02-14 18:00"),
    ("pt", "avisa-me no sábado à tarde do comboio às 6 da manhã", "2027-02-13 12:00"),
    ("en", "remind me tomorrow evening about the flight at 5 am", "2027-02-11 18:00"),
    ("de", "erinnere mich morgen Abend an den Flug um 5 Uhr morgens", "2027-02-11 18:00"),
    ("ru", "напомни завтра вечером о рейсе в 5 утра", "2027-02-11 18:00"),
    # and so with a day of the thing
    ("en", "remind me tomorrow evening about the exam on friday at 9", "2027-02-11 18:00"),
    ("en", "remind me tonight about the meeting tomorrow at 10", "2027-02-10 21:00"),
    ("en", "remind me on thursday morning about the party on saturday at 9 pm",
     "2027-02-11 06:00"),
    ("de", "erinnere mich morgen Abend an die Prüfung am Freitag um 9 Uhr", "2027-02-11 18:00"),
    ("de", "kannst du mich morgen Abend an die Prüfung am Freitag um 9 erinnern",
     "2027-02-11 18:00"),
    ("pt", "lembra-me amanhã à noite do exame de sexta às 9", "2027-02-11 19:00"),
    ("ru", "напомни завтра вечером об экзамене в пятницу в 9", "2027-02-11 18:00"),
    ("cs", "připomeň mi zítra večer, že schůzka je v pátek v 9", "2027-02-11 18:00"),
    ("en", "remind me tonight about the exam, it is on friday at 9", "2027-02-10 21:00"),
    # an evening behind which a thing stands holds no hour of the next day
    ("en", "remind me tomorrow night about the flight at 2 am", "2027-02-11 21:00"),
    ("pt", "lembra-me amanhã à noite do voo às 5 da manhã", "2027-02-11 19:00"),
    # but it holds its own hours, and a clock takes the evening behind something to do
    ("pt", "lembra-me amanhã à noite de ligar à mãe às 8", "2027-02-11 20:00"),
    ("pt", "lembra-me às 9 de ligar à mãe esta noite", "2027-02-10 21:00"),
    ("hr", "Podsjeti me u 10 da nazovem mamu navečer", "2027-02-10 22:00"),
    ("en", "remind me at 10 about the party tonight", "2027-02-10 10:00"),
    ("sv", "påminn mig i morgon att ringa mamma klockan 8", "2027-02-11 08:00"),
    # a topic word needs a reminder word in its sentence
    ("de", "wir treffen uns morgen an der Schule am Abend", "2027-02-11 18:00"),
    ("en", "tonight we talk about the exam on friday at 9", "2027-02-12 09:00"),
    ("en", "you remind me of anna. tonight we talk about the exam on friday at 9",
     "2027-02-12 09:00"),
    ("en", "tonight we talk about the exam on friday at 9. remind me", "2027-02-12 09:00"),
    # but "in the afternoon" and "this week" name no day, and "how about" no thing
    ("en", "remind me in the afternoon about the meeting on friday at 10", "2027-02-12 10:00"),
    ("en", "remind me this week about the dentist on friday at 9", "2027-02-12 09:00"),
    ("en", "tonight i can't, how about friday at 8 pm", "2027-02-12 20:00"),
    ("en", "I am busy this evening, let's meet tomorrow at 9", "2027-02-11 09:00"),
    ("en", "tomorrow evening i eat at noon", "2027-02-11 12:00"),
    # the hour of the clock fits the part of the day
    ("en", "tonight we meet at 8", "2027-02-10 20:00"),
    ("en", "tomorrow night we leave at 2 am", "2027-02-12 02:00"),
    ("en", "remind me tomorrow evening, the flight is at 5 am", "2027-02-11 18:00"),
    ("en", "tomorrow night we leave at 2", "2027-02-12 02:00"),
])
def test_the_time_of_a_thing_is_not_the_main_one(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    ("de", "erinnere mich heute Abend daran, morgen um 9 Uhr Bob anzurufen",
     "2027-02-10 18:00"),
    ("de", "erinnere mich heute Abend den Tisch für Freitag um 19 Uhr zu reservieren",
     "2027-02-10 18:00"),
    ("de", "kannst du mich heute Abend daran erinnern, morgen um 9 Uhr Bob anzurufen",
     "2027-02-10 18:00"),
    ("ru", "напомни завтра вечером собрать чемодан на рейс в субботу в 6 утра",
     "2027-02-11 18:00"),
    ("en", "remind me this evening, the dentist is on friday at 9 am", "2027-02-10 18:00"),
    ("pt", "lembra-me hoje à noite, a consulta é na sexta às 9", "2027-02-10 19:00"),
    # the clause of the reminder word counts more than the nearest word
    ("en", "the dentist is on friday at 9 am, remind me tomorrow evening", "2027-02-11 18:00"),
    ("ru", "экзамен в пятницу в 9 утра, напомни завтра вечером", "2027-02-11 18:00"),
    # one time
    ("ru", "напомни позвонить бобу завтра в 9 утра", "2027-02-11 09:00"),
    # "in the evening" names no day, and "this week" no single one
    ("en", "remind me in the evening, the dentist is on friday at 9 am", "2027-02-12 09:00"),
    ("en", "remind me this week, the dentist is on friday at 9", "2027-02-12 09:00"),
    # the reminder of another sentence
    ("en", "on monday the dentist is closed, remind me. tomorrow at 9 i work",
     "2027-02-15 00:00"),
    ("ru", "аренду платить 1 марта. напомни в понедельник в 9 утра", "2027-03-01 00:00"),
])
def test_the_time_beside_the_reminder_word(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    ("en", "call me at 3 pm or on tuesday", "2027-02-10 15:00"),
    ("de", "Ruf mich um 15 Uhr oder am Dienstag an", "2027-02-10 15:00"),
    ("pt", "liga-me às 15h ou na terça", "2027-02-10 15:00"),
    ("ru", "позвони мне в 15:00 или во вторник", "2027-02-10 15:00"),
    ("nb", "ring meg klokka 15 eller på tirsdag", "2027-02-10 15:00"),
    ("nn", "ring meg klokka 15 eller på tysdag", "2027-02-10 15:00"),
    ("cs", "zavolej mi v 15 hodin nebo v úterý", "2027-02-10 15:00"),
    # one date, and the clock of it
    ("en", "on friday at 9 am or 10 am", "2027-02-12 09:00"),
    ("de", "am Freitag um 9 oder 10 Uhr", "2027-02-12 09:00"),
])
def test_or_keeps_the_clock_from_the_day_behind_it(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    # the weekday opens a clause
    ("en", "exam on the 20th, on monday at 9 am i study", "2027-02-20 00:00"),
    ("en", "we fly on may 5th; on friday at 9 am we pack", "2027-05-05 00:00"),
    ("de", "Wir fliegen am 5. Mai, am Freitag um 9 Uhr packen wir", "2027-05-05 00:00"),
    ("pt", "exame no dia 20, na segunda às 9h estudo", "2027-02-20 00:00"),
    ("ru", "вылетаем 5 мая, в пятницу в 9 утра собираем вещи", "2027-05-05 00:00"),
    # 15 May 2027 is a saturday, but the word "on" and a clause behind the clock tell them apart
    ("en", "the wedding is on may 15th, on saturday at 10 am we taste the cake",
     "2027-05-15 00:00"),
    ("de", "Die Hochzeit ist am 15. Mai, am Samstag um 10 Uhr probieren wir die Torte",
     "2027-05-15 00:00"),
    ("ru", "свадьба 15 мая, в субботу в 10 утра пробуем торт", "2027-05-15 00:00"),
    ("en", "we fly on may 5th, on friday at 9 am", "2027-05-05 00:00"),
    # christmas 2027 is a saturday
    ("de", "Zahnarzt an Weihnachten um 9, Samstagabend Party", "2027-12-25 09:00"),
    # the weekday names the date
    ("en", "on may 5th, wednesday at 3 pm we meet", "2027-05-05 15:00"),
    ("en", "on friday, the 12th, at 6 pm", "2027-02-12 18:00"),
    ("en", "on the 12th, a friday, at 6 pm", "2027-02-12 18:00"),
    ("en", "on may 5th, a wednesday, at 3 pm we meet", "2027-05-05 15:00"),
    ("de", "Am Freitag, dem 12., um 18 Uhr", "2027-02-12 18:00"),
    ("pt", "no dia 12, sexta, às 18h", "2027-02-12 18:00"),
    ("ru", "12 февраля, в пятницу, в 18:00", "2027-02-12 18:00"),
])
def test_a_weekday_behind_a_date_and_a_comma(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    ("de", "Ich komme am Freitag später, um 9:30 Uhr", "2027-02-12 09:30"),
    ("de", "Morgen Abend Kino, 20:15 Uhr", "2027-02-11 20:15"),
    ("pt", "na segunda reunião de pais, às 18:30 horas", "2027-02-15 18:30"),
    # a clause behind the hour word
    ("de", "Am Freitag backen wir, um 10:15 Uhr klingelt die Post", "2027-02-12 00:00"),
])
def test_the_hour_word_belongs_to_the_clock(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    # 5 March and 2 April 2027 are fridays, and 1 March is a monday
    ("en", "see you on friday at 9. my birthday is on march 5", "2027-02-12 09:00"),
    ("en", "call the embassy on friday at 9. the visa ends on april 2", "2027-02-12 09:00"),
    ("en", "is march 5 ok? otherwise friday at 9", "2027-03-05 00:00"),
    ("de", "Die Miete ist am 1. März fällig. Erinnere mich am Montag um 9 Uhr",
     "2027-03-01 00:00"),
    ("en", "rent is due on march 1. on monday at 9 i pay", "2027-03-01 00:00"),
    ("en", "Dentist on March 5. At 9 on Friday", "2027-03-05 09:00"),
    ("en", "dentist on friday at 9 am, march 5 is my birthday", "2027-02-12 09:00"),
    # two clauses
    ("en", "party on saturday, in the evening at 8 at tom's place", "2027-02-13 20:00"),
])
def test_two_sentences_share_a_date_only_when_one_says_nothing_else(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    ("en", "the meeting is on march 5th, a friday, at 3 pm", "2027-03-05 15:00"),
    ("de", "die Prüfung ist am 20. Februar, einem Samstag, um 10 Uhr", "2027-02-20 10:00"),
    ("pt", "o exame é a 20 de fevereiro, um sábado, às 10", "2027-02-20 10:00"),
    ("de", "Freitag Nacht, morgens um 2", "2027-02-13 02:00"),
    ("de", "verschiebe das Abendessen heute Abend auf Freitag um 20 Uhr", "2027-02-12 20:00"),
    ("pt", "muda o jantar de hoje à noite para sexta às 20h", "2027-02-12 20:00"),
])
def test_a_clock_behind_a_comma_or_another_day(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text", [
    ("en", "email the notes from last week on friday at 10"),
    ("de", "das Spiel von gestern am Freitag um 10 besprechen"),
    ("pt", "falar do jogo de ontem na sexta às 10"),
    ("ru", "отправь счета за прошлый месяц в пятницу в 10"),
    ("ru", "отправь отчёт за прошлую неделю в пятницу в 10"),
])
def test_a_past_day_of_a_thing_is_not_the_time(read, lang, text):
    assert read(text, lang, WEDNESDAY)[0] == "2027-02-12 10:00"


def test_a_past_day_with_its_own_clock(read):
    assert read("send the invoices of last month at 10", "en", WEDNESDAY)[0] == "2027-02-10 10:00"
    assert read("the evening of last friday at 9", "en", WEDNESDAY)[0] == "2027-02-05 21:00"
    assert read("the meeting of last friday at 9", "en", WEDNESDAY)[0] == "2027-02-05 09:00"


@pytest.mark.xfail(strict=True, reason="one match holds the period and the weekday")
@pytest.mark.parametrize("lang, text", [
    ("de", "schick den Bericht von letzter Woche am Montag um 10 Uhr"),
    ("pt", "envia o relatório da semana passada na segunda às 10"),
])
def test_a_past_week_that_swallows_the_weekday(read, lang, text):
    assert read(text, lang, WEDNESDAY)[0] == "2027-02-15 10:00"


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "at 8 this morning", 8), ("en", "this morning at 8", 8),
    ("en", "at 8 this evening", 20), ("de", "um 8 heute Abend", 20),
    ("pt", "às 8 hoje à noite", 20), ("pt", "hoje à noite às 8", 20),
])
def test_this_part_of_the_day_stays_today_in_each_order(read, lang, text, hour):
    # ruling 28
    assert read(text, lang, datetime(2017, 6, 27, 22, 0)) == (f"2017-06-27 {hour:02}:00", "")


@pytest.mark.parametrize("lang, text, start", [
    ("en", "friday at 1500", "2017-06-30 15:00"),
    ("de", "Montag um 1430", "2017-07-03 14:30"),
    ("pt", "sexta às 1430", "2017-06-30 14:30"),
    ("ru", "в пятницу в 1430", "2017-06-30 14:30"),
    ("en", "friday at 1575", "2017-06-30 00:00"),
    ("en", "friday in 2017", "2017-06-30 00:00"),
    # no word stands in front of the year
    ("en", "2030 is the year that we look at", "2030-01-01 00:00"),
    ("en", "2030 on friday what are you looking at", "2017-06-30 00:00"),
])
def test_four_digits_behind_at_are_no_year(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text", [
    ("en", "tomorrow morning at 9 pm"),
    ("en", "17:00 at night"),
    ("en", "tomorrow at 17:00 at night"),
])
def test_a_contradiction_refuses_the_text(read, lang, text):
    # ruling 20
    assert read(text, lang) is None


@pytest.mark.parametrize("lang, text, start", [
    ("en", "add event baseball practice five p. m. tonight", "2017-06-27 17:00"),
    ("en", "every wednesday night at five p. m. remind me to meet phil", "2017-06-28 17:00"),
    ("pt", "quarta-feira à noite às cinco da tarde uma reunião", "2017-06-28 17:00"),
])
def test_the_night_of_a_day_does_not_refuse_an_afternoon_clock(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    # "eine" is the article of the noun, and "второй" counts the half
    ("de", "habe ich nächsten dienstag freie zeit um eine besprechung zu planen",
     "2017-07-04 00:00"),
    ("de", "am dienstag um eins", "2017-07-04 01:00"),
    ("de", "am dienstag um ein uhr", "2017-07-04 01:00"),
    ("ru", "запланируй встречу в этот понедельник с виталием во второй половине дня",
     "2017-07-03 00:00"),
    # "ab heute" is where the weeks start
    ("de", "stelle einen alarm in zwölf wochen ab heute um acht uhr ein", "2017-09-19 13:04"),
    # a clock with a month and no day is not today
    ("pt", "programar o alarme das dez da manhã a semana toda no mês de abril",
     "2018-04-01 10:00"),
    ("en", "wake me at 7 pm, in august we travel", "2017-06-27 19:00"),
])
def test_no_clock_that_the_text_does_not_say(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text, start, remainder", [
    ("en", "the 24th at 23:00", "2017-07-24 23:00", ""),
    ("en", "please put the party on the twenty second at seven p. m.",
     "2017-07-22 19:00", "please put the party"),
    # the number and its weekday: november has the next tuesday the 21st
    ("en", "put me in on tuesday the twenty first at ten with al",
     "2017-11-21 10:00", "put me in with al"),
    ("en", "do i have an appointment for january the third", "2018-01-03 00:00",
     "do i have an appointment for"),
    ("de", "am 24. um 23 Uhr", "2017-07-24 23:00", ""),
    ("de", "um 9 Uhr am 24.", "2017-07-24 09:00", ""),
    ("de", "was habe ich für den neunzehnten vierzehn uhr geplant", "2017-07-19 14:00",
     "was habe ich für geplant"),
    ("en", "the 5th at 9 am", "2017-07-05 09:00", ""),
    ("en", "the evening of the 24th at 21:00", "2017-07-24 21:00", ""),
    # ruling 7: the genitive in digits, directly beside a clock
    ("ru", "24-го в 23:00", "2017-07-24 23:00", ""),
    ("ru", "в 23:00 24-го", "2017-07-24 23:00", ""),
    ("ru", "встреча 24-го в 9 утра", "2017-07-24 09:00", "встреча"),
    ("uk", "24-го о 23:00", "2017-07-24 23:00", ""),
    # the accusative neuter stands for "число"
    ("ru", "запиши меня на пятое в 9 утра", "2017-07-05 09:00", "запиши меня на"),
    ("ru", "что у меня на двадцать второе в 9 утра", "2017-07-22 09:00", "что у меня на"),
    ("uk", "о 23:00 24-го", "2017-07-24 23:00", ""),
    ("cs", "zkouška, 24. ve 23 hodin", "2017-07-24 23:00", "zkouška"),
    # friday the 13th is in october
    ("ru", "в пятницу 13-го в 18:30", "2017-10-13 18:30", ""),
    ("ro", "pe 24 la ora 23", "2017-07-24 23:00", ""),
])
def test_a_day_number_beside_a_clock_or_a_month(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start", [
    # floors and places
    ("en", "the 24th floor at 9 pm", "2017-06-27 21:00"),
    ("de", "um 21 Uhr im 5. Stock", "2017-06-27 21:00"),
    ("de", "am 5. Platz um 21 Uhr", "2017-06-27 21:00"),
    ("pt", "às 9 da noite no 5º andar", "2017-06-27 21:00"),
    ("ru", "в 9 вечера на 5-м этаже", "2017-06-27 21:00"),
    # rooms and buses
    ("en", "meet me in room 12 at 9 pm", "2017-06-27 21:00"),
    ("de", "Zimmer 24 um 21 Uhr", "2017-06-27 21:00"),
    ("de", "die Linie 24 um 21 Uhr", "2017-06-27 21:00"),
    ("pt", "a sala 12 às 9 da noite", "2017-06-27 21:00"),
    ("ru", "автобус 24 в 9 вечера", "2017-06-27 21:00"),
    # scores and counts
    ("de", "Spiel 3 zu 2 um 21 Uhr", "2017-06-27 21:00"),
    ("en", "table for 5 at 9 pm", "2017-06-27 21:00"),
    ("ru", "столик на 5 в 9 вечера", "2017-06-27 21:00"),
    # ranks
    ("en", "he finished 5th at 9 pm", "2017-06-27 21:00"),
    ("de", "Er wurde 3. um 21 Uhr", "2017-06-27 21:00"),
    ("pt", "ficou em 3º às 9 da noite", "2017-06-27 21:00"),
    ("ru", "он пришёл третьим в 9 вечера", "2017-06-27 21:00"),
    # an article alone does not make a day of a word that counts
    ("en", "take two pills, the first at 9 pm, the second at 10 pm", "2017-06-27 21:00"),
    ("en", "the twenty second at 9 pm", "2017-06-27 21:00"),
    ("de", "es fahren zwei Züge, der erste um 21 Uhr, der zweite um 22 Uhr", "2017-06-27 21:00"),
    ("pt", "toma dois comprimidos, o primeiro às 9 da noite", "2017-06-27 21:00"),
    ("ru", "прими две таблетки, первую в 9 вечера", "2017-06-27 21:00"),
    ("en", "the best of the 3rd at 9 pm", "2017-06-27 21:00"),
    # nor of digits behind a name or a place
    ("en", "charles the 3rd at 9 pm on tv", "2017-06-27 21:00"),
    ("de", "wir treffen uns in der 3. um 21 Uhr", "2017-06-27 21:00"),
    ("de", "Papst Johannes der 23. um 21 Uhr", "2017-06-27 21:00"),
    ("pt", "moro no 5.º às 9 da noite vêm entregar", "2017-06-27 21:00"),
    ("ru", "он живёт на пятом в 9 вечера доставка", "2017-06-27 21:00"),
    # ruling 7
    ("ru", "пятого в 9 вечера", "2017-06-27 21:00"),
    ("ru", "встречаемся на пятом в 9 вечера", "2017-06-27 21:00"),
    ("ru", "лифт на пятый в 9 вечера", "2017-06-27 21:00"),
    ("ru", "запиши на пятое место в 9 вечера", "2017-06-27 21:00"),
    ("ru", "пятое в 9 вечера", "2017-06-27 21:00"),
    ("ru", "в 9 вечера двадцатого", "2017-06-27 21:00"),
    ("uk", "двадцятого о 9 вечора", "2017-06-27 21:00"),
    ("ru", "для 24-го автобуса в 9 вечера", "2017-06-27 21:00"),
    ("ru", "в 9 вечера 24-го автобуса не было", "2017-06-27 21:00"),
    ("ru", "туфли 24-го размера в 9 вечера", "2017-06-27 21:00"),
    ("ru", "у дома 24-го квартала в 9 вечера", "2017-06-27 21:00"),
    ("ru", "квартира 24-го дома, в 9 вечера", "2017-06-27 21:00"),
    ("uk", "для 24-го автобуса о 9 вечора", "2017-06-27 21:00"),
    ("ru", "24-й в 9 вечера", "2017-06-27 21:00"),
    # a comma parts them
    ("en", "he was the 24th, at 9 pm we left", "2017-06-27 21:00"),
])
def test_a_number_that_is_no_day(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text", [
    ("ru", "24-го"), ("ru", "встреча 24-го"), ("ru", "двадцатого"), ("uk", "24-го")])
def test_ruling_7_a_genitive_with_no_clock_stays_unread(read, lang, text):
    assert read(text, lang) is None


@pytest.mark.parametrize("lang, text, remainder", [
    ("en", "we open late on monday, not before 11 am", "we open late not before 11 am"),
    ("en", "on monday not before 11 am", "not before 11 am"),
    ("en", "on monday, not after 5 pm", "not after 5 pm"),
    ("en", "on monday, no later than 5 pm", "no later than 5 pm"),
    ("pt", "na segunda, não antes das 11", "não antes das 11"),
])
def test_a_limit_with_not_is_no_clock_of_the_day(read, lang, text, remainder):
    assert read(text, lang) == ("2017-07-03 00:00", remainder)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "on monday before 11 am", "2017-07-03 11:00"),
    ("en", "on monday, after 5 pm", "2017-07-03 17:00"),
    ("en", "not before 11 am", "2017-06-28 11:00"),
    # «nicht» can negate the verb
    ("de", "am Montag, nicht vor 11 Uhr", "2017-07-03 11:00"),
])
def test_another_limit_is_the_clock(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text, said, start", [
    ("de", "heute Nacht um 2", "2026-06-10T00:30", "2026-06-10 02:00"),
    ("de", "heute Nacht um halb zwei", "2026-06-10T00:30", "2026-06-10 01:30"),
    ("ru", "сегодня ночью в 2", "2026-06-10T00:30", "2026-06-10 02:00"),
    ("uk", "сьогодні вночі о 2", "2026-06-10T00:30", "2026-06-10 02:00"),
    # that night has passed the hour, or is still to come
    ("de", "heute Nacht um 2", "2026-06-10T03:30", "2026-06-11 02:00"),
    ("de", "heute Nacht um 2", "2026-06-10T14:00", "2026-06-11 02:00"),
    ("de", "heute Nacht um 23 Uhr", "2026-06-10T00:30", "2026-06-10 23:00"),
    ("de", "heute Abend um 8", "2026-06-10T00:30", "2026-06-10 20:00"),
])
def test_ruling_40_this_night_is_the_running_one_after_midnight(read, lang, text, said, start):
    assert read(text, lang, datetime.fromisoformat(said))[0] == start


@pytest.mark.parametrize("text, expected", [
    ("neulich nachts um 23 Uhr", None),
    ("neulich abends um 8", None),
    ("neulich war ich da, heute Abend um 8 komme ich",
     ("2017-06-27 20:00", "neulich war ich da komme ich")),
    ("ich war neulich krank, morgen um 9 Uhr", ("2017-06-28 09:00", "ich war neulich krank")),
])
def test_a_night_of_the_recent_past_names_no_date(read, text, expected):
    assert read(text, "de") == expected


@pytest.mark.parametrize("lang, text, start", [
    ("en", "tomorrow noon at 1", "2017-06-28 13:00"),
    ("en", "tomorrow at noon at 12:30", "2017-06-28 12:30"),
    ("en", "friday at noon 11:30", "2017-06-30 11:30"),
    ("en", "friday at midnight at 12", "2017-06-30 00:00"),
    ("de", "Freitagmittag um 1", "2017-06-30 13:00"),
    ("de", "morgen Mittag um halb eins", "2017-06-28 12:30"),
    ("de", "Freitag um Mitternacht um halb eins", "2017-06-30 00:30"),
    ("pt", "amanhã ao meio-dia à uma", "2017-06-28 13:00"),
    ("pt", "sexta ao meio-dia às 13h", "2017-06-30 13:00"),
    ("ru", "завтра в полдень в 13:00", "2017-06-28 13:00"),
    ("ru", "завтра в полдень в половине первого", "2017-06-28 12:30"),
])
def test_noon_beside_a_clock_is_the_part_of_the_day(read, lang, text, start):
    assert read(text, lang) == (start, "")


def test_the_ordinals_of_a_thing_with_or_are_no_hour(read):
    text = "позвонить завтра в третью или пятую школу"
    assert read(text, "ru") == ("2017-06-28 00:00", "позвонить в третью или пятую школу")


@pytest.mark.parametrize("lang, text, start, remainder", [
    # noon and three share no time: no clock, and the day stays
    ("sv", "imorgon middag klockan tre", "2017-06-28 00:00", "middag klockan tre"),
    ("pl", "w niedzielę w południe o drugiej po południu", "2017-07-02 00:00",
     "w południe o drugiej po południu"),
    ("es", "este domingo al mediodía dos p. m.", "2017-07-02 00:00", "al mediodía dos p. m"),
    ("fr", "ce dimanche midi deux heures après midi", "2017-07-02 00:00",
     "midi deux heures après midi"),
    ("de", "Freitagmittag um 2", "2017-06-30 00:00", "mittag um 2"),
    ("de", "morgen Mittag um 9 Uhr", "2017-06-28 00:00", "Mittag um 9 Uhr"),
    ("en", "tomorrow at noon at 3", "2017-06-28 00:00", "at noon at 3"),
    ("en", "tomorrow noon 1 am", "2017-06-28 00:00", "noon 1 am"),
    ("en", "tomorrow at midnight at 3", "2017-06-28 00:00", "at midnight at 3"),
    ("es", "mañana a medianoche a las tres", "2017-06-28 00:00", "a medianoche a las tres"),
    ("en", "today at noon at 3", "2017-06-27 00:00", "at noon at 3"),
    # a day of another sentence or clause is not the day of that clock
    ("en", "at noon at 3, dentist is on friday at 10", "2017-06-28 12:00",
     "at 3, dentist is on friday at 10"),
    ("en", "lunch at noon 3 pm meeting and friday dentist", "2017-06-28 12:00",
     "lunch 3 pm meeting and friday dentist"),
    # a list of clocks gives the first one
    ("en", "friday 8 am noon and 6 pm pills", "2017-06-30 08:00", "noon and 6 pm pills"),
    ("en", "tomorrow 9 am noon 5 pm", "2017-06-28 09:00", "noon 5 pm"),
])
def test_noon_beside_a_clock_far_from_it(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("said_at", ["2017-06-27T02:00", "2017-06-27T13:04"])
@pytest.mark.parametrize("text, start, remainder", [
    ("om drie uur in de middag", "2017-06-27 15:00", ""),
    ("vandaag om vijf uur in de middag", "2017-06-27 17:00", ""),
    ("zet een wekker voor vier uur in de middag op dinsdag", "2017-06-27 16:00",
     "zet een wekker voor"),
    ("morgen om drie uur in de middag", "2017-06-28 15:00", ""),
    ("morgen om drie uur dertig in de middag", "2017-06-28 15:30", ""),
    ("morgenmiddag om drie uur", "2017-06-28 15:00", ""),
    ("woensdagmiddag om vier uur", "2017-06-28 16:00", ""),
])
def test_nl_middag_behind_a_day_or_in_de_is_the_afternoon(read, text, start, remainder, said_at):
    assert read(text, "nl", datetime.fromisoformat(said_at)) == (start, remainder)


@pytest.mark.parametrize("lang, text, start", [
    ("nl", "morgen om drie uur vanmiddag", "2017-06-28 15:00"),
    ("en", "tomorrow at 7 this evening", "2017-06-28 19:00"),
    ("de", "morgen um 3 heute Nachmittag", "2017-06-28 15:00"),
])
def test_the_part_of_today_behind_the_clock_of_another_day(read, lang, text, start):
    assert read(text, lang) == (start, "")


@pytest.mark.parametrize("lang, text, start, remainder", [
    ("fr", "à huit heures du matin chaque jour cette semaine", "2017-06-28 08:00",
     "chaque jour cette semaine"),
    ("it", "a mezzogiorno tutti i giorni questa settimana", "2017-06-28 12:00",
     "tutti i giorni questa settimana"),
    ("es", "a las ocho de la mañana todos los días de esta semana", "2017-06-28 08:00",
     "todos los días de esta semana"),
    ("pl", "o ósmej codziennie w tym tygodniu", "2017-06-27 20:00", "codziennie w tym tygodniu"),
    ("en", "wake me at 5 am every day this week", "2017-06-28 05:00",
     "wake me every day this week"),
    # every thursday of february starts on the first one, 2018-02-01
    ("es", "a las diez de la mañana todos los jueves de febrero", "2018-02-01 10:00", ""),
])
def test_a_clock_on_every_day_of_a_period(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start, remainder", [
    # two things, each at its hour
    ("fr", "médecin 9h demain à 14h dentiste", "2017-06-28 09:00", "médecin à 14h dentiste"),
    ("fr", "8h le 9 juin et à 14h", "2018-06-09 08:00", "et à 14h"),
    # a thing of an hour is at that hour: a train, a film
    ("fr", "un train de 8h30 demain", "2017-06-28 08:30", "un train de"),
    ("pt", "um comboio das 8h amanhã", "2017-06-28 08:00", "um comboio das"),
])
def test_the_hour_of_a_thing(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start, remainder", [
    ("en", "tomorrow lunch at noon, meeting at 1", "2017-06-28 12:00", "lunch meeting at 1"),
    ("en", "tomorrow noon, 1 pm", "2017-06-28 12:00", "1 pm"),
    ("de", "morgen Mittag mit Tom, Treffen um 1", "2017-06-28 12:00", "mit Tom, Treffen um 1"),
    ("pt", "amanhã almoço ao meio-dia, reunião à 1", "2017-06-28 12:00", "almoço reunião à 1"),
    ("ru", "завтра обед в полдень, встреча в 13:00", "2017-06-28 12:00", "обед встреча в 13:00"),
])
def test_noon_apart_from_a_clock_is_a_clock(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start", [
    ("de", "1. Um 9 Uhr Zahnarzt\n2. Um 11 Uhr Friseur", "2017-06-28 09:00"),
    ("de", "Plan:\n1. 9 Uhr Zahnarzt\n2. 11 Uhr Friseur", "2017-06-28 09:00"),
    ("pt", "1. às 7h acordar\n2. às 8h autocarro", "2017-06-28 07:00"),
    ("pt", "1.º às 9h dentista, 2.º às 11h barbeiro", "2017-06-28 09:00"),
    # an article, a lead word or another clause
    ("de", "der 20. um 9 Uhr", "2017-07-20 09:00"),
    ("de", "am 20. um 9 Uhr", "2017-07-20 09:00"),
    ("de", "Prüfung, 24. um 9 Uhr", "2017-07-24 09:00"),
    ("en", "5th at 9 am is ok for me", "2017-07-05 09:00"),
])
def test_the_number_of_a_list_is_no_day(read, lang, text, start):
    assert read(text, lang)[0] == start


@pytest.mark.parametrize("text, start, remainder", [
    ("i'm on the third at 8 pm tomorrow", "2017-06-28 20:00", "i'm on the third"),
    ("tomorrow the 28th at 8 pm", "2017-06-28 20:00", ""),
    ("the 24th at 9 pm next month", "2017-07-24 21:00", ""),
    ("1500 on friday what are you looking at", "2017-06-30 00:00",
     "1500 what are you looking at"),
])
def test_a_number_beside_a_sure_day(read, text, start, remainder):
    assert read(text, "en") == (start, remainder)


@pytest.mark.xfail(strict=True, reason="#2553: the number of a list is written the same way")
def test_a_day_at_the_start_of_a_line_with_no_article(read):
    assert read("24. ve 23 hodin", "cs")[0] == "2017-07-24 23:00"


@pytest.mark.parametrize("lang, text, start", [
    # ruling 40: the night begins on the evening of the date
    ("en", "the night of june 3 at 1 am", "2018-06-04 01:00"),
    ("en", "at 1 am on the night of june 3", "2018-06-04 01:00"),
    ("en", "june 3 night at 1", "2018-06-04 01:00"),
    ("en", "the night of june 3 at 11 pm", "2018-06-03 23:00"),
    ("pt", "na noite de 3 de junho à 1 da manhã", "2018-06-04 01:00"),
    ("pt", "3 de junho à noite às 2", "2018-06-04 02:00"),
    # the night of the date holds the hour when it starts after midnight
    ("de", "Nacht vom 3. Juni um 1 Uhr", "2018-06-03 01:00"),
    ("de", "Nacht des 3. Juni um 2", "2018-06-03 02:00"),
    ("de", "3. Juni Nacht um 1", "2018-06-03 01:00"),
    ("ru", "ночью 3 июня в 2", "2018-06-03 02:00"),
    ("ru", "3 июня ночью в 2", "2018-06-03 02:00"),
    ("uk", "вночі 3 червня о 2", "2018-06-03 02:00"),
    # no night word, or one that belongs to the clock
    ("en", "june 3 at 1 am", "2018-06-03 01:00"),
    ("en", "june 3 at 1 at night", "2018-06-03 01:00"),
    ("en", "at 1 at night on june 3", "2018-06-03 01:00"),
    ("de", "am 3. Juni um 1 Uhr", "2018-06-03 01:00"),
    ("de", "am 3. Juni um 1 Uhr nachts", "2018-06-03 01:00"),
    ("pt", "3 de junho às 2 da manhã", "2018-06-03 02:00"),
    ("pt", "na madrugada de 3 de junho às 2", "2018-06-03 02:00"),
    ("ru", "3 июня в 2", "2018-06-03 02:00"),
    ("ru", "3 июня в 2 ночи", "2018-06-03 02:00"),
])
def test_ruling_40_the_night_of_a_written_date(read, lang, text, start):
    assert read(text, lang) == (start, "")


@pytest.mark.parametrize("lang, text, start", [
    # the band of the night word, with no clock: ru and uk 00:00 to 04:00 of the date
    ("ru", "ночью 11 сентября 2018", "2018-09-11 00:00"),
    ("ru", "3 июня ночью", "2018-06-03 00:00"),
    ("uk", "вночі 3 червня", "2018-06-03 00:00"),
    ("en", "the night of june 3", "2018-06-03 21:00"),
    # ru "в пятницу ночью" is the night behind the friday
    ("ru", "в пятницу ночью", "2017-07-01 00:00"),
])
def test_the_night_of_a_date_with_no_clock(read, lang, text, start):
    assert read(text, lang) == (start, "")


@pytest.mark.parametrize("text, start", [
    # the band of "Nacht" starts after midnight: an unread word can name another night
    ("in der Nacht vor der Hochzeit um 23 Uhr", None),
    ("in der Nacht auf Freitag um 23 Uhr", None),
    ("Freitag Feier in der Nacht um 23 Uhr", None),
    ("am 24. in der Nacht um 23 Uhr", None),
    # no word, or a night that has its day
    ("in der Nacht am Freitag um 23 Uhr", "2017-06-30 23:00"),
    ("Freitag Nacht wecke mich um 23 Uhr", "2017-06-30 23:00"),
    ("stelle einen Wecker in der Nacht um 23 Uhr", "2017-06-27 23:00"),
    ("Raum 12 heute Nacht um 23 Uhr", "2017-06-27 23:00"),
])
def test_a_late_hour_outside_the_band_of_its_night(read, text, start):
    found = read(text, "de")
    assert (found and found[0]) == start


@pytest.mark.parametrize("lang, text, start", [
    # a place, company or the deed of a reminder stands between the hour and its evening
    ("en", "see you at 8 in the cinema tonight", "2027-02-10 20:00"),
    ("en", "remind me at 8 to call mum tonight", "2027-02-10 20:00"),
    ("en", "the 9 o'clock news tonight", "2027-02-10 21:00"),
    ("de", "um 8 ins Kino heute Abend", "2027-02-10 20:00"),
    ("de", "erinnere mich um 9 meine Tabletten zu nehmen heute Abend", "2027-02-10 21:00"),
    ("pt", "encontramo-nos às 8 à porta esta noite", "2027-02-10 20:00"),
    ("pt", "lembra-me às 9 de ligar à mãe esta noite", "2027-02-10 21:00"),
    ("de", "morgen um 8, am Abend", "2027-02-11 20:00"),
    ("ru", "завтра в 7, вечером", "2027-02-11 19:00"),
    ("en", "book a table at 8 for two people tonight", "2027-02-10 20:00"),
    ("de", "reservier einen Tisch um 8 für zwei Personen heute Abend", "2027-02-10 20:00"),
    ("pt", "reserva uma mesa às 8 para duas pessoas esta noite", "2027-02-10 20:00"),
    ("en", "turn off the heating at 11 downstairs tonight", "2027-02-10 23:00"),
    ("en", "at 11 we meet in the bar tonight", "2027-02-10 23:00"),
    # the evening of another thing leaves the hour as said: at 09:00, 8 is tomorrow
    ("en", "call me at 8 with ideas for tonight", "2027-02-11 08:00"),
    ("de", "erinnere mich um 8 Brot zu kaufen für heute Abend", "2027-02-11 08:00"),
    ("de", "um 8 im Büro dann Feier heute Abend", "2027-02-11 08:00"),
    ("en", "remind me at 8 what we are doing tonight", "2027-02-11 08:00"),
    ("en", "remind me at 8 to send the photos from last night", "2027-02-11 08:00"),
    ("en", "wake me at 8 and we leave tonight", "2027-02-11 08:00"),
    ("de", "Termin um 10 mit dem Caterer für Freitag Abend", "2027-02-10 10:00"),
    ("pt", "às 8 no trabalho e festa hoje à noite", "2027-02-11 08:00"),
    ("pt", "lembra-me às 8 de comprar bilhetes para hoje à noite", "2027-02-11 08:00"),
    ("en", "i wake at 8 and work at the gym tonight", "2027-02-11 08:00"),
    ("en", "set an alarm at 8 for the flight tonight", "2027-02-11 08:00"),
    ("en", "call me at 8 unless tonight", "2027-02-11 08:00"),
    ("ru", "я встаю в 8 и работаю вечером", "2027-02-11 08:00"),
])
def test_the_evening_behind_other_words_is_of_the_clock_or_not(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    # the day in front opens the sentence
    ("en", "on friday we meet in the evening at 8", "2027-02-12 20:00"),
    ("en", "tomorrow we have in the evening a meeting at 8", "2027-02-11 20:00"),
    ("pt", "amanhã temos à noite uma reunião às 8", "2027-02-11 20:00"),
    ("en", "tomorrow we meet at night at 2", "2027-02-12 02:00"),
    # a day that a word excludes, that belongs to another thing, or that is over
    ("en", "but not on friday, we eat in the evening at 8", "2027-02-10 20:00"),
    ("de", "nicht am Freitag wir essen am Abend um 8", "2027-02-10 20:00"),
    ("en", "the exam is on friday, we meet this evening at 8", "2027-02-10 20:00"),
    ("pt", "o exame é na sexta-feira, encontramo-nos esta noite às 8", "2027-02-10 20:00"),
    ("en", "yesterday i was ill we eat in the evening at 8", "2027-02-10 20:00"),
    # the evening of a later weekday, and one that is over, do not lead
    ("en", "we do it tomorrow. friday evening at 8 is cinema", "2027-02-11 00:00"),
    ("en", "tomorrow i send what you wrote last night at 8", "2027-02-11 00:00"),
])
def test_an_evening_with_its_clock_and_the_day_in_front(read, lang, text, start):
    assert read(text, lang, WEDNESDAY)[0] == start


@pytest.mark.parametrize("lang, text, start", [
    # a season or a decade beside a clock names a thing
    ("en", "the summer concert starts at 6 pm", "2017-06-27 18:00"),
    ("en", "the summer concert starts at 6 pm CET", "2017-06-27 18:00"),
    ("en", "at 8 the 80s party starts", "2017-06-27 20:00"),
    ("en", "friday the 13th in october", "2017-10-13 00:00"),
    # but one that leads the sentence is its time
    ("en", "in summer the concert starts at 6 pm", "2017-06-01 00:00"),
    ("en", "in 2018 we start at 9 am", "2018-01-01 00:00"),
    ("en", "winter evenings at 7", "2017-12-01 00:00"),
    ("en", "send the invoices for last month on friday at 9 am", "2017-06-30 09:00"),
    ("en", "what was on my calendar for last week on friday at 9 am", "2017-06-23 09:00"),
    ("en", "at 12 midnight", "2017-06-28 00:00"),
    ("en", "this weekend friday evening", "2017-06-30 18:00"),
    ("en", "tomorrow next monday", "2017-06-28 00:00"),
    # no day of the month
    ("en", "annually at 9 on the 31st of february", None),
    ("pt", "no dia 30/2 \u00e0s 10", "2017-06-27 22:00"),
])
def test_words_beside_a_time_that_are_no_part_of_it(read, lang, text, start):
    assert (read(text, lang) or [None])[0] == start


@pytest.mark.parametrize("lang, text, start, remainder", [
    # no ruling decides: the reading of the released reader stays
    ("de", "halb eins", "2017-06-28 00:30", ""),
    ("de", "viertel nach zwölf", "2017-06-28 12:15", ""),
    ("pt", "esta madrugada às 3", "2017-06-28 03:00", ""),
    ("pt", "às 3 esta madrugada", "2017-06-27 03:00", ""),
    ("pt", "esta madrugada", "2017-06-27 00:00", ""),
    ("pt", "o dia 20, terça", "2017-07-20 00:00", "terça"),
    ("pt", "terça, dia 20", "2018-02-20 00:00", ""),
    ("pt", "o dia 20, quinta", "2017-07-20 00:00", ""),
    ("ru", "завтра в 2 ночью", "2017-06-29 02:00", ""),
    ("ru", "в 2 ночью завтра", "2017-06-28 02:00", ""),
    ("hr", "sutra u 2 noću", "2017-06-28 02:00", ""),
    ("pt", "junho às três", "2017-06-01 03:00", ""),
    ("pt", "março à noite", "2018-03-01 00:00", "à noite"),
    ("en", "at 12 tonight tomorrow", "2017-06-29 00:00", ""),
    # docs/extraction-dates.md: two parts of one day, and of two days
    ("en", "tomorrow morning and evening", "2017-06-28 00:00", "morning and evening"),
    ("en", "yesterday evening and this morning at 8", "2017-06-26 18:00",
     "and this morning at 8"),
    # the past month is that of the bills
    ("ru", "отправь счета за прошлый месяц в понедельник в 10 утра", "2017-07-03 10:00",
     "отправь счета за прошлый месяц"),
])
def test_a_reading_that_stays(read, lang, text, start, remainder):
    assert read(text, lang) == (start, remainder)


@pytest.mark.parametrize("lang, text, start", [
    # the evening of a thing in the deed of a reminder leaves a bare clock (ruling 17)
    ("en", "remind me at 6 to shower before the concert tonight", "2017-06-27 18:00"),
    ("en", "remind me at 7 to lock up unless sam is home tonight", "2017-06-27 19:00"),
    ("de", "erinnere mich um 9 uhr kuchen zu kaufen vor dem besuch heute nachmittag",
     "2017-06-28 09:00"),
    ("de", "erinnere mich um 9 anna anzurufen wegen der party heute abend", "2017-06-27 21:00"),
    ("pt", "lembra-me às 6 de tomar banho antes do concerto hoje à noite", "2017-06-27 18:00"),
    ("pt", "lembra-me às 9 de levar casaco por causa do jantar desta noite", "2017-06-27 21:00"),
    ("ru", "напомни в 6 помыться перед концертом сегодня вечером", "2017-06-27 18:00"),
    ("ru", "напомни в 6 помыться из-за концерта сегодня вечером", "2017-06-27 18:00"),
    ("de", "erinnere mich um 10 uhr mama anzurufen wegen heute abend", "2017-06-28 10:00"),
    # directly behind the clock the thing is the topic of the reminder, or a place
    ("de", "erinnere mich um 9 wegen der party heute abend", "2017-06-28 09:00"),
    ("de", "erinnere mich um 8 vor dem kino heute abend", "2017-06-27 20:00"),
    # outside a reminder "vor" opens a place
    ("de", "wir treffen uns um 8 vor dem kino heute abend", "2017-06-27 20:00"),
    # the evening that is ruled out
    ("de", "erinnere mich um 8 die pille zu nehmen außer wenn es heute abend ist",
     "2017-06-28 08:00"),
    ("pt", "lembra-me às 8 de tomar o comprimido a não ser que seja hoje à noite",
     "2017-06-28 08:00"),
    ("ru", "напомни в 8 принять таблетку если не сегодня вечером", "2017-06-28 08:00"),
    ("en", "remind me at 8 to take the pill unless it is tonight", "2017-06-28 08:00"),
    # the time of one clause is not that of another
    ("en", "the dentist called yesterday and wants me there at 8 am", "2017-06-26 00:00"),
    ("de", "mutti kommt am sonntag und wir essen um 19 uhr", "2017-07-02 00:00"),
    ("de", "ruf mich in einem monat und zwei tagen um zehn uhr morgens an", "2017-07-29 10:00"),
    ("de", "am freitagabend in der nacht um 23 uhr", "2017-06-30 23:00"),
    ("en", "at 12 tonight in 2 days", "2017-06-30 00:00"),
    ("cs", "dnes v noci kolem 23 hodin", "2017-06-27 23:00"),
    # a week has no first day that holds the clock
    ("en", "the week of june 15 at 3pm", "2018-06-11 00:00"),
    # "and" between two things opens no clause
    ("en", "tomorrow dinner with mum and dad at 8 pm", "2017-06-28 20:00"),
    ("de", "am freitag mittagessen mit ben und anna um 13 uhr", "2017-06-30 13:00"),
    ("pt", "lembra-me amanhã de comprar pão e leite às 18h", "2017-06-28 18:00"),
    ("pt", "amanhã buscar a ana ou o rui às 17h", "2017-06-28 17:00"),
    ("ru", "завтра купить рис и фасоль в 17:00", "2017-06-28 17:00"),
    ("pt", "ontem jantei com a mãe e o pai às 20h", "2017-06-26 20:00"),
    # an hour with its unit and no clock word is a length (ruling 2)
    ("ru", "завтра спать 9 часов", "2017-06-28 00:00"),
    ("ru", "концерт завтра вечером продлится 3 часа", "2017-06-28 18:00"),
    ("ru", "завтра 9 часов", "2017-06-28 09:00"),
    ("pt", "amanhã trabalho 8h", "2017-06-28 00:00"),
    ("pt", "amanhã reunião 9h", "2017-06-28 09:00"),
    ("pt", "amanhã, 9h, dentista", "2017-06-28 09:00"),
    ("ta", "நாளை அருங்காட்சியகம் 10 மணிக்கு திறக்கும்", "2017-06-28 10:00"),
])
def test_what_belongs_to_another_thing(read, lang, text, start):
    assert read(text, lang)[0] == start


#: A reminder with a thing of a part of the day behind its clock.  Behind "before" the clock
#: takes its next reading.  Behind "after" it takes the first one from the start of the part
#: on, or the next one when the part is over.  "+" is the next day, "-" a clock of 24 hours
#: that is over in a part that is not, which has no clear value.
REMINDER_OF_A_THING = """
part       word    clock  07:00   09:00   12:30   14:00   19:00   22:00
morning    after   3      15:00   15:00   15:00   15:00   +03:00  +03:00
morning    after   15:00  15:00   15:00   15:00   15:00   +15:00  +15:00
morning    before  11     11:00   11:00   23:00   23:00   23:00   23:00
morning    before  08:30  08:30   +08:30  +08:30  +08:30  +08:30  +08:30
afternoon  after   4      16:00   16:00   16:00   16:00   16:00   16:00
afternoon  after   16:00  16:00   16:00   16:00   16:00   -       -
afternoon  before  4      16:00   16:00   16:00   16:00   +04:00  +04:00
afternoon  before  13:30  13:30   13:30   13:30   +13:30  +13:30  +13:30
evening    after   8      20:00   20:00   20:00   20:00   20:00   20:00
evening    after   2      +02:00  +02:00  +02:00  +02:00  +02:00  +02:00
evening    after   21:00  21:00   21:00   21:00   21:00   21:00   -
evening    before  8      08:00   20:00   20:00   20:00   20:00   +08:00
evening    before  18:00  18:00   18:00   18:00   18:00   +18:00  +18:00
"""
REMINDERS = {
    "en": ("remind me at {} to call ben", {
        "morning": "{} the meeting this morning", "afternoon": "{} the match this afternoon",
        "evening": "{} dinner tonight"}, {"after": "after", "before": "before"}),
    "de": ("erinnere mich um {} ben anzurufen", {
        "morning": "{} dem termin heute morgen", "afternoon": "{} dem spiel heute nachmittag",
        "evening": "{} dem essen heute abend"}, {"after": "nach", "before": "vor"}),
    "pt": ("lembra-me às {} de ligar ao rui", {
        "morning": "{} da reunião desta manhã", "afternoon": "{} do jogo desta tarde",
        "evening": "{} do jantar desta noite"}, {"after": "depois", "before": "antes"}),
    "ru": ("напомни в {} позвонить маме", {
        "morning": "{} сегодня утром", "afternoon": "{} сегодня днём",
        "evening": "{} сегодня вечером"}, {"after": "после концерта", "before": "перед концертом"}),
}


def _reminder_rows():
    (_, _, _, *times), *rows = map(str.split, REMINDER_OF_A_THING.strip().splitlines())
    for lang, (request, things, limits) in REMINDERS.items():
        for part, word, clock, *values in rows:
            text = f"{request.format(clock)} {things[part].format(limits[word])}"
            for said_at, value in zip(times, values):
                if value != "-":
                    fault = _fault(lang, part, word, clock, value)
                    yield pytest.param(lang, text, said_at, value, marks=pytest.mark.xfail(
                        strict=True, reason=fault) if fault else ())


def _fault(lang, part, word, clock, value):
    if lang == "en":
        return (part == "morning" or ":" in clock) and "#2479: \"to call\" ends a range"
    if word == "after" and clock in ("4", "8"):
        return "#2414: behind a verb the clock does not join the part of the day"


@pytest.mark.parametrize("lang, text, said_at, value", _reminder_rows())
def test_a_reminder_before_or_after_a_thing_of_a_part_of_the_day(read, lang, text, said_at,
                                                                 value):
    span = extract_timespan(text, lang, datetime.fromisoformat(f"2027-09-15T{said_at}")).span
    day = 16 if value.startswith("+") else 15
    start = datetime.fromisoformat(f"2027-09-{day}T{value.lstrip('+')}")
    assert (span.start.datetime(), span.end.datetime()) == (start, start + timedelta(minutes=1))


def test_the_words_in_front_of_a_part_of_the_day_apart_from_its_clock(read):
    assert read("see you at 8 in the cinema in the evening", "en") \
        == ("2017-06-27 20:00", "see you in the cinema")
