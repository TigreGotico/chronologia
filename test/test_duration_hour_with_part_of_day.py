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
    ("pt", "pode avisar me quando forem duas horas da manhã"),
    ("pt", "alarme para seis horas da manhã"),
    # "the hour" and "all the days" beside a clock are no length
    ("fr", "quand il est dix heures du matin quelle est l'heure de l'est"),
    ("pt", "converter nove horas da manhã no porto para a hora atual na florida"),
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
    ("en", "set a timer for ten hours", 10),
    ("en", "wake me up in ten hours", 10),
    # the length beside a clock
    ("nl", "vergadering drie uur 's middags morgen herinner mij vier uur voor die vergadering", 4),
    ("ru", "три часа дня встреча завтра напомни мне за четыре часа до этой встречи", 4),
])
def test_a_length_stays(lang, text, hours):
    assert extract_duration(text, lang, anchor=ANCHOR).duration == timedelta(hours=hours)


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
@pytest.mark.parametrize("lang, text", [
    ("nl", "de vergadering duurt twee uur in de ochtend"),
    ("nl", "twee uur 's nachts werken is zwaar"),
    ("fr", "deux heures du matin perdues à attendre"),
    ("ru", "я работал завтра два часа утром"),
])
def test_a_length_before_a_part_of_the_day(lang, text):
    length = extract_duration(text, lang, anchor=ANCHOR)
    assert length is not None and length.duration == timedelta(hours=2)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2600")
def test_after_one_hour_and_before_another():
    span, _ = extract_timespan("wat gebeurt er na één uur en voor drie uur vanmiddag",
                               "nl", ANCHOR)
    assert (span.start, span.end) == (datetime(2026, 6, 10, 13), datetime(2026, 6, 10, 15))
