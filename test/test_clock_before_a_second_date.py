"""A clock keeps its date when a second date or clock follows ("concert at 9pm
on june 5 and june 6").

Expected values are counted by hand from Monday 1 June 2026.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 1)
#: a word that the clock takes for its own, or a length behind a second date
OPEN = pytest.mark.xfail(strict=True, reason="#2147")


def _wrong(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=issue)


def _june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def _is_clock(got, start):
    assert got is not None
    assert (got.span.start_datetime, got.span.end_datetime) == (
        start, start + timedelta(minutes=1))


def _is_day(got, day):
    assert (got.span.start_datetime, got.span.end_datetime) == (
        _june(day), _june(day + 1))


@pytest.mark.parametrize("lang,text,left_over", [
    ("en", "concert at 9pm on june 5 and june 6", "june 6"),
    ("en", "concert on june 5 at 9pm and june 6", "june 6"),
    ("en", "concert at 9pm on friday june 5 and june 6", "june 6"),
    ("en", "concert on june 5 at 9pm and june 6 at 10pm", "june 6 at 10pm"),
    ("en", "concert at 9pm on june 5 and at 10pm on june 6", "at 10pm on june 6"),
    ("en", "at 9 in the evening on june 5 and june 6", "june 6"),
    ("de", "konzert um 21 uhr am 5. juni und am 6. juni", "am 6. juni"),
    ("de", "konzert am 5. juni um 21 uhr und am 6. juni", "am 6. juni"),
    ("fr", "concert le 5 juin à 21h et le 6 juin", "le 6 juin"),
    ("es", "concierto a las 21 el 5 de junio y el 6 de junio", "el 6 de junio"),
    ("es", "concierto el 5 de junio a las 21 y el 6 de junio", "el 6 de junio"),
    ("it", "concerto alle 21 il 5 giugno e il 6 giugno", "il 6 giugno"),
    ("it", "concerto il 5 giugno alle 21 e il 6 giugno", "il 6 giugno"),
    ("pt", "concerto às 21h de 5 de junho e 6 de junho", "6 de junho"),
    ("pt", "concerto no dia 5 de junho às 21h e no dia 6 de junho",
     "no dia 6 de junho"),
    ("gl", "concerto ás 21 o 5 de xuño e o 6 de xuño", "o 6 de xuño"),
    ("ca", "concert el 5 de juny a les 21 i el 6 de juny", "el 6 de juny"),
    ("nl", "concert om 21 uur op 5 juni en op 6 juni", "op 6 juni"),
    ("sv", "konsert klockan 21 den 5 juni och den 6 juni", "den 6 juni"),
    ("da", "koncert klokken 21 den 5. juni og den 6. juni", "den 6. juni"),
    ("pl", "koncert o 21:00 5 czerwca i 6 czerwca", "6 czerwca"),
    ("cs", "koncert ve 21:00 5. června a 6. června", "6. června"),
    ("ru", "концерт в 21:00 5 июня и 6 июня", "6 июня"),
    ("uk", "концерт о 21:00 5 червня і 6 червня", "6 червня"),
    ("tr", "5 haziran saat 21:00 ve 6 haziran konser", "6 haziran"),
    ("hu", "koncert június 5-én 21:00-kor és június 6-án", "június 6-án"),
    ("el", "συναυλία στις 21:00 στις 5 ιουνίου και στις 6 ιουνίου",
     "στις 6 ιουνίου"),
    ("eu", "kontzertua ekainaren 5ean 21:00etan eta ekainaren 6an",
     "ekainaren 6an"),
    ("fi", "konsertti 5. kesäkuuta kello 21 ja 6. kesäkuuta", "6. kesäkuuta"),
])
def test_the_first_date_keeps_its_clock(lang, text, left_over):
    got = extract_timespan(text, lang, ANCHOR)
    _is_clock(got, _june(5, 21))
    assert left_over in got.remainder


@pytest.mark.parametrize("lang,text,start", [
    ("en", "wake me at 7 tomorrow and at 8 on saturday", _june(2, 7)),
    ("en", "wake me tomorrow at 7 and saturday at 8", _june(2, 7)),
    ("en", "remind me at 9am tomorrow that marie arrives on friday", _june(2, 9)),
    ("en", "remind me on friday june 5 at 9am about the trip on june 12", _june(5, 9)),
    ("en", "tomorrow evening at 9 and friday morning", _june(2, 21)),
    ("en", "tomorrow at 9 or friday", _june(2, 9)),
    ("en", "train at 9am on june 5, return on june 7", _june(5, 9)),
    ("en", "train at 8 on june 5 and return at 18:00 on june 7", _june(5, 8)),
    ("en", "departure june 5 at 9:40, arrival june 6 at 7:15", _june(5, 9, 40)),
    ("es", "vuelo el 5 de junio a las 9:40 y regreso el 7 de junio a las 18:00",
     _june(5, 9, 40)),
    ("en", "monday at 9, tuesday at 10", _june(1, 9)),
    ("de", "erinnere mich morgen um 9 uhr dass marie am freitag kommt", _june(2, 9)),
    ("de", "heute um 9 uhr und morgen um 10 uhr", _june(1, 9)),
    ("fr", "concert à 21h demain et vendredi", _june(2, 21)),
    ("es", "mañana a las 9 de la mañana y el viernes", _june(2, 9)),
    pytest.param("it", "domani alle 9 e venerdì alle 10", _june(2, 9),
                 marks=OPEN),
    ("nl", "morgen om 9 uur en vrijdag om 10 uur", _june(2, 9)),
    ("sv", "imorgon klockan 9 och fredag klockan 10", _june(2, 9)),
    ("pl", "jutro o 9 i w piątek o 10", _june(2, 9)),
    ("ru", "завтра в 9 и в пятницу в 10", _june(2, 9)),
])
def test_a_named_day_keeps_its_clock(lang, text, start):
    _is_clock(extract_timespan(text, lang, ANCHOR), start)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start", [
    ("en", "train at 8 on june 5 and return at 18:00 on june 7", _june(5, 8)),
    ("en", "at 9 on friday or saturday at 10", _june(5, 9)),
    ("en", "friday at 9, saturday at 10 and sunday at 11", _june(5, 9)),
    ("en", "friday at 9 and at 11 and saturday at 10", _june(5, 9)),
    ("de", "abfahrt am 5. juni um 9:40, ankunft am 6. juni um 7:15",
     _june(5, 9, 40)),
    ("fr", "à 9h vendredi à 10h samedi", _june(5, 9)),
    ("es", "a las 9 el viernes y a las 10 el sábado", _june(5, 9)),
])
def test_the_first_of_many_clocks_keeps_its_day(lang, text, start, hour):
    # a bare clock that has passed is tomorrow
    _is_clock(extract_timespan(text, lang, _june(2, hour, 30)), start)


@pytest.mark.parametrize("text,start,end", [
    ("from 9 on friday to 5 on sunday", _june(5, 9), _june(7, 17, 1)),
    ("friday at 9 until sunday at 17:00", _june(5, 9), _june(7, 17, 1)),
    ("between friday at 9 and sunday at 17:00", _june(5, 9), _june(7, 17, 1)),
])
def test_a_range_with_a_day_at_each_end_stays_a_range(text, start, end):
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime) == (start, end)


def test_the_day_of_the_second_date_is_no_minute():
    got = extract_timespan("domani alle 9 e l'8 giugno", "it", ANCHOR).span
    assert (got.start_datetime, got.end_datetime) == (
        _june(2, 9), _june(2, 9) + timedelta(minutes=1))


@pytest.mark.parametrize("text,start,left_over", [
    ("today at 5 tomorrow", _june(1, 5), "tomorrow"),
    ("june 5 at 9pm june 6", _june(5, 21), "june 6"),
    ("good friday at 9am tomorrow", datetime(2027, 3, 26, 9), "tomorrow"),
])
def test_a_clock_between_two_dates_joins_the_first(text, start, left_over):
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        start, start + timedelta(minutes=1), left_over)


@pytest.mark.parametrize("anchor", [datetime(2026, 6, 1),
                                    datetime(2026, 6, 3, 13, 4)])
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "next month on friday at 9 and saturday",
     datetime(2026, 7, 1), datetime(2026, 8, 1)),
    ("en", "on friday in june at 9 and saturday", _june(1), datetime(2026, 7, 1)),
    ("en", "in june on friday at 9 and saturday", _june(1), datetime(2026, 7, 1)),
    ("de", "im juni am freitag um 9 uhr und samstag",
     _june(1), datetime(2026, 7, 1)),
    ("fr", "en juin vendredi à 9h et samedi", _june(1), datetime(2026, 7, 1)),
    ("es", "en junio el viernes a las 9 y el sábado",
     _june(1), datetime(2026, 7, 1)),
    pytest.param("en", "2026 at 9 and 2027", datetime(2026, 1, 1), datetime(2027, 1, 1),
                 marks=_wrong("https://github.com/TigreGotico/chronologia/issues/2672")),
])
def test_a_clock_joins_no_month_and_no_year(lang, text, start, end, anchor):
    span = extract_timespan(text, lang, anchor).span
    assert (span.start_datetime, span.end_datetime) == (start, end)


@pytest.mark.parametrize("anchor,start", [
    (datetime(2026, 6, 1), datetime(2026, 6, 1, 9)),
    (datetime(2026, 6, 3, 13, 4), datetime(2026, 6, 3, 21)),
])
def test_a_clock_with_a_month_is_its_first_one_ahead(anchor, start):
    assert extract_timespan("june at 9 and july", "en", anchor
                            ).span.start_datetime == start


@pytest.mark.parametrize("lang,text", [
    ("en", "friday next week at 9 and saturday"),
    ("en", "friday at 9 next week and june 20"),
    ("de", "nächste woche am freitag um 9 uhr und samstag"),
    ("fr", "la semaine prochaine vendredi à 9h et samedi"),
    ("en", "next week on friday at 9 and saturday"),
    ("sv", "nästa vecka på fredag klockan 9 och lördag"),
    ("pl", "w przyszłym tygodniu w piątek o 9 i w sobotę"),
    ("ru", "на следующей неделе в пятницу в 9 и в субботу"),
])
def test_a_weekday_of_next_week_is_one_day(lang, text):
    span = extract_timespan(text, lang, ANCHOR).span
    assert span.start_datetime == _june(12, 9)


def test_a_year_belongs_to_its_date():
    _is_clock(extract_timespan("at 9pm on june 5, 2027 and june 6, 2028", "en", ANCHOR),
              datetime(2027, 6, 5, 21))


def test_the_length_behind_the_date_ends_the_event():
    got = extract_timespan("at 9pm on june 5 for two hours and june 6", "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime) == (
        _june(5, 21), _june(5, 23))


@pytest.mark.parametrize("lang,text", [
    ("en", "meeting monday and tuesday at 9am"),
    ("de", "am montag und dienstag um 9 uhr"),
    ("fr", "lundi et mardi à 9h"),
    ("es", "el lunes y el martes a las 9"),
    ("pt", "segunda e terça às 9"),
    ("it", "lunedì e martedì alle 9"),
])
def test_a_clock_behind_two_days_leaves_the_first_day_whole(lang, text):
    _is_day(extract_timespan(text, lang, ANCHOR), 1)


@pytest.mark.parametrize("text", [
    "june 5 9 people and june 6",
    "june 5 at 9 people come and june 6",
    "see you on june 5. at 9pm we sleep. june 6 is free",
    "we leave on june 5, at 9 on june 7 we come back",
])
def test_a_number_or_a_clock_of_another_clause_is_no_clock_of_the_date(text):
    _is_day(extract_timespan(text, "en", ANCHOR), 5)


@pytest.mark.parametrize("text", [
    "call me at 9. on june 5 we leave and on june 7 we come back",
    "call me at 9, on june 5 we leave and on june 7 we come back",
])
def test_a_clock_does_not_take_the_date_of_the_next_clause(text):
    _is_clock(extract_timespan(text, "en", ANCHOR), _june(1, 9))


@pytest.mark.parametrize("text", [
    "june 5 at 9pm to june 6 at 2am",
    "from june 5 at 9pm to june 6 at 2am",
])
def test_a_range_of_two_dated_clocks_stays_a_range(text):
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime) == (
        _june(5, 21), _june(6, 2, 1))


@pytest.mark.parametrize("lang,text", [
    ("en", "not at 7 but at 8 tomorrow"),
    ("de", "nicht um 7 sondern um 8 uhr morgen"),
    ("fr", "pas à 7h mais à 8h demain"),
])
def test_a_refused_clock_is_not_read(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("en", "tomorrow at 7, no, at 8", _june(2, 8), _june(2, 8, 1),
                 marks=_wrong("https://github.com/TigreGotico/chronologia/issues/2669")),
    ("en", "we stay until friday, dinner at 8 tomorrow", _june(5), _june(6)),
    ("en", "friday from 9:00 to 17:00 and saturday from 10:00 to 13:00",
     _june(5, 9), _june(5, 17, 1)),
    ("ca", "divendres de les 9 a les 18 i dissabte de les 10 a les 13",
     _june(5, 9), _june(5, 18, 1)),
    ("es", "mañana de 14:00 a 16:00 viernes de 9 a 11",
     _june(2, 14), _june(2, 16, 1)),
])
def test_two_clocks_of_one_day_or_a_range_word_leave_the_reading(lang, text, start, end):
    got = extract_timespan(text, lang, ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime) == (start, end)


def test_each_reading_keeps_its_clock():
    got = extract_timespans("concert at 9pm on june 5 and june 6", "en", ANCHOR)
    assert [(r.span.start_datetime, r.span.end_datetime) for r in got] == [
        (_june(5, 21), _june(5, 21, 1)), (_june(6), _june(7))]


def test_the_later_date_stays_in_the_summary_of_an_event():
    got = extract_event("concert at 9pm on june 5 and june 6", "en", ANCHOR)
    assert got.span.start_datetime == _june(5, 21)
    assert "june 6" in got.summary


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,first,one,second,two", [
    ("en", "friday at 9", "for an hour", "and saturday at 10", "for two hours"),
    ("de", "am freitag um 9 uhr", "für eine stunde", "und am samstag um 10 uhr",
     "für zwei stunden"),
    ("es", "el viernes a las 9", "durante una hora", "y el sábado a las 10",
     "durante dos horas"),
    ("fr", "vendredi à 9h", "pendant une heure", "et samedi à 10h",
     "pendant deux heures"),
    ("pt", "sexta às 9", "durante uma hora", "e sábado às 10",
     "durante duas horas"),
    ("nl", "vrijdag om 9 uur", "gedurende een uur", "en zaterdag om 10 uur",
     "gedurende twee uur"),
])
def test_a_length_belongs_to_the_date_before_it(lang, first, one, second, two, hour):
    def read(*parts):
        got = extract_timespan(" ".join(parts), lang, _june(2, hour))
        assert got.span.start_datetime == _june(5, 9)
        return got.span.end_datetime, got.remainder

    assert read(first, one, second, two) == (_june(5, 10), f"{second} {two}")
    assert read(first, second, two) == (_june(5, 9, 1), f"{second} {two}")
    assert read(first, one, second) == (_june(5, 10), second)
    assert read(first, two) == (_june(5, 11), "")


@pytest.mark.parametrize("text,end,rest", [
    ("june 5 at 9 for 45 minutes and june 6 at 10 for 30 minutes",
     _june(5, 9, 45), "and june 6 at 10 for 30 minutes"),
    ("friday at 9 for an hour and saturday evening at 8 for two hours",
     _june(5, 10), "and saturday evening at 8 for two hours"),
    ("friday at 9 for 2 hours until 11", _june(5, 11), "until 11"),
    ("yoga friday at 9 for an hour and saturday at 10 for two hours at the gym",
     _june(5, 10), "yoga and saturday at 10 for two hours at the gym"),
])
def test_the_text_of_a_length_ends_at_the_next_date_with_a_clock(text, end, rest):
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        _june(5, 9), end, rest)


@pytest.mark.parametrize("lang,text,rest", [
    # a topic with a date
    ("en", "yoga tomorrow at 9 with the friday team for 2 hours",
     "yoga with the friday team"),
    ("en", "yoga tomorrow at 9 with april and june for 2 hours",
     "yoga with april and june"),
    ("es", "reunión mañana a las 9 sobre la fiesta de navidad durante dos horas",
     "reunión sobre la fiesta de navidad"),
    ("es", "reunión mañana a las 9 con el equipo del viernes durante dos horas",
     "reunión con el equipo del viernes"),
    ("fr", "réunion demain à 9h sur la fête de noël pendant deux heures",
     "réunion sur la fête de noël"),
    ("pt", "reunião amanhã às 9 sobre a festa de natal durante duas horas",
     "reunião sobre a festa de natal"),
    ("de", "treffen morgen um 9 uhr mit dem team vom freitag für zwei stunden",
     "treffen mit dem team vom freitag"),
    # a restated day
    ("en", "yoga tomorrow at 9, tuesday, for 2 hours", "yoga"),
    ("es", "yoga mañana a las 9, martes, durante dos horas", "yoga"),
    ("fr", "yoga demain à 9h, mardi, pendant deux heures", "yoga"),
    ("pt", "yoga amanhã às 9, terça, durante duas horas", "yoga"),
    ("de", "yoga morgen um 9 uhr, dienstag, für zwei stunden", "yoga"),
    # another day
    ("en", "yoga tomorrow at 9 instead of saturday for 2 hours",
     "yoga instead of saturday"),
    ("es", "yoga mañana a las 9 en lugar del viernes durante dos horas",
     "yoga en lugar del viernes"),
    ("de", "yoga morgen um 9 uhr statt freitag für zwei stunden",
     "yoga statt freitag"),
])
def test_a_date_without_a_clock_keeps_the_length(lang, text, rest):
    got = extract_timespan(text, lang, ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        _june(2, 9), _june(2, 11), rest)


@pytest.mark.parametrize("text,end", [
    pytest.param("friday at 9 and saturday for two hours", _june(5, 9, 1), marks=OPEN),
    pytest.param("friday at 9 for an hour and next week for two hours", _june(5, 10),
                 marks=OPEN),
    pytest.param("friday at 9 for an hour and in 5 days at 10 for two hours", _june(5, 10),
                 marks=OPEN),
])
def test_a_length_behind_a_date_without_a_clock(text, end):
    got = extract_timespan(text, "en", ANCHOR)
    assert (got.span.start_datetime, got.span.end_datetime) == (_june(5, 9), end)
