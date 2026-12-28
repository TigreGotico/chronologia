"""Which half of the day the start of a range of hours takes.

The start takes the half of the end only when it is then still before the end: "9 to 5
in the afternoon" starts at 09:00 and "8 to 10 in the evening" at 20:00.  A bare 12 is
noon, as in "at 12", and the end follows it.  Expected values are counted by hand from
Monday 1 June 2026; 5 June is the Friday.  The last hour of a range ends one minute on.
"""
from datetime import datetime

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans


def _friday(hour, minute=0):
    day, hour = (6, hour - 24) if hour >= 24 else (5, hour)
    return datetime(2026, 6, day, hour, minute)


HOURS = pytest.mark.parametrize("hour", [9, 14, 22])


def _hours(text, lang, hour):
    """The start and end hour of the range, the day left out."""
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour, 30))
    start, end = got.span.start_datetime, got.span.end_datetime
    assert got.remainder == ""
    return start.strftime("%H:%M"), end.strftime("%H:%M"), (end - start).days


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 12 to 1", "12:00", "13:01"),
    ("en", "from twelve to one", "12:00", "13:01"),
    ("en", "between 12 and 1", "12:00", "13:01"),
    ("en", "from 12 to 5", "12:00", "17:01"),
    ("en", "from 12 to 1:30", "12:00", "13:31"),
    ("en", "from 12:30 to 1:30", "12:30", "13:31"),
    ("en", "from half past twelve to half past one", "12:30", "13:31"),
    ("en", "from 12 o'clock to 1 o'clock", "12:00", "13:01"),
    ("es", "de 12 a 2", "12:00", "14:01"),
    ("es", "de 12:30 a 1:30", "12:30", "13:31"),
    ("ca", "de 12 a 2", "12:00", "14:01"),
    ("pt", "das 12 às 2", "12:00", "14:01"),
    ("it", "dalle 12 alle 2", "12:00", "14:01"),
    ("fr", "de 12 à 2", "12:00", "14:01"),
    ("fr", "de midi à 2 heures", "12:00", "14:01"),
    ("de", "von 12 bis 1 uhr", "12:00", "13:01"),
    ("de", "von 12 bis 1", "12:00", "13:01"),
    ("nl", "van 12 tot 1 uur", "12:00", "13:01"),
    ("sv", "från 12 till 1", "12:00", "13:01"),
    ("da", "fra 12 til 1", "12:00", "13:01"),
    ("pl", "od 12 do 2", "12:00", "14:01"),
    ("ru", "с 12 до 2 часов", "12:00", "14:01"),
])
def test_a_range_from_a_bare_twelve_starts_at_noon(lang, text, start, end, hour):
    assert _hours(text, lang, hour) == (start, end, 0)


def test_a_range_that_is_not_over_is_the_one_of_today():
    got = extract_timespan("from 12 to 1:30", "en", datetime(2026, 6, 1, 9, 30))
    assert got.span.start_datetime == datetime(2026, 6, 1, 12)
    assert got.span.end_datetime == datetime(2026, 6, 1, 13, 31)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 12 to 8 am", "00:00", "08:01"),
    ("en", "from 12 to 3 in the morning", "00:00", "03:01"),
    ("en", "from 12 to 3 at night", "00:00", "03:01"),
    ("en", "from midnight to 3", "00:00", "03:01"),
    ("en", "from 00:00 to 01:00", "00:00", "01:01"),
    ("es", "de 12 a 8 de la mañana", "00:00", "08:01"),
    ("de", "von 12 bis 6 uhr morgens", "00:00", "06:01"),
    ("nl", "van 12 uur 's nachts tot 3 uur", "00:00", "03:01"),
])
def test_a_range_from_midnight_says_so(lang, text, start, end, hour):
    assert _hours(text, lang, hour) == (start, end, 0)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 10 to 12", "10:00", "12:01"),
    ("en", "from 9 pm to 12", "21:00", "00:01"),
    ("en", "from 10 to 12 in the evening", "22:00", "00:01"),
    ("en", "from 12 to 1 pm", "12:00", "13:01"),
    ("en", "from 12:00 to 01:00", "12:00", "01:01"),
    ("de", "von 12 bis 14 uhr", "12:00", "14:01"),
])
def test_other_ranges_with_a_twelve_stay(lang, text, start, end, hour):
    assert _hours(text, lang, hour) == (start, end, 0)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 9 to 5 in the afternoon", "09:00", "17:01"),
    ("en", "from 8 to 5 in the evening", "08:00", "17:01"),
    ("es", "de 8 a 5 de la tarde", "08:00", "17:01"),
    ("en", "from 10 to 2 pm", "10:00", "14:01"),
    ("nl", "van 9 tot 5 uur 's middags", "09:00", "17:01"),
    ("nl", "van 10 tot 2 uur 's middags", "10:00", "14:01"),
    ("nl", "van 8 tot 12 uur 's middags", "08:00", "12:01"),
    ("nl", "van 9 tot 6 uur 's avonds", "09:00", "18:01"),
    ("fy", "fan 9 oant 5 oere middeis", "09:00", "17:01"),
    ("cs", "od 9 do 5 hodin odpoledne", "09:00", "17:01"),
    ("cs", "od 9 do 6 hodin večer", "09:00", "18:01"),
    ("ru", "с 9 до 6 часов вечера", "09:00", "18:01"),
    ("ru", "с 10 до 2 часов дня", "10:00", "14:01"),
    ("bg", "от 9 до 5 часа следобед", "09:00", "17:01"),
    ("fr", "de 9 à 5 heures de l'après-midi", "09:00", "17:01"),
    ("gl", "de 9 a 8 da noite", "09:00", "20:01"),
    ("ro", "de la 9 la 5 după-amiaza", "09:00", "17:01"),
])
def test_a_start_that_would_pass_the_end_stays_in_the_morning(
        lang, text, start, end, hour):
    assert _hours(text, lang, hour) == (start, end, 0)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "from 8 to 10 at night", "20:00", "22:01"),
    ("en", "from 10 to 2 at night", "22:00", "02:01"),
    ("nl", "van 8 tot 10 uur 's avonds", "20:00", "22:01"),
    ("cs", "od 8 do 10 hodin večer", "20:00", "22:01"),
    ("ru", "с 8 до 10 часов вечера", "20:00", "22:01"),
    ("gl", "de 8 a 10 da noite", "20:00", "22:01"),
])
def test_a_start_takes_the_half_of_the_end(lang, text, start, end, hour):
    assert _hours(text, lang, hour) == (start, end, 0)


@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("text,start,end", [
    ("from 8 to 10 in the evening", "20:00", "22:01"),
])
def test_the_part_of_the_day_is_of_the_end(text, start, end, hour):
    assert _hours(text, "en", hour) == (start, end, 0)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "lunch friday from 12 to 1", _friday(12), _friday(13, 1)),
    ("en", "lunch from 12 to 2 on friday", _friday(12), _friday(14, 1)),
    ("en", "lunch on june 5 from 12:30 to 1:30", _friday(12, 30),
     _friday(13, 31)),
    ("en", "from 12 to 1:30 on june 5", _friday(12), _friday(13, 31)),
    ("en", "from 12 on friday to 1:30", _friday(12), _friday(13, 31)),
    ("nl", "lunch vrijdag van 12 tot 1 uur", _friday(12), _friday(13, 1)),
    ("nl", "kantoor vrijdag van 9 tot 5 uur 's middags", _friday(9),
     _friday(17, 1)),
    ("de", "mittagessen am freitag von 12 bis 1 uhr", _friday(12),
     _friday(13, 1)),
    ("it", "pranzo venerdì dalle 12 alle 2", _friday(12), _friday(14, 1)),
])
def test_the_range_of_a_named_day(lang, text, start, end, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour, 30))
    assert (got.span.start_datetime, got.span.end_datetime) == (start, end)


@HOURS
@pytest.mark.parametrize("lang,text,start,end", [
    ("nl", "kantoor vrijdag van 9 tot 5 uur 's middags", _friday(9),
     _friday(17, 1)),
    ("en", "lunch friday from 12:30 to 1:30", _friday(12, 30), _friday(13, 31)),
])
def test_extract_timespans_reads_the_same_range(lang, text, start, end, hour):
    got = extract_timespans(text, lang, datetime(2026, 6, 1, hour, 30))
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] == [
        (start, end)]


@pytest.mark.parametrize("lang,text", [
    ("nl", "van 12 tot 2 kilo"), ("nl", "van 12 tot 14 kilo"),
    ("en", "sleep from 6 to 8 hours"), ("es", "dormir de 6 a 8 horas"),
    ("pt", "dormir de 6 a 8 horas"), ("en", "from 12 to 15 people"),
])
def test_a_range_of_a_length_or_a_count_is_no_time(lang, text):
    assert extract_timespan(text, lang, datetime(2026, 6, 1, 14, 30)) is None


def test_an_article_before_a_noun_is_no_hour():
    text = ("Els veïns del barri han organitzat un concert a la plaça a les nou "
            "del vespre")
    span = extract_timespan(text, "ca", datetime(2026, 6, 1, 14, 30)).span
    assert span.start_datetime == datetime(2026, 6, 1, 21)
    assert span.end_datetime == datetime(2026, 6, 1, 21, 1)


@pytest.mark.parametrize("lang,text", [
    ("el", "Η πρόβα κρατάει σήμερα το απόγευμα από τη μία έως τις τρεις"),
    ("hi", "बैठक आज दोपहर एक बजे से तीन बजे तक चलेगी"),
])
def test_a_range_from_one_keeps_its_start(lang, text):
    span = extract_timespan(text, lang, datetime(2026, 6, 1, 9, 30)).span
    assert span.start_datetime == datetime(2026, 6, 1, 13)
    assert span.end_datetime == datetime(2026, 6, 1, 15, 1)


@pytest.mark.parametrize("lang,text", [
    ("nl", "overleg vrijdag van 2 tot 4 uur 's middags"),
    ("fy", "freed fan 2 oant 4 oere middeis"),
])
def test_the_hours_of_an_event_are_no_length(lang, text):
    event = extract_event(text, lang, datetime(2026, 6, 1, 14, 30))
    assert event.duration is None
    assert (event.span.start_datetime, event.span.end_datetime) == (
        _friday(14), _friday(16, 1))


@HOURS
@pytest.mark.parametrize("lang,text,day,end,rest", [
    ("it", "venerdì notte dalle 12 alle 2", 5, 2, ""),
    ("it", "venerdì notte dalle 12 alle 3", 5, 3, ""),
    ("it", "festa venerdì notte dalle 12 alle 2", 5, 2, "festa"),
    ("it", "domani notte dalle 12 alle 2", 2, 2, ""),
    ("it", "stanotte dalle 12 alle 2", 2, 2, "stanotte"),
    ("da", "fredag nat fra 12 til 2", 5, 2, ""),
    ("sv", "fredag natt från 12 till 2", 5, 2, ""),
    ("nb", "fredag natt fra 12 til 2", 5, 2, ""),
    ("de", "morgen nacht von 12 bis 2 uhr", 2, 2, ""),
    ("de", "samstag nacht von 12 bis 2 uhr", 6, 2, ""),
    # the night of Friday goes on after midnight
    ("it", "venerdì sera dalle 12 alle 2", 6, 2, ""),
    ("en", "friday night from 12 to 2", 6, 2, ""),
    ("es", "el viernes por la noche de 12 a 2", 6, 2, ""),
])
def test_twelve_beside_a_night_is_midnight(lang, text, day, end, rest, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour, 30))
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        datetime(2026, 6, day), datetime(2026, 6, day, end, 1), rest)


@HOURS
@pytest.mark.parametrize("lang,text,end,rest", [
    ("nb", "fra 12 til 2 om natten", 2, "om"),
    ("nb", "fra 12 til 3 om natta", 3, "om"),
    ("de", "heute nacht von 12 bis 2 uhr", 2, ""),
    ("de", "heute nacht von 12 bis 3 uhr", 3, ""),
    ("es", "bar abierto de 12 a 2 de la madrugada", 2, "bar abierto"),
    ("es", "de 12 a 2 de la madrugada", 2, ""),
])
def test_twelve_and_a_word_for_the_night(lang, text, end, rest, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour, 30))
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        datetime(2026, 6, 1), datetime(2026, 6, 1, end, 1), rest)


@HOURS
@pytest.mark.parametrize("lang,text,end", [
    # an hour with "h" is on the 24-hour clock
    ("fr", "de 12h à 2h", "02:01"),
    ("fr", "de 12h à 2h du matin", "02:01"),
    ("pt", "das 12h às 2h", "02:01"),
    ("es", "de 12h a 2h", "02:01"),
    ("fr", "de midi à 2h", "14:01"),
])
def test_an_hour_with_h(lang, text, end, hour):
    assert _hours(text, lang, hour) == ("12:00", end, 0)


@pytest.mark.parametrize("lang,text", [
    ("fr", "ouvert de 12h à 2h du matin"),
    ("fr", "ouvert de 12 heures à 2 heures du matin"),
    ("pt", "aberto das 12h às 2h da manhã"),
])
def test_a_morning_word_is_not_dropped(lang, text):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9, 30))
    assert got is None or got.span.end_datetime.hour == 2


@pytest.mark.parametrize("lang,text,hour,day,start,end", [
    ("en", "from 12 to 3 at night", 1, 2, 0, 3),
    ("es", "de las 9 a las 5 de la tarde", 10, 3, 9, 17),
    ("nl", "van 8 tot 10 uur 's avonds", 20, 3, 20, 22),
    ("ru", "с 8 до 10 часов вечера", 20, 3, 20, 22),
    ("en", "from 8 to 10 in the evening", 20, 2, 20, 22),
])
def test_the_day_of_a_range_that_runs(lang, text, hour, day, start, end):
    # which day it is stays open in issue 2229; the rows pin the present answer
    got = extract_timespan(text, lang, datetime(2026, 6, 2, hour, 30))
    assert (got.span.start_datetime, got.span.end_datetime) == (
        datetime(2026, 6, day, start), datetime(2026, 6, day, end, 1))
