"""A range of days with its hours and a week word behind them: "from monday to
friday from 9 to 5 next week".

The week after Monday 1 June 2026 is 8 to 14 June, so its Monday to Friday is
8 June to the end of 12 June.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NEXT_MONDAY_TO_FRIDAY = datetime(2026, 6, 8), datetime(2026, 6, 13)

TEXTS = [
    ("en", "from monday to friday from 9 to 5 next week"),
    ("en", "from monday to friday from nine to five next week"),
    ("de", "von montag bis freitag von 9 bis 17 uhr nächste woche"),
    ("es", "de lunes a viernes de 9 a 5 la próxima semana"),
    ("fr", "du lundi au vendredi de 9h à 17h la semaine prochaine"),
    ("pt", "de segunda a sexta das 9 às 17 na próxima semana"),
    ("it", "da lunedì a venerdì dalle 9 alle 17 la prossima settimana"),
    ("nl", "van maandag tot vrijdag van 9 tot 17 uur volgende week"),
]


def _days(got):
    return got.span.start_datetime, got.span.end_datetime


@pytest.mark.parametrize("lang,text", TEXTS)
def test_the_days_are_in_the_next_week(lang, text):
    # on the Tuesday, the next Monday to Friday is in that week also
    got = extract_timespan(text, lang, datetime(2026, 6, 2, 14, 30))
    assert _days(got) == NEXT_MONDAY_TO_FRIDAY


@pytest.mark.parametrize("lang,text", TEXTS)
@pytest.mark.parametrize("hour", [9, 14, 22])
def test_the_week_word_moves_the_days(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _days(got) == NEXT_MONDAY_TO_FRIDAY


JULY = datetime(2026, 7, 1), datetime(2026, 8, 1)
THIS = datetime(2026, 6, 1), datetime(2026, 6, 6)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,days,rest", [
    ("en", "monday to friday from 9 to 5 next week", NEXT_MONDAY_TO_FRIDAY,
     "from 9 to 5"),
    ("en", "monday to friday from 9 am to 5 pm next week",
     NEXT_MONDAY_TO_FRIDAY, "from 9 am to 5 pm"),
    ("sv", "måndag till fredag från 9 till 17 nästa vecka",
     NEXT_MONDAY_TO_FRIDAY, "från 9 till 17"),
    ("pl", "od poniedziałku do piątku od 9 do 17 w przyszłym tygodniu",
     NEXT_MONDAY_TO_FRIDAY, "od 9 do 17"),
    ("cs", "od pondělí do pátku od 9 do 17 příští týden",
     NEXT_MONDAY_TO_FRIDAY, "od 9 do 17"),
    ("en", "from monday to friday from 9 to 5 last week",
     (datetime(2026, 5, 25), datetime(2026, 5, 30)), "from 9 to 5"),
    ("en", "from monday to friday from 9 to 5 in two weeks",
     (datetime(2026, 6, 15), datetime(2026, 6, 20)), "from 9 to 5"),
    ("en", "monday to friday from 9 to 5 in july", JULY, "from 9 to 5"),
    ("es", "abierto de lunes a viernes de 9 a 17 en agosto",
     (datetime(2026, 8, 1), datetime(2026, 9, 1)), "abierto de 9 a 17"),
    # the words behind the period are left over
    ("en", "open from monday to friday from 9 to 5 next week and closed on sunday",
     NEXT_MONDAY_TO_FRIDAY, "open from 9 to 5 and closed on sunday"),
    ("en", "monday to friday from 3 to 6 people next week and saturday",
     NEXT_MONDAY_TO_FRIDAY, "from 3 to 6 people and saturday"),
    # no period of the days stands behind these hours
    ("en", "from monday to friday from 9 to 5", THIS, "from 9 to 5"),
    ("en", "from monday to friday from 9 to 5 tomorrow", THIS,
     "from 9 to 5 tomorrow"),
    ("en", "monday to friday from 9 to 5 and saturday", THIS,
     "from 9 to 5 and saturday"),
    ("en", "monday to friday from 9 to 5, saturday from 10 to 2", THIS,
     "from 9 to 5, saturday from 10 to 2"),
    ("en", "from monday to friday from 9 to 5 with a break at noon", THIS,
     "from 9 to 5 with a break at noon"),
])
def test_the_period_behind_the_hours(lang, text, days, rest, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert (_days(got), got.remainder) == (days, rest)


# The week of 15 June 2026 is 15 to 21 June; its Tuesday to Thursday is 16 to 18.
WEEK_OF_15 = datetime(2026, 6, 15), datetime(2026, 6, 20)
JUNE_DAYS = range(1, 8)


@pytest.mark.parametrize("day", JUNE_DAYS)
@pytest.mark.parametrize("lang,text,days,rest", [
    ("en", "from monday to friday from 9 to 5 the week of june 15",
     WEEK_OF_15, "from 9 to 5"),
    ("en", "monday to friday from 9 am to 5 pm the week of june 17",
     WEEK_OF_15, "from 9 am to 5 pm"),
    ("en", "from tuesday to thursday from 9 to 5 the week of june 15",
     (datetime(2026, 6, 16), datetime(2026, 6, 19)), "from 9 to 5"),
    ("en", "from tuesday to thursday from 3 to 6 people the week of june 15",
     (datetime(2026, 6, 16), datetime(2026, 6, 19)), "from 3 to 6 people"),
    ("it", "da lunedì a venerdì dalle 9 alle 17 la settimana del 15 giugno",
     WEEK_OF_15, "dalle 9 alle 17 la"),
])
def test_the_week_of_a_date(lang, text, days, rest, day):
    got = extract_timespan(text, lang, datetime(2026, 6, day, 9, 30))
    assert (_days(got), got.remainder) == (days, rest)


# 1 to 5 June are the Monday to the Friday, and two weeks later is 15 to 19 June
@pytest.mark.parametrize("day,hour", [
    (1, 9), (2, 22), (3, 9), (3, 14), (3, 22), (4, 9), (5, 22)])
@pytest.mark.parametrize("lang,text,rest", [
    ("en", "from monday to friday from 9 to 5 in two weeks", "from 9 to 5"),
    ("en", "monday to friday from 3 to 6 people in two weeks",
     "from 3 to 6 people"),
    ("de", "von montag bis freitag von 9 bis 17 uhr in zwei wochen",
     "von 9 bis 17 uhr"),
    ("es", "de lunes a viernes de 9 a 17 en dos semanas", "de 9 a 17"),
    ("fr", "du lundi au vendredi de 9h à 17h dans deux semaines",
     "de 9h à 17h"),
])
def test_a_length_on_each_working_day(lang, text, rest, day, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, day, hour))
    assert (_days(got), got.remainder) == (WEEK_OF_15, rest)


@pytest.mark.parametrize("day", JUNE_DAYS)
@pytest.mark.parametrize("lang,days,hours,period", [
    ("en", "from monday to friday", "from 9 to 5", "this week"),
    ("en", "from monday to friday", "from 9 to 5", "last week"),
    ("en", "from saturday to monday", "from 9 to 5", "in two weeks"),
    ("en", "from wednesday to friday", "between 9 and 5", "in three weeks"),
    ("de", "von montag bis freitag", "von 9 bis 17 uhr", "in zwei wochen"),
    ("es", "de lunes a viernes", "de 9 a 17", "en dos semanas"),
    ("fr", "du lundi au vendredi", "de 9h à 17h", "dans deux semaines"),
    ("it", "da lunedì a venerdì", "dalle 9 alle 17", "la prossima settimana"),
])
def test_the_days_are_read_as_without_the_hours(lang, days, hours, period, day):
    anchor = datetime(2026, 6, day, 9, 30)
    got = extract_timespan(f"{days} {hours} {period}", lang, anchor)
    alone = extract_timespan(f"{days} {period}", lang, anchor)
    assert got.span == alone.span


@pytest.mark.parametrize("lang,text", [
    pytest.param(lang, text, marks=pytest.mark.xfail(strict=True, reason=issue))
    for lang, text, issue in [
        ("en", "from monday to friday from 9 to 5, the week of june 15",
         "#2271"),
        ("fr", "du lundi au vendredi de 9h à 17h la semaine du 15 juin",
         "#2317"),
        ("de", "von montag bis freitag von 9 bis 17 uhr in der woche vom 15. juni",
         "#2317"),
        ("es", "de lunes a viernes de 9 a 17 la semana del 15 de junio",
         "#2317"),
        ("it", "da lunedì a venerdì dalle 9 alle 17 tra due settimane",
         "#2317"),
    ]])
def test_the_week_is_not_read_yet(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9, 30))
    assert _days(got) == WEEK_OF_15


@pytest.mark.parametrize("lang,text", [
    ("en", "from monday to friday from 9 to 5 next week"),
    ("en", "from monday to friday from 9 am to 5 pm next week"),
    ("de", "von montag bis freitag von 9 bis 17 uhr nächste woche"),
])
def test_the_mention_is_the_days_of_the_next_week(lang, text):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, 9))
    assert [_days(m) for m in got] == [NEXT_MONDAY_TO_FRIDAY]


@pytest.mark.parametrize("lang,ranges,tails", [
    ("en", ["from {} to {}", "between {} and {}", "{} to {}"],
     ["next week", "tomorrow", "2027", "in the evening"]),
    ("de", ["von {} bis {}", "zwischen {} und {}"],
     ["nächste woche", "morgen", "2027", "abends"]),
    ("es", ["de {} a {}", "entre {} y {}"],
     ["la próxima semana", "mañana", "2027", "de la tarde"]),
    ("fr", ["de {} à {}", "entre {} et {}"],
     ["la semaine prochaine", "demain", "2027", "du soir"]),
    ("pt", ["de {} a {}", "entre {} e {}"],
     ["na próxima semana", "amanhã", "2027", "da tarde"]),
    ("it", ["da {} a {}", "tra {} e {}"],
     ["la prossima settimana", "domani", "2027", "di sera"]),
    ("nl", ["van {} tot {}", "tussen {} en {}"],
     ["volgende week", "morgen", "2027", "'s avonds"]),
])
def test_a_word_behind_two_ranges_raises_nothing(lang, ranges, tails):
    """The word behind the second range is lent to an end of the first."""
    days = {"en": "monday friday", "de": "montag freitag",
            "es": "lunes viernes", "fr": "lundi vendredi",
            "pt": "segunda sexta", "it": "lunedì venerdì",
            "nl": "maandag vrijdag"}[lang].split()
    numbers = [("9", "5"), ("20", "9"), ("5", "9")]
    for days_in in ranges:
        for hours_in in ranges:
            for pair in numbers:
                for tail in tails:
                    text = " ".join([days_in.format(*days),
                                     hours_in.format(*pair), tail])
                    extract_timespan(text, lang, datetime(2026, 6, 1, 9))
                    extract_timespans(text, lang, datetime(2026, 6, 1, 9))


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("en", "we are open from monday to friday from 9 to 5. "
           "the week of june 15 we are closed"),
    ("en", "i work from monday to friday from 9 to 5, "
           "the week of june 15 i am off"),
    ("en", "i work from monday to friday from 9 to 5. "
           "the week of june 15 i am off"),
    ("en", "we are open from monday to friday from 9 to 5, "
           "in two weeks we are closed"),
    ("en", "we are open from monday to friday from 9 to 5; "
           "next week we are closed"),
    ("en", "we are open from monday to friday from 9 to 5 - "
           "next week we are closed"),
    ("en", "we are open from monday to friday from 9 to 5 "
           "(next week we are closed)"),
    ("en", "we are open from monday to friday from 9 to 5! "
           "next week we are closed"),
    ("en", "we are open from monday to friday from 3 to 6 people, "
           "in two weeks we are closed"),
    ("de", "geöffnet von montag bis freitag von 9 bis 17 uhr, "
           "in zwei wochen geschlossen"),
    ("fr", "ouvert du lundi au vendredi de 9h à 17h. "
           "la semaine prochaine fermé"),
    ("it", "aperto da lunedì a venerdì dalle 9 alle 17. "
           "la prossima settimana chiuso"),
    ("it", "aperto da lunedì a venerdì dalle 9 alle 17. "
           "la settimana del 15 giugno chiuso"),
    # the tokenizer keeps the full stop on the number in these languages
    ("pl", "od poniedziałku do piątku od 9 do 17. w przyszłym tygodniu mam urlop"),
    ("pl", "Pracuję od poniedziałku do piątku od 9 do 17. "
           "W przyszłym tygodniu mam urlop."),
    ("cs", "od pondělí do pátku od 9 do 17. příští týden zavřeno"),
    ("cs", "Otevřeno od pondělí do pátku od 9 do 17. Příští týden zavřeno."),
    ("de", "von montag bis freitag von 9 bis 17. nächste woche geschlossen"),
    ("de", "Ich arbeite von Montag bis Freitag von 9 bis 17. "
           "In zwei Wochen habe ich Urlaub."),
    ("de", "von montag bis freitag von 9 bis 17. juni"),
    ("sk", "Otvorené od pondelka do piatku od 9 do 17. Budúci týždeň zatvorené."),
    ("es", "de lunes a viernes de 9 a 17. la próxima semana cerrado"),
    ("es", "De lunes a viernes de 9 a 17. La próxima semana cerrado."),
    ("pt", "de segunda a sexta das 9 às 17. na próxima semana fechado"),
    ("pt", "De segunda a sexta das 9 às 17. Na próxima semana fechado."),
])
def test_a_week_behind_a_mark_is_not_the_week_of_the_days(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _days(got) == THIS


@pytest.mark.xfail(strict=True, reason="#2351")
@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("es", "Abierto de lunes a viernes de 9 a 17. La próxima semana cerrado."),
    ("es", "abierto de lunes a viernes de 9 a 17. la próxima semana cerrado"),
    ("pt", "Aberto de segunda a sexta das 9 às 17. Na próxima semana fechado."),
    ("pt", "aberto de segunda a sexta das 9 às 17. na próxima semana fechado"),
])
def test_a_word_in_front_and_a_full_stop(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert _days(got) == THIS
