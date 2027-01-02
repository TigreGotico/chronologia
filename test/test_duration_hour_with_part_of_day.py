"""An hour with a part of the day right behind it is a clock, no length.

"tien uur in de ochtend" is ten o'clock.  Most requests are from the MASSIVE
corpus (Amazon Science, 1.1).  Anchor: Wednesday 10 June 2026, 09:00.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event, extract_timespan

ANCHOR = datetime(2026, 6, 10, 9)


@pytest.mark.parametrize("lang, text", [
    ("nl", "zet de alarm voor tien uur in de ochtend"),
    ("nl", "de alarm vijf uur vanmiddag"),
    ("nl", "verwijder mijn wekker van zes uur in de ochtend"),
    ("nl", "regel een ticket voor de trein van vijf uur 's middags naar haarlem"),
    ("fr", "désactiver l'alarme de huit heures du matin"),
    ("fr", "régler une alarme pour neuf heure du soir"),
    ("fr", "déprogramme mon alarme de trois heures de l'après-midi"),
    ("ru", "заведи будильник на пять часов утра"),
    ("ru", "новое напоминание на три часа дня"),
    ("uk", "постав будильник на п'ять годин ранку"),
    ("pt", "pode avisar me quando forem duas horas da manhã"),
    ("pt", "alarme para seis horas da manhã"),
    # "the hour" and "all the days" beside a clock are no length
    ("fr", "quand il est dix heures du matin quelle est l'heure de l'est"),
    ("pt", "converter nove horas da manhã no porto para a hora atual na florida"),
    ("fr", "annule la réunion de la semaine prochaine jeudi à deux heures du soir"),
    ("fr", "réveil à sept heures toute la semaine"),
    ("fr", "je veux un réveil pour six heures du matin tous les jours"),
    # the part of the day holds for both hours
    ("fr", "entre dix heures et onze heures du matin"),
    ("nl", "tussen tien uur en twaalf uur 's ochtends"),
])
def test_a_part_of_the_day_makes_a_clock(lang, text):
    assert extract_duration(text, lang, anchor=ANCHOR) is None


@pytest.mark.parametrize("lang, text, hours", [
    ("nl", "zet een timer voor tien uur", 10),
    ("nl", "maak me over acht uur wakker", 8),
    ("nl", "de film duurt twee uur", 2),
    ("nl", "ik heb gisteren acht uur geslapen", 8),
    ("fr", "mets un minuteur de deux heures", 2),
    ("fr", "réveille-moi dans dix heures", 10),
    ("fr", "deux heures le matin", 2),
    ("fr", "une réunion de deux heures demain matin", 2),
    ("pt", "duas horas de manhã", 2),
    ("ru", "поставь таймер на два часа", 2),
    ("ru", "я спал восемь часов вчера", 8),
    # "in the morning", and not "o'clock in the morning"
    ("ru", "я работал два часа утром", 2),
    ("ru", "поспал два часа днём", 2),
    ("ru", "гулять три часа вечером", 3),
    ("ru", "не спал три часа ночью", 3),
    ("ru", "я работал завтра два часа утром", 2),
    ("uk", "спав три години вранці", 3),
    # one word for both senses
    ("cs", "spát tři hodiny ráno", 3),
    ("cs", "dvě hodiny dopoledne", 2),
    ("bg", "спах три часа сутринта", 3),
    ("sr", "спавати три сата ујутру", 3),
    ("hr", "spavati tri sata ujutro", 3),
    ("sk", "spať tri hodiny ráno", 3),
    ("pl", "spać trzy godziny rano", 3),
    ("en", "set a timer for ten hours", 10),
    ("en", "wake me up in ten hours", 10),
    # the length beside a clock
    ("nl", "vergadering drie uur 's middags morgen herinner mij vier uur voor die vergadering", 4),
    ("ru", "три часа дня встреча завтра напомни мне за четыре часа до этой встречи", 4),
])
def test_a_length_stays(lang, text, hours):
    assert extract_duration(text, lang, anchor=ANCHOR).duration == timedelta(hours=hours)


@pytest.mark.parametrize("text, start, end", [
    ("я работал два часа утром", 4, 6),
    ("поспал два часа днём", 12, 14),
    ("гулять три часа вечером", 18, 21),
])
def test_the_event_lasts_the_length_in_the_part_of_the_day(text, start, end):
    event = extract_event(text, "ru", anchor=ANCHOR)
    assert (event.span.start, event.span.end) == (
        datetime(2026, 6, 10, start), datetime(2026, 6, 10, end))


@pytest.mark.parametrize("lang, text, start", [
    ("nl", "herinner me aan mijn afspraak van twee uur vanmiddag", datetime(2026, 6, 10, 14)),
    ("nl", "zet een alarm voor zeven uur in de ochtend", datetime(2026, 6, 11, 7)),
    ("fr", "réunion pour deux heures du matin", datetime(2026, 6, 11, 2)),
])
def test_the_event_starts_at_the_clock(lang, text, start):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert (event.span.start, event.duration) == (start, None)


@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "entre dix heures et onze heures du matin",
     datetime(2026, 6, 10, 10), datetime(2026, 6, 10, 11, 1)),
    ("fr", "entre vingt heures et sept heures du matin",
     datetime(2026, 6, 10, 20), datetime(2026, 6, 11, 7, 1)),
])
def test_the_event_lasts_the_range(lang, text, start, end):
    event = extract_event(text, lang, anchor=ANCHOR)
    assert (event.span.start, event.span.end, event.duration) == (start, end, None)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2599")
@pytest.mark.parametrize("lang, text, hours", [
    ("nl", "de vergadering duurt twee uur in de ochtend", 2),
    ("nl", "de film duurt twee uur in de avond", 2),
    ("nl", "we hebben acht uur in de nacht geslapen", 8),
    ("nl", "ik heb drie uur vanochtend gewerkt", 3),
    ("nl", "morgen een vergadering van twee uur in de ochtend", 2),
    ("nl", "twee uur 's ochtends sporten elke dag", 2),
    ("nl", "twee uur 's nachts werken is zwaar", 2),
    ("nl", "zet een timer van een uur vanmiddag", 1),
    ("nl", "over twee uur vanavond", 2),
    ("fr", "deux heures du matin perdues à attendre", 2),
    ("fr", "travailler dix heures du matin au soir", 10),
    ("fr", "j'ai perdu trois heures de la nuit", 3),
    ("fr", "réunion de deux heures à neuf heures du matin", 2),
    ("fr", "à neuf heures du matin pour la semaine", 7 * 24),
    ("fr", "location à dix heures du matin pour l'heure", 1),
    ("pt", "trabalhei duas horas da manhã", 2),
    ("pt", "perdi três horas da tarde à espera", 3),
    ("pt", "às nove horas da manhã para o dia todo", 24),
    ("ru", "потратил два часа вечера", 2),
])
def test_a_length_beside_a_part_of_the_day(lang, text, hours):
    length = extract_duration(text, lang, anchor=ANCHOR)
    assert length is not None and length.duration == timedelta(hours=hours)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2599")
def test_a_length_before_the_clock_of_the_event():
    event = extract_event("réunion de deux heures à neuf heures du matin", "fr", anchor=ANCHOR)
    assert event is not None and (event.span.start, event.span.end) == (
        datetime(2026, 6, 10, 9), datetime(2026, 6, 10, 11))


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2600")
@pytest.mark.parametrize("lang, text", [
    ("nl", "wat gebeurt er na één uur en voor drie uur vanmiddag"),
    ("fr", "après une heure et avant trois heures du soir"),
])
def test_after_one_hour_and_before_another(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None
    assert (found.span.start, found.span.end) == (
        datetime(2026, 6, 10, 13), datetime(2026, 6, 10, 15))
