"""In a list, a clock with no day is on the day of the clock in front of it (ruling 42)."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2027, 5, 12, 9)      # a Wednesday


def starts(text, lang, now=NOW):
    return [mention.span.start for mention in extract_timespans(text, lang, now)]


def times(*said):
    """"14 14:00" is 14 May at 14:00."""
    return [datetime(2027, 5, int(day), *map(int, clock.split(":")))
            for day, clock in (one.split() for one in said)]


LAWYER = [
    ("en", "On friday I see the lawyer at 2 pm and the accountant at 4:30 pm"),
    ("pt", "Na sexta tenho o advogado às 14h e o contabilista às 16h30"),
    ("es", "El viernes veo al abogado a las 14:00 y al contable a las 16:30"),
    ("fr", "Vendredi je vois l'avocat à 14h et le comptable à 16h30"),
    ("de", "Am Freitag bin ich um 14 Uhr beim Anwalt und um 16:30 Uhr beim Steuerberater"),
    ("nl", "Vrijdag zie ik de advocaat om 14:00 en de boekhouder om 16:30"),
    ("sv", "På fredag träffar jag advokaten klockan 14 och revisorn klockan 16:30"),
    ("da", "På fredag ser jeg advokaten klokken 14 og revisoren klokken 16:30"),
    ("pl", "W piątek mam adwokata o 14:00 i księgowego o 16:30"),
    ("ru", "В пятницу у меня адвокат в 14:00 и бухгалтер в 16:30"),
    ("uk", "У п'ятницю в мене адвокат о 14:00 і бухгалтер о 16:30"),
    ("it", "Venerdì vedo l'avvocato alle 14:00 e il commercialista alle 16:30"),
]


@pytest.mark.parametrize("lang, text", LAWYER)
def test_two_clocks_on_one_day(lang, text):
    assert starts(text, lang) == times("14 14:00", "14 16:30")
    assert extract_timespan(text, lang, NOW).span.start == datetime(2027, 5, 14, 14)


@pytest.mark.parametrize("lang, text", [
    ("en", "Tomorrow standup at 9 am, review at 11 am, demo at 3 pm"),
    ("pt", "Amanhã reunião às 9h, revisão às 11h e demonstração às 15h"),
    ("es", "Mañana reunión a las 9:00, revisión a las 11:00 y demo a las 15:00"),
    ("fr", "Demain réunion à 9h, revue à 11h et démo à 15h"),
    ("de", "Morgen Besprechung um 9 Uhr, Durchsicht um 11 Uhr und Vorführung um 15 Uhr"),
    ("nl", "Morgen overleg om 9 uur, controle om 11 uur en demo om 15 uur"),
    ("sv", "Imorgon möte klockan 9, granskning klockan 11 och demo klockan 15"),
    ("da", "I morgen møde klokken 9, gennemgang klokken 11 og demo klokken 15"),
    ("pl", "Jutro spotkanie o 9:00, przegląd o 11:00 i demo o 15:00"),
    ("ru", "Завтра встреча в 9:00, обзор в 11:00 и демо в 15:00"),
    ("uk", "Завтра зустріч о 9:00, огляд об 11:00 і демо о 15:00"),
    ("it", "Domani riunione alle 9:00, revisione alle 11:00 e demo alle 15:00"),
])
def test_three_clocks_on_one_day(lang, text):
    assert starts(text, lang) == times("13 9:00", "13 11:00", "13 15:00")


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "Tomorrow I start at 8:30 and finish at 5 pm", ("13 8:30", "13 17:00")),
    ("en", "Friday at 6 pm in the bar and at 8 pm in the theatre", ("14 18:00", "14 20:00")),
    ("en", "My flight is on may 20 at 14:00, so pick me up at noon", ("20 14:00", "20 12:00")),
    ("en", "On tuesday take the pills at 8 am and at 8 pm", ("18 8:00", "18 20:00")),
    ("en", "The london call is friday at 10 am, the berlin one at 11 am", ("14 10:00", "14 11:00")),
    ("en", "every friday at 9 and at 11", ("14 9:00", "14 11:00")),
    # over a full stop
    ("en", "Hi all, tomorrow we meet at 10 am in room 4. Lunch is at 12:30. The next session is "
           "friday at 9 am.", ("13 10:00", "13 12:30", "14 9:00")),
    ("en", "Yesterday we met at 7 pm, ate something and at 9 pm we went home. On friday we do it "
           "again.", ("11 19:00", "11 21:00", "14 0:00")),
    ("en", "Plan for tomorrow: at 9 am the garage, at 2 pm school. Friday morning is free.",
     ("13 9:00", "13 14:00", "14 6:00")),
    ("de", "Morgen um 10 Uhr Besprechung. Das Essen ist um 12:30 Uhr.", ("13 10:00", "13 12:30")),
    ("es", "Mañana a las 10:00 reunión. La comida es a las 12:30.", ("13 10:00", "13 12:30")),
])
def test_a_day_reaches_the_clocks_behind_it(lang, text, expected):
    assert starts(text, lang) == times(*expected)


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "friday at 9 and at 3", ("14 9:00", "14 15:00")),
    ("en", "tomorrow at 8 breakfast, lunch at 1 and dinner at 7", ("13 8:00", "13 13:00", "13 19:00")),
    ("en", "Tomorrow evening yoga at 6:30 and dinner at 8", ("13 18:30", "13 20:00")),
    ("de", "morgen um 8 frühstück, um 1 essen", ("13 8:00", "13 13:00")),
    ("es", "mañana a las 9 el banco y a las 3 el médico", ("13 9:00", "13 15:00")),
    ("fr", "demain à 9h la banque et à 3h le médecin", ("13 9:00", "13 15:00")),
    ("it", "domani alle 9 la banca e alle 3 il medico", ("13 9:00", "13 15:00")),
    # neither half is later than 21:00
    ("en", "friday at 9 pm the film and at 8 the dinner", ("14 21:00", "14 8:00")),
])
def test_an_open_hour_goes_forward(lang, text, expected):
    assert starts(text, lang) == times(*expected)


@pytest.mark.parametrize("lang, text, expected", [
    # a day of its own
    ("en", "friday at 9 am, and call mum today at 5 pm", ("14 9:00", "12 17:00")),
    ("en", "dentist tomorrow at 9 am and party friday at 8 pm", ("13 9:00", "14 20:00")),
    # a day with no clock
    ("en", "i was away on friday. at 9 pm we meet", ("14 0:00", "12 21:00")),
    # a reminder
    ("en", "the exam is friday at 10, remind me at 8", ("14 10:00", "12 20:00")),
    ("es", "el examen es el viernes a las 10:00, recuérdame a las 20:00", ("14 10:00", "12 20:00")),
    ("de", "die prüfung ist am freitag um 10 uhr, erinnere mich um 20 uhr", ("14 10:00", "12 20:00")),
    # a request
    ("en", "dentist friday at 9. call mum at 5", ("14 9:00", "12 17:00")),
    ("en", "Dentist friday at 9. Please call mum at 5", ("14 9:00", "12 17:00")),
    ("es", "El viernes a las 9:00 el dentista. Llama a mamá a las 17:00", ("14 9:00", "12 17:00")),
    ("pt", "Sexta às 9h dentista. Liga à mãe às 17h", ("14 9:00", "12 17:00")),
    ("fr", "Vendredi à 9h le dentiste. Appelle maman à 17h", ("14 9:00", "12 17:00")),
    ("de", "Am Freitag um 9 Uhr Zahnarzt. Ruf Mama um 17 Uhr an", ("14 9:00", "12 17:00")),
    ("nl", "Vrijdag om 9:00 tandarts. Bel mama om 17:00", ("14 9:00", "12 17:00")),
    ("sv", "På fredag klockan 9 tandläkare. Ring mamma klockan 17", ("14 9:00", "12 17:00")),
    ("da", "På fredag klokken 9 tandlæge. Ring til mor klokken 17", ("14 9:00", "12 17:00")),
    ("pl", "W piątek o 9:00 dentysta. Zadzwoń do mamy o 17:00", ("14 9:00", "12 17:00")),
    ("ru", "В пятницу в 9:00 стоматолог. Позвони маме в 17:00", ("14 9:00", "12 17:00")),
    ("uk", "У п'ятницю о 9:00 стоматолог. Зателефонуй мамі о 17:00", ("14 9:00", "12 17:00")),
    ("it", "Venerdì alle 9:00 dentista. Chiama mamma alle 17:00", ("14 9:00", "12 17:00")),
    ("en", "we met yesterday at 7, call me at 5", ("11 7:00", "12 17:00")),
    # open: the night after friday?
    ("en", "friday at 9 pm and at 2 am", ("14 21:00", "13 2:00")),
])
def test_a_clock_keeps_its_own_day(lang, text, expected):
    assert starts(text, lang) == times(*expected)


def test_a_zone_at_one_clock():
    assert len(starts("friday at 9 UTC and the next call at 11", "en")) == 2
