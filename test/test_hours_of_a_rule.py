"""The hours of a rule: "every day from ten in the evening to seven in the morning".

A time of the day recurs with the rule and does not end it.  The rule takes the hour at
which the range starts, because RFC 5545 has no part for the end of a window.  The long
sentences are from MASSIVE 1.1 (CC BY 4.0) and Tatoeba (CC BY 2.0 FR).
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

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


@pytest.mark.parametrize("text, expected", [
    ("every day until tonight", ("FREQ=DAILY;UNTIL=20170627T210000", "")),
    ("every day until friday 5 pm", ("FREQ=DAILY;UNTIL=20170630T170000", "")),
    ("every day from 10 am tomorrow to 5 pm on friday",
     ("FREQ=DAILY;UNTIL=20170630T170000", "")),
    ("every day from ten in the evening to seven in the morning for two weeks",
     ("FREQ=DAILY;COUNT=14;BYHOUR=22", "")),
])
def test_a_named_day_ends_the_rule(text, expected):
    assert rule(text, "en") == expected
