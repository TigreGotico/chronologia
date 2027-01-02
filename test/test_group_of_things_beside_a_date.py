"""A number and "of" that name no day leave the date of the sentence (#2485).

"Em 2005, Lisboa sofreu um dos desastres" is 2005: the text writes the year.  A
number that could be the day of the date still refuses it ("5 of septemer 2005"),
and so does each date with no written year ("one of the next few days at 9 am").
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHORS = [datetime(2026, 6, 1, hour) for hour in (9, 14, 22)]
at_each_hour = pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")

Y2005 = (datetime(2005, 1, 1), datetime(2006, 1, 1))
MAY_2005 = (datetime(2005, 5, 1), datetime(2005, 6, 1))
MAY_5 = (datetime(2027, 5, 5), datetime(2027, 5, 6))
LAST_WEEK = (datetime(2026, 5, 25), datetime(2026, 6, 1))
JUNE_7 = (datetime(2026, 6, 7), datetime(2026, 6, 8))
JUNE_7_2005 = (datetime(2005, 6, 7), datetime(2005, 6, 8))
MARCH_2005 = (datetime(2005, 3, 1), datetime(2005, 4, 1))
JUNE_2 = (datetime(2026, 6, 2), datetime(2026, 6, 3))
JULY_21 = (datetime(2026, 7, 21), datetime(2026, 7, 22))
JANUARY_2010 = (datetime(2010, 1, 1), datetime(2010, 2, 1))
SUMMER_2005 = (datetime(2005, 6, 1), datetime(2005, 9, 1))
WEEKEND = (datetime(2026, 6, 6), datetime(2026, 6, 8))

#: language, text, span, words left over
KEPT = [
    # a plural "of the"
    ("pt", "Em 2005, Lisboa sofreu um dos desastres", Y2005,
     "Lisboa sofreu um dos desastres"),
    ("pt", "Lisboa sofreu um dos desastres em 2005", Y2005,
     "Lisboa sofreu um dos desastres"),
    ("pt", "Em maio de 2005, Lisboa sofreu um dos desastres", MAY_2005,
     "Em Lisboa sofreu um dos desastres"),
    ("es", "En 2005, Lisboa sufrió uno de los desastres", Y2005,
     "Lisboa sufrió uno de los desastres"),
    ("gl", "En 2005, un dos desastres", Y2005, "un dos desastres"),
    ("ca", "El 2005, un dels desastres", Y2005, "un dels desastres"),
    ("fr", "En 2005, deux des désastres", Y2005, "deux des désastres"),
    ("it", "Nel 2005, due dei disastri", Y2005, "due dei disastri"),
    ("it", "Nel 2005, due delle scuole", Y2005, "due delle scuole"),
    ("de", "Im Jahr 2005 eine der Katastrophen", Y2005,
     "eine der Katastrophen"),
    ("de", "einer der Läden schloss im Sommer 2005", SUMMER_2005,
     "einer der Läden schloss"),
    ("nl", "in 2005 verliet een van de leerlingen de stad", Y2005,
     "verliet een van de leerlingen de stad"),
    ("sv", "2005 lämnade två av eleverna staden", Y2005,
     "lämnade två av eleverna staden"),
    ("sv", "2005 stängde en av de gamla skolorna", Y2005,
     "stängde en av de gamla skolorna"),
    ("en", "In 2005, Lisbon suffered one of the disasters", Y2005,
     "Lisbon suffered one of the disasters"),
    ("en", "In May 2005, one of the shops closed", MAY_2005,
     "one of the shops closed"),
    ("en", "In 2005, one of the 32 schools closed", Y2005,
     "one of the 32 schools closed"),
    ("en", "one of the 32 schools closed in march 2005", MARCH_2005,
     "one of the 32 schools closed"),
    ("en", "one of the schools closed on tuesday, 7 june 2005", JUNE_7_2005,
     "one of the schools closed"),
    ("en", "one of the best days, 7 june 2005 at 9 pm",
     (datetime(2005, 6, 7, 21), datetime(2005, 6, 7, 21, 1)),
     "one of the best days"),
    ("en", "15 of the 31 children that were arrested in 2005 are free", Y2005,
     "15 of the 31 children that were arrested are free"),
    ("en", "the second of the meetings took place in 2005", Y2005,
     "the second of the meetings took place"),
    ("pt", "o primeiro dos concertos foi em 2005", Y2005,
     "o primeiro dos concertos foi"),
    ("es", "el primero de los conciertos fue en 2005", Y2005,
     "el primero de los conciertos fue"),
    # ... with a noun of the calendar: the year holds the day that was meant
    ("en", "one of the mondays in 2005", Y2005, "one of the mondays"),
    ("en", "one of the best years, 2005", Y2005, "one of the best"),
    ("es", "uno de los veranos de 2005", Y2005, "uno de los veranos de"),
    ("fr", "deux des étés de 2005", Y2005, "deux des étés de"),
    ("en", "one of the coldest months was january 2010", JANUARY_2010,
     "one of the coldest months was"),
    # no plural "of the", and the number has no form of a day
    ("en", "In 2005 two of them left", Y2005, "two of them left"),
    ("es", "En 2005, seis de cada diez mexicanos están casados", Y2005,
     "seis de cada diez mexicanos están casados"),
    ("en", "She was born in 1750. She was one of six children.",
     (datetime(1750, 1, 1), datetime(1751, 1, 1)),
     "She was born She was one of six children"),
    ("en", "all four of my grandparents died in 2013",
     (datetime(2013, 1, 1), datetime(2014, 1, 1)),
     "all four of my grandparents died"),
    ("en", "40 of every 100 patients died in 2005", Y2005,
     "40 of every 100 patients died"),
    ("fr", "cinq de mes amis sont partis en 2005", Y2005,
     "cinq de mes amis sont partis"),
    ("de", "Amédée baute 2005 eines der ersten dampfgetriebenen Automobile",
     Y2005, "Amédée baute eines der ersten dampfgetriebenen Automobile"),
]


@at_each_hour
@pytest.mark.parametrize("lang, text, span, rest", KEPT)
def test_the_date_is_read(lang, text, span, rest, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start_datetime, got.span.end_datetime) == span
    assert got.remainder == rest
    event = extract_event(text, lang, anchor)
    assert (event.span.start_datetime, event.span.end_datetime) == span
    best = extract_candidates(text, lang, anchor)[0]
    assert (best.span.start_datetime, best.span.end_datetime) == span
    mention, = extract_timespans(text, lang, anchor)
    assert (mention.span.start_datetime, mention.span.end_datetime) == span
    assert extract_recurrence(text, lang, anchor) is None


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    # no such day
    ("en", "the 32nd of february 2017"), ("en", "the 32nd, of february 2017"),
    ("en", "the 32nd of the month, 2005"), ("en", "in 2005 on the 32nd of the month"),
    ("en", "On the 31st of June, we met one of them."),
    ("en", "one of them came on the 31st of june"),
    ("pt", "32 de fevereiro de 2017"), ("pt", "em 2017, 32 de fevereiro"),
    ("pt", "32 de fevereiro temos reunião às 9 da manhã"),
    ("es", "32 de febrero de 2017"), ("ca", "32 de febrer de 2017"),
    ("fr", "32 de février 2017"), ("it", "32 di febbraio 2017"),
    # "der" is also the feminine singular
    ("de", "der 32. der Woche"),
    ("de", "der 32. der Woche im Mai"),
    ("de", "der 32. der Stunde im Jahr 2005"),
    # a misspelt month beside the date
    ("en", "5 of septemer 2005"), ("en", "5 of septemer in 2005"),
    ("en", "5, of septemer 2005"), ("en", "In 2005. 5 of septemer"),
    ("en", "at 9 am, 5 of septemer"), ("en", "5 of septemer at 9 am"),
    ("pt", "5 de septimbro de 2005"), ("pt", "às 9 da manhã, 5 de septimbro"),
    ("es", "5 de septimbre de 2005"), ("gl", "5 de setembrio de 2005"),
    ("ca", "5 de setenbre de 2005"), ("fr", "5 de septenbre 2005"),
    ("it", "5 di setembre 2005"), ("de", "5 des septemer im Jahr 2005"),
    ("nl", "5 van septemer 2005"), ("nl", "om 9 uur, 5 van septemer"),
    ("sv", "5 av septemer år 2005"), ("eo", "5 de septemro en 2005"),
    # a day, a month or a clock with no written year
    ("en", "one of the evenings in may"),
    ("pt", "um dos domingos de maio"), ("pt", "uma das noites de maio"),
    ("fr", "deux des lundis de mai"), ("it", "due delle notti di maggio"),
    ("nl", "twee van de maandagen in mei"),
    ("fr", "deux des soirs de mai"), ("de", "eine der Nächte im Mai"),
    ("de", "zwei von den Abenden im Mai"),
    ("ca", "una de les nits de maig"), ("ca", "un dels diumenges de maig"),
    ("gl", "un dos sábados de maio"), ("es", "una de las noches de mayo"),
    ("it", "due delle domeniche di maggio"), ("nl", "een van de avonden in mei"),
    # a day of the month in digits, away from the date
    ("en", "5 of septemer we meet at 9 am"), ("en", "in 2005 we meet 5 of septemer"),
    ("en", "at 9 am we meet on the 5th of septemer"),
    ("en", "32 of february we meet at 9 am"),
    ("pt", "5 de septimbro temos reunião em 2005"),
    ("es", "a las 9 de la mañana hay reunión 5 de septimbre"),
    ("sv", "5 av septemer ses vi 2005"), ("eo", "je la 9a, 5 de septemro"),
    # a day in words, away from the date: an ordinal
    ("en", "remind me on the thirtieth of february to call mum at 9 am"),
    ("en", "set an alarm for the thirty first of september and wake me at 7 am"),
    ("en", "at 9 am we meet on the fifth of septmber"),
    ("en", "the fifth of septmber we have a meeting at 9 am"),
    ("nl", "herinner me op de vijfde van septemer de huur te betalen om 9 uur"),
    ("nl", "op de dertigste van februari hebben we vergadering om 9 uur"),
    ("pt", "no primeiro do mês tenho de ligar ao banco às 9 da manhã"),
    ("pt", "no primeiro de septimbro temos reunião às 9 da manhã"),
    ("es", "recuérdame el primero de septimbre pagar el alquiler a las 9 de la mañana"),
    ("fr", "le premier de septenbre nous avons réunion à 9 heures"),
    ("it", "il primo di setembre abbiamo riunione alle 9 di mattina"),
    # ... and a cardinal
    ("es", "el treinta y uno de abril tenemos reunión a las 20 horas"),
    ("es", "el cinco de septimbre tenemos reunión a las 9 de la mañana"),
    ("pt", "trinta e um de abril temos reunião às 20 horas"),
    ("pt", "às 9 da manhã temos reunião no dia cinco de septimbro"),
    ("fr", "le cinq de septenbre nous avons réunion à 9 heures"),
    ("it", "il cinque di setembre abbiamo riunione alle 9 di mattina"),
    ("gl", "o cinco de setenbro temos reunión ás 9 da mañá"),
    # ... the first, behind a word for the day
    ("es", "el día uno de septimbre tenemos reunión a las 9 de la mañana"),
    ("gl", "o día un de setenbro temos reunión ás 9 da mañá"),
    # an article before the date itself opens no group
    ("nl", "op de vijfde van de volgende maand hebben we vergadering"),
    ("nl", "op de eerste van de komende maand hebben we vergadering"),
    ("nl", "op de eerste van de volgende week"),
    ("es", "el cinco de la próxima semana"),
    ("sv", "den femte av den kommande månaden"),
    ("da", "den femte af den kommende måned"),
    ("en", "one of the next few days at 9 am"),
    ("en", "one of the next days"), ("es", "uno de los próximos días"),
    ("nl", "een van de volgende dagen"),
    # an adjective before the calendar plural that the date takes
    ("en", "one of the long weekends in may"),
    ("en", "two of the long weekends in october"),
    ("en", "one of the early mornings this week"),
    ("en", "one of the hot summer evenings in 2005"),
    ("en", "one of the long and very hot evenings in may"),
    ("es", "uno de los largos y calurosos fines de semana"),
    ("de", "einer der langen Sommer"),
    ("es", "uno de los largos fines de semana de mayo"),
    ("pt", "um dos longos fins de semana de maio"),
    # ... in the Scandinavian languages
    ("sv", "en av de närmaste dagarna klockan 9 ringer jag"),
    ("sv", "en av de här dagarna klockan 9"),
    ("sv", "en av de sista dagarna i maj"),
    ("sv", "en av de lediga måndagarna i juni"),
    ("sv", "en av de sista kvällarna i maj"),
    ("nb", "en av de nærmeste dagene klokka 9 ringer jeg"),
    ("nb", "en av de siste dagene i mai"), ("nb", "en av de siste kveldene i mai"),
    ("nn", "ein av dei næraste dagane klokka 9 ringjer eg"),
    ("nn", "ein av dei siste dagane i mai"), ("nn", "ein av dei siste kveldane i mai"),
    ("da", "en af de nærmeste dage klokken 9 ringer jeg"),
    ("da", "en af de sidste dage i maj"), ("da", "en af de sidste aftener i maj"),
    # an adjective, an adverb or a count before the noun
    ("en", "one of the next three days at 9 am"),
    ("en", "one of the next few weeks at 9 am"),
    ("en", "one of the next few weekends"), ("en", "one of the weekdays at 9 am"),
    ("en", "one of the first really warm weekends in may"),
    ("en", "one of the last three free weekends in july"),
    ("en", "one of the sunny weekends last year"),
    ("en", "one of the very next days we meet"),
    ("en", "on five of the very next month"),
    ("en", "one of the bank holidays in may"),
    ("en", "wake me on one of the bank holidays at 9 am"),
    ("en", "remind me on one of the weeknights at 8 pm"),
    ("en", "one of the birthdays at 3 pm"),
    ("es", "uno de los próximos tres días a las 9"),
    ("es", "uno de los festivos a las 9"),
    ("es", "uno de los largos lunes esta semana"),
    ("es", "el cinco de la misma semana que viene"),
    ("nl", "een van de volgende mooie en zonnige dagen om 9 uur"),
    ("nl", "op een van de vrijdagavonden om 8 uur"),
    ("nl", "op een van de feestdagen om 9 uur"),
    ("nl", "vijf van de hele volgende maand"),
    ("de", "an einem der nächsten freien und sonnigen Tage um 9 Uhr"),
    ("de", "an einem der Samstagabende um 20 Uhr"),
    ("de", "an einem der Werktage um 9 Uhr"),
    ("pt", "um dos feriados às 9"), ("pt", "uma das quintas às 9"),
    ("pt", "uma das quintas de maio"),
    ("ca", "un dels festius a les 9"), ("gl", "un dos festivos ás 9"),
    ("sv", "en av de kommande dagarna klockan 9"),
    # a season or a weekend that the text gives no year
    ("en", "one of the best weekends of 2005"),
    ("en", "one of the best summer concerts in 2005"),
    ("en", "one of the worst winter storms of 1987"),
    ("pt", "um dos longos e quentes fins de semana de 2005"),
    # a clock or a part of the day in a year, with no day
    ("en", "one of the fridays in 2005 at 9 am"),
    ("en", "one of the first 3 days of 2005 at 9 am"),
    ("en", "one of the last days of 2005 at 9 am"),
    # a misspelt month in words behind an article or a word for the day
    ("es", "en 2005 nos vemos el cinco de septimbre"),
    ("pt", "em 2005 reunimos no dia cinco de septimbro"),
])
def test_a_number_that_could_be_the_day_refuses_the_date(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None
    assert extract_event(text, lang, anchor) is None


#: ``extract_event`` reads the rule, so only ``extract_timespan`` is silent
@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("en", "remind me on the fifth of every month to pay the rent at 9 am"),
    ("nl", "herinner me op de vijfde van elke maand de huur te betalen om 9 uur"),
    ("pt", "lembra-me no primeiro de cada mês de pagar a renda às 9 da manhã"),
    ("es", "recuérdame el cinco de cada mes pagar el alquiler a las 9 de la mañana"),
    ("fr", "rappelle-moi le cinq de chaque mois de payer le loyer à 9 heures"),
    ("it", "ricordami il cinque di ogni mese di pagare l'affitto alle 9 di mattina"),
    ("ca", "el cinc de cada mes tenim reunió a les 9 del matí"),
    ("en", "remind me on the 32nd of every month to pay the rent at 9 am"),
    ("en", "the fortieth of each month we meet at 9 am"),
    ("en", "the 32 of every month we meet at 9 am"),
    ("en", "the 45 of each month pay rent at 9 am"),
    ("es", "el 32 de cada mes tenemos reunión a las 9 de la mañana"),
    ("es", "el treinta y dos de cada mes tenemos reunión a las 9 de la mañana"),
    ("pt", "o 32 de cada mês temos reunião às 9 da manhã"),
    ("pt", "o dia trinta e dois de cada mês temos reunião às 9 da manhã"),
    ("fr", "le trente-deux de chaque mois nous avons réunion à 9 heures"),
    ("it", "il trentadue di ogni mese abbiamo riunione alle 9 di mattina"),
    ("ca", "el trenta-dos de cada mes tenim reunió a les 9 del matí"),
    ("gl", "o día trinta e dous de cada mes temos reunión ás 9 da mañá"),
])
def test_a_day_of_every_month_is_no_clock_of_today(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None
    assert extract_recurrence(text, lang, anchor) is not None


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("de", "im Jahr 2005 der 32. der Woche")])
def test_only_the_timespan_is_refused(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None


# the group has no day, and its month or its year stays
@at_each_hour
@pytest.mark.parametrize("lang, text, start, end", [
    ("es", "uno de los lunes de mayo", datetime(2027, 5, 1), datetime(2027, 6, 1)),
    ("es", "uno de los largos lunes de mayo", datetime(2027, 5, 1), datetime(2027, 6, 1)),
    ("es", "uno de los fríos jueves de enero a las 9",
     datetime(2027, 1, 1), datetime(2027, 2, 1)),
    ("en", "one of the long mornings in 2005", datetime(2005, 1, 1), datetime(2006, 1, 1)),
])
def test_the_period_of_a_group_is_read(lang, text, start, end, anchor):
    span = extract_timespan(text, lang, anchor).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


#: ``extract_event`` takes the length out of the text before it reads the date
@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("en", "one of the last 3 days of june 2026"),
    ("en", "remind me on one of the last 3 days of june 2026"),
    ("en", "one of the last 2 weeks of june 2026"),
    ("en", "one of the final 3 days of june 2026"),
    ("en", "one of the long 3 days of june 2026"),
    ("en", "one of the last 3 days of 2005"),
    ("en", "one of the 5 days of 2005"),
    ("en", "one of 5 days of 2005"),
    ("en", "one of the very last 3 days of june 2026"),
    ("en", "one of my last 3 days of june 2026"),
    ("en", "one of these 3 days of june 2026"),
    ("es", "uno de estos 3 días de junio de 2026"),
    ("es", "uno de los últimos 3 días de junio de 2026"),
    ("pt", "um dos últimos 3 dias de junho de 2026"),
    ("nl", "een van de laatste 3 dagen van juni 2026"),
])
def test_a_length_in_the_group_is_no_event(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None
    assert extract_event(text, lang, anchor) is None


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("en", "one of the rooms is booked on 7 june 2005 for 3 days"),
    ("pt", "um dos quartos está reservado a 7 de junho de 2005 por 3 dias"),
    ("es", "una de las salas se alquila el 7 de junio de 2005 durante 3 días"),
])
def test_a_length_outside_the_group_is_the_length_of_the_event(lang, text, anchor):
    event = extract_event(text, lang, anchor)
    assert event.span.start_datetime == datetime(2005, 6, 7)
    assert event.duration == timedelta(days=3)


@pytest.mark.parametrize("lang, text, start, days", [
    ("en", "one of the rooms is booked for 3 days from friday", datetime(2026, 6, 5), 3),
    ("en", "two of us stay 3 days from friday", datetime(2026, 6, 5), 3),
    ("en", "book one of the rooms for 3 days from friday", datetime(2026, 6, 5), 3),
    ("en", "one of us needs the car for 3 days from friday", datetime(2026, 6, 5), 3),
    ("de", "reserviere eines der Zimmer für 3 Tage ab Freitag", datetime(2026, 6, 5), 3),
    ("nl", "reserveer een van de kamers voor 3 dagen vanaf vrijdag", datetime(2026, 6, 5), 3),
    ("es", "reserva una de las salas durante 3 días desde el viernes", datetime(2026, 6, 5), 3),
    ("pt", "reserva um dos quartos por 3 dias a partir de sexta", datetime(2026, 6, 5), 3),
    ("pt", "um dos quartos fica reservado por 3 dias a partir de sexta", datetime(2026, 6, 5), 3),
    ("es", "uno de los días más calurosos, el 21 de julio", datetime(2026, 7, 21), 1),
])
def test_an_event_of_a_refused_text_is_kept(lang, text, start, days):
    event = extract_event(text, lang, datetime(2026, 6, 1, 9))
    assert event.span.start_datetime == start
    assert event.duration == timedelta(days=days)


@at_each_hour
def test_a_named_day_behind_a_group_is_read(anchor):
    got = extract_timespan("einer der Läden schließt morgen", "de", anchor)
    assert (got.span.start_datetime, got.span.end_datetime) == JUNE_2


def upcoming(anchor, hours):
    """The next time the clock shows one of ``hours``."""
    return min(start for day in (1, 2) for hour in hours
               if (start := datetime(2026, 6, day, hour)) >= anchor)


#: The plurals of calendar words are no small words: "except" does not reach the
#: clock through "saturdays".
@at_each_hour
@pytest.mark.parametrize("lang, text, hours", [
    ("en", "set an alarm for every day except saturdays and sundays at 7 am", (7,)),
    ("en", "wake me every day but sundays at 7 am", (7,)),
    ("en", "every weekday except mondays at 9 am", (9,)),
    ("es", "todos los días menos los domingos a las 9", (9, 21)),
    ("pt", "acorda-me todos os dias exceto aos sábados às 7", (7, 19)),
    ("fr", "réveille-moi tous les jours sauf les samedis à 7 heures", (7,)),
    ("it", "svegliami tutti i giorni tranne i sabati alle 7", (7, 19)),
    ("de", "weck mich jeden Tag außer Samstagen um 7 Uhr", (7,)),
    ("nl", "wek me elke dag behalve zaterdagen om 7 uur", (7, 19)),
    ("ca", "desperta'm cada dia excepte els dissabtes a les 7", (7, 19)),
    ("gl", "espértame todos os días agás os sábados ás 7", (7, 19)),
])
def test_an_excluded_plural_day_keeps_the_clock(lang, text, hours, anchor):
    start = upcoming(anchor, hours)
    assert extract_timespan(text, lang, anchor).span.start_datetime == start
    mention, = extract_timespans(text, lang, anchor)
    assert mention.span.start_datetime == start
    assert start in [c.span.start_datetime
                     for c in extract_candidates(text, lang, anchor)]


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("en", "not on mondays, on friday at 9 am"),
    ("pt", "não aos sábados, na sexta às 9"),
])
def test_an_excluded_plural_day_keeps_the_named_day(lang, text, anchor):
    friday = datetime(2026, 6, 5, 9)
    assert extract_timespan(text, lang, anchor).span.start_datetime == friday
    assert friday in [c.span.start_datetime
                      for c in extract_candidates(text, lang, anchor)]


@at_each_hour
def test_a_plural_day_joins_no_clock_to_another_date(anchor):
    text = "my birthday is june 7, mondays at 9 am i swim"
    got = extract_timespan(text, "en", anchor).span
    assert (got.start_datetime, got.end_datetime) == (
        datetime(2026, 6, 7), datetime(2026, 6, 8))


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    # in the form of a day: digits, or an ordinal
    ("pt", "em 2005 a cidade tinha 5 de suas escolas"),
    ("en", "the first of my books came out in 2005"),
    ("pt", "o primeiro de muitos prémios chegou em 2005"),
])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#2485: a count with no plural \"of the\" that could be "
                          "a day of the year")
def test_a_count_with_no_plural_of_the(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert got is not None
    assert (got.span.start_datetime, got.span.end_datetime) == Y2005


@at_each_hour
@pytest.mark.parametrize("lang, text, span", [
    ("en", "one of the shops opens this weekend", WEEKEND),
    ("es", "una de las tiendas abre este fin de semana", WEEKEND),
    ("en", "one of the students left last week", LAST_WEEK),
    ("en", "two of my cousins arrive on june 7", JUNE_7),
    ("en", "On May 5, one of the shops closes", MAY_5),
    ("pt", "No dia 5 de maio, um dos desastres", MAY_5),
    ("en", "one of the hottest days, 21 july", JULY_21),
    ("de", "einer der heißesten Tage, der 21. Juli", JULY_21),
    ("en", "in the 1950s one of the schools closed",
     (datetime(1950, 1, 1), datetime(1960, 1, 1))),
])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#2485: with no written year the date looks like \"one of "
                          "the next few days at 9 am\", which has no date")
def test_a_group_and_a_date_with_no_written_year(lang, text, span, anchor):
    got = extract_timespan(text, lang, anchor)
    assert got is not None
    assert (got.span.start_datetime, got.span.end_datetime) == span


@at_each_hour
@pytest.mark.parametrize("lang, text", [
    ("en", "one of the towns has 2005 residents"),
    ("de", "einer der Berge ist 1897 Meter hoch"),
])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#2459: a count that reads as a year")
def test_a_count_that_is_no_year(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None


@at_each_hour
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#2485: \"der\" is also a singular article, so a "
                          "misspelt month behind it looks like a group")
@pytest.mark.parametrize("text", ["5 der Septemer 2005", "32 der Woche im Mai 2005"])
def test_a_day_behind_a_german_article(text, anchor):
    assert extract_timespan(text, "de", anchor) is None
