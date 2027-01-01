"""A day word or day part plus a later explicit clock reads as that clock on
that day, also when a zone abbreviation, a place or a long clause follows.

Anchor Tuesday 2017-06-27 13:04 at UTC+01:00 (CET).  A clock without a zone
is a wall clock in the anchor zone, so each expected UTC instant is the
written hour minus one (the written hour for GMT).
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import extract_timespan

CET = timezone(timedelta(hours=1))
ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=CET)


def utc(text, lang):
    start = extract_timespan(text, lang, ANCHOR)[0].start.datetime()
    return start.replace(tzinfo=start.tzinfo or CET).astimezone(timezone.utc).replace(tzinfo=None)


@pytest.mark.parametrize("lang,text,hour,minute", [
    ("fr", "Ce soir, le débat sur la réforme des retraites sera diffusé en direct à 19 h CET, alors pensez à vous installer devant l'écran un peu avant.", 18, 0),
    ("fr", "Ce soir, on se retrouve à 21 heures devant le cinéma pour voir le film dont tout le monde parle.", 20, 0),
    ("fr", "Ce soir, on se retrouve à 21 heures chez Julien pour regarder le match ensemble.", 20, 0),
    ("fr", "Ce soir, le grand débat sur la réforme des retraites sera diffusé en direct à 21 h, alors pensez à vous installer.", 20, 0),
    ("it", "Stasera la trasmissione speciale sul jazz europeo andrà in onda alle 19:00 GMT, quindi preparate i popcorn e non fate tardi!", 19, 0),
    ("it", "Stasera la trasmissione speciale sul jazz europeo andrà in onda alle 21, quindi non fate tardi.", 20, 0),
    ("de", "Unser Vereinstreffen beginnt heute pünktlich um 20 Uhr CET im kleinen Saal hinter der Bibliothek.", 19, 0),
    ("de", "Heute pünktlich um 20 Uhr im kleinen Saal beginnt das Treffen.", 19, 0),
    ("pt-PT", "A transmissão em direto do concerto de verão começa às 18h00 CET, por isso convém ligar a televisão uns minutos antes.", 17, 0),
    ("pt-PT", "O concerto de verão começa às 18h, por isso liguem a televisão.", 17, 0),
    ("pt-PT", "Hoje o concerto grande começa às 18h00 CET, por isso liguem a televisão.", 17, 0),
    ("en", "Tonight the big show on the main stage will start at 8pm CET, so hurry up and find a seat.", 19, 0),
])
def test_clock_beats_day_part_day_word_and_season(lang, text, hour, minute):
    assert utc(text, lang) == datetime(2017, 6, 27, hour, minute)


@pytest.mark.parametrize("lang,text,hour", [
    ("fr", "Ce soir à 21 heures.", 20),
    ("fr", "Ce soir, on dîne à 21 heures.", 20),
    ("it", "Stasera alle 21 andiamo al cinema.", 20),
    ("de", "Heute um 20 Uhr gehen wir ins Kino.", 19),
    ("pt-PT", "Hoje às 18h vamos jantar.", 17),
])
def test_short_forms_keep_their_clock(lang, text, hour):
    assert utc(text, lang) == datetime(2017, 6, 27, hour, 0)


@pytest.mark.parametrize("lang,text,start", [
    ("fr", "Ce soir, on mange.", datetime(2017, 6, 27, 17, 0)),
    ("fr", "Ce soir, on a 21 invités.", datetime(2017, 6, 27, 17, 0)),
    ("it", "Stasera abbiamo 21 ospiti.", datetime(2017, 6, 27, 17, 0)),
    ("fr", "Ce soir, de 19h à 21h, concert.", datetime(2017, 6, 27, 18, 0)),
    ("pt-PT", "Amanhã de manhã vamos ao mercado.", datetime(2017, 6, 28, 5, 0)),
    ("pt-PT", "Este verão vamos à praia.", datetime(2017, 5, 31, 23, 0)),
    ("en", "This evening we go out.", datetime(2017, 6, 27, 17, 0)),
    pytest.param("fr", "Ce soir il a dit à 21 heures il part.", datetime(2017, 6, 27, 17, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    pytest.param("en", "Monday he said at 3 o'clock he left.", datetime(2017, 7, 2, 23, 0), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
])
def test_day_part_without_a_clock_clause_is_unchanged(lang, text, start):
    assert utc(text, lang) == start
