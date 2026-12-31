"""``extract_timespans`` reads a range of clocks on the day in front of it, also
when its end is a bare hour: "tomorrow a meeting from 8:30 to 10"."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_event, extract_timespan, extract_timespans

# a Wednesday
DAY = datetime(2026, 6, 3)
MINUTE = timedelta(minutes=1)
MORNING = (4, 8, 30), (4, 10, 0)
EVENING = (4, 20, 30), (4, 22, 0)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/"


def _spans(lang, text, hour):
    return [(m.span.start_datetime, m.span.end_datetime)
            for m in extract_timespans(text, lang, DAY.replace(hour=hour))]


def _clocks(start, end):
    return datetime(2026, 6, *start), datetime(2026, 6, *end) + MINUTE


def _day(day):
    return datetime(2026, 6, day), datetime(2026, 6, day + 1)


ONE_RANGE = [
    ("en", "tomorrow from 8:30 to 10", *MORNING),
    ("en", "tomorrow a meeting from 8:30 to 10", *MORNING),
    ("en", "tomorrow from 8:30 in the evening to 10", *EVENING),
    ("en", "tomorrow a meeting from 8:30 in the evening to 10", *EVENING),
    ("en", "tomorrow from 8 in the evening to 10", (4, 20, 0), (4, 22, 0)),
    ("en", "in two days a meeting from 8:30 in the evening to 10",
     (5, 20, 30), (5, 22, 0)),
    ("en", "on friday a meeting from 8:30 in the evening to 10",
     (5, 20, 30), (5, 22, 0)),
    ("de", "morgen von 8:30 bis 10", *MORNING),
    ("de", "morgen ein Treffen von 8:30 bis 10", *MORNING),
    ("de", "morgen ein Treffen von 8:30 abends bis 10", *EVENING),
    ("de", "in zwei Tagen ein Treffen von 7:30 abends bis 9",
     (5, 19, 30), (5, 21, 0)),
    ("sv", "imorgon från 8:30 till 10", *MORNING),
    ("sv", "imorgon ett möte från 8:30 till 10", *MORNING),
    ("sv", "imorgon ett möte från 8:30 på kvällen till 10", *EVENING),
    ("da", "i morgen fra 8:30 til 10", *MORNING),
    ("da", "i morgen et møde fra 8:30 om aftenen til 10", *EVENING),
    ("es", "mañana de 8:30 a 10", *MORNING),
    ("es", "mañana una reunión de 8:30 a 10", *MORNING),
    ("es", "mañana una reunión de 8:30 de la noche a 10", *EVENING),
    ("es", "en dos días una reunión de 7:30 de la tarde a 9",
     (5, 19, 30), (5, 21, 0)),
    ("pt", "amanhã uma reunião das 8:30 às 10", *MORNING),
    ("pt", "amanhã uma reunião das 8:30 da noite às 10", *EVENING),
    ("it", "domani dalle 8:30 alle 10", *MORNING),
    ("it", "domani una riunione dalle 8:30 di sera alle 10", *EVENING),
    ("pl", "jutro od 8:30 do 10", *MORNING),
    ("pl", "jutro spotkanie od 8:30 do 10", *MORNING),
    ("pl", "jutro spotkanie od 8:30 wieczorem do 10", *EVENING),
    ("pl", "za dwa dni spotkanie od 7:30 wieczorem do 9",
     (5, 19, 30), (5, 21, 0)),
    ("ru", "завтра с 8:30 до 10", *MORNING),
    ("ru", "завтра встреча с 8:30 до 10", *MORNING),
    ("ru", "завтра встреча с 8:30 вечера до 10", *EVENING),
    ("uk", "завтра зустріч з 8:30 до 10", *MORNING),
    ("uk", "завтра зустріч з 8:30 вечора до 10", *EVENING),
]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, start, end", ONE_RANGE)
def test_the_readers_agree_on_one_range(lang, text, start, end, hour):
    anchor = DAY.replace(hour=hour)
    expected = _clocks(start, end)
    assert _spans(lang, text, hour) == [expected]
    for found in (extract_timespan(text, lang, anchor),
                  extract_event(text, lang, anchor)):
        assert (found.span.start_datetime, found.span.end_datetime) == expected


def test_the_mention_holds_the_day_and_the_range():
    text = "ok, tomorrow a meeting from 8:30 to 10 in the big room"
    mention, = extract_timespans(text, "en", DAY.replace(hour=9))
    assert mention.text == "tomorrow a meeting from 8:30 to 10"
    assert text[slice(*mention.char_span)] == mention.text


@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("lang, text, expected", [
    # each range has its own day
    ("en", "tomorrow a meeting from 8:30 in the evening to 10 and friday a "
     "party from 9:30 in the evening to 11",
     [_clocks(*EVENING), _clocks((5, 21, 30), (5, 23, 0))]),
    ("de", "morgen ein Treffen von 8:30 abends bis 10 und am Freitag von 9 "
     "bis 11", [_clocks(*EVENING), _clocks((5, 9, 0), (5, 11, 0))]),
    ("pl", "jutro spotkanie od 8:30 wieczorem do 10 i w piątek od 9 do 11",
     [_clocks(*EVENING), _clocks((5, 9, 0), (5, 11, 0))]),
    # the nearest day owns the range
    ("en", "tomorrow I am off, friday a meeting from 8:30 to 10",
     [_day(4), _clocks((5, 8, 30), (5, 10, 0))]),
    ("ru", "завтра врач, а встреча в пятницу с 8:30 вечера до 10",
     [_day(4), _clocks((5, 20, 30), (5, 22, 0))]),
    ("en", "tomorrow is a holiday, today a meeting from 11:30 in the evening "
     "to 12", [_day(4), _clocks((3, 23, 30), (4, 0, 0))]),
    # the day is in another part of the sentence
    ("en", "dentist tomorrow, and a call from 8:30 in the evening to 10",
     [_day(4), None]),
    ("en", "dentist tomorrow, and a call from 8 to 10 pm", [_day(4), None]),
    ("en", "since monday a course from 8:30 in the evening to 10",
     [_day(8), None]),
    ("pl", "jutro o 9 dentysta i spotkanie od 8:30 wieczorem do 10",
     [_clocks((4, 9, 0), (4, 9, 0)), None]),
])
def test_two_mentions(lang, text, expected, hour):
    today = _clocks((3, 20, 30), (3, 22, 0)) if "8:30" in text \
        else _clocks((3, 20, 0), (3, 22, 0))
    assert _spans(lang, text, hour) == [e or today for e in expected]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, expected", [
    ("en", "on friday from 9:30 to 11, on saturday from 10:30 to 12",
     [((5, 9, 30), (5, 11, 0)), ((6, 10, 30), (6, 12, 0))]),
    ("de", "morgen ein Treffen von 8:30 bis 10 und Freitag von 9:30 bis 11",
     [MORNING, ((5, 9, 30), (5, 11, 0))]),
    ("es", "mañana una reunión de 8:30 a 10 y el viernes de 9:30 a 11",
     [MORNING, ((5, 9, 30), (5, 11, 0))]),
    ("pl", "jutro spotkanie od 8:30 do 10 i w piątek od 9:30 do 11",
     [MORNING, ((5, 9, 30), (5, 11, 0))]),
    # words between the second day and its range
    ("es", "mañana una reunión de 8:30 a 10 y el viernes una cena de 9:30 a "
     "11", [MORNING, ((5, 9, 30), (5, 11, 0))]),
    ("de", "morgen ein Treffen von 8:30 bis 10 und Freitag ein Essen von "
     "9:30 bis 11", [MORNING, ((5, 9, 30), (5, 11, 0))]),
    ("pt", "amanhã uma reunião das 8:30 às 10 e na sexta-feira das 9:30 às 11",
     [MORNING, ((5, 9, 30), (5, 11, 0))]),
    ("en", "monday from 9:30 to 11, tuesday from 10:30 to 12, friday from "
     "8:30 to 10", [((8, 9, 30), (8, 11, 0)), ((9, 10, 30), (9, 12, 0)),
                    ((5, 8, 30), (5, 10, 0))]),
    ("de", "Montag von 9:30 bis 11, Dienstag von 10:30 bis 12, Freitag von "
     "8:30 bis 10", [((8, 9, 30), (8, 11, 0)), ((9, 10, 30), (9, 12, 0)),
                     ((5, 8, 30), (5, 10, 0))]),
    ("ru", "в понедельник с 9:30 до 11, во вторник с 10:30 до 12, в пятницу "
     "с 8:30 до 10", [((8, 9, 30), (8, 11, 0)), ((9, 10, 30), (9, 12, 0)),
                      ((5, 8, 30), (5, 10, 0))]),
])
def test_each_range_keeps_its_own_day(lang, text, expected, hour):
    assert _spans(lang, text, hour) == [_clocks(*e) for e in expected]


@pytest.mark.parametrize("hour", [7, 9])
@pytest.mark.parametrize("lang, text, day, last", [
    ("en", "a meeting from 8:30 to 10 tomorrow, on friday a call", 4, 5),
    ("en", "from 8:30 to 10 tomorrow, on friday off", 4, 5),
    ("en", "the shop is open from 8:30 to 10 today, on sunday it is closed",
     3, 7),
    ("de", "ein Treffen von 8:30 bis 10 morgen, am Freitag ein Anruf", 4, 5),
    ("fr", "une réunion de 8h30 à 10h demain, vendredi un appel", 4, 5),
    ("es", "una reunión de 8:30 a 10 el jueves, el viernes una llamada",
     4, 5),
    ("pt", "uma reunião das 8:30 às 10 amanhã, na sexta-feira uma chamada",
     4, 5),
    ("nl", "een vergadering van 8:30 tot 10 morgen, op vrijdag een "
     "telefoontje", 4, 5),
])
def test_the_day_directly_behind_the_range(lang, text, day, last, hour):
    assert _spans(lang, text, hour) == [
        _clocks((day, 8, 30), (day, 10, 0)), _day(last)]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, start, end", [
    ("fr", "demain on se voit le soir de 20h à 22h", (4, 20, 0), (4, 22, 0)),
    ("fr", "demain on se voit le soir de 20h30 à 22h", *EVENING),
    ("fr", "vendredi le magasin est ouvert le matin de 8h30 à 10h",
     (5, 8, 30), (5, 10, 0)),
    ("pt", "amanhã encontramo-nos à noite das 20:30 às 22:00", *EVENING),
    ("pt", "amanhã a loja está aberta de manhã das 8:30 às 10:00", *MORNING),
    ("de", "morgen treffen wir uns am Abend von 20:30 bis 22:00", *EVENING),
    ("de", "am Freitag ist der Laden am Vormittag von 8:30 bis 10:00 offen",
     (5, 8, 30), (5, 10, 0)),
    ("es", "mañana nos vemos por la noche de 20:30 a 22:00", *EVENING),
    ("es", "el viernes la tienda abre por la mañana de 8:30 a 10:00",
     (5, 8, 30), (5, 10, 0)),
])
def test_a_part_of_the_day_behind_other_words(lang, text, start, end, hour):
    assert _spans(lang, text, hour) == [_clocks(start, end)]


@pytest.mark.parametrize("hour", [9, 14, 22])
def test_the_word_before_the_second_day_goes_with_it(hour):
    text = ("on monday a meeting with the team from 8:30 to 10. on tuesday a "
            "course from 9:30 to 11")
    assert _spans("en", text, hour) == [
        _clocks((8, 8, 30), (8, 10, 0)), _clocks((9, 9, 30), (9, 11, 0))]


def test_a_range_with_its_day_behind_an_earlier_clock():
    text = "breakfast at 8, a meeting from 9:30 to 11 tomorrow, on friday a call"
    assert _spans("en", text, 7) == [
        _clocks((3, 8, 0), (3, 8, 0)), _clocks((4, 9, 30), (4, 11, 0)), _day(5)]


NEXT_WEEK = datetime(2026, 6, 8), datetime(2026, 6, 15)
WEEKEND = datetime(2026, 6, 6), datetime(2026, 6, 8)
JULY = datetime(2026, 7, 1), datetime(2026, 8, 1)
NEXT_YEAR = datetime(2027, 1, 1), datetime(2028, 1, 1)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang, text, period", [
    ("en", "next week a course from 8:30 to 10", NEXT_WEEK),
    ("en", "next week a course from 8 in the evening to 10", NEXT_WEEK),
    ("en", "this weekend a market from 8:30 to 2", WEEKEND),
    ("en", "in july a course from 8:30 to 10", JULY),
    ("en", "next year the school runs from 8:30 to 3", NEXT_YEAR),
    ("it", "la prossima settimana un corso dalle 8:30 alle 10", NEXT_WEEK),
    ("it", "a luglio un corso dalle 8:30 alle 10", JULY),
    ("pl", "w przyszłym tygodniu kurs od 8:30 do 10", NEXT_WEEK),
    ("pl", "w lipcu kurs od 8:30 do 10", JULY),
    ("ru", "на следующей неделе курс с 8:30 до 10", NEXT_WEEK),
    ("ru", "в июле курс с 8:30 до 10", JULY),
    ("uk", "наступного тижня курс з 8:30 до 10", NEXT_WEEK),
    ("cs", "příští týden kurz od 8:30 do 10", NEXT_WEEK),
])
def test_a_longer_period_in_front_stays(lang, text, period, hour):
    spans = _spans(lang, text, hour)
    assert spans[0] == period
    assert len(spans) == 2


@pytest.mark.parametrize("text", [
    "not tomorrow, a meeting from 8:30 in the evening to 10"])
def test_an_excluded_day_leaves_the_range(text):
    assert _spans("en", text, 9) == [_clocks((3, 20, 30), (3, 22, 0))]


def test_numbers_with_no_clock_leave_the_day():
    assert _spans("en", "tomorrow scores from 3 to 1", 9) == [_day(4)]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2506")
@pytest.mark.parametrize("lang, text", [
    # a bare hour is no clock, so nothing says that the range is one
    ("en", "tomorrow a meeting from 8 to 10"),
    ("sv", "imorgon ett möte från 8 till 10"),
    ("da", "i morgen et møde fra 8 til 10"),
])
def test_two_bare_hours_behind_other_words(lang, text):
    assert _spans(lang, text, 9) == [_clocks((4, 8, 0), (4, 10, 0))]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2506")
@pytest.mark.parametrize("lang, text", [
    # a half hour in words is no clock for the join
    ("en", "tomorrow a meeting from half past 8 to 10"),
    ("de", "morgen ein Treffen von halb neun bis 10"),
    ("sv", "imorgon ett möte från halv nio till 10"),
])
def test_a_half_hour_in_words(lang, text):
    assert _spans(lang, text, 9) == [_clocks(*MORNING)]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2495")
def test_a_range_before_a_later_day_with_no_clock():
    # Friday takes the range
    text = "tomorrow a meeting from 8:30 to 10, on friday a call"
    assert _spans("en", text, 9) == [_clocks(*MORNING), _day(5)]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2506")
@pytest.mark.parametrize("lang, text", [
    # the end is a bare hour
    ("en", "tomorrow we meet in the evening from 8:30 to 10"),
    ("de", "morgen treffen wir uns am Abend von 8:30 bis 10"),
    ("es", "mañana nos vemos por la noche de 8:30 a 10"),
])
def test_a_part_of_the_day_and_a_bare_end(lang, text):
    assert _spans(lang, text, 9) == [_clocks(*EVENING)]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ISSUE + "2506")
def test_a_second_day_with_words_in_portuguese():
    # Friday takes the first range
    text = ("amanhã uma reunião das 8:30 às 10 e na sexta-feira um jantar das "
            "9:30 às 11")
    assert _spans("pt", text, 9) == [
        _clocks(*MORNING), _clocks((5, 9, 30), (5, 11, 0))]
