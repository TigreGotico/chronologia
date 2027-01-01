"""``extract_timespans`` gives one mention for a day and the clock that closes
its clause, as ``extract_timespan`` does: "tomorrow I have a meeting at 6 pm".

Said on Tuesday 27 June 2017.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)
MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)


def mentions(text, lang, hour):
    return [(m.span.start_datetime, m.span.end_datetime) for m in
            extract_timespans(text, lang, datetime(2017, 6, 27, hour, 4))]


def clock(month, day, hour):
    start = datetime(2017, month, day, hour)
    return start, start + MINUTE


def whole(month, day):
    start = datetime(2017, month, day)
    return start, start + DAY


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang, text, value", [
    ("en", "tomorrow i have a meeting at 6 pm", (6, 28, 18)),
    ("en", "tomorrow, we have a party at 6 pm", (6, 28, 18)),
    ("en", "on friday the shop opens at 9 am", (6, 30, 9)),
    ("en", "on july 5 we have a party at 6 pm", (7, 5, 18)),
    ("en", "tomorrow evening we have a party at 7", (6, 28, 19)),
    ("en", "tonight the party starts at 10", (6, 27, 22)),
    ("en", "yesterday evening he called at 9", (6, 26, 21)),
    ("en", "wednesday, july 5 we have a party at 6 pm", (7, 5, 18)),
    ("en", "yesterday he worked at 9", (6, 26, 9)),
    ("en", "call mom tomorrow, the shop opens at 9 am", (6, 28, 9)),
    # "on" makes the holiday a day
    ("en", "on christmas we eat at 8 pm", (12, 25, 20)),
    ("en", "on halloween the party starts at 8 pm", (10, 31, 20)),
    ("en", "on new year's eve the party starts at 10 pm", (12, 31, 22)),
    ("de", "an Weihnachten essen wir um 20 Uhr", (12, 25, 20)),
    ("fr", "à noël on mange à 20 heures", (12, 25, 20)),
    ("it", "a natale mangiamo alle 20", (12, 25, 20)),
    ("nl", "met kerstmis eten we om 20 uur", (12, 25, 20)),
    ("es", "reunión mañana en la oficina a las 6 de la tarde", (6, 28, 18)),
    ("es", "recuérdame mañana llamar a mamá a las 5 de la tarde",
     (6, 28, 17)),
    ("de", "Meeting morgen im Büro um 14 Uhr", (6, 28, 14)),
    ("fr", "demain on se retrouve à 21 heures", (6, 28, 21)),
    ("nl", "vergadering morgen op kantoor om 14 uur", (6, 28, 14)),
    ("pt", "reunião amanhã no escritório às 14 horas", (6, 28, 14)),
    ("it", "riunione domani in ufficio alle 14", (6, 28, 14)),
    ("pl", "spotkanie jutro w biurze o 14", (6, 28, 14)),
    ("ru", "встреча завтра в офисе в 18:00", (6, 28, 18)),
    ("uk", "зустріч завтра в офісі о 18:00", (6, 28, 18)),
])
def test_one_mention_as_extract_timespan(lang, text, value, hour):
    assert mentions(text, lang, hour) == [clock(*value)]
    span = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 4)).span
    assert (span.start_datetime, span.end_datetime) == clock(*value)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text, values", [
    ("tomorrow i have a meeting at 6 pm, friday i have dinner at 8 pm",
     [clock(6, 28, 18), clock(6, 30, 20)]),
    ("tomorrow we meet at 9 am, and friday we meet at 5 pm",
     [clock(6, 28, 9), clock(6, 30, 17)]),
    ("tomorrow i work, friday i have dinner at 8 pm",
     [whole(6, 28), clock(6, 30, 20)]),
    ("tomorrow i have a meeting at 6 pm, friday",
     [clock(6, 28, 18), whole(6, 30)]),
    ("tomorrow at 9 am and friday at 5 pm",
     [clock(6, 28, 9), clock(6, 30, 17)]),
])
def test_each_clause_keeps_its_day(text, values, hour):
    assert mentions(text, "en", hour) == values


@pytest.mark.parametrize("text, day", [
    pytest.param("Monday he said at 3 o'clock he left", whole(7, 3), marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2621")),
    ("i saw him on monday and call at 9 am", whole(7, 3)),
])
def test_a_clock_of_another_clause_stays_apart(text, day):
    got = mentions(text, "en", 9)
    assert len(got) == 2
    assert got[0] == day


@pytest.mark.parametrize("lang, text", [
    ("en", "except friday the shop opens at 9 am"),
    ("en", "every day except friday the shop opens at 9 am"),
    ("fr", "tous les jours sauf le vendredi le musée ouvre à 9 heures"),
    ("es", "todos los días excepto el viernes el museo abre a las 9:00"),
])
def test_an_excluded_day_leaves_the_clock(lang, text):
    assert mentions(text, lang, 8) == [clock(6, 27, 9)]


@pytest.mark.parametrize("lang, text", [
    ("en", "from monday to friday the shop opens at 9 am"),
    ("en", "monday to friday wake me up at 9 am"),
    ("en", "from july 3 to july 7 i have class at 9 am"),
    ("es", "de lunes a viernes la tienda abre a las 9:00"),
    ("ru", "с понедельника по пятницу магазин открывается в 9 утра"),
])
def test_a_day_that_ends_a_range_leaves_the_clock(lang, text):
    assert mentions(text, lang, 8) == [
        (datetime(2017, 7, 3), datetime(2017, 7, 8)), clock(6, 27, 9)]


@pytest.mark.parametrize("text", [
    "since monday i work at 9 am", "until friday the shop opens at 9 am"])
def test_a_bound_is_not_the_day_of_the_clock(text):
    assert clock(6, 27, 9) in mentions(text, "en", 8)


def test_the_mention_covers_the_words_between():
    text = "tomorrow I have a meeting at 6 pm"
    mention, = extract_timespans(text, "en", datetime(2017, 6, 27, 9, 4))
    assert mention.text == text


@pytest.mark.parametrize("lang, text, days", [
    ("en", "tomorrow, not at 9 am", [whole(6, 28)]),
    ("en", "the meeting is on friday, not at 9 am", [whole(6, 30)]),
    ("en", "on friday the shop is open except at noon", [whole(6, 30)]),
    ("en", "tomorrow i can come anytime except at 9 am", [whole(6, 28)]),
    ("es", "mañana estoy libre excepto a las 9:00", [whole(6, 28)]),
    ("fr", "demain je suis libre sauf à 9 heures", [whole(6, 28)]),
    ("it", "domani sono libero tranne alle 9:00", [whole(6, 28)]),
    ("pt", "amanhã estou livre exceto às 9:00", [whole(6, 28)]),
    ("de", "morgen bin ich da außer um 9 Uhr", [whole(6, 28)]),
    # "not" is of the verb
    ("en", "on friday we do not eat at 8 pm", [clock(6, 30, 20)]),
])
def test_an_excluded_clock_leaves_the_day(lang, text, days):
    assert mentions(text, lang, 8) == days


@pytest.mark.parametrize("text, dinner", [
    ("christmas dinner is at 8 pm", datetime(2017, 12, 25, 20)),
    ("christmas eve we eat at 8 pm", datetime(2017, 12, 24, 20)),
    ("halloween party starts at 8 pm", datetime(2017, 10, 31, 20)),
    ("every christmas we eat at 8 pm", datetime(2017, 12, 25, 20)),
    ("my easter dinner is at 8 pm", datetime(2018, 4, 1, 20)),
])
def test_a_holiday_gives_its_day_to_the_clock(text, dinner):
    assert mentions(text, "en", 9) == [(dinner, dinner + MINUTE)]


@pytest.mark.parametrize("lang, text", [
    ("en", "this summer the shop opens at 9 am"),
    ("en", "it is summer, the shop opens at 9 am"),
    ("en", "summer concert starts at 9 am"),
    ("de", "diesen Sommer öffnet der Laden um 9 Uhr"),
    ("fr", "cet été le magasin ouvre à 9 heures"),
    ("it", "quest'estate il negozio apre alle 9:00"),
    ("ru", "этим летом магазин открывается в 9:00"),
    ("nl", "deze zomer opent de winkel om 9 uur"),
    # a part of a day
    ("en", "tonight we eat at 9 am"),
    ("en", "this evening we eat at 9 am"),
])
def test_a_mention_that_is_no_day_stays(lang, text):
    got = mentions(text, lang, 8)
    assert len(got) == 2
    assert got[0][1] - got[0][0] != DAY
    assert clock(6, 27, 9) in got


def test_the_clock_beside_tomorrow_evening_is_of_tomorrow():
    got = mentions("tomorrow evening we eat at 9 am", "en", 8)
    assert clock(6, 28, 9) in got


def test_the_clock_of_tonight():
    assert mentions("tonight we eat at 8", "en", 9) == [clock(6, 27, 20)]


def test_a_clock_out_of_its_part_of_the_day():
    morning, clock_ = mentions("this morning he said the shop closes at 9 pm",
                               "en", 8)
    assert clock_ == clock(6, 27, 21)
    assert morning[1] <= datetime(2017, 6, 27, 12)


@pytest.mark.parametrize("text, noon", [
    ("tonight i sleep late so wake me at noon", clock(6, 28, 12)),
    ("tonight i sleep late so wake me at midday", clock(6, 28, 12)),
    ("tomorrow night i work so i eat lunch at noon", clock(6, 28, 12)),
    ("on friday night the bar opens at noon", clock(6, 30, 12)),
    ("it is friday night, wake me at noon", clock(6, 28, 12)),
])
def test_noon_does_not_move_to_midnight(text, noon):
    got = mentions(text, "en", 14)
    assert len(got) == 2
    assert got[1] == noon


@pytest.mark.parametrize("text, value", [
    ("tomorrow i travel so wake me at noon", (6, 28, 12)),
    ("on friday the shop closes at midday", (6, 30, 12)),
    ("tomorrow night the party ends at midnight", (6, 29, 0)),
    ("tonight i sleep late so wake me at 11", (6, 27, 23)),
])
def test_a_clock_in_its_half_of_the_day(text, value):
    assert mentions(text, "en", 14) == [clock(*value)]


@pytest.mark.parametrize("lang, text", [
    ("en", "5 minutes ago he told me the meeting is at 6 pm"),
    ("pl", "5 minut temu powiedział że spotkanie jest o 18:00"),
    ("ru", "5 минут назад он сказал что встреча в 18:00"),
])
def test_a_minute_and_a_clock_stay(lang, text):
    ago = datetime(2017, 6, 27, 8, 59)
    assert mentions(text, lang, 9) == [(ago, ago + MINUTE), clock(6, 27, 18)]


@pytest.mark.parametrize("text", [
    "since monday i work at midnight", "until friday the shop opens at midnight"])
def test_a_bound_from_midnight_keeps_the_clock(text):
    assert len(mentions(text, "en", 8)) == 2


@pytest.mark.parametrize("hour", HOURS)
def test_a_clock_with_a_zone(hour):
    got, = extract_timespans("tomorrow i have a meeting at 6 pm EST", "en",
                             datetime(2017, 6, 27, hour, 4))
    assert got.span.start_datetime.replace(tzinfo=None) \
        == datetime(2017, 6, 28, 18)


@pytest.mark.parametrize("hour", HOURS)
def test_two_holidays_with_two_clocks(hour):
    assert mentions("on christmas we eat at 8 pm, on new year's eve we eat "
                    "at 9 pm", "en", hour) \
        == [clock(12, 25, 20), clock(12, 31, 21)]


def test_a_range_and_a_day_in_two_clauses():
    assert mentions("monday to friday i start at 9 am, saturday i start at "
                    "10 am", "en", 8) == [
        (datetime(2017, 7, 3), datetime(2017, 7, 8)), clock(6, 27, 9),
        clock(7, 1, 10)]
