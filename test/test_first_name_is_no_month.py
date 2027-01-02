"""A word that is a month and a more frequent word reads as the month only with
a date cue: de and nl "Jan" and pt "Marco" (first names), en "may" (the verb).

Said on Thursday 12 November 2026, at 09:00 and at 22:00.  Each expected value
is counted by hand: tomorrow is Friday 13 November, the next Monday is 16
November, and the next January, March and May are those of 2027.
"""
from datetime import datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

HOURS = (9, 22)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/2361"


def nov(day, hour=0, minute=0):
    return datetime(2026, 11, day, hour, minute)


def month(year, n):
    return datetime(year, n, 1), datetime(year, n + 1, 1)


JANUARY, MARCH, MAY = month(2027, 1), month(2027, 3), month(2027, 5)
FRIDAY = nov(13), nov(14)
MONDAY = nov(16), nov(17)


def pair(got):
    return got.span.start_datetime, got.span.end_datetime


def one(lang, text, hour):
    got = extract_timespan(text, lang, nov(12, hour))
    return got and (pair(got), got.remainder)


def every(lang, text, hour):
    return [pair(m) for m in extract_timespans(text, lang, nov(12, hour))]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("de", "ruf bitte jan zurück"),
    ("de", "Hast du etwas von Jan gehört?"),
    ("de", "ein Foto mit Jan und Lena"),
    ("de", "Lena und Jan heiraten"),
    ("nl", "stuur jan het adres van de garage"),
    ("nl", "Wat vindt Jan van het huis?"),
    ("nl", "een foto met jan en lotte"),
    ("nl", "luister naar jan smit"),
    ("pt", "liga ao marco"),
    ("pt", "a mota do marco está avariada"),
    ("pt", "põe a tocar marco paulo"),
    ("pt", "o marco e a inês vão casar"),
    ("en", "may i open the window"),
    ("en", "it may snow"),
    ("en", "You may be right."),
    ("en", "the keys may be under the mat"),
])
def test_the_other_word_is_no_date(lang, text, hour):
    assert one(lang, text, hour) is None
    assert every(lang, text, hour) == []
    assert extract_event(text, lang, nov(12, hour)) is None
    assert extract_candidates(text, lang, nov(12, hour)) == []
    assert extract_recurrence(text, lang, nov(12, hour)) is None


OTHER_DATE = [
    ("de", "kaffee mit jan morgen um elf uhr", (nov(13, 11), nov(13, 11, 1)),
     "kaffee mit jan"),
    ("de", "sag jan morgen bescheid", FRIDAY, "sag jan bescheid"),
    ("de", "Besuch bei Jan am Montag", MONDAY, "Besuch bei Jan"),
    ("de", "Essen mit Jan nächsten Montag", MONDAY, "Essen mit Jan"),
    ("nl", "koffie met jan morgen om elf uur", (nov(13, 11), nov(13, 11, 1)),
     "koffie met jan"),
    ("nl", "herinner me eraan om jan maandag te bellen", MONDAY,
     "herinner me eraan om jan te bellen"),
    ("nl", "is Jan morgen thuis", FRIDAY, "is Jan thuis"),
    ("pt", "buscar o marco amanhã às 11", (nov(13, 11), nov(13, 11, 1)),
     "buscar o marco"),
    ("pt", "amanhã almoço com o Marco", FRIDAY, "almoço com o Marco"),
    ("pt", "o marco paulo canta na segunda-feira", MONDAY,
     "o marco paulo canta"),
    ("en", "it may snow tomorrow", FRIDAY, "it may snow"),
    ("en", "may we leave tomorrow at 11 am", (nov(13, 11), nov(13, 11, 1)),
     "may we leave"),
    ("en", "she may call on monday", MONDAY, "she may call"),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,span,rest", OTHER_DATE)
def test_the_other_date_of_the_sentence_is_read(lang, text, span, rest, hour):
    assert one(lang, text, hour) == (span, rest)
    assert every(lang, text, hour) == [span]
    assert pair(extract_event(text, lang, nov(12, hour))) == span
    assert all(pair(c) not in (JANUARY, MARCH, MAY)
               for c in extract_candidates(text, lang, nov(12, hour)))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,span", [
    ("de", "im jan", JANUARY),
    ("de", "Jan.", JANUARY),
    ("de", "jan 2027", JANUARY),
    ("de", "nächsten jan", JANUARY),
    ("de", "die Zahlen für Jan 2027", JANUARY),
    ("de", "Abgabe: Jan", JANUARY),
    ("de", "3 jan", (datetime(2027, 1, 3), datetime(2027, 1, 4))),
    ("de", "von jan bis märz", (JANUARY[0], MARCH[1])),
    ("nl", "in jan", JANUARY),
    ("nl", "half jan gaan we weg", JANUARY),
    ("nl", "volgende jan", JANUARY),
    ("nl", "3 jan", (datetime(2027, 1, 3), datetime(2027, 1, 4))),
    ("nl", "tussen jan en maart", (JANUARY[0], MARCH[1])),
    ("nl", "van jan tot maart", (JANUARY[0], MARCH[1])),
    ("pt", "em marco", MARCH),
    ("pt", "como vai estar o tempo em marco", MARCH),
    ("pt", "marco de 2027", MARCH),
    ("pt", "no mês de marco", MARCH),
    ("pt", "a partir de marco", MARCH),
    ("pt", "no próximo marco", MARCH),
    ("pt", "3 de marco", (datetime(2027, 3, 3), datetime(2027, 3, 4))),
    ("pt", "de marco a maio", (MARCH[0], MAY[1])),
    ("pt", "o relatório de março", MARCH),
    ("en", "what is the weather in may", MAY),
    ("en", "what about may", MAY),
    ("en", "How is May for you?", MAY),
    ("en", "the flat was cold, the May bill was small", MAY),
    ("de", "Umsatz Jan. war gut", JANUARY),
    ("de", "Umsatz Jan.", JANUARY),
    ("de", "wetter jan", JANUARY),
    ("pt", "todos os dias de marco", MARCH),
    ("pt", "marco inteiro em casa", MARCH),
    ("pt", "férias de marco", MARCH),
    ("pt", "previsão para marco", MARCH),
    ("en", "may the first", (datetime(2027, 5, 1), datetime(2027, 5, 2))),
    ("en", "May the 5th", (datetime(2027, 5, 5), datetime(2027, 5, 6))),
    ("en", "happy may the fourth", (datetime(2027, 5, 4), datetime(2027, 5, 5))),
    ("en", "may bank holiday", MAY),
    ("en", "may half term", MAY),
    ("en", "may holidays", MAY),
    ("en", "may weather", MAY),
    ("en", "may is my favourite month", MAY),
    ("en", "May was cold", MAY),
    ("en", "show my may calendar", MAY),
    ("en", "all may", MAY),
    ("en", "may 2027", MAY),
    ("en", "May 3", (datetime(2027, 5, 3), datetime(2027, 5, 4))),
])
def test_the_month_with_a_cue_stays(lang, text, span, hour):
    assert one(lang, text, hour)[0] == span
    assert every(lang, text, hour) == [span]
    assert span in [pair(c)
                    for c in extract_candidates(text, lang, nov(12, hour))]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,first,second", [
    ("de", "Jan oder März", JANUARY, MARCH),
    ("de", "Jan und März", JANUARY, MARCH),
    ("nl", "jan of maart", JANUARY, MARCH),
    ("pt", "marco ou maio", MARCH, MAY),
    ("en", "march or may", MARCH, MAY),
    ("en", "may or march", MAY, MARCH),
])
def test_a_month_beside_a_month_stays(lang, text, first, second, hour):
    assert one(lang, text, hour)[0] == first
    assert every(lang, text, hour) == [first, second]


@pytest.mark.parametrize("hour", HOURS)
def test_the_first_reading_of_may_and_an_ordinal_is_may(hour):
    got = one("en", "May the 5th at noon", hour)
    assert (got[0][0].year, got[0][0].month) == (2027, 5)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", ["may of 2027", "May of 2027"])
def test_may_of_a_year_is_may(text, hour):
    assert one("en", text, hour)[0] == MAY
    assert every("en", text, hour)[0] == MAY


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,span", [
    # a month has no evening of its own, so the month stays
    ("ro", "luna mai seara", MAY),
    ("pt", "mês de marco à noite", MARCH),
    ("ro", "vino mai seara", MAY),
    ("ro", "ședința mai dimineața", MAY),
    ("da", "koncert maj aften", MAY),
    ("uk", "концерт лютий вранці", (datetime(2027, 2, 1), datetime(2027, 3, 1))),
    ("bg", "среща май вечерта", MAY),
    ("nl", "vraag jan vanavond", (nov(12, 18), nov(13))),
    ("de", "ruf jan abends an", (nov(12, 18), nov(13))),
    ("en", "Call may tonight", (nov(12, 21), nov(13, 6))),
])
def test_the_evening_behind_the_word(lang, text, span, hour):
    assert one(lang, text, hour)[0] == span
    assert every(lang, text, hour) == [span]


@pytest.mark.parametrize("hour", HOURS)
def test_an_evening_behind_a_verb(hour):
    # ruling 28: the evening ends at 21:00
    day = 13 if hour >= 21 else 12
    assert one("en", "things may evening out", hour)[0] == (nov(day, 18), nov(day, 21))


@pytest.mark.parametrize("hour", [
    pytest.param(hour, marks=() if hour == 14 else pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="TODO-text-48")) for hour in HOURS])
@pytest.mark.parametrize("text", [
    "ring til August i aften", "jeg ringer til maj i aften", "mind mig om August i aften"])
def test_the_evening_of_a_call_to_a_person(text, hour):
    assert every("da", text, hour) == [(nov(12, 18), nov(13))]


@pytest.mark.parametrize("hour", HOURS)
def test_may_through_august_is_one_range(hour):
    assert every("en", "may through august", hour) == [
        (MAY[0], datetime(2027, 9, 1))]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("da", "jeg så august. han var glad"),
    ("da", "spørg august. ja"),
    ("ro", "stai mai. plec"),
    ("ro", "nu mai. și gata"),
    ("uk", "цей вовк лютий. так"),
])
def test_a_full_stop_makes_no_month_of_the_other_word(lang, text, hour):
    assert one(lang, text, hour) is None
    assert every(lang, text, hour) == []


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,rule,rest", [
    ("de", "jeden montag training mit jan", "FREQ=WEEKLY;BYDAY=MO",
     "training mit jan"),
    ("nl", "elke maandag voetbal met jan", "FREQ=WEEKLY;BYDAY=MO",
     "voetbal met jan"),
    ("pt", "todas as segundas treino com o marco", "FREQ=WEEKLY;BYDAY=MO",
     "treino com o marco"),
    ("en", "you may rest every monday", "FREQ=WEEKLY;BYDAY=MO", "you may rest"),
])
def test_the_rule_beside_the_word(lang, text, rule, rest, hour):
    got = extract_recurrence(text, lang, nov(12, hour))
    assert (str(got.recurrence), got.remainder) == (rule, rest)


def test_the_whole_of_january():
    assert one("de", "den ganzen Jan", 9)[0] == JANUARY


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE)
@pytest.mark.parametrize("lang,text,expected", [
    # the word opens a range
    ("en", "the party may be moved to monday", MONDAY),
    ("de", "urlaub mit jan bis montag", (nov(12, 9), nov(17))),
    # "last" is the verb
    ("en", "the rain may last", None),
    # "voor" is "for" and "before"
    ("nl", "een cadeau voor jan morgen", FRIDAY),
    # the article reads as the day number 1
    ("nl", "geef jan een sleutel", None),
    # "this" is a date cue
    ("en", "this may take 5 minutes", None),
    # the capital can be the name
    ("de", "das ist spätestens Jan", JANUARY),
    # the word before it can go with the name too
    ("de", "termin jan", JANUARY),
    ("nl", "afspraak jan", JANUARY),
    ("pt", "reunião de marco", MARCH),
    ("en", "flights to paris may", MAY),
])
def test_known_limits(lang, text, expected):
    got = one(lang, text, 9)
    assert (got and got[0]) == expected
