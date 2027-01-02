"""Texts put together at random from times, places and small words: no reader fails."""
import random
from datetime import datetime

import pytest

from chronologia import extract_candidates, extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)      # a Wednesday
TEXTS = 60      # for each language
PIECES = {
    "en": ["at 24:00", "at 0:00", "at 12 at night", "at 12 noon",
           "at 7", "at 8 pm", "at noon", "at one", "from 9 to 11", "friday", "tomorrow", "june 20",
           "in the evening", "tonight", "this morning", "next week", "at the hotel", "in the lobby",
           "dinner", "the meeting", "remind me", "we meet", "and", "or", "about", "of", "then", ","],
    "de": ["um 24 uhr", "um 0 uhr", "um 12 uhr nachts", "um 12 uhr mittags",
           "um 8", "um 20 uhr", "um eins", "mittags", "von 9 bis 11", "am dienstag", "morgen",
           "am 20. juni", "am abend", "heute abend", "nächste woche", "im kino", "in der bar",
           "zu hause", "das treffen", "erinnere mich", "und", "oder", "über", "von", "dann", ","],
    "fr": ["à 24h", "à 0h", "à minuit et demie", "à 12h du matin",
           "à 8h", "à 20h", "à midi", "de 9h à 11h", "vendredi", "demain", "le 20 juin", "le soir",
           "ce soir", "la semaine prochaine", "au bar", "à la maison", "la réunion",
           "rappelle-moi", "et", "ou", "pour", "de", "puis", ","],
    "es": ["a las 24:00", "a las 0:00", "a las 12 de la noche", "a las 12 del mediodía",
           "a las 8", "a las 20:00", "a la una", "al mediodía", "de 9 a 11", "el viernes", "mañana",
           "el 20 de junio", "por la tarde", "esta noche", "la semana que viene", "en el bar",
           "la reunión", "recuérdame", "y", "o", "sobre", "de", "luego", ","],
    "pt": ["às 24h", "às 0h", "às 12 da noite", "às 12 do meio-dia",
           "às 8", "às 20h", "à uma", "ao meio-dia", "das 9 às 11", "na sexta", "amanhã",
           "20 de junho", "à noite", "hoje à noite", "na próxima semana", "no bar", "a reunião",
           "lembra-me", "e", "ou", "sobre", "de", "depois", ","],
    "it": ["alle 24", "alle 0:00", "alle 12 di notte", "alle 12 di mezzogiorno",
           "alle 8", "alle 20", "all'una", "a mezzogiorno", "dalle 9 alle 11", "venerdì", "domani",
           "il 20 giugno", "di sera", "stasera", "la prossima settimana", "al bar", "la riunione",
           "ricordami", "e", "o", "per", "di", "poi", ","],
    "ru": ["в 24:00", "в 0:00", "в 12 ночи", "в 12 дня",
           "в 8", "в 20:00", "в полдень", "с 9 до 11", "в пятницу", "завтра", "20 июня", "вечером",
           "сегодня вечером", "на следующей неделе", "в баре", "встреча", "напомни мне", "и",
           "или", "о", "потом", ","],
}


@pytest.mark.parametrize("lang", PIECES)
@pytest.mark.parametrize("read", [extract_timespan, extract_timespans, extract_candidates])
def test_a_random_text_raises_nothing(read, lang):
    rng = random.Random(lang)
    for _ in range(TEXTS):
        text = " ".join(rng.choices(PIECES[lang], k=rng.randint(4, 12)))
        try:
            read(text, lang, NOW)
        except Exception as error:
            raise AssertionError(text) from error


@pytest.mark.parametrize("read", [extract_timespan, extract_timespans, extract_candidates])
@pytest.mark.parametrize("lang, text", [
    ("en", "dinner at 7 at the hotel friday at 9 at the club and brunch at 11"),
    ("en", "we meet at 7 in the lobby tomorrow at 8 in the gym and at 9 for breakfast"),
    ("de", "um 8 im kino am dienstag um 9 in der bar und um 10 zu hause"),
    # a midnight with its part of the day is one clock
    ("en", "Meet me at 8 in the cinema tuesday at 24:00"),
    ("es", "Quedamos a las 8 en el cine el viernes a las 12 de la noche en el bar"),
    ("fr", "hier vendredi à minuit et demie avec anna le 20 à 24h"),
    ("de", "um 1 Uhr mittags um 8 erinnere mich im Kino Weihnachten. um 24 Uhr,"),
])
def test_a_clock_behind_two_clocks_with_places(read, lang, text):
    assert read(text, lang, NOW)
