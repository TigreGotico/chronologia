"""A range to the end of the week, the weekend or the month ends in the period that holds its start.

The week runs from Monday to Sunday.  Anchor: Wednesday 10 June 2026, 09:00.
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 10, 9)
MONDAY, NEXT_MONDAY = datetime(2026, 6, 15), datetime(2026, 6, 22)


def _read(text, lang, anchor=ANCHOR):
    event, span = extract_event(text, lang, anchor=anchor), extract_timespan(text, lang, anchor)
    assert (event.span.start, event.span.end) == (span.span.start, span.span.end)
    return span.span.start, span.span.end


@pytest.mark.parametrize("lang, text", [
    ("en", "book a room from monday to the end of the week"),
    ("en", "book a room from monday until the end of the week"),
    ("en", "book a room from monday through the end of the week"),
    ("en", "book a room from monday till the end of the week"),
    ("en", "book a room from monday until the weekend"),
    ("es", "reserva una habitación del lunes hasta el final de la semana"),
    ("fr", "réserve une chambre de lundi jusqu'à la fin de la semaine"),
    ("nl", "boek een kamer van maandag tot het einde van de week"),
    ("de", "buche ein zimmer von montag bis zum ende der woche"),
    ("de", "buche ein zimmer ab montag bis zum wochenende"),
    ("pt", "reserva um quarto de segunda até ao fim da semana"),
])
def test_the_week_of_the_start(lang, text):
    assert _read(text, lang) == (MONDAY, NEXT_MONDAY)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "book a room from thursday until the end of the week", 11),
    ("es", "estoy fuera a partir del jueves hasta el final de la semana", 11),
    ("nl", "boek een kamer vanaf donderdag tot het einde van de week", 11),
    ("it", "prenota una camera da domani alla fine della settimana", 11),
])
def test_a_start_in_this_week(lang, text, start):
    assert _read(text, lang) == (datetime(2026, 6, start), MONDAY)


@pytest.mark.parametrize("lang, text", [
    ("en", "book a room from monday to the end of the month"),
])
def test_the_month_of_a_weekday(lang, text):
    assert _read(text, lang, datetime(2026, 6, 30, 9)) == (
        datetime(2026, 7, 6), datetime(2026, 8, 1))


@pytest.mark.parametrize("lang, text", [
    ("es", "vacaciones a partir del jueves hasta el fin de semana"),
    ("nl", "vakantie vanaf donderdag tot het weekend"),
    ("pt", "férias a partir de quinta até ao fim de semana"),
])
def test_the_weekend_of_the_start(lang, text):
    assert _read(text, lang, datetime(2026, 6, 14, 9)) == (datetime(2026, 6, 18), NEXT_MONDAY)


# Ruling 1 reads a date with no year.
@pytest.mark.parametrize("lang, text, start, end", [
    ("en", "book a room from march 3 to the end of the month",
     datetime(2026, 3, 3), datetime(2026, 7, 1)),
    ("en", "book a room from july 3 to the end of the month",
     datetime(2025, 7, 3), datetime(2026, 7, 1)),
    ("it", "prenota una camera dal 3 luglio alla fine del mese",
     datetime(2026, 7, 3), datetime(2026, 7, 4)),
    ("it", "prenota una camera dal 3 luglio alla fine di questo mese",
     datetime(2026, 7, 3), datetime(2026, 7, 4)),
    ("es", "estoy fuera a partir del 3 de julio hasta el fin del mes",
     datetime(2026, 7, 3), datetime(2026, 7, 4)),
])
def test_a_written_date_keeps_its_reading(lang, text, start, end):
    assert _read(text, lang) == (start, end)


def test_said_on_a_sunday():
    assert _read("book a room from tomorrow until the end of the week", "en",
                 datetime(2026, 6, 14, 22)) == (MONDAY, NEXT_MONDAY)


@pytest.mark.parametrize("text, start, end", [
    ("from monday to friday", MONDAY, datetime(2026, 6, 20)),
    ("until the end of the week", ANCHOR, MONDAY),
    ("from june 1 to the end of the month", datetime(2026, 6, 1), datetime(2026, 7, 1)),
    ("from june 8 to the end of the week", datetime(2026, 6, 8), MONDAY),
    ("from monday until the end of next week", MONDAY, NEXT_MONDAY),
    ("from monday to the end of june", MONDAY, datetime(2026, 7, 1)),
    ("from july 3 until the end of the year", datetime(2026, 7, 3), datetime(2027, 1, 1)),
])
def test_these_ranges_stay(text, start, end):
    assert _read(text, "en") == (start, end)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2630")
def test_the_rest_of_the_week():
    assert _read("vacation starting monday the rest of the week", "en") == (
        MONDAY, NEXT_MONDAY)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/2630")
@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "réserve une chambre de demain à la fin de la semaine",
     datetime(2026, 6, 11), MONDAY),
    ("fr", "réserve une chambre de lundi à la fin de la semaine", MONDAY, NEXT_MONDAY),
    ("es", "reserva una habitación del lunes al final de la semana", MONDAY, NEXT_MONDAY),
    ("pt", "reserva um quarto de segunda ao fim da semana", MONDAY, NEXT_MONDAY),
    ("es", "reserva una habitación desde el lunes hasta el final de la semana",
     MONDAY, NEXT_MONDAY),
    ("it", "prenota una camera da lunedì alla fine della settimana", MONDAY, NEXT_MONDAY),
    ("it", "prenota una camera da venerdì alla fine della settimana",
     datetime(2026, 6, 12), MONDAY),
])
def test_a_range_that_an_ambiguous_word_opens(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("lang, text, start", [
    ("es", "pon una alarma a partir del lunes a las 9", datetime(2026, 6, 15, 9)),
    ("fr", "mets une alarme à partir du 3 juillet à 9h", datetime(2026, 7, 3, 9)),
    ("pt", "põe um alarme a partir da segunda às 9", datetime(2026, 6, 15, 9)),
    ("it", "metti una sveglia da domani alla mattina presto", datetime(2026, 6, 11, 6)),
])
def test_a_clock_behind_the_start_stays(lang, text, start):
    assert _read(text, lang)[0] == start


@pytest.mark.parametrize("lang, text, start, end", [
    ("pt", "lembra-me da reunião de amanhã ao meio-dia",
     datetime(2026, 6, 11, 12), datetime(2026, 6, 11, 12, 1)),
    ("pt", "o almoço de domingo ao meio dia",
     datetime(2026, 6, 14, 12), datetime(2026, 6, 14, 12, 1)),
    ("fr", "la réunion de demain à la fin de l'après-midi",
     datetime(2026, 6, 11, 12), datetime(2026, 6, 11, 18)),
    ("fr", "déplace la réunion de demain à lundi",
     datetime(2026, 6, 11), datetime(2026, 6, 12)),
    ("es", "recuérdame la reunión del lunes a finales de mes",
     datetime(2026, 6, 15), datetime(2026, 6, 16)),
    ("it", "sveglia da domani alla mattina presto fino alla fine della settimana",
     datetime(2026, 6, 11, 6), datetime(2026, 6, 15)),
    ("it", "lavoro da domani alla sera fino alla metà del mese",
     datetime(2026, 6, 11, 18), datetime(2026, 6, 21)),
    ("it", "da sabato alla prossima settimana, alla fine del mese pago",
     datetime(2026, 6, 20), datetime(2026, 6, 21)),
    ("it", "vado da marco domani alla fine della settimana",
     datetime(2026, 6, 11), datetime(2026, 6, 12)),
])
def test_a_time_or_a_target_behind_a_day_stays(lang, text, start, end):
    assert _read(text, lang) == (start, end)


@pytest.mark.parametrize("lang, text", [
    ("en", "remind me on monday to finish the report by the end of the week"),
    ("en", "remind me monday to call mom before the weekend"),
    ("en", "reschedule monday to the weekend"),
    ("en", "monday to work, home for the weekend"),
    ("pt", "lembra-me na segunda de entregar o relatório até ao fim da semana"),
    ("es", "recuérdame el lunes que tengo hasta el final de la semana para pagar"),
    ("es", "mueve la reunión del lunes al fin de semana"),
    ("fr", "rappelle-moi lundi que j'ai jusqu'à la fin de la semaine pour payer"),
    ("fr", "déplace la réunion de lundi au week-end"),
    ("it", "ricordami lunedì di finire il rapporto entro la fine della settimana"),
    ("it", "sposta la riunione di lunedì al fine settimana"),
    ("nl", "herinner me maandag dat ik tot het einde van de week heb om te betalen"),
])
def test_a_day_and_a_deadline_are_no_range(lang, text):
    assert _read(text, lang) == (MONDAY, datetime(2026, 6, 16))


def test_a_german_day_and_deadline_are_no_range():
    text = "erinnere mich am montag den bericht bis ende der woche abzugeben"
    span = extract_timespan(text, "de", ANCHOR).span
    assert (span.start, span.end) == (MONDAY, datetime(2026, 6, 16))


@pytest.mark.parametrize("lang, text", [
    ("de", "seit montag bis ende der woche"),
    ("fr", "depuis lundi jusqu'à la fin de la semaine"),
    ("nl", "sinds maandag tot het einde van de week"),
])
def test_since_monday_starts_on_the_last_monday(lang, text):
    assert extract_timespan(text, lang, ANCHOR).span.start == datetime(2026, 6, 8)


def test_a_moved_event_keeps_both_mentions():
    text = "déplace la réunion de lundi à la fin de la semaine"
    assert [s.span.start for s in extract_timespans(text, "fr", ANCHOR)][0] == MONDAY
    assert len(extract_timespans(text, "fr", ANCHOR)) == 2
