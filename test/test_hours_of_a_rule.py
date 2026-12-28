"""The hours of a rule: "every day from ten in the evening to seven in the morning".

A time of the day recurs with the rule and does not end it.  The rule takes the hour at
which the range starts, because RFC 5545 has no part for the end of a window.  The long
sentences are from MASSIVE 1.1 (CC BY 4.0) and Tatoeba (CC BY 2.0 FR).
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_recurrence

ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got if got is None else (
        got[0].to_string().removeprefix("RRULE:"), got[1])


@pytest.mark.parametrize("text, lang, hour, rest", [
    ("every day from 9 to 5", "en", 9, ""),
    ("every day from ten in the evening to seven in the morning", "en", 22, ""),
    ("every day from 9 in the morning to 5 in the afternoon call mom", "en", 9,
     "call mom"),
    # the part of the day behind the second hour is also that of the first
    ("every day between ten and eleven in the morning", "en", 10, ""),
    ("every day from nine to eleven in the evening", "en", 21, ""),
    ("todos los días de siete y media de la tarde a nueve de la noche", "es", "19;BYMINUTE=30",
     ""),
    ("ich will auf alle emails antworten die ich jeden tag zwischen zehn uhr abends und "
     "sieben uhr morgens erhalte", "de", 22,
     "ich will auf alle emails antworten die ich erhalte"),
    ("jeden Tag von 9 Uhr morgens bis 5 Uhr nachmittags", "de", 9, ""),
    ("alle e-mails ontvangen tussen tien uur 's avonds en zeven uur 's ochtends elke dag "
     "moeten worden beantwoord", "nl", 22,
     "alle e-mails ontvangen moeten worden beantwoord"),
    ("antwoord op alle e-mails ontvangen tussen tien uur 's avonds en zeven uur 's "
     "ochtends elke dag", "nl", 22, "antwoord op alle e-mails ontvangen"),
    ("alle ontvangen emails moeten beantwoord zijn elke dag tussen tien uur 's avonds en "
     "zeven uur 's morgens", "nl", 22, "alle ontvangen emails moeten beantwoord zijn"),
    ("deze winkel is elke dag op van tien uur 's ochtends tot zes uur 's avonds.", "nl",
     10, "deze winkel is op"),
    ("todos los correos electrónicos recibidos entre las diez de la noche y las siete de "
     "la mañana todos los días deben ser contestados", "es", 22,
     "todos los correos electrónicos recibidos deben ser contestados"),
    ("responde a todos los correos electrónicos recibidos entre las diez de la noche y la "
     "siete de la mañana todos los días", "es", 22,
     "responde a todos los correos electrónicos recibidos"),
    ("todos los días entre las diez de la noche y la siete de la mañana todos los correos "
     "electrónicos recibidos deben ser respondidos a", "es", 22,
     "todos los correos electrónicos recibidos deben ser respondidos a"),
    ("todos los días de nueve de la mañana a cinco de la tarde", "es", 9, ""),
    ("démarrer mon aspirateur tous les jours de dix heures du matin à onze heures du "
     "matin", "fr", 10, "démarrer mon aspirateur"),
    ("rispondi a tutte le email ricevute tra le dieci di sera e le sette di mattina ogni "
     "giorno", "it", 22, "rispondi a tutte le email ricevute"),
    ("tutte le email ricevute tra le dieci di sera e le sette di mattina ogni giorno "
     "devono avere una risposta", "it", 22,
     "tutte le email ricevute devono avere una risposta"),
    ("tra le dieci di sera e le sette di mattina di ogni giorno tutte le mail ricevute "
     "devono avere una risposta", "it", 22,
     "di tutte le mail ricevute devono avere una risposta"),
    ("mellem klokken toogtyve og syv om morgenen hver dag skal der svares på alle "
     "modtagede emails", "da", 22, "skal der svares på alle modtagede emails"),
    ("svar på alle emails jeg har modtager mellem klokken toogtyve og syv om morgenen "
     "hver dag", "da", 22, "svar på alle emails jeg har modtager"),
    ("alle emails modtaget mellem klokken toogtyve og syv om morgenen hver dag skal der "
     "svares på", "da", 22, "alle emails modtaget skal der svares på"),
    ("svara alla mejl jag mottagit mellan tio på kvällen och sju på morgonen varje dag",
     "sv", 22, "svara alla mejl jag mottagit"),
    ("mellan tio på kvällen och sju på morgonen varje dag alla mottagna mejl måste svaras "
     "på", "sv", 22, "alla mottagna mejl måste svaras på"),
    ("codziennie od dziesiątej wieczorem do siódmej rano", "pl", 22, ""),
    ("каждый день с десяти вечера до семи утра", "ru", 22, ""),
    ("çdo ditë nga ora dhjetë e mbrëmjes deri në shtatë të mëngjesit", "sq", 22, ""),
])
def test_a_range_of_hours_gives_the_hour_of_its_start(text, lang, hour, rest):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", rest)


@pytest.mark.parametrize("text, lang, expected", [
    # "de ... à" and "de ... a" are also the words of a range
    ("rappelle-moi de prendre mes médicaments tous les jours à sept heures du soir pour "
     "les deux prochaines semaines", "fr",
     ("FREQ=DAILY;BYHOUR=19", "rappelle-moi de prendre mes médicaments pour les deux "
      "prochaines semaines")),
    ("réveillez-moi tous les jours de la semaine à sept heures du matin", "fr",
     ("FREQ=DAILY;BYHOUR=7", "réveillez-moi de la semaine")),
    ("mettre du travail sur mon calendrier à huit heures du matin chaque jour cette "
     "semaine", "fr",
     ("FREQ=DAILY;BYHOUR=8", "mettre du travail sur mon calendrier cette semaine")),
    ("por favor programe la reunión de trabajo a las doce por la noche para todos los "
     "jueves de febrero", "es",
     ("FREQ=WEEKLY;BYDAY=TH;BYHOUR=0",
      "por favor programe la reunión de trabajo para de febrero")),
])
def test_a_clock_behind_another_word_does_not_end_the_rule(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, rest", [
    ("every day until the evening", "en", "until the evening"),
    ("every day from morning to evening", "en", "from morning to evening"),
    ("jeden Tag bis zum Abend", "de", "bis zum Abend"),
    ("tous les jours jusqu'au soir", "fr", "jusqu'au soir"),
])
def test_a_part_of_the_day_does_not_end_the_rule(text, lang, rest):
    assert rule(text, lang) == ("FREQ=DAILY", rest)


@pytest.mark.xfail(strict=True, reason="#2360")
@pytest.mark.parametrize("text, lang, rest", [
    ("todos os dias desde cedo de manhã até tarde da noite", "pt",
     "desde cedo de manhã até tarde da noite"),
    ("täglich vom frühen Morgen bis zum späten Abend", "de",
     "vom frühen Morgen bis zum späten Abend"),
])
def test_the_start_of_a_range_does_not_end_the_rule(text, lang, rest):
    assert rule(text, lang) == ("FREQ=DAILY", rest)


@pytest.mark.parametrize("text, expected", [
    ("gather every monday at ten o'clock in the morning to water the tomato beds before "
     "the afternoon heat sets in",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=10",
      "gather to water the tomato beds before the afternoon heat sets in")),
    ("every monday at 10 am water the plants before the evening gets cold",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=10", "water the plants before the evening gets cold")),
    ("every day at 9 before the morning meeting",
     ("FREQ=DAILY;BYHOUR=9", "before the morning meeting")),
])
def test_a_clause_with_a_part_of_the_day_does_not_end_the_rule(text, expected):
    # issue 2327
    assert rule(text, "en") == expected


@pytest.mark.parametrize("text, expected", [
    ("every day until tonight", ("FREQ=DAILY;UNTIL=20170627T210000", "")),
    ("every day until the next morning", ("FREQ=DAILY;UNTIL=20170628T060000", "")),
    ("every day until friday 5 pm", ("FREQ=DAILY;UNTIL=20170630T170000", "")),
    ("every day from 10 am tomorrow to 5 pm on friday",
     ("FREQ=DAILY;UNTIL=20170630T170000", "")),
    ("every day from ten in the evening to seven in the morning for two weeks",
     ("FREQ=DAILY;COUNT=14;BYHOUR=22", "")),
])
def test_a_named_day_ends_the_rule(text, expected):
    assert rule(text, "en") == expected


@pytest.mark.parametrize("text, lang, hour", [
    # the start does not move past midnight
    ("elke dag van 9 tot 5 uur 's middags", "nl", 9),
    ("elke dag van negen tot vijf uur 's middags", "nl", 9),
    ("elke dag van 10 tot 2 uur 's middags", "nl", 10),
    ("elke dag van 8 tot 12 uur 's middags", "nl", 8),
    ("každý den od 9 do 5 hodin odpoledne", "cs", 9),
    ("каждый день с 9 до 6 часов вечера", "ru", 9),
    ("каждый день с 10 до 2 часов дня", "ru", 10),
    ("todos os días de 9 a 8 da noite", "gl", 9),
    ("every day from 9 to 5 in the afternoon", "en", 9),
    ("every day from 10 at night to 6 in the morning", "en", 22),
    ("every day from ten at night to six in the morning", "en", 22),
    ("every day from 11 at night until 5 in the morning", "en", 23),
    # the start is in the last half of the day before its end
    ("every day from 8 to 10 at night", "en", 20),
    ("every day from 12 to 9 at night", "en", 12),
])
def test_office_hours_and_night_hours(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("jeden Montag von 9 bis 17 Uhr eine Schulung", "de",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "eine Schulung")),
    ("jeden Tag von 9 bis 10 Uhr zwei Tabletten nehmen", "de",
     ("FREQ=DAILY;BYHOUR=9", "zwei Tabletten nehmen")),
    ("jeden Tag von 8 bis 16 Uhr einer Arbeit nachgehen", "de",
     ("FREQ=DAILY;BYHOUR=8", "einer Arbeit nachgehen")),
    ("tous les jours de 9 heures à 10 heures un cours", "fr",
     ("FREQ=DAILY;BYHOUR=9", "un cours")),
    ("tous les jours de 9 heures à 10 heures 2 comprimés", "fr",
     ("FREQ=DAILY;BYHOUR=9", "2 comprimés")),
    ("every day from 9 to 10 in the morning two pills", "en",
     ("FREQ=DAILY;BYHOUR=9", "two pills")),
    ("every day from 9 to half past ten a class", "en",
     ("FREQ=DAILY;BYHOUR=9", "a class")),
    ("varje dag från klockan 9 till klockan 10 två tabletter", "sv",
     ("FREQ=DAILY;BYHOUR=9", "två tabletter")),
])
def test_the_number_behind_the_range_stays(text, lang, expected):
    assert rule(text, lang) == expected


def test_the_part_of_the_day_of_a_bokmal_range():
    # MASSIVE 1.1, nb
    assert rule("mellom ti på kvelden og syv om morgenen hver dag må alle eposter "
                "som mottas besvares", "nb") == (
        "FREQ=DAILY;BYHOUR=22", "må alle eposter som mottas besvares")


def test_a_spoken_half_hour_starts_the_range():
    assert rule("every day from half past seven in the morning to nine in the evening",
                "en") == ("FREQ=DAILY;BYHOUR=7;BYMINUTE=30", "")


@pytest.mark.parametrize("text, start, end", [
    ("every day from 10 at night to 6 in the morning", (27, 22, 0), (28, 6, 1)),
    ("every day from half past seven in the evening to nine at night", (27, 19, 30),
     (27, 21, 1)),
    ("every day from 8 to 10 at night", (27, 20, 0), (27, 22, 1)),
])
def test_an_event_has_the_length_of_the_range(text, start, end):
    span = extract_event(text, "en", anchor=ANCHOR).span
    assert (span.start, span.end) == (
        datetime(2017, 6, *start), datetime(2017, 6, *end))


@pytest.mark.parametrize("text, lang, expected", [
    ("cada lunes antes de navidad", "es", "FREQ=WEEKLY;UNTIL=20171225T000000;BYDAY=MO"),
    ("cada dilluns de 9 fins al 5 de desembre", "ca",
     "FREQ=WEEKLY;UNTIL=20171205T000000;BYDAY=MO"),
    # "से पहले" is "before"
    ("26 जून से पहले तक हर दिन 9 बजे", "hi", "FREQ=DAILY;UNTIL=20180626T000000;BYHOUR=9"),
])
def test_a_date_behind_a_word_of_a_range_ends_the_rule(text, lang, expected):
    assert rule(text, lang)[0] == expected


def test_the_range_of_days_behind_the_hours_opens_with_its_own_word():
    assert rule("le bureau du service est ouvert tous les jours de 8 h à 17 h du lundi au "
                "vendredi", "fr")[1] == "le bureau du service est ouvert"


def test_a_list_of_clocks_is_no_range():
    # pt "ao" is an "at" and a "to"
    assert rule("todos os dias às seis horas da manhã, ao meio-dia e às seis da tarde",
                "pt")[0] == "FREQ=DAILY;BYHOUR=6,12,18"


def test_the_second_window_stays_in_the_remainder():
    assert rule("jeden Dienstag von 8 bis 12 Uhr und von 14 bis 18 Uhr", "de") == (
        "FREQ=WEEKLY;BYDAY=TU;BYHOUR=8", "und von 14 bis 18 Uhr")


def test_the_hours_of_another_rule_are_no_second_window():
    assert rule("jeden Montag von 8 bis 12 Uhr sowie jeden Dienstag von 16 bis 18 Uhr",
                "de") is None


@pytest.mark.parametrize("text, lang, hour", [
    ("every day from 8 in the morning to 9 in the evening", "en", "8"),
    ("every day from 7 in the morning to 10 at night", "en", "7"),
    ("täglich von 8 Uhr morgens bis 9 Uhr abends", "de", "8"),
    ("jeden Tag von halb neun morgens bis elf Uhr abends", "de", "8;BYMINUTE=30"),
    ("tous les jours de 8h du matin à 9h du soir", "fr", "8"),
    ("todos los días de 8 de la mañana a 9 de la noche", "es", "8"),
    ("todos os dias entre as 8h da manhã e as 9h da noite", "pt", "8"),
    ("varje dag från klockan 8 på morgonen till klockan 9 på kvällen", "sv", "8"),
    ("zilnic de la ora 8 dimineața la ora 9 seara", "ro", "8"),
    ("každý den od 8 hodin ráno do 9 hodin večer", "cs", "8"),
    ("ogni giorno dalle 7 di mattina alle 10 di sera", "it", "7"),
    ("elke dag van 7 uur 's ochtends tot 10 uur 's avonds", "nl", "7"),
])
def test_a_start_with_its_own_part_of_the_day_keeps_it(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("ogni giorno tra le 9 e le 11 di mattina", "it", "9"),
    ("ogni giorno tra le 9 e le 5 di pomeriggio", "it", "9"),
    ("ogni giorno tra le 7 e le 9 di sera", "it", "19"),
    ("todos los días entre las 7 y las 9 de la noche", "es", "19"),
])
def test_the_article_is_no_part_of_the_clock(text, lang, expected):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={expected}", "")


@pytest.mark.parametrize("text, lang, expected, rest", [
    ("every day from 9 am to friday", "en", "FREQ=DAILY;UNTIL=20170701T000000;BYHOUR=9", "from"),
    ("every day from 9 am to july 5", "en", "FREQ=DAILY;UNTIL=20170706T000000;BYHOUR=9", "from"),
    ("every monday from noon to july 30", "en",
     "FREQ=WEEKLY;UNTIL=20170731T000000;BYDAY=MO;BYHOUR=12", "from"),
    ("every day from morning to sunday", "en", "FREQ=DAILY;UNTIL=20170703T000000", "from morning"),
    ("tous les jours de 9 heures du matin au 5 juillet", "fr",
     "FREQ=DAILY;UNTIL=20170706T000000;BYHOUR=9", "de"),
    ("todos los días de 9 de la mañana a viernes", "es",
     "FREQ=DAILY;UNTIL=20170701T000000;BYHOUR=9", "de"),
    ("ogni giorno dalle 9 di mattina a venerdì", "it",
     "FREQ=DAILY;UNTIL=20170701T000000;BYHOUR=9", "dalle"),
])
def test_a_range_from_an_hour_to_a_day_has_both(text, lang, expected, rest):
    assert rule(text, lang) == (expected, rest)


@pytest.mark.xfail(strict=True, reason="#2377")
def test_the_portuguese_article_before_a_bare_hour_is_no_part_of_the_clock():
    assert rule("todos os dias entre as 8 e as 10h", "pt") == ("FREQ=DAILY;BYHOUR=8", "")
