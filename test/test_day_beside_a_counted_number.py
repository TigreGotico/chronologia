"""A weekday or a named day keeps its date beside "<number> of <things>".

Arabic "please" (من فضلك) opens with the word for "of", so it has the shape of
a counted group behind an hour.  Each date is counted by hand from Monday
1 June 2026: Friday is 5 June, tomorrow is 2 June.
"""
from datetime import date, datetime

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

ANCHORS = [datetime(2026, 6, 1, hour) for hour in (9, 14, 22)]
FRIDAY, TOMORROW = date(2026, 6, 5), date(2026, 6, 2)

KEPT = [
    ("ar", "الجمعة بعد 5 من فضلك", FRIDAY, "بعد 5 من فضلك"),
    ("ar", "يوم الجمعة بعد الخامسة من فضلك", FRIDAY, "بعد الخامسة من فضلك"),
    ("ar", "ذكرني يوم الجمعة بعد 5 من فضلك", FRIDAY, "ذكرني بعد 5 من فضلك"),
    ("ar", "من فضلك الجمعة بعد 5", FRIDAY, "من فضلك بعد 5"),
    ("ar", "يوم الجمعة بعد 5 لو سمحت", FRIDAY, "بعد 5 لو سمحت"),
    ("ar", "اجتماع الجمعة بعد 3 من الموظفين", FRIDAY, "اجتماع بعد 3 من الموظفين"),
    ("ar", "غدا 5 من الموظفين", TOMORROW, "5 من الموظفين"),
    ("en", "friday after 5 of the guests leave", FRIDAY, "after 5 of the guests leave"),
    ("en", "call me friday when 3 of them are ready", FRIDAY,
     "call me when 3 of them are ready"),
    ("en", "tomorrow 5 of us will come", TOMORROW, "5 of us will come"),
    ("en", "two of us meet tomorrow", TOMORROW, "two of us meet"),
    ("en", "5 of us meet tomorrow", TOMORROW, "5 of us meet"),
    ("en", "tomorrow two of us meet", TOMORROW, "two of us meet"),
    ("de", "morgen kommen 5 von uns", TOMORROW, "kommen 5 von uns"),
    ("es", "el viernes 5 de los empleados vienen", FRIDAY, "5 de los empleados vienen"),
    ("es", "mañana vienen 3 de mis amigos", TOMORROW, "vienen 3 de mis amigos"),
    ("pt", "amanhã chegam 5 dos convidados", TOMORROW, "chegam 5 dos convidados"),
    ("fr", "demain 5 des invités arrivent", TOMORROW, "5 des invités arrivent"),
    ("it", "venerdì vengono 3 di loro", FRIDAY, "vengono 3 di loro"),
    ("ca", "divendres vénen 3 dels meus amics", FRIDAY, "vénen 3 dels meus amics"),
    ("de", "freitag kommen 5 von uns", FRIDAY, "kommen 5 von uns"),
    ("nl", "vrijdag komen 3 van ons", FRIDAY, "komen 3 van ons"),
    ("sv", "på fredag kommer 3 av oss", FRIDAY, "kommer 3 av oss"),
]


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text, day, rest", KEPT)
def test_the_day_is_read(lang, text, day, rest, anchor):
    start = datetime(day.year, day.month, day.day)
    end = datetime(day.year, day.month, day.day + 1)
    span, remainder = extract_timespan(text, lang, anchor)
    assert (span.start_datetime, span.end_datetime, remainder) == (start, end, rest)
    event = extract_event(text, lang, anchor)
    assert (event.span.start_datetime, event.span.end_datetime) == (start, end)
    first, = extract_timespans(text, lang, anchor)
    assert (first.span.start_datetime, first.span.end_datetime) == (start, end)


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text", [
    ("ar", "الجمعة 32 من يونيو"),
    ("ar", "الجمعة 32 من الشهر"),
    ("en", "friday the 32nd of june"),
    ("en", "friday the 32nd of the month"),
    ("en", "friday the 32nd of next month"),
    ("en", "friday the 32nd of the year"),
    ("en", "tomorrow, the 30th of february"),
    ("es", "el viernes 32 de junio"),
    ("es", "el viernes 32 del mes"),
    ("pt", "sexta 32 do mês"),
    ("fr", "vendredi 32 du mois"),
    ("de", "freitag der 32. des monats"),
    # an ordinal is a date, also when its month is misspelt
    ("en", "friday the 12th of septemer"),
    ("en", "friday the 32nd of the quarter"),
    ("nl", "vrijdag de 12e van septemer"),
])
def test_a_day_the_calendar_rejects_gives_nothing(lang, text, anchor):
    assert extract_timespan(text, lang, anchor) is None
    assert extract_event(text, lang, anchor) is None


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H}h")
@pytest.mark.parametrize("lang, text", [
    ("fa", "کارگاه نقاشی امروز بعدازظهر از ساعت سه تا شش در کتابخانه برگزار می‌شود."),
    ("sk", "Workshop sa koná dnes popoludní od tretej do piatej v malej dielni."),
    ("mt", "Il-laqgħa ffissajniha għal illum fi kwart għat-tmienja ta' filgħodu."),
])
def test_a_lost_hour_gives_no_whole_day(lang, text, anchor):
    """Until the hours are read, an empty answer is better than all of today."""
    assert extract_timespan(text, lang, anchor) is None


def test_a_counted_day_takes_no_unit_for_a_date():
    got = extract_timespan("in 2 days 3 of the hours are free", "en", ANCHORS[0])
    assert got.span.start_datetime.date() == date(2026, 6, 3)
