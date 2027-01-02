"""The work for a long message without punctuation grows with its length."""
import cProfile
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)      # a Wednesday
#: about 30 words each, with numbers that are no clock
MESSAGES = {
    "en": "hi tomorrow I have a meeting of 2 teams and then I go to the dentist at 9 and after "
          "that we eat with the kids at 2 and in the evening there is a match at 6",
    "es": "hola mira mañana tengo una reunión de 2 equipos y luego voy al dentista a las 9 y "
          "después comemos con los niños a las 2 y por la tarde hay un partido de 3 clubes a las 6",
    "fr": "salut demain j'ai une réunion de 2 équipes et puis je vais chez le dentiste à 9h et "
          "après on regarde un film de 5 épisodes à 14h et le soir il y a un match à 18h",
    "de": "hallo morgen habe ich ein treffen von 2 gruppen und dann gehe ich zum zahnarzt um 9 "
          "und danach essen wir mit den 3 kindern um 14 uhr und am abend gibt es ein spiel um 18 uhr",
    "pt": "olá amanhã tenho uma reunião de 2 equipas e depois vou ao dentista às 9 e depois "
          "almoçamos com os miúdos às 2 e à tarde há um jogo de 3 clubes às 6",
}


def calls(read, text, lang):
    profile = cProfile.Profile()
    profile.runcall(read, text, lang, NOW)
    return sum(entry.callcount for entry in profile.getstats())


@pytest.mark.parametrize("read", [extract_timespan, extract_timespans])
@pytest.mark.parametrize("lang", MESSAGES)
def test_the_work_for_four_times_the_words(read, lang):
    short, long = (" ".join([MESSAGES[lang]] * times) for times in (2, 8))
    read(short, lang, NOW)      # loads the locale
    # a pass over every pair of words makes it 16 times
    assert calls(read, long, lang) < 12 * calls(read, short, lang)
