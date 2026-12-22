# -*- coding: utf-8 -*-
"""Reminder phrases from chronologia#1882.

Anchor: Monday 2026-12-14 19:40, the anchor of the issue.  Every expected value
is anchor arithmetic or the rule that the phrase states.  The sources of the
words are in the headers of the ``.voc`` files.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 12, 14, 19, 40)
WORKWEEK = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
OPEN_SPAN = pytest.mark.xfail(strict=True, raises=AssertionError,
                              reason="chronologia#1098")


def _rule(text, lang):
    found = extract_recurrence(text, lang, ANCHOR)
    return None if found is None else (found[0].to_string(), found[1])


def _start(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    return None if found is None else (found[0].start, found[1])


# -- Every working day -------------------------------------------------------

@pytest.mark.parametrize("lang,text,hour,rest", [
    # the rows of the issue
    ("es", "todos los días laborables a las 7", 7, ""),
    ("it", "ogni giorno feriale alle 7", 7, ""),
    ("pt", "todos os dias úteis às 7", 7, ""),
    ("ca", "cada dia feiner a les 7", 7, ""),
    ("gl", "cada día laborable ás 7", 7, ""),
    ("fr", "tous les jours de semaine à 7 heures", 7, ""),
    # the other number, and the synonyms that the same sources give
    ("es", "cada día laborable a las 7", 7, ""),
    ("es", "todos los días hábiles a las 7", 7, ""),
    ("it", "tutti i giorni feriali alle 7", 7, ""),
    ("it", "ogni giorno lavorativo alle 7", 7, ""),
    ("pt", "cada dia útil às 7", 7, ""),
    ("pt", "todos os dias de semana às 7", 7, ""),
    ("ca", "tots els dies feiners a les 7", 7, ""),
    ("ca", "cada dia laborable a les 7", 7, ""),
    ("ca", "cada dia de feina a les 7", 7, ""),
    ("gl", "todos os días laborables ás 7", 7, ""),
    ("gl", "cada día de traballo ás 7", 7, ""),
    ("fr", "chaque jour de semaine à 7 heures", 7, ""),
    ("fr", "tous les jours ouvrés à 7 heures", 7, ""),
    ("fr", "tous les jours ouvrables à 7 heures", 7, ""),
    ("en", "every working day at 7", 7, ""),
    ("en", "every business day at 7", 7, ""),
    # the rest of the request stays
    ("es", "enciende la luz todos los días laborables a las 7", 7,
     "enciende la luz"),
    ("fr", "allume la lumière tous les jours de semaine à 7 heures", 7,
     "allume la lumière"),
])
def test_every_working_day(lang, text, hour, rest):
    assert _rule(text, lang) == (f"{WORKWEEK};BYHOUR={hour}", rest)


@pytest.mark.parametrize("lang,text", [
    ("es", "todos los días a las 7"),
    ("it", "ogni giorno alle 7"),
    ("pt", "todos os dias às 7"),
    ("ca", "cada dia a les 7"),
    ("gl", "cada día ás 7"),
    ("fr", "tous les jours à 7 heures"),
    ("en", "every day at 7"),
])
def test_every_day_is_still_daily(lang, text):
    assert _rule(text, lang) == ("FREQ=DAILY;BYHOUR=7", "")


def test_en_every_day_working_is_not_the_working_day():
    """"working" after "day" is the verb."""
    assert _rule("every day working from home", "en") == (
        "FREQ=DAILY", "working from home")


@pytest.mark.parametrize("lang,text", [
    ("es", "cada 3 días laborables"),
    ("pt", "a cada 3 dias úteis"),
    ("en", "every other working day"),
    ("en", "every 2 working days"),
    ("en", "every first business day"),
    ("es", "cada primer día laborable"),
])
def test_every_nth_working_day_has_no_rule(lang, text):
    """A count of working days steps over the weekend, and RFC 5545 has no
    part that says so.  An ordinal with no period names no rule either."""
    assert _rule(text, lang) is None


@pytest.mark.parametrize("text,rrule", [
    ("every other weekday", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR"),
    ("every second weekday", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR"),
    ("every third weekday", "FREQ=WEEKLY;INTERVAL=3;BYDAY=MO,TU,WE,TH,FR"),
    ("every 2 weekdays", "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR"),
    ("every 3 weekdays", "FREQ=WEEKLY;INTERVAL=3;BYDAY=MO,TU,WE,TH,FR"),
    ("every first weekday", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
])
def test_single_word_weekday_keeps_its_interval_reading(text, rrule):
    """The pre-existing one-word class noun keeps its base reading."""
    assert _rule(text, "en") == (rrule, "")


def test_the_working_day_takes_an_end():
    """Friday of the anchor's week is 18 December."""
    assert _rule("todos los días laborables hasta el viernes", "es") == (
        "FREQ=WEEKLY;UNTIL=20261218T000000;BYDAY=MO,TU,WE,TH,FR", "")


def test_an_adjective_after_a_comma_is_an_aside():
    assert _rule("todos los días, laborables y festivos, a las 7", "es") == (
        "FREQ=DAILY;BYHOUR=7", "laborables y festivos")


def test_pt_todo_o_dia_util_is_one_whole_day():
    """Priberam s.v. "todo": Inteiro, íntegro, completo."""
    assert _rule("todo o dia útil", "pt") is None


@pytest.mark.parametrize("lang,text", [
    ("es", "el primer día laborable de cada mes"),
    ("en", "the first working day of every month"),
])
def test_first_working_day_of_the_month_is_monthly(lang, text):
    assert _rule(text, lang) == (
        "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=1", "")


# -- de: the word after "Uhr" ------------------------------------------------

@pytest.mark.parametrize("text,start,rest", [
    ("schalte das licht um 8 uhr ein", (15, 8, 0), "schalte das licht ein"),
    ("schalte das licht um acht uhr ein", (15, 8, 0), "schalte das licht ein"),
    ("schalte die lampe morgen um 20 uhr ein", (15, 20, 0),
     "schalte die lampe ein"),
    ("stell den wecker um ein uhr ein", (15, 1, 0), "stell den wecker ein"),
    ("um 8 uhr ein meeting", (15, 8, 0), "ein meeting"),
    ("um 8 uhr eine besprechung", (15, 8, 0), "eine besprechung"),
    ("um 8 uhr einen termin", (15, 8, 0), "einen termin"),
    ("um 8 uhr eines tages", (15, 8, 0), "eines tages"),
])
def test_de_ein_after_uhr_is_no_minute(text, start, rest):
    day, hour, minute = start
    assert _start(text, "de") == (AstroDate(2026, 12, day, hour, minute), rest)


@pytest.mark.parametrize("text,minute", [
    ("um acht uhr eins", 1), ("um 8 uhr 1", 1), ("um acht uhr zwei", 2),
    ("um acht uhr einundzwanzig", 21), ("um 8 uhr 15", 15),
])
def test_de_minute_after_uhr_still_reads(text, minute):
    assert _start(text, "de") == (AstroDate(2026, 12, 15, 8, minute), "")


def test_de_eine_minute_after_uhr_is_a_minute():
    assert _start("um 8 uhr eine minute", "de")[0] == AstroDate(
        2026, 12, 15, 8, 1)


# -- gl: "dun" and "dunha" are "de" and the article --------------------------

@pytest.mark.parametrize("text,start,rest", [
    ("dentro dunha hora", (2026, 12, 14, 20, 40), ""),
    ("avísame dentro dunha hora", (2026, 12, 14, 20, 40), "avísame"),
    ("dentro dun minuto", (2026, 12, 14, 19, 41), ""),
    ("dentro dunha semana", (2026, 12, 21, 19, 40), ""),
    ("dentro dun mes", (2027, 1, 14, 19, 40), ""),
])
def test_gl_dentro_dunha(text, start, rest):
    assert _start(text, "gl") == (AstroDate(*start), rest)


@pytest.mark.parametrize("text", [
    "dentro dunha caixa", "a casa dunha amiga", "os choros dun neno"])
def test_gl_dunha_before_another_noun_is_no_date(text):
    assert extract_timespan(text, "gl", ANCHOR) is None


# -- da: "kl" before a written clock -----------------------------------------

@pytest.mark.parametrize("text,rest", [
    ("varm bilen kl 6.30", "varm bilen"),
    ("varm bilen kl. 6.30", "varm bilen"),
    ("varm bilen kl. 6:30", "varm bilen"),
    ("varm bilen klokken 6.30", "varm bilen"),
    ("klokken 06.30", ""),
])
def test_da_kl_before_a_written_clock_is_read(text, rest):
    assert _start(text, "da") == (AstroDate(2026, 12, 15, 6, 30), rest)


def test_da_kl_on_both_ends_of_a_range():
    found = extract_timespan("fra kl 6.30 til kl 7.30", "da", ANCHOR)
    assert (found[0].start, found[1]) == (AstroDate(2026, 12, 15, 6, 30), "")


@pytest.mark.parametrize("text,start", [
    ("kl 7 om aftenen", (2026, 12, 15, 19, 0)),
    ("halv otte om aftenen", (2026, 12, 15, 19, 30)),
    # three days on from the anchor day, at 7
    ("klokken 7 om tre dage", (2026, 12, 17, 7, 0)),
])
def test_da_om_after_a_clock(text, start):
    """"om" belongs to the clock only before a part of the day."""
    assert _start(text, "da") == (AstroDate(*start), "")


# -- da: "om mandagen" is "hver mandag" --------------------------------------

@pytest.mark.parametrize("text,rule,rest", [
    ("om mandagen kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", ""),
    ("om tirsdagen kl 7", "FREQ=WEEKLY;BYDAY=TU;BYHOUR=7", ""),
    ("om onsdagen kl 7", "FREQ=WEEKLY;BYDAY=WE;BYHOUR=7", ""),
    ("om torsdagen kl 7", "FREQ=WEEKLY;BYDAY=TH;BYHOUR=7", ""),
    ("om fredagen kl 7", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=7", ""),
    ("om lørdagen kl 7", "FREQ=WEEKLY;BYDAY=SA;BYHOUR=7", ""),
    ("om søndagen kl 7", "FREQ=WEEKLY;BYDAY=SU;BYHOUR=7", ""),
    ("om mandagen og onsdagen kl 7", "FREQ=WEEKLY;BYDAY=MO,WE;BYHOUR=7", ""),
    ("om lørdagen og om søndagen kl 9", "FREQ=WEEKLY;BYDAY=SA,SU;BYHOUR=9", ""),
    ("om mandagen halv otte", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=30", ""),
    ("om mandagen", "FREQ=WEEKLY;BYDAY=MO", ""),
    ("tænd lyset om mandagen kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "tænd lyset"),
    ("tænd lyset kl 7 om mandagen", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "tænd lyset"),
])
def test_da_om_mandagen_is_every_monday(text, rule, rest):
    assert _rule(text, "da") == (rule, rest)


@pytest.mark.parametrize("text", [
    "fortæl om mandag",
    "fortæl om mandagen",
    "fortæl om mandagens program kl 7",
    "om mandag kl 7",
    # DDO, "om mandagen", sense 2: one certain Monday
    "om mandagen, da Petruska og Marie kom hjem",
])
def test_da_om_without_the_habitual_reading(text):
    assert extract_recurrence(text, "da", ANCHOR) is None


# -- "after" a clock is an open span (ruling 33) -----------------------------

@OPEN_SPAN
@pytest.mark.parametrize("lang,text", [
    ("en", "after 6 pm"), ("da", "efter klokken 18")])
def test_after_a_clock_starts_after_it(lang, text):
    """18:00 is past at the anchor, so the next one is on 15 December."""
    found = extract_timespan(text, lang, ANCHOR)
    assert found is not None
    assert found[0].start == AstroDate(2026, 12, 15, 18, 1)
