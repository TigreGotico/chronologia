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
    ("en", "friday at 10 two weeks ago", (2026, 12, 4, 10, 0), ""),
    ("en", "dinner monday at 7 two weeks from now",
     (2026, 12, 28, 7, 0), "dinner"),
    ("en", "i worked friday at 5 two weeks ago for three hours",
     (2026, 12, 4, 5, 0), "i worked"),
    # one week or one month, said with the unit alone
    ("pl", "w piątek o 10 za tydzień", (2026, 12, 25, 10, 0), ""),
    ("ru", "в пятницу в 10 через неделю", (2026, 12, 25, 10, 0), ""),
    ("cs", "v pátek v 10 za týden", (2026, 12, 25, 10, 0), ""),
    ("uk", "зустріч у понеділок о 9 через місяць",
     (2027, 1, 18, 9, 0), "зустріч"),
    ("sk", "v piatok o 10 za týždeň", (2026, 12, 25, 10, 0), ""),
    ("hr", "u petak navečer za tjedan", (2026, 12, 25, 18, 0), ""),
    ("sr", "u petak u 10 za mesec", (2027, 1, 15, 10, 0), ""),
    ("bg", "в петък в 10 след седмица", (2026, 12, 25, 10, 0), ""),
    ("mk", "во петок во 10 за седмица", (2026, 12, 25, 10, 0), ""),
    ("is", "föstudag klukkan 10 eftir viku", (2026, 12, 25, 10, 0), ""),
    # any other count leaves the day and its clock together
    ("en", "friday from 9:30, in three days i rest",
     (2026, 12, 18, 9, 30), "in three days i rest"),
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
    "om mandagen kl 7, den 21. december",
    "møde om mandagen kl 10, 4. januar i lokale 3",
    "om mandagen i denne uge kl 7",
    "om mandagen kl 7 i denne uge",
    # the clock belongs to another day or another clause
    "filmen handler om mandagen, den vises i morgen kl 20",
    "mind mig i morgen kl 9 om fredagen",
    "om mandagen, da de kom hjem kl 7",
    "filmen starter kl 20, om mandagen spiser vi",
    "mødet om mandagen er flyttet til fredag kl 7",
    # "om" is "about"
    "fortæl om mandagen kl 7",
    "fortæl mig om mandagen kl 7",
    "vi ses kl 9 og snakker om fredagen",
    "vi ses i morgen kl 9 i hallen om fredagen",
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
    ("om søndagen ringer jeg til mor kl 10",
     "FREQ=WEEKLY;BYDAY=SU;BYHOUR=10", "ringer jeg til mor"),
    ("om mandagen går jeg til yoga kl 18",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "går jeg til yoga"),
    ("hver dag går jeg til yoga kl 19", "FREQ=DAILY;BYHOUR=19",
     "går jeg til yoga"),
])
def test_da_til_before_an_activity_is_no_end(text, rule, rest):
    found = extract_recurrence(text, "da", ANCHOR)
    assert (found[0].to_string(), found[1]) == (rule, rest)


def test_nb_til_before_an_activity_is_no_end():
    text = "jeg går til yoga hver mandag klokka 18"
    rule, rest = extract_recurrence(text, "nb", ANCHOR)
    assert (rule.to_string(), rest) == (
        "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "jeg går til yoga")
    assert extract_event(text, "nb", ANCHOR).recurrence == rule


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#2472")
@pytest.mark.parametrize("lang,text", [
    ("es", "trabajo todos los viernes hasta el mediodía"),
    ("pt", "trabalho todas as sextas até o meio-dia"),
    ("nl", "elke vrijdag tot de middag"),
    ("de", "jeden montag bis etwa 18 uhr"),
    ("en", "every friday until noon"),
])
def test_the_hour_after_until_is_not_the_start(lang, text):
    """The hour ends each day of the rule, so no date starts at it."""
    assert extract_recurrence(text, lang, ANCHOR)[0].byhour == ()


@pytest.mark.parametrize("lang,text,rule,rest", [
    ("da", "fra januar går jeg til yoga hver onsdag kl 19",
     "FREQ=WEEKLY;BYDAY=WE;BYHOUR=19", "fra januar går jeg til yoga"),
    ("es", "desde enero corro hasta el parque todos los lunes a las 8",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=8", "desde enero corro hasta el parque"),
    ("en", "from january i run until the park every monday at 8",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=8", "from january i run until the park"),
])
def test_a_start_before_the_word_to_is_no_end(lang, text, rule, rest):
    assert _rule(text, lang) == (rule, rest)


@pytest.mark.parametrize("lang,text", [
    ("hi", "हर सोमवार जून तक 8 बजे"),
    ("tr", "her pazartesi haziran ayına kadar saat 8"),
])
def test_an_end_stands_before_its_postposed_word(lang, text):
    """The clock after the word is no end, so the words before it are."""
    until = extract_recurrence(text, lang, ANCHOR)[0].until
    assert (until.year, until.month) == (2027, 6)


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
    # the noun has a "de", which is also "from"
    ("es", "todos los días laborables y fines de semana de 9 a 12",
     "FREQ=DAILY;BYHOUR=9"),
    ("pt", "todos os dias úteis e fins de semana das 8 às 12",
     "FREQ=DAILY;BYHOUR=8"),
    ("fr", "tous les jours ouvrables et week-ends de 8h à 12h",
     "FREQ=DAILY;BYHOUR=8"),
    ("es", "todos los días laborables y fines de semana desde enero",
     "FREQ=DAILY"),
    ("fr", "tous les jours de semaine et fériés à 8 heures",
     "FREQ=DAILY;BYHOUR=8"),
    ("ca", "tots els dies de feina i festius a les 8", "FREQ=DAILY;BYHOUR=8"),
    ("gl", "todos os días de traballo e festivos ás 8", "FREQ=DAILY;BYHOUR=8"),
    # a bound can follow "or not"
    ("it", "tutti i giorni feriali e non per 2 settimane",
     "FREQ=DAILY;COUNT=14"),
    ("it", "tutti i giorni feriali e non fino a giugno",
     "FREQ=DAILY;UNTIL=20270601T000000"),
    ("it", "tutti i giorni feriali e non dalle 8 alle 18",
     "FREQ=DAILY;BYHOUR=8"),
    # a word of the bound stands again after it
    ("it", "tutti i giorni feriali e non per 10 giorni prendere 10 gocce",
     "FREQ=DAILY;COUNT=10"),
    ("es", "todos los días laborables o no hasta nuevo aviso", "FREQ=DAILY"),
    # the exception takes one day out of every day
    ("es", "todos los días laborables y festivos menos los domingos a las 8",
     "FREQ=DAILY;BYHOUR=8"),
    ("fr", "tous les jours ouvrables et fériés sauf le dimanche à 8h",
     "FREQ=DAILY;BYHOUR=8"),
])
def test_working_days_and_the_other_days_are_every_day(lang, text, rule):
    assert extract_recurrence(text, lang, ANCHOR)[0].to_string() == rule


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1980")
def test_da_a_cancelled_meeting_is_no_weekly_rule():
    assert extract_recurrence("mødet om mandagen kl 7 er aflyst", "da",
                              ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="chronologia#1999")
@pytest.mark.parametrize("lang,text,rule", [
    ("es", "todos los días laborables y no laborables", "FREQ=DAILY"),
    ("it", "tutti i giorni lavorativi e non lavorativi", "FREQ=DAILY"),
])
def test_words_after_the_working_days(lang, text, rule):
    assert extract_recurrence(text, lang, ANCHOR)[0].to_string() == rule


@pytest.mark.parametrize("lang,text,rest", [
    ("es", "abierto todos los días laborables y festivos cerrado",
     "abierto y festivos cerrado"),
    ("it", "tutti i giorni feriali e festivi esclusi", "e festivi esclusi"),
    ("fr", "tous les jours ouvrables et fériés exclus", "et fériés exclus"),
    ("pt", "todos os dias úteis e feriados excluídos", "e feriados excluídos"),
    ("en", "every weekday and the weekend (december 19)",
     "and the weekend (december 19"),
])
def test_other_days_that_a_word_leaves_out(lang, text, rest):
    """The rows of chronologia#1999 on holidays that are closed or excluded."""
    assert _rule(text, lang) == (WORKWEEK, rest)


def test_an_exception_after_the_holidays_keeps_the_daily_rule():
    assert _rule("todos los días laborables y festivos menos el domingo",
                 "es") == ("FREQ=DAILY", "menos el domingo")


def test_a_weekday_range_after_a_length_limits_the_days():
    """chronologia#2000: 14-16 and 21-23 December."""
    rule = extract_recurrence(
        "every weekday for 2 weeks from monday to wednesday", "en", ANCHOR)[0]
    assert ([day for _, day in rule.byday], rule.count) == ([0, 1, 2], 6)


@pytest.mark.parametrize("text,hour,rest", [
    ("daily for two weeks at 9", (9,), ""),
    ("every weekday for 2 weeks at 7 call mom", (7,), "call mom"),
    ("every monday until june call mom", (), "call mom"),
    pytest.param("until june 1 every monday at 7", (7,), "",
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason="chronologia#2001")),
])
def test_a_bound_takes_only_its_own_words(text, hour, rest):
    rule, remainder = extract_recurrence(text, "en", ANCHOR)
    assert (rule.byhour, remainder) == (hour, rest)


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
    # every Tuesday and Wednesday of 14 days
    ("every tuesday and wednesday for 2 weeks", datetime(2026, 12, 17),
     "FREQ=WEEKLY;COUNT=4;BYDAY=TU,WE", ""),
    # less than a week is the length of the event
    ("workshop every monday for 2 days", ANCHOR, "FREQ=WEEKLY;BYDAY=MO",
     "workshop for 2 days"),
    # Mondays of 14 December 2026 to 13 December 2027
    ("every monday for a year", ANCHOR, "FREQ=WEEKLY;COUNT=53;BYDAY=MO", ""),
    # 15-17 and 22-23 December
    ("every weekday from tuesday to thursday for 10 days", ANCHOR,
     "FREQ=WEEKLY;COUNT=5;BYDAY=TU,WE,TH", ""),
    # 14, 16, 18, 22 and 24 December
    ("every 2 days from monday to friday for 2 weeks", ANCHOR,
     "FREQ=DAILY;INTERVAL=2;COUNT=5;BYDAY=MO,TU,WE,TH,FR", ""),
    # 14-16, 21-23 December
    ("every day from monday to wednesday for 10 days", ANCHOR,
     "FREQ=DAILY;COUNT=6;BYDAY=MO,TU,WE", ""),
    # 14-18 December and 28 December to 1 January
    ("every other weekday for 3 weeks", ANCHOR,
     "FREQ=WEEKLY;INTERVAL=2;COUNT=10;BYDAY=MO,TU,WE,TH,FR", ""),
    # the three weeks from 1 March are not the three weeks from the anchor
    ("every other monday starting march 1 for 3 weeks", ANCHOR,
     "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO", "starting march 1 for 3 weeks"),
    # more dates than a rule can hold
    ("every day for 300 years", ANCHOR, "FREQ=DAILY", "for 300 years"),
    ("every weekday for 400 years", ANCHOR, WORKWEEK, "for 400 years"),
    ("every monday for 6 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;COUNT=6;BYDAY=MO", ""),
    ("every week for 6 weeks", datetime(2026, 12, 16),
     "FREQ=WEEKLY;COUNT=6", ""),
    ("every weekday for 2 weeks", None,
     "FREQ=WEEKLY;COUNT=10;BYDAY=MO,TU,WE,TH,FR", ""),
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
    ("da", "fredag kl 10. Om to uger rejser vi",
     (2026, 12, 18, 10, 0), "Om to uger rejser vi"),
    ("de", "freitag um 10. In zwei wochen fahren wir",
     (2026, 12, 18, 10, 0), "In zwei wochen fahren wir"),
    ("fr", "vendredi à 10 heures, il y a deux semaines on partait",
     (2026, 12, 18, 10, 0), "il y a deux semaines on partait"),
    ("ca", "divendres a les 8, d'aquí a dues setmanes marxem",
     (2026, 12, 18, 8, 0), "d'aquí a dues setmanes marxem"),
    # the first clock stays with its day beside a third event
    ("en", "tomorrow at 9 school, football at 17:00, in two weeks holidays",
     (2026, 12, 15, 9, 0), "school, football at 17:00, in two weeks holidays"),
    ("en", "saturday at 9 and gym at 10 in two weeks",
     (2026, 12, 19, 9, 0), "and gym at 10 in two weeks"),
    # what stands after the count belongs to it
    ("en", "breakfast tomorrow at 8, in three days in the evening we travel",
     (2026, 12, 15, 8, 0), "breakfast in three days in the evening we travel"),
    ("en", "monday at 7 and in two weeks at 9",
     (2026, 12, 21, 7, 0), "and in two weeks at 9"),
    # the comma ends the clause of the count
    ("en", "in two weeks at 9, friday gym at 10",
     (2026, 12, 28, 19, 40), "at 9, friday gym at 10"),
    # 18 December is a Friday
    ("en", "in four days at 10 friday", (2026, 12, 18, 10, 0), ""),
    ("da", "mandag kl. 7.30 om to uger", (2026, 12, 28, 7, 30), ""),
    ("fr", "vendredi à 10 heures il y a deux semaines",
     (2026, 12, 4, 10, 0), ""),
    ("ca", "divendres a les 8 d'aquí a dues setmanes",
     (2027, 1, 1, 8, 0), ""),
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
    ("gl", "dentro dunha hora e media hora", (2026, 12, 14, 21, 10), ""),
    ("gl", "dentro dunha semana, e media ducia de ovos",
     (2026, 12, 21, 19, 40), "e media ducia de ovos"),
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
    ("indtil 1. juni om mandagen kl 7",
     "FREQ=WEEKLY;UNTIL=20270601T070000;BYDAY=MO", ""),
    ("fra 1. januar om mandagen kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "fra 1. januar"),
    # the comma starts another clause
    ("jeg har fri i dag, om mandagen kl 7 træner jeg",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "jeg har fri i dag træner jeg"),
    ("yoga om mandagen kl 18, onsdag kl 19 fodbold",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "yoga onsdag kl 19 fodbold"),
    ("tænd lyset om mandagen mellem klokken 18 og 22",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "tænd lyset"),
    ("om mandagen skal vi mødes kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "skal vi mødes"),
    ("om mandagen fra 1. januar kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "fra 1. januar"),
    ("siden 1. december om mandagen kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "siden 1. december"),
    ("om mandagen kl 18 onsdag kl 19", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18",
     "onsdag kl 19"),
    ("yoga om mandagen kl 18, i morgen svømmer jeg",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "yoga i morgen svømmer jeg"),
    # the clock can stand before the phrase in the same clause
    ("butikken har åbent fra kl 9 til 17 om lørdagen",
     "FREQ=WEEKLY;BYDAY=SA;BYHOUR=9", "butikken har åbent"),
    ("vi træner kl 19 i hallen om fredagen",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=19", "vi træner i hallen"),
    ("yoga om mandagen indtil 1. juni kl 7",
     "FREQ=WEEKLY;UNTIL=20270601T070000;BYDAY=MO", "yoga"),
    # 14 December is a Monday, but the full stop ends the sentence
    ("yoga om mandagen kl 7. I dag er der aflyst.",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "yoga I dag er der aflyst"),
    # a colon or an abbreviation ends no clause
    ("om mandagen: yoga kl 18", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "yoga"),
    ("om mandagen underviser hr. Jensen kl 9",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "underviser hr. Jensen"),
    ("om mandagen præcis kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "præcis"),
    ("om mandagen kl 7 næste år", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "næste år"),
    ("om mandagen kl 7 til juni",
     "FREQ=WEEKLY;UNTIL=20270601T000000;BYDAY=MO;BYHOUR=7", ""),
    ("kl 7 om morgenen om mandagen", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", ""),
    ("om mandagen klokken halv otte",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7;BYMINUTE=30", ""),
    ("om mandagen om morgenen kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", ""),
    ("tænd lyset om mandagen, kl 7", "FREQ=WEEKLY;BYDAY=MO;BYHOUR=7",
     "tænd lyset"),
    # the comma starts another clause, which holds a whole week
    ("yoga om mandagen kl 18, næste uge er aflyst",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=18", "yoga næste uge er aflyst"),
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
    ("it", "tutti i giorni feriali e non a natale"),
    ("it", "tutti i giorni feriali e non alla domenica"),
    ("es", "todos los días laborables y festivos no"),
    ("es", "cada día laborable o no me despierto"),
    ("es", "cada día laborable y los fines de semana no"),
    ("es", "cada día laborable y fines de semana alternos"),
    ("fr", "tous les jours de semaine et un week-end sur deux"),
    ("en", "every weekday and weekends off"),
    # "per" and "da" start no bound here
    ("it", "lavoro tutti i giorni feriali e non da casa"),
    ("it", "lavoro tutti i giorni feriali e non da casa alle 9"),
    ("it", "lavoro tutti i giorni feriali e non per divertimento"),
    ("en", "every weekday and a weekend a month"),
    # "de" is "of": one weekend, or the weekends of one season
    ("es", "todos los días laborables y el fin de semana de navidad"),
    ("es", "todos los días laborables y el fin de semana del 19 de diciembre"),
    ("es", "todos los días laborables y fines de semana de verano"),
    ("es", "todos los días laborables y fines de semana de esta semana"),
    ("es", "todos los días laborables y fines de semana de 3 días"),
    ("pt", "todos os dias úteis e o fim de semana de natal"),
    ("fr", "tous les jours ouvrables et le week-end de noël"),
    ("ca", "tots els dies feiners i el cap de setmana de nadal"),
    ("gl", "todos os días laborables e a fin de semana de nadal"),
    ("de", "jeden werktag und das wochenende von weihnachten"),
    ("nl", "elke werkdag en het weekend van kerst"),
    ("en", "every weekday and the weekend for christmas"),
    # a question about the working days
    ("es", "¿abren todos los días laborables o no?"),
    ("fr", "tu travailles tous les jours ouvrables ou pas ?"),
])
def test_working_days_and_not_the_others_is_monday_to_friday(lang, text):
    assert _rule(text, lang)[0].removesuffix(";BYHOUR=9") == WORKWEEK


@pytest.mark.parametrize("text,rest", [
    ("todos os dias úteis e feriados", "e feriados"),
    ("todos os dias de semana e feriados", "e feriados"),
    ("todos os dias úteis e nos feriados", "e nos feriados"),
    ("todos os dias úteis ou feriados", "ou feriados"),
])
def test_pt_working_days_and_holidays_leave_the_weekend_out(text, rest):
    """Ruling 42: "dias úteis e feriados: 08h00 – 20h00, fins de semana: 08h00 –
    18h00"."""
    assert _rule(text, "pt") == (WORKWEEK, rest)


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
        "es": ["y festivo", "y festivos", "o festivo", "o festivos", "o no",
               "y los festivos", "y días festivos", "y dias festivos",
               "y los días festivos", "y los dias festivos"],
        "it": ["e festivo", "e festivi", "o festivo", "o festivi", "o non",
               "o no", "e non", "o meno", "e i festivi", "e nei festivi",
               "e giorni festivi", "e nei giorni festivi"],
        "pt": ["ou não"],
        "fr": ["et férié", "et fériés", "ou férié", "ou fériés", "ou non",
               "ou pas", "et jours fériés", "et les jours fériés",
               "et les fériés"],
        "ca": ["i festiu", "i festius", "o festiu", "o festius", "o no",
               "i els festius", "i dies festius", "i els dies festius"],
        "gl": ["e festivo", "e festivos", "ou festivo", "ou festivos",
               "ou non", "e os festivos", "e días festivos",
               "e dias festivos", "e os días festivos",
               "e os dias festivos"],
    }.items() for rest in rows])
def test_each_word_that_adds_the_other_days(lang, rest):
    """One row for each entry of ``marker_weekday_rest.voc`` and
    ``marker_weekday_or_not.voc``."""
    noun = {"es": "todos los días laborables", "it": "tutti i giorni feriali",
            "pt": "todos os dias úteis", "fr": "tous les jours ouvrables",
            "ca": "tots els dies feiners", "gl": "todos os días laborables"}
    assert _rule(f"{noun[lang]} {rest}", lang)[0] == "FREQ=DAILY"


@pytest.mark.parametrize("verb", [
    "fortæl", "fortælle", "fortæller", "fortalte", "fortalt", "handle",
    "handler", "handlede", "handlet", "tal", "tale", "taler", "talte", "talt",
    "snak", "snakke", "snakker", "snakkede", "snakket"])
def test_da_each_verb_that_takes_om(verb):
    assert _rule(f"{verb} om mandagen kl 7", "da") is None


@pytest.mark.parametrize("lang,text", [
    ("en", "every tenth business day of every quarter"),
    ("en", "every fifth working day of every year"),
    ("en", "every 2 working days each week"),
    ("en", "check every 2 business days, not every day"),
    ("es", "cada 2 días laborables los lunes"),
    ("en", "check every 2 business days and not every day"),
    ("es", "revisar cada 2 días laborables y no todos los días"),
    ("en", "every 2 working days between june and august every year"),
    ("en", "every 2 working days in june and july every year"),
    ("es", "cada 2 días laborables entre enero y marzo de cada año"),
    # the clock or the end belongs to the first rule
    ("en", "every 2 working days at 9 and every monday at 10"),
    ("en", "every 2 working days until june and every monday"),
    ("en", "every 2 working days for 3 weeks and every monday"),
    ("en", "every 2 working days and definitely not every day"),
    ("ru", "каждый второй рабочий день и не каждый день"),
    ("es", "cada 2 días laborables y nunca los viernes"),
])
def test_a_counted_working_day_with_its_own_period_has_no_rule(lang, text):
    """Only an "and" directly after the noun opens another rule."""
    assert _rule(text, lang) is None


@pytest.mark.parametrize("lang,text,day", [
    ("en", "dentist in two weeks at 9am friday gym at 10am", (2026, 12, 28)),
    ("en", "dentist in two weeks at 9 friday gym at 10", (2026, 12, 28)),
    ("en", "dentist in two weeks at 9am friday gym in the evening",
     (2026, 12, 28)),
    ("en", "in a month at 9 friday gym at 10", (2027, 1, 14)),
    ("en", "dentist in four days at 9am friday gym at 10am", (2026, 12, 18)),
    ("de", "zahnarzt in zwei wochen um 9 freitag sport um 10", (2026, 12, 28)),
    ("es", "dentista en dos semanas a las 9 viernes gimnasio a las 10",
     (2026, 12, 28)),
    ("ru", "через неделю в 9 пятница спорт в 10", (2026, 12, 21)),
])
def test_a_count_and_the_weekday_of_a_second_event_stay_apart(lang, text, day):
    start = extract_timespan(text, lang, ANCHOR)[0].start
    assert (start.year, start.month, start.day) == day


@pytest.mark.parametrize("text", [
    "in two weeks at 9 on friday morning",
    "in two weeks at 9 friday in the morning",
])
def test_a_part_of_the_day_stays_with_its_weekday(text):
    assert extract_timespan(text, "en", ANCHOR)[0].start == AstroDate(
        2027, 1, 1, 9, 0)


def test_a_bound_with_a_clock_does_not_take_the_count_after_it():
    span, rest = extract_timespan("until friday at 5 in two weeks", "en",
                                  ANCHOR)
    assert (span.end, rest) == (AstroDate(2026, 12, 18, 5, 1), "in two weeks")


def test_ru_a_daily_rule_with_a_bound_and_a_count_reads():
    rule = extract_recurrence("каждый день до пятницы в 10 через неделю", "ru",
                              ANCHOR)[0]
    assert rule.freq == "DAILY"


def test_a_count_of_days_and_another_weekday_stay_apart():
    """Friday is not two days after Monday, so the clock joins neither."""
    for text in ("dentist in two days at 9 friday gym at 10",
                 "dentist in two days at 9am friday"):
        start = extract_timespan(text, "en", ANCHOR)[0].start
        assert (start.year, start.month, start.day) == (2026, 12, 16)


def test_from_9_to_5_before_a_count_is_no_minute_of_an_hour():
    found = extract_timespan(
        "i work tomorrow from 9 to 5, in three days i rest", "en", ANCHOR)
    start = found[0].start
    assert (start.month, start.day) == (12, 15)
    assert (start.hour, start.minute) != (4, 51)
