"""The part of the day at the end of a range holds for a start with minutes.

"between 6:30 and 7:15 pm" is 18:30 to 19:15, as "between 6 and 7 pm" is 18:00
to 19:00.  An end that is a minute lasts until the next minute."""
from datetime import datetime, timedelta

import pytest

from chronologia import (
    extract_candidates, extract_event, extract_recurrence, extract_timespan,
    extract_timespans)

# Wednesday
AT_NINE = datetime(2026, 3, 4, 9)
MINUTE = timedelta(minutes=1)


def ends(span):
    return span.start_datetime, span.end_datetime


SHARED = [
    ("en", "between 6:30 and 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "from 6:30 to 8 pm", (4, 18, 30), (4, 20, 0)),
    ("en", "between half past six and eight pm", (4, 18, 30), (4, 20, 0)),
    ("en", "from 6:30 to 8 in the evening", (4, 18, 30), (4, 20, 0)),
    ("en", "from 12:30 to 2:15 am", (5, 0, 30), (5, 2, 15)),
    ("en", "tomorrow between 6:30 and 7:15 pm", (5, 18, 30), (5, 19, 15)),
    ("en", "between 6:30 and 7:15 pm tomorrow", (5, 18, 30), (5, 19, 15)),
    ("en", "on friday from 6:30 to 7:15 pm", (6, 18, 30), (6, 19, 15)),
    ("en", "from 6:30 to 7:15 pm on friday", (6, 18, 30), (6, 19, 15)),
    ("en", "from 6:30 to 8:00 on friday evening", (6, 18, 30), (6, 20, 0)),
    ("en", "6:30 to 8:00 friday evening", (6, 18, 30), (6, 20, 0)),
    ("en", "from 6:30 to 8 tonight", (4, 18, 30), (4, 20, 0)),
    ("da", "mellem halv syv og otte om aftenen", (4, 18, 30), (4, 20, 0)),
    ("sv", "mellan halv sju och åtta på kvällen", (4, 18, 30), (4, 20, 0)),
    ("nl", "tussen half zeven en acht uur 's avonds", (4, 18, 30), (4, 20, 0)),
    ("de", "zwischen halb sieben und acht Uhr abends", (4, 18, 30), (4, 20, 0)),
    ("de", "zwischen 6:30 und 8:15 Uhr abends", (4, 18, 30), (4, 20, 15)),
    ("pl", "między wpół do siódmej a ósmą wieczorem", (4, 18, 30), (4, 20, 0)),
    ("cs", "mezi půl sedmou a osmou večer", (4, 18, 30), (4, 20, 0)),
    # with a word or a day before a range that has no "from"
    ("en", "meeting 6:30 to 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "dinner 6:30 to 8 pm tomorrow", (5, 18, 30), (5, 20, 0)),
    ("en", "yoga class 6:30 to 7:30 pm", (4, 18, 30), (4, 19, 30)),
    ("en", "dentist 2:30 to 3:15 pm", (4, 14, 30), (4, 15, 15)),
    ("en", "dinner with 4 people 6:30 to 8 pm", (4, 18, 30), (4, 20, 0)),
    ("en", "friday 6:30 to 8 pm", (6, 18, 30), (6, 20, 0)),
    ("en", "tomorrow 6:30 to 8 pm", (5, 18, 30), (5, 20, 0)),
    ("en", "from friday 6:30 to 8 pm", (6, 18, 30), (6, 20, 0)),
    ("en", "from quarter past six to eight pm", (4, 18, 15), (4, 20, 0)),
    ("de", "morgen halb sieben bis acht Uhr abends", (5, 18, 30), (5, 20, 0)),
    ("nl", "vergadering half zeven tot acht uur 's avonds", (4, 18, 30), (4, 20, 0)),
    ("sq", "nga ora 6:30 deri në 8 të mbrëmjes", (4, 18, 30), (4, 20, 0)),
    ("ru", "встреча с 6:30 до 8 вечера", (4, 18, 30), (4, 20, 0)),
    # "p.m." is one word
    ("en", "between 6 and 7 p.m.", (4, 18, 0), (4, 19, 0)),
    ("en", "between 6:30 and 7:15 p.m.", (4, 18, 30), (4, 19, 15)),
    ("en", "friday 6:30 to 8 p.m.", (6, 18, 30), (6, 20, 0)),
    ("es", "de las 6:30 a las 8 p. m.", (4, 18, 30), (4, 20, 0)),
    # "6:00" has minutes
    ("en", "from 6:00 to 8:00 pm", (4, 18, 0), (4, 20, 0)),
    ("en", "meeting 6:00 to 7:30 pm", (4, 18, 0), (4, 19, 30)),
    ("en", "friday 6:00 to 8:00 pm", (6, 18, 0), (6, 20, 0)),
    ("en", "from 12:00 to 1:30 am", (5, 0, 0), (5, 1, 30)),
    ("es", "de 6:00 a 7:30 pm", (4, 18, 0), (4, 19, 30)),
    ("nl", "van 6:00 tot 8:00 uur 's avonds", (4, 18, 0), (4, 20, 0)),
    ("ru", "с 6:00 до 8:00 вечера", (4, 18, 0), (4, 20, 0)),
    # the opening hours of a day read as an evening, as "from 9 to 10 pm" does
    ("en", "the shop is open from 9:30 to 10 pm", (4, 21, 30), (4, 22, 0)),
    ("en", "the shop is open from 9:00 to 10:00 pm", (4, 21, 0), (4, 22, 0)),
]
# the start keeps its own half of the day
KEPT = [
    # with the "pm" it would come after the end
    ("en", "between 11:30 and 1:15 pm", (4, 11, 30), (4, 13, 15)),
    ("en", "from 10:45 to 12:15 pm", (4, 10, 45), (4, 12, 15)),
    ("en", "from 10:30 to 11:15 am", (4, 10, 30), (4, 11, 15)),
    ("en", "from 6:30 am to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 6:30 in the morning to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 06:30 to 7:15 pm", (5, 6, 30), (5, 19, 15)),
    ("en", "from 18:30 to 7:15 pm", (4, 18, 30), (4, 19, 15)),
    ("en", "friday 9:30 to 5 pm", (6, 9, 30), (6, 17, 0)),
    ("en", "work 8:30 to 5 pm", (5, 8, 30), (5, 17, 0)),
    ("en", "friday 06:30 to 8 pm", (6, 6, 30), (6, 20, 0)),
    ("en", "friday morning 6:30 to 8 pm", (6, 6, 30), (6, 20, 0)),
    ("en", "friday 6:30 to saturday 8 pm", (6, 6, 30), (7, 20, 0)),
    ("en", "friday 6:30 to 8 pm on saturday", (6, 6, 30), (7, 20, 0)),
    ("es", "del viernes a las 6:30 a las 8 y media de la tarde del sábado",
     (6, 6, 30), (7, 20, 30)),
    ("en", "from 9:00 to 5:00 pm", (4, 9, 0), (4, 17, 0)),
    ("en", "from 9:00 to 9:00 pm", (4, 9, 0), (4, 21, 0)),
    ("en", "from 11:00 to 1:00 pm", (4, 11, 0), (4, 13, 0)),
    ("en", "from 06:00 to 8:00 pm", (5, 6, 0), (5, 20, 0)),
    ("en", "between 11 and 1 p.m.", (4, 11, 0), (4, 13, 0)),
    ("en", "between 6 and 7 pm", (4, 18, 0), (4, 19, 0)),
    ("en", "between 11 and 1 pm", (4, 11, 0), (4, 13, 0)),
    # the end borrows the part of the day of the start
    ("hi", "सुबह 6:30 से 8 बजे तक", (5, 6, 30), (5, 8, 0)),
    ("mwr", "3:30 दिनूगै सूं 10 बज्या ताई", (5, 3, 30), (5, 10, 0)),
]


@pytest.mark.parametrize("lang, text, start, end", SHARED + KEPT)
def test_the_two_ends(lang, text, start, end):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE
    assert ends(extract_timespan(text, lang, AT_NINE).span) == expected
    assert [ends(m.span) for m in extract_timespans(text, lang, AT_NINE)] == [expected]
    assert ends(extract_event(text, lang, AT_NINE).span) == expected
    assert ends(extract_candidates(text, lang, AT_NINE)[0].span) == expected


@pytest.mark.parametrize("text, start, end", [
    ("friday 6:30 to 8 pm, bring snacks on sunday", (6, 18, 30), (6, 20, 0)),
    ("friday 6:30 to 8 pm and saturday 9:30 to 5 pm", (6, 18, 30), (6, 20, 0)),
    ("friday 6:00 to 8:00 pm and sunday 9:30 to 5 pm", (6, 18, 0), (6, 20, 0)),
    ("gym tuesday 6:30 to 7:30 pm and thursday 6:30 to 7:30 pm", (10, 18, 30), (10, 19, 30)),
    ("tuesday 6:30 to 7:30 pm until june", (10, 18, 30), (10, 19, 30)),
])
def test_a_second_day_behind_the_range(text, start, end):
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE
    assert ends(extract_timespan(text, "en", AT_NINE).span) == expected
    assert ends(extract_timespans(text, "en", AT_NINE)[0].span) == expected
    assert ends(extract_event(text, "en", AT_NINE).span) == expected
    assert ends(extract_candidates(text, "en", AT_NINE)[0].span) == expected


@pytest.mark.parametrize("text, start, end", [
    ("wake me up at 6:30 to run, dinner at 8 pm", (5, 6, 30), (5, 20, 0)),
    ("tomorrow wake me up at 6:30 to pack, flight at 8 pm", (5, 6, 30), (5, 20, 0)),
    ("wake me at 7:00 to go to work, dinner with anna at 8 pm", (5, 7, 0), (5, 20, 0)),
    ("alarm 6:45 to walk the dog and pills at 9 pm", (5, 6, 45), (5, 21, 0)),
    ("wake me at 6:30 to catch the 8 pm train", (5, 6, 30), (5, 20, 0)),
    ("leave home at 9:00 to be in madrid by 10 pm", (4, 9, 0), (4, 22, 0)),
])
def test_words_before_the_clock_of_the_end(text, start, end):
    """The range itself is wrong (#2479), but the alarm rings in the morning."""
    expected = datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE
    assert ends(extract_timespan(text, "en", AT_NINE).span) == expected
    assert [ends(m.span) for m in extract_timespans(text, "en", AT_NINE)] == [expected]
    assert ends(extract_event(text, "en", AT_NINE).span) == expected
    assert ends(extract_candidates(text, "en", AT_NINE)[0].span) == expected


@pytest.mark.parametrize("lang, text, end", [
    ("en", "tomorrow from 6:30 to friday 8 pm", datetime(2026, 3, 6, 20)),
    ("en", "tomorrow from 6:30 to friday evening at 8", datetime(2026, 3, 6, 20)),
    ("en", "tomorrow from 6:30 to march 6 at 8 pm", datetime(2026, 3, 6, 20)),
    ("en", "tomorrow from 6:30 to friday 8:15 pm", datetime(2026, 3, 6, 20, 15)),
    ("en", "from 6:30 to tomorrow 8 pm", datetime(2026, 3, 5, 20)),
    ("fr", "demain de 6h30 à vendredi 8h du soir", datetime(2026, 3, 6, 20)),
    ("es", "mañana de 6:30 a viernes a las 8 pm", datetime(2026, 3, 6, 20)),
    ("it", "domani dalle 6:30 a venerdì alle 8 di sera", datetime(2026, 3, 6, 20)),
    ("de", "morgen von 6:30 bis Freitag 8 Uhr abends", datetime(2026, 3, 6, 20)),
    # a day of the month, an ISO date and a holiday
    ("pt", "amanhã das 6:30 até ao dia 7 às 8 da noite", datetime(2026, 3, 7, 20)),
    ("es", "mañana desde las 6:30 hasta el día 7 a las 8 de la tarde",
     datetime(2026, 3, 7, 20)),
    ("gl", "mañá desde as 6:30 ata o día 7 ás 8 da tarde", datetime(2026, 3, 7, 20)),
    ("en", "tomorrow from 6:30 to 2026-03-07 8 pm", datetime(2026, 3, 7, 20)),
    ("en", "tomorrow from 6:30 to christmas eve at 8 pm", datetime(2026, 12, 24, 20)),
    ("de", "morgen von 6:30 bis Karfreitag 8 Uhr abends", datetime(2026, 4, 3, 20)),
    ("sv", "imorgon från 6:30 till julafton 8 på kvällen", datetime(2026, 12, 24, 20)),
])
@pytest.mark.parametrize("hour", [9, 22])
def test_an_end_with_a_day_before_its_clock(lang, text, end, hour):
    """The "pm" is of the other day, so the start keeps its morning."""
    anchor = AT_NINE.replace(hour=hour)
    expected = datetime(2026, 3, 5, 6, 30), end + MINUTE
    assert ends(extract_timespan(text, lang, anchor).span) == expected
    assert ends(extract_event(text, lang, anchor).span) == expected
    assert ends(extract_candidates(text, lang, anchor)[0].span) == expected


@pytest.mark.parametrize("lang, text", [
    ("pt", "amanhã das 6:30 até ao 7 às 8 da noite"),
    ("en", "tomorrow from 6:30 to the 7th at 8 pm"),
])
def test_a_number_before_the_clock_of_the_end(lang, text):
    """The end does not read the day, but the start keeps its morning."""
    assert extract_timespan(text, lang, AT_NINE).span.start_datetime == \
        datetime(2026, 3, 5, 6, 30)


@pytest.mark.parametrize("lang, text, end", [
    ("en", "from 6:30 to at 8 pm", (20, 0)),
    ("en", "from 6:30 to around 8 pm", (20, 0)),
    ("en", "from 6:30 to quarter past 8 pm", (20, 15)),
    ("en", "from 6:30 to ten to eight pm", (19, 50)),
    ("en", "from 6:30 to eight fifteen pm", (20, 15)),
    ("de", "von 6:30 bis um 8 Uhr abends", (20, 0)),
    ("nl", "van 6:30 tot kwart over acht 's avonds", (20, 15)),
    ("sv", "från 6:30 till klockan 8 på kvällen", (20, 0)),
    ("pt", "das 6:30 até por volta das 8 da noite", (20, 0)),
])
def test_words_of_the_clock_of_the_end(lang, text, end):
    assert ends(extract_timespan(text, lang, AT_NINE).span) == (
        datetime(2026, 3, 4, 18, 30), datetime(2026, 3, 4, *end) + MINUTE)


@pytest.mark.parametrize("text", [
    "3:30 दिनूगै सूं 10h ताई",
    "सनीसरवार सूं वज्या 3 ताई बज्या 3:30 दिनूगै सूं 10h ताई 4 सांम 14 अक्टूबर",
])
def test_an_end_with_only_the_borrowed_part_of_the_day(text):
    """mwr "10h" is no clock, so the end reads only the "दिनूगै" (morning) of the start."""
    start = datetime(2026, 3, 5, 3, 30)
    assert extract_timespan(text, "mwr", AT_NINE).span.start_datetime == start
    assert extract_timespans(text, "mwr", AT_NINE)[0].span.start_datetime == start


def _check_rule(lang, text, rule, start, end, rest):
    got = extract_recurrence(text, lang, AT_NINE)
    assert (got.recurrence.to_string().removeprefix("RRULE:"), got.remainder) == (rule, rest)
    event = extract_event(text, lang, AT_NINE)
    assert event.recurrence == got.recurrence
    assert ends(event.span) == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.parametrize("text, rule, start, end, rest", [
    ("every friday from 6:30 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), ""),
    ("every friday from 6:00 to 8:00 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18",
     (6, 18, 0), (6, 20, 0), ""),
    ("every friday evening from 6:30 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), "evening"),
    ("every friday from 8:30 to 5 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=8;BYMINUTE=30",
     (6, 8, 30), (6, 17, 0), ""),
    # the morning before "from" is the half of the start
    ("every friday morning from 6:30 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=6;BYMINUTE=30",
     (6, 6, 30), (6, 20, 0), "morning"),
    ("every friday morning from 6 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=6",
     (6, 6, 0), (6, 20, 0), "morning"),
])
def test_the_hours_of_a_rule(text, rule, start, end, rest):
    _check_rule("en", text, rule, start, end, rest)


@pytest.mark.parametrize("lang, text, days, hour", [
    # "am" is the verb
    ("en", "every friday i am from 6 to 8 pm at school", "FR", 18),
    ("en", "on tuesdays i am from 6 to 8 pm in class", "TU", 18),
    ("en", "every friday morning from 6 to 8 pm", "FR", 6),
    ("de", "jeden Freitag morgens von 6 bis 8 Uhr abends", "FR", 6),
    ("fr", "tous les vendredis matin de 6 à 8 heures du soir", "FR", 6),
    ("it", "ogni venerdì mattina dalle 6 alle 8 di sera", "FR", 6),
])
def test_only_a_part_of_the_day_is_the_half_of_the_start(lang, text, days, hour):
    rule = f"FREQ=WEEKLY;BYDAY={days};BYHOUR={hour}"
    assert extract_recurrence(text, lang, AT_NINE).recurrence.to_string() \
        .removeprefix("RRULE:") == rule
    event = extract_event(text, lang, AT_NINE)
    assert event.recurrence.to_string().removeprefix("RRULE:") == rule
    assert event.span.start_datetime.hour == hour


@pytest.mark.xfail(strict=True, raises=(AssertionError, AttributeError),
                   reason="TigreGotico/chronologia#2478: a rule reads only the start "
                          "of a range with no \"from\"")
@pytest.mark.parametrize("lang, text, rule, start, end, rest", [
    ("en", "every friday 6:30 to 8 pm", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), ""),
    ("en", "6:30 to 8 pm every friday", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), ""),
    ("en", "every weekday 8:30 to 5 pm", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=8;BYMINUTE=30",
     (4, 8, 30), (4, 17, 0), ""),
    ("en", "every friday evening 6:30 to 8:00", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), ""),
    ("de", "jeden Freitag 6:30 bis 8 Uhr abends", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=18;BYMINUTE=30",
     (6, 18, 30), (6, 20, 0), ""),
])
def test_a_rule_with_a_range_and_no_from(lang, text, rule, start, end, rest):
    _check_rule(lang, text, rule, start, end, rest)


@pytest.mark.parametrize("text, hour", [
    ("every friday evening 6:30 to 8:00", 18),
    ("every weekday afternoon 1:30 to 2:30 nap", 13),
    ("every monday morning 8:30 to 9 pm", 8),
])
def test_the_start_of_a_rule_with_a_part_of_the_day(text, hour):
    rule = extract_recurrence(text, "en", AT_NINE).recurrence
    assert (rule.byhour, rule.byminute) == ((hour,), (30,))


@pytest.mark.parametrize("hour, day", [(9, 4), (14, 4), (22, 5)])
def test_the_next_evening(hour, day):
    got = extract_timespan("between 6:30 and 7:15 pm", "en", datetime(2026, 3, 4, hour))
    assert ends(got.span) == (datetime(2026, 3, day, 18, 30), datetime(2026, 3, day, 19, 16))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2466: the part of the day is not read")
@pytest.mark.parametrize("lang, text, day", [
    ("nb", "mellom halv sju og åtte om kvelden", 4),
    ("es", "reunión de 6:30 a 8 pm", 4),
    ("hi", "6:30 से 8 बजे शाम तक", 4),
    ("nl", "van half zeven tot acht uur 's avonds morgen", 5),
    ("en", "friday 6:30 to 8 with anna in the evening", 6),
])
def test_a_part_of_the_day_that_the_range_does_not_read(lang, text, day):
    assert ends(extract_timespan(text, lang, AT_NINE).span) == (
        datetime(2026, 3, day, 18, 30), datetime(2026, 3, day, 20, 1))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2461: a range past midnight starts in the morning")
@pytest.mark.parametrize("text, start, end", [
    ("from 10:30 to 1:15 am", (4, 22, 30), (5, 1, 15)),
    ("from 10 to 1 am", (4, 22, 0), (5, 1, 0)),
    ("party from 9:30 to 2 am", (4, 21, 30), (5, 2, 0)),
])
def test_a_range_past_midnight(text, start, end):
    assert ends(extract_timespan(text, "en", AT_NINE).span) == (
        datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#2462: extract_timespans ends a clause at \"p.m.\"")
@pytest.mark.parametrize("text, start, end", [
    ("from 9 a.m. to 5 p.m.", (4, 9, 0), (4, 17, 0)),
    ("from 6:30 to 8 p.m. on friday", (6, 18, 30), (6, 20, 0)),
    ("at 6 p.m. tomorrow", (5, 18, 0), (5, 18, 0)),
])
def test_all_readings_behind_a_dotted_pm(text, start, end):
    assert [ends(m.span) for m in extract_timespans(text, "en", AT_NINE)] == [
        (datetime(2026, 3, *start), datetime(2026, 3, *end) + MINUTE)]
