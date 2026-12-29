"""One month beside a rule of days is part of the rule: "every monday in june" is
``BYMONTH=6``, and it comes back each June.  No other month word may do that."""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_recurrence, occurrences

MONDAY = "WEEKLY;BYMONTH=6;BYDAY=MO"
DAY = "DAILY;BYMONTH=6"


def rule(text, lang, anchor=datetime(2026, 6, 1, 9)):
    got = extract_recurrence(text, lang, anchor)
    return got and (got.recurrence.to_string().removeprefix("FREQ="), got.remainder)


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "every day in june", DAY),
    ("en", "in june every day", DAY),
    ("en", "every day in june at 7", f"{DAY};BYHOUR=7"),
    ("en", "every day at 7 in june", f"{DAY};BYHOUR=7"),
    ("en", "in june every day at 7", f"{DAY};BYHOUR=7"),
    ("en", "in june, every day at 7", f"{DAY};BYHOUR=7"),
    ("en", "every monday in june, at 7", f"{MONDAY};BYHOUR=7"),
    ("en", "every monday of the month of june", MONDAY),
    ("en", "in the month of june every monday", MONDAY),
    ("en", "every weekday in june", "WEEKLY;BYMONTH=6;BYDAY=MO,TU,WE,TH,FR"),
    ("en", "every weekend in june", "WEEKLY;BYMONTH=6;BYDAY=SA,SU"),
    ("en", "every monday and thursday in june", "WEEKLY;BYMONTH=6;BYDAY=MO,TH"),
    ("en", "every weekday in june from 9 to 5",
     "WEEKLY;BYMONTH=6;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9"),
    ("en", "every morning in june from 7 to 9", f"{DAY};BYHOUR=7"),
    ("en", "every evening at 7 in june", f"{DAY};BYHOUR=19"),
    ("en", "in june every evening at 7", f"{DAY};BYHOUR=19"),
    ("en", "monday mornings at 7 in june", f"{MONDAY};BYHOUR=7"),
    ("en", "every day in june at 7 and at 9", f"{DAY};BYHOUR=7,9"),
    ("en", "daily in june", DAY),
    ("en", "every week in june", "WEEKLY;BYMONTH=6"),
    ("de", "jeden Montag im Juni", MONDAY),
    ("de", "im Juni jeden Montag", MONDAY),
    ("de", "jeden Tag im Juni um 7 Uhr", f"{DAY};BYHOUR=7"),
    ("de", "jeden Abend um 7 Uhr im Juni", f"{DAY};BYHOUR=19"),
    ("de", "jeden Tag im Monat Juni", DAY),
    ("fr", "tous les lundis en juin", MONDAY),
    ("fr", "en juin tous les lundis", MONDAY),
    ("fr", "chaque jour de juin", DAY),
    ("fr", "tous les jours à 7h en juin", f"{DAY};BYHOUR=7"),
    ("fr", "chaque jour au mois de juin", DAY),
    ("fr", "au mois de juin tous les lundis", MONDAY),
    ("fr", "tous les lundis du mois de juin", MONDAY),
    ("es", "todos los lunes en junio", MONDAY),
    ("es", "en junio todos los lunes", MONDAY),
    ("es", "todos los días de junio a las 7", f"{DAY};BYHOUR=7"),
    ("es", "todos los días en el mes de junio", DAY),
    ("es", "todas las noches a las 10 en junio", f"{DAY};BYHOUR=22"),
    ("pt", "todas as segundas em junho", MONDAY),
    ("pt", "em junho todas as segundas", MONDAY),
    ("pt", "todos os dias de junho às 7", f"{DAY};BYHOUR=7"),
    ("pt", "todos os dias no mês de junho às 7", f"{DAY};BYHOUR=7"),
    ("it", "ogni lunedì a giugno", MONDAY),
    ("it", "a giugno ogni lunedì", MONDAY),
    ("it", "ogni giorno di giugno", DAY),
    ("it", "ogni lunedì in giugno", MONDAY),
    ("it", "ogni giorno a giugno alle 7", f"{DAY};BYHOUR=7"),
    ("it", "ogni giorno alle 7 a giugno", f"{DAY};BYHOUR=7"),
    ("it", "ogni giorno nel mese di giugno", DAY),
    ("nl", "elke maandag in juni", MONDAY),
    ("nl", "in juni elke maandag", MONDAY),
    ("nl", "elke dag in juni om 7 uur", f"{DAY};BYHOUR=7"),
    ("nl", "elke dag in de maand juni", DAY),
    ("gl", "todos os luns en xuño", MONDAY),
    ("gl", "en xuño todos os luns", MONDAY),
    ("gl", "todos os días en xuño ás 7", f"{DAY};BYHOUR=7"),
    ("ca", "cada dilluns de juny", MONDAY),
    ("da", "hver mandag i juni", MONDAY),
    ("da", "hver dag i juni kl 7", f"{DAY};BYHOUR=7"),
    ("sv", "varje måndag i juni", MONDAY),
    ("nb", "hver mandag i juni", MONDAY),
    ("ro", "în fiecare luni în iunie", MONDAY),
    ("pl", "codziennie w czerwcu o 7", f"{DAY};BYHOUR=7"),
    ("cs", "každé pondělí v červnu", MONDAY),
    ("sk", "každý pondelok v júni", MONDAY),
    ("sl", "vsak ponedeljek v juniju", MONDAY),
    ("hr", "svaki ponedjeljak u lipnju", MONDAY),
    ("ru", "каждый понедельник в июне", MONDAY),
    ("uk", "кожен день у червні о 7", f"{DAY};BYHOUR=7"),
    ("bg", "всеки ден в юни в 7", f"{DAY};BYHOUR=7"),
    ("ar", "كل يوم في يونيو", DAY),
    ("fa", "هر روز در ژوئن", DAY),
])
def test_the_month_is_in_the_rule(lang, text, expected):
    assert rule(text, lang) == (expected, "")


@pytest.mark.parametrize("text, expected, rest", [
    ("take pills every day in june at 7", f"{DAY};BYHOUR=7", "take pills"),
    ("every day in june, call mom", DAY, "call mom"),
    ("every day in june at 7, call mom", f"{DAY};BYHOUR=7", "call mom"),
])
def test_the_other_words_stay(text, expected, rest):
    assert rule(text, "en") == (expected, rest)


@pytest.mark.parametrize("text, expected, rest", [
    # one june, and no rule of each year
    ("every day in june 2027", "DAILY", "in june 2027"),
    ("every monday in june 2027 at 7", "WEEKLY;BYDAY=MO;BYHOUR=7", "in june 2027"),
    ("in june 2027 every monday", "WEEKLY;BYDAY=MO", "in june 2027"),
    ("every day in june this year", "DAILY", "in june this year"),
    # a day, a part or another side of the month
    ("every day in june on the 5th", "DAILY", "in june on the 5th"),
    ("every day in early june", "DAILY", "in early june"),
    ("every day last june", "DAILY", "last june"),
    ("every day since june", "DAILY", "since june"),
    ("every day except in june", "DAILY", "except in june"),
    # two months
    ("every day in june and july", "DAILY", "in june and july"),
    ("every monday in june, july and august", "WEEKLY;BYDAY=MO",
     "in june, july and august"),
    ("every monday in june and every friday in july", "WEEKLY;BYDAY=MO",
     "in june and every friday in july"),
    ("every day in summer", "DAILY", "in summer"),
    # the month word is part of a name, or of no phrase
    ("every day in august street at 7", "DAILY;BYHOUR=7", "in august street"),
    ("every day in march madness", "DAILY", "in march madness"),
    ("every day in may i go", "DAILY", "in may i go"),
    ("every day in may's garden", "DAILY", "in may's garden"),
    ("every day in the june heat", "DAILY", "in the june heat"),
    ("every day with april at 7", "DAILY;BYHOUR=7", "with april"),
    ("call june every monday at 7", "WEEKLY;BYDAY=MO;BYHOUR=7", "call june"),
    ("visit augusta every monday", "WEEKLY;BYDAY=MO", "visit augusta"),
    # the month belongs to other words
    ("pay rent in june every monday", "WEEKLY;BYDAY=MO", "pay rent in june"),
    ("study every day for the exam in june", "DAILY", "study for the exam in june"),
    ("study every day for the exam in june at 7", "DAILY;BYHOUR=7",
     "study for the exam in june"),
    ("the exam is in june, study every day at 7", "DAILY;BYHOUR=7",
     "the exam is in june, study"),
    ("it is due in june, every day i work on it", "DAILY",
     "it is due in june i work on it"),
    ("i run every day. in june, i rest", "DAILY", "i run in june, i rest"),
    ("i was born in june and i run every day", "DAILY",
     "i was born in june and i run"),
    ("every monday in paris in june", "WEEKLY;BYDAY=MO", "in paris in june"),
    ("every day at 7 in june take pills", "DAILY;BYHOUR=7", "in june take pills"),
    # a rule with a count, an end, or another period
    ("every day in june for 2 weeks", "DAILY;COUNT=14", "in june"),
    ("every month in june", "MONTHLY", "in june"),
    ("every first monday in june", "MONTHLY;BYDAY=1MO", "in june"),
    ("every june", "YEARLY;BYMONTH=6;BYMONTHDAY=1", ""),
    ("every year in june", "YEARLY;BYMONTH=6;BYMONTHDAY=1", ""),
    ("every 5th of june", "YEARLY;BYMONTH=6;BYMONTHDAY=5", ""),
    ("every last day of june", "YEARLY;BYMONTH=6;BYMONTHDAY=-1", ""),
])
def test_no_month_of_the_rule(text, expected, rest):
    assert rule(text, "en") == (expected, rest)


@pytest.mark.parametrize("lang, text, until", [
    ("en", "every day from june to august", "20260901"),
    ("it", "ogni giorno da giugno ad agosto", "20260901"),
    ("it", "da giugno ad agosto ogni giorno", "20260901"),
    ("it", "ogni giorno fino ad agosto", "20260801"),
    ("it", "fino a luglio ogni giorno", "20260701"),
])
def test_a_range_of_months_stays(lang, text, until):
    assert rule(text, lang) == (f"DAILY;UNTIL={until}T000000", "")


@pytest.mark.parametrize("lang, text", [
    ("es", "a partir de agosto todos los días a las 7"),
    ("es", "antes de agosto todos los días a las 7"),
    ("es", "todos los días antes de agosto"),
    ("pt", "a partir de agosto todos os dias às 7"),
    ("pt", "todos os dias a partir de agosto"),
    ("fr", "à partir d'août tous les jours à 7h"),
    ("fr", "fin août tous les jours"),
    ("it", "prima di agosto ogni giorno alle 7"),
    ("it", "a metà di agosto ogni giorno"),
    ("ca", "a partir d'agost cada dia a les 7"),
    ("de", "Anfang im August jeden Tag"),
])
def test_another_side_of_a_month(lang, text):
    got = extract_recurrence(text, lang, datetime(2026, 6, 1, 9))
    assert got.recurrence.bymonth == ()


@pytest.mark.parametrize("anchor, first", [
    (datetime(2026, 5, 15, 9), datetime(2026, 6, 1)),
    (datetime(2026, 6, 16, 9), datetime(2026, 6, 22)),
    # the last Monday of June 2026 is the 29th
    (datetime(2026, 6, 30, 22), datetime(2027, 6, 7)),
    (datetime(2026, 7, 10, 9), datetime(2027, 6, 7)),
])
def test_the_first_day_lies_in_the_month(anchor, first):
    text = "every monday in june"
    assert extract_event(text, "en", anchor).span.start.datetime() == first
    got = extract_recurrence(text, "en", anchor).recurrence
    assert next(iter(occurrences(got, anchor, count=1))).start.datetime() == first


def test_the_rule_comes_back_the_next_year():
    got = extract_recurrence("every monday in june", "en", datetime(2026, 6, 16, 9))
    days = [span.start.datetime() for span in occurrences(
        got.recurrence, datetime(2026, 6, 16, 9), count=3)]
    assert days == [datetime(2026, 6, 22), datetime(2026, 6, 29), datetime(2027, 6, 7)]


@pytest.mark.parametrize("text, expected", [
    ("every other monday in june", "WEEKLY;INTERVAL=2;BYDAY=MO"),
    ("every 3 days in june", "DAILY;INTERVAL=3"),
])
def test_an_interval_leaves_the_month(text, expected):
    assert rule(text, "en") == (expected, "in june")


@pytest.mark.xfail(strict=True, reason="#2455: the interval counts from the day on which "
                                       "the text is said")
def test_every_other_monday_starts_with_the_month():
    span = extract_event("every other monday in june", "en",
                         datetime(2026, 5, 15, 9)).span
    assert span.start.datetime() == datetime(2026, 6, 1)


@pytest.mark.xfail(strict=True, reason="#2456: the word for \"in\" is an ending, or no "
                                       "\"in\" word of the locale")
@pytest.mark.parametrize("lang, text", [
    ("tr", "haziranda her pazartesi"),
    ("fi", "joka maanantai kesäkuussa"),
    ("hu", "minden hétfőn júniusban"),
    ("et", "iga esmaspäev juunis"),
    ("he", "כל יום שני ביוני"),
    ("hi", "जून में हर सोमवार"),
    ("sr", "сваки понедељак у јуну"),
    ("bg", "всеки понеделник през юни"),
    ("el", "κάθε Δευτέρα τον Ιούνιο"),
    ("ca", "cada dilluns al juny"),
    ("id", "setiap Senin di bulan Juni"),
    ("ga", "gach Luan i mí an Mheithimh"),
])
def test_the_month_with_another_word_for_in(lang, text):
    assert rule(text, lang) == (MONDAY, "")


@pytest.mark.parametrize("lang, text, expected, rest", [
    # one day of the year, or an hour
    ("en", "every day on the 4th in july", "DAILY", "on the 4th in july"),
    ("es", "cada mañana del 6 de enero a las 8",
     "YEARLY;BYMONTH=1;BYMONTHDAY=6;BYHOUR=8", ""),
    ("es", "cada mañana a las 7 de agosto", "DAILY;BYMONTH=8;BYHOUR=7", ""),
    ("ca", "cada dilluns de 9 fins al 5 de desembre",
     "WEEKLY;UNTIL=20261205T000000;BYDAY=MO", "de 9"),
    ("es", "cada mañana a las 7 en agosto", "DAILY;BYMONTH=8;BYHOUR=7", ""),
    ("da", "hver dag kl. 7 i august", "DAILY;BYMONTH=8;BYHOUR=7", ""),
    ("pt", "todas as manhãs a 6 de janeiro", "YEARLY;BYMONTH=1;BYMONTHDAY=6", ""),
])
def test_a_number_before_the_month(lang, text, expected, rest):
    assert rule(text, lang) == (expected, rest)


@pytest.mark.xfail(strict=True, reason="#2457: a night at 22 o'clock gives no rule")
@pytest.mark.parametrize("lang, text", [
    ("de", "jede Nacht um 22 Uhr im Juni"),
    ("nl", "elke nacht om 22 uur in juni"),
    ("de", "jede Nacht im Juni um 22 Uhr"),
    ("nl", "elke nacht in juni om 22 uur"),
])
def test_the_night_at_22(lang, text):
    assert rule(text, lang) == (f"{DAY};BYHOUR=22", "")
