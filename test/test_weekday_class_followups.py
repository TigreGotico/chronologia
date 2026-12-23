# -*- coding: utf-8 -*-
"""Working-day rules, Danish "om mandagen", Galician "dentro dun" and a count
after a clock.

Anchor: Monday 2026-12-14 19:40.  Every expected value is counted on the
calendar of December 2026 or stated by the phrase.
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_recurrence, extract_timespan
from chronologia.astrodate import AstroDate
from chronologia.recurrence import occurrences

ANCHOR = datetime(2026, 12, 14, 19, 40)


@pytest.mark.parametrize("lang,text,dates", [
    # a whole number of weeks holds each weekday once a week
    ("es", "todos los días laborables a las 7 durante 2 semanas", 10),
    ("fr", "tous les jours de semaine pendant 2 semaines", 10),
    ("ca", "tots els dies feiners durant 2 setmanes", 10),
    ("gl", "todos os días laborables durante 2 semanas", 10),
    ("it", "tutti i giorni feriali per una settimana", 5),
    ("pt", "todos os dias úteis durante uma semana", 5),
    ("en", "every working day for 2 weeks", 10),
    ("en", "every weekday for 2 weeks", 10),
    ("en", "every monday and friday for 2 weeks", 4),
    ("en", "every weekend for 3 weeks", 6),
    # 14 to 23 December: 14-18 and 21-23
    ("es", "todos los días laborables durante 10 días", 8),
    # 14, 15 and 16 December
    ("en", "every weekday for 3 days", 3),
    # the weeks of 14 and 28 December
    ("en", "every other weekday for 4 weeks", 10),
    # the weekday range leaves three days of each week
    ("en", "every weekday from monday to wednesday for 2 weeks", 6),
])
def test_a_length_counts_each_weekday_of_the_rule(lang, text, dates):
    rule = extract_recurrence(text, lang, ANCHOR)[0]
    assert rule.count == dates
    assert len(list(occurrences(rule, ANCHOR))) == dates


@pytest.mark.parametrize("lang,text,start,rest", [
    # the weekday of the week that the count reaches, as in the other word
    # order ("mandag om to uger kl 7")
    ("da", "mandag kl 7 om to uger", (2026, 12, 28, 7, 0), ""),
    ("da", "mandag kl 7.30 om to uger", (2026, 12, 28, 7, 30), ""),
    ("da", "mandag halv otte om to uger", (2026, 12, 28, 7, 30), ""),
    ("da", "fredag kl 14 om to uger", (2027, 1, 1, 14, 0), ""),
    ("sv", "måndag klockan 7 om två veckor", (2026, 12, 28, 7, 0), ""),
    ("nb", "mandag klokka 7 om to uker", (2026, 12, 28, 7, 0), ""),
    ("en", "monday at 7 in two weeks", (2026, 12, 28, 7, 0), ""),
    ("de", "montag um 7 uhr in zwei wochen", (2026, 12, 28, 7, 0), ""),
    ("nl", "maandag om 7 uur over twee weken", (2026, 12, 28, 7, 0), ""),
    ("es", "el lunes a las 7 en dos semanas", (2026, 12, 28, 7, 0), ""),
    ("en", "monday evening in two weeks", (2026, 12, 28, 18, 0), ""),
    # any other count leaves the day and its clock together
    ("da", "i morgen kl 7 om en uge", (2026, 12, 15, 7, 0), "om en uge"),
    ("da", "møde på fredag kl 10 om en dag i skoven",
     (2026, 12, 18, 10, 0), "møde om en dag i skoven"),
    ("da", "den 21. december kl 7 om to uger",
     (2026, 12, 21, 7, 0), "om to uger"),
    ("en", "monday at 7 or in two weeks",
     (2026, 12, 21, 7, 0), "or in two weeks"),
])
def test_a_count_after_a_clock_does_not_take_the_clock(lang, text, start, rest):
    found = extract_timespan(text, lang, ANCHOR)
    assert (found[0].start, found[1]) == (AstroDate(*start), rest)


@pytest.mark.parametrize("text", [
    # a date, a day or a week names the one Monday
    "om mandagen den 21. december kl 7",
    "om mandagen kl 7 den 21. december",
    "om mandagen i denne uge kl 7",
    "om mandagen kl 7 i denne uge",
    # the clock belongs to another day or another clause
    "filmen handler om mandagen, den vises i morgen kl 20",
    "mind mig i morgen kl 9 om fredagen",
    "om mandagen, da de kom hjem kl 7",
    # "om" is "about"
    "fortæl om mandagen kl 7",
    "fortæl mig om mandagen kl 7",
])
def test_da_om_mandagen_that_names_one_monday(text):
    assert extract_recurrence(text, "da", ANCHOR) is None


@pytest.mark.parametrize("text,start", [
    ("om mandagen den 21/12/2026 kl 7", (2026, 12, 21, 7, 0)),
    ("mind mig i morgen kl 9 om fredagen", (2026, 12, 15, 9, 0)),
])
def test_da_event_beside_om_mandagen_keeps_its_date(text, start):
    event = extract_event(text, "da", ANCHOR)
    assert (event.span.start, event.recurrence) == (AstroDate(*start), None)


@pytest.mark.parametrize("text,rule,rest", [
    ("jeg går til yoga hver onsdag kl 19", "FREQ=WEEKLY;BYDAY=WE;BYHOUR=19",
     "jeg går til yoga"),
    ("jeg går til yoga om onsdagen kl 19", "FREQ=WEEKLY;BYDAY=WE;BYHOUR=19",
     "jeg går til yoga"),
    ("husk at tage til fodbold om lørdagen kl 10",
     "FREQ=WEEKLY;BYDAY=SA;BYHOUR=10", "husk at tage til fodbold"),
])
def test_da_til_before_an_activity_is_no_end(text, rule, rest):
    found = extract_recurrence(text, "da", ANCHOR)
    assert (found[0].to_string(), found[1]) == (rule, rest)


@pytest.mark.parametrize("lang,text,rule,rest", [
    ("en", "every 2 working days and every monday",
     "FREQ=WEEKLY;BYDAY=MO", "every 2 working days and"),
    ("en", "water the plants every 2 working days and call mum every sunday",
     "FREQ=WEEKLY;BYDAY=SU",
     "water the plants every 2 working days and call mum"),
    ("es", "cada 3 días laborables y todos los lunes",
     "FREQ=WEEKLY;BYDAY=MO", "cada 3 días laborables y"),
])
def test_a_counted_working_day_does_not_hide_a_later_rule(
        lang, text, rule, rest):
    found = extract_recurrence(text, lang, ANCHOR)
    assert found is not None
    assert (found[0].to_string(), found[1]) == (rule, rest)


@pytest.mark.parametrize("text,summary", [
    ("reunión dentro dun edificio o luns ás 10",
     "reunión dentro dun edificio"),
    ("gardar o regalo dentro dunha caixa mañá ás 7",
     "gardar o regalo dentro dunha caixa"),
])
def test_gl_dun_before_a_thing_stays_one_word(text, summary):
    assert extract_event(text, "gl", ANCHOR).summary == summary


@pytest.mark.parametrize("text", [
    "revisar as contas dentro dun trimestre",
    "dentro dunha noite",
    "dentro dunha tarde",
    "en dunha hora",
])
def test_gl_dun_before_no_unit_is_no_date(text):
    assert extract_timespan(text, "gl", ANCHOR) is None


@pytest.mark.parametrize("lang,text,rule", [
    ("es", "todos los días laborables y festivos a las 7", "FREQ=DAILY;BYHOUR=7"),
    ("it", "tutti i giorni feriali e festivi alle 7", "FREQ=DAILY;BYHOUR=7"),
    ("pt", "todos os dias úteis e feriados às 7", "FREQ=DAILY;BYHOUR=7"),
    ("fr", "tous les jours ouvrables et fériés à 7 heures",
     "FREQ=DAILY;BYHOUR=7"),
    ("ca", "tots els dies feiners i festius a les 7", "FREQ=DAILY;BYHOUR=7"),
    ("gl", "todos os días laborables e festivos ás 7", "FREQ=DAILY;BYHOUR=7"),
    ("es", "todos los días laborables o no", "FREQ=DAILY"),
    ("it", "tutti i giorni lavorativi e non", "FREQ=DAILY"),
    ("pt", "todos os dias úteis ou não", "FREQ=DAILY"),
    ("fr", "tous les jours ouvrables ou non", "FREQ=DAILY"),
    ("pt", "todos os dias úteis e fins de semana", "FREQ=DAILY"),
    ("es", "todos los días laborables y los fines de semana", "FREQ=DAILY"),
    ("en", "every weekday and weekend", "FREQ=DAILY"),
])
def test_working_days_and_the_other_days_are_every_day(lang, text, rule):
    assert extract_recurrence(text, lang, ANCHOR)[0].to_string() == rule


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1980")
def test_da_a_cancelled_meeting_is_no_weekly_rule():
    assert extract_recurrence("mødet om mandagen kl 7 er aflyst", "da",
                              ANCHOR) is None


# -- controls ----------------------------------------------------------------

def _rule(text, lang, anchor=ANCHOR):
    found = extract_recurrence(text, lang, anchor)
    return None if found is None else (found[0].to_string(), found[1])


WORKWEEK = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"


@pytest.mark.parametrize("text,anchor,rule,rest", [
    # Wednesday 16 December: 16-18, 21-25 and 28-29 December
    ("every weekday for 2 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;COUNT=10;BYDAY=MO,TU,WE,TH,FR", ""),
    # 16-18 December and 28 December to 1 January
    ("every other weekday for 3 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;INTERVAL=2;COUNT=8;BYDAY=MO,TU,WE,TH,FR", ""),
    # Saturday 19 and Sunday 20 December hold no weekday
    ("every weekday for 2 days", datetime(2026, 12, 19), WORKWEEK,
     "for 2 days"),
    # every Tuesday and Wednesday of 14 days, and 6 days from a Thursday
    ("every tuesday and wednesday for 2 weeks", datetime(2026, 12, 17),
     "FREQ=WEEKLY;COUNT=4;BYDAY=TU,WE", ""),
    ("every tuesday and wednesday for 6 days", datetime(2026, 12, 17),
     "FREQ=WEEKLY;COUNT=1;BYDAY=TU,WE", ""),
    ("every monday for 6 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;COUNT=6;BYDAY=MO", ""),
    ("every week for 6 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;COUNT=6", ""),
    ("every weekday for 2 weeks", None,
     "FREQ=WEEKLY;COUNT=10;BYDAY=MO,TU,WE,TH,FR", ""),
    # ten days hold six to eight weekdays, by the day that they start on
    ("every weekday for 10 days", None, WORKWEEK, "for 10 days"),
    ("every weekday starting march 1 for 10 days", ANCHOR, WORKWEEK,
     "starting march 1 for 10 days"),
    ("every day from monday to friday for 2 weeks", ANCHOR,
     "FREQ=DAILY;COUNT=10;BYDAY=MO,TU,WE,TH,FR", ""),
])
def test_a_length_counts_from_the_anchor_day(text, anchor, rule, rest):
    assert _rule(text, "en", anchor) == (rule, rest)


@pytest.mark.parametrize("lang,text,start,rest", [
    # the comma starts another clause
    ("en", "monday at 7, in two weeks we leave",
     (2026, 12, 21, 7, 0), "in two weeks we leave"),
    ("en", "friday at 7:30 in two weeks", (2027, 1, 1, 7, 30), ""),
    ("en", "in two weeks at 7 on monday", (2026, 12, 28, 7, 0), ""),
    ("en", "dinner in six days at 10 pm", (2026, 12, 20, 22, 0), "dinner"),
    # the first Friday on or after 14 January 2027
    ("en", "friday at 10 in a month", (2027, 1, 15, 10, 0), ""),
    ("da", "mandag om to uger kl 7", (2026, 12, 28, 7, 0), ""),
    ("da", "kvart over tre om tre dage", (2026, 12, 17, 3, 15), ""),
    ("da", "fem over syv om tre dage", (2026, 12, 17, 7, 5), ""),
    ("de", "um 8 uhr einem freund schreiben",
     (2026, 12, 15, 8, 0), "einem freund schreiben"),
    ("de", "um 8 uhr einer freundin schreiben",
     (2026, 12, 15, 8, 0), "einer freundin schreiben"),
    ("gl", "unha reunión dun mes en maio",
     (2027, 5, 1, 0, 0), "unha reunión dun mes"),
    ("gl", "dentro dunha hora", (2026, 12, 14, 20, 40), ""),
    ("gl", "dentro dunha quincena", (2026, 12, 28, 19, 40), ""),
])
def test_a_clock_or_a_count_reads(lang, text, start, rest):
    found = extract_timespan(text, lang, ANCHOR)
    assert (found[0].start, found[1]) == (AstroDate(*start), rest)


def test_gl_dentro_dunha_hora_e_media_does_not_lose_the_half():
    """One and a half hours from the anchor is 21:10, never 20:40."""
    found = extract_timespan("dentro dunha hora e media", "gl", ANCHOR)
    assert found is None or found[0].start == AstroDate(2026, 12, 14, 21, 10)


@pytest.mark.parametrize("text,rule,rest", [
    ("om mandagen kl 7 fra 1. januar", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "fra 1. januar"),
    ("om mandagen kl 7 næste år", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "næste år"),
    ("om mandagen kl 7 til juni",
     "FREQ=WEEKLY;UNTIL=20270601T000000;BYDAY=MO;BYHOUR=7", ""),
    ("kl 7 om morgenen om mandagen", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", ""),
    ("hver onsdag til jul", "FREQ=WEEKLY;UNTIL=20261225T000000;BYDAY=WE", ""),
])
def test_da_om_mandagen_with_a_bound_is_still_a_habit(text, rule, rest):
    assert _rule(text, "da") == (rule, rest)


@pytest.mark.parametrize("lang,text", [
    # "and not" leaves the other days out
    ("es", "todos los días laborables y no los fines de semana"),
    ("es", "todos los días laborables y no festivos"),
    ("it", "tutti i giorni feriali e non festivi"),
    ("it", "tutti i giorni feriali e non la domenica"),
    ("fr", "tous les jours ouvrables et non le week-end"),
])
def test_working_days_and_not_the_others_is_monday_to_friday(lang, text):
    assert _rule(text, lang)[0] == WORKWEEK


def test_every_other_weekday_and_weekend_is_not_every_second_day():
    assert _rule("every other weekday and weekend", "en") == (
        "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR", "and weekend")


@pytest.mark.parametrize("lang,text", [
    ("es", "cada día laborable"), ("es", "todos los días laborables"),
    ("es", "cada dia laborable"), ("es", "todos los dias laborables"),
    ("es", "cada día hábil"), ("es", "todos los días hábiles"),
    ("es", "cada dia habil"), ("es", "todos los dias habiles"),
    ("it", "ogni giorno feriale"), ("it", "tutti i giorni feriali"),
    ("it", "ogni giorno lavorativo"), ("it", "tutti i giorni lavorativi"),
    ("pt", "cada dia útil"), ("pt", "todos os dias úteis"),
    ("pt", "cada dia util"), ("pt", "todos os dias uteis"),
    ("pt", "cada dia de semana"), ("pt", "todos os dias de semana"),
    ("fr", "chaque jour de semaine"), ("fr", "tous les jours de semaine"),
    ("fr", "chaque jour ouvrable"), ("fr", "tous les jours ouvrables"),
    ("fr", "chaque jour ouvré"), ("fr", "tous les jours ouvrés"),
    ("ca", "cada dia feiner"), ("ca", "tots els dies feiners"),
    ("ca", "cada dia laborable"), ("ca", "tots els dies laborables"),
    ("ca", "cada dia de feina"), ("ca", "tots els dies de feina"),
    ("gl", "cada día laborable"), ("gl", "todos os días laborables"),
    ("gl", "cada dia laborable"), ("gl", "todos os dias laborables"),
    ("gl", "cada día hábil"), ("gl", "todos os días hábiles"),
    ("gl", "cada dia habil"), ("gl", "todos os dias habiles"),
    ("gl", "cada día de traballo"), ("gl", "todos os días de traballo"),
    ("gl", "cada dia de traballo"), ("gl", "todos os dias de traballo"),
])
def test_each_working_day_noun(lang, text):
    """One row for each entry of ``marker_weekday.voc``."""
    assert _rule(text, lang) == (WORKWEEK, "")


@pytest.mark.parametrize("lang,rest", [
    (lang, rest) for lang, rows in {
        "es": ["y festivo", "y festivos", "o festivo", "o festivos", "o no"],
        "it": ["e festivo", "e festivi", "o festivo", "o festivi", "o non",
               "o no", "e non"],
        "pt": ["e feriado", "e feriados", "ou feriado", "ou feriados",
               "ou não"],
        "fr": ["et férié", "et fériés", "ou férié", "ou fériés", "ou non",
               "ou pas"],
        "ca": ["i festiu", "i festius", "o festiu", "o festius", "o no"],
        "gl": ["e festivo", "e festivos", "ou festivo", "ou festivos",
               "ou non"],
    }.items() for rest in rows])
def test_each_word_that_adds_the_other_days(lang, rest):
    """One row for each entry of ``marker_weekday_rest*.voc``."""
    noun = {"es": "todos los días laborables", "it": "tutti i giorni feriali",
            "pt": "todos os dias úteis", "fr": "tous les jours ouvrables",
            "ca": "tots els dies feiners", "gl": "todos os días laborables"}
    assert _rule(f"{noun[lang]} {rest}", lang)[0] == "FREQ=DAILY"


@pytest.mark.parametrize("verb", [
    "fortæl", "fortælle", "fortæller", "fortalte", "fortalt", "handle",
    "handler", "handlede", "handlet", "tal", "tale", "taler", "talte", "talt"])
def test_da_each_verb_that_takes_om(verb):
    assert _rule(f"{verb} om mandagen kl 7", "da") is None
