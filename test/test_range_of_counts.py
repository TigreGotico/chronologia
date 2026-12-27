"""A range of bare numbers before a counted noun is a count, not two clocks.

Ruling 22 of docs/rulings.md, for a range: "from 10 to 12 people tomorrow" is
tomorrow.  A range word with the masculine article joins days of the month: "del
10 al 12" (es) has no clock.  Any other word leaves the clocks.  A clock end
takes in its minute.  Anchor: Monday 1 June 2026, 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

ANCHOR = datetime(2026, 6, 1, 13, 4)

#: language, the counted range, tomorrow
COUNTS = [
    ("ar", "من {} إلى {} شخصا", "غدا"),
    ("ast", "de {} a {} persones", "mañana"),
    ("ca", "de {} a {} persones", "demà"),
    ("ca", "de {} a {} euros", "demà"),
    ("de", "von {} bis {} Personen", "morgen"),
    ("en", "from {} to {} people", "tomorrow"),
    ("en", "between {} and {} people", "tomorrow"),
    ("en", "from {} to {} euros", "tomorrow"),
    ("es", "de {} a {} personas", "mañana"),
    ("es", "entre {} y {} personas", "mañana"),
    ("fr", "de {} à {} personnes", "demain"),
    ("fr", "entre {} et {} personnes", "demain"),
    ("gl", "de {} a {} persoas", "mañá"),
    ("gl", "entre {} e {} persoas", "mañá"),
    ("it", "da {} a {} persone", "domani"),
    ("it", "tra {} e {} persone", "domani"),
    ("it", "da {} fino a {} persone", "domani"),
    ("nl", "van {} tot {} personen", "morgen"),
    ("oc", "de {} a {} personas", "deman"),
    ("oc", "de {} fins a {} personas", "deman"),
    ("pl", "od {} do {} osób", "jutro"),
    ("pt", "de {} a {} pessoas", "amanhã"),
    ("pt", "de {} a {} euros", "amanhã"),
    ("sl", "od {} do {} oseb", "jutri"),
    ("sq", "nga {} deri në {} veta", "nesër"),
    ("sq", "midis {} dhe {} veta", "nesër"),
    ("sv", "från {} till {} personer", "imorgon"),
]


def read(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    return found and (found.span.start.datetime(), found.span.end.datetime())


@pytest.mark.parametrize("first,last", [(10, 12), (2, 4), (9, 5)])
@pytest.mark.parametrize("lang,count,tomorrow", COUNTS)
def test_a_counted_range_has_no_clock(lang, count, tomorrow, first, last):
    count = count.format(first, last)
    assert read(lang, count) is None
    assert extract_timespans(count, lang, ANCHOR) == []
    for text in (f"{count} {tomorrow}", f"{tomorrow} {count}"):
        assert read(lang, text) == (datetime(2026, 6, 2), datetime(2026, 6, 3)), text


@pytest.mark.parametrize("lang,text", [
    ("en", "10 to 12 people"),
    ("es", "entre 20 y 30 personas"),
    ("it", "tra 20 e 30 persone"),
    ("gl", "desde 2 ao 4"),
    ("pt", "desde 2 a 4 pessoas"),
])
def test_two_counts_or_days_are_no_clock(lang, text):
    assert read(lang, text) is None


@pytest.mark.parametrize("first,last", [(10, 12), (2, 4)])
@pytest.mark.parametrize("lang,days,month", [
    ("ast", "del {} al {}", "de xunu"),
    ("ca", "del {} al {}", "de juny"),
    ("es", "del {} al {}", "de junio"),
    ("fr", "du {} au {}", "juin"),
    ("gl", "do {} ao {}", "de xuño"),
    ("it", "dal {} al {}", "giugno"),
    ("oc", "del {} al {}", "de junh"),
    ("pt", "do {} ao {}", "de junho"),
])
def test_a_range_of_days_has_no_clock(lang, days, month, first, last):
    days = days.format(first, last)
    assert read(lang, days) is None
    assert extract_timespans(days, lang, ANCHOR) == []
    assert read(lang, f"{days} {month}") == (datetime(2026, 6, first),
                                             datetime(2026, 6, last + 1))


@pytest.mark.parametrize("lang,text,day,start,end", [
    ("en", "from 10 to 12 please", 2, 10, 12),
    ("en", "from 9 to 5 on friday", 5, 9, 17),
    ("en", "from 9 to 5 next friday", 5, 9, 17),
    ("en", "from 9 to 5 tomorrow at the office", 2, 9, 17),
    ("en", "from 10 am to 12 people arrive", 2, 10, 12),
    ("es", "de 10 a 12 mañana en casa", 2, 10, 12),
    ("es", "mañana de las 10 a las 12", 2, 10, 12),
    ("it", "domani dalle 10 alle 12", 2, 10, 12),
    ("fr", "réunion du 10h au 12h demain", 2, 10, 12),
    ("pt", "das 9 ao meio-dia", 2, 9, 12),
    ("gl", "das 9 ao mediodía", 2, 9, 12),
    ("es", "de 9 al mediodía", 2, 9, 12),
    ("ca", "de 9 al migdia", 2, 9, 12),
    ("oc", "de 9 al miègjorn", 2, 9, 12),
    ("ast", "de 9 al mediudía", 2, 9, 12),
    ("it", "da 9 al mezzogiorno", 2, 9, 12),
    ("cs", "zítra od 10 do 12", 2, 10, 12),
    ("sq", "nesër nga ora 10 deri në 12", 2, 10, 12),
])
def test_any_other_range_keeps_its_clocks(lang, text, day, start, end):
    assert read(lang, text) == (datetime(2026, 6, day, start),
                                datetime(2026, 6, day, end, 1))


def test_a_part_of_the_day_after_the_article_ends_the_range():
    assert read("fr", "de 9 h au soir") == (datetime(2026, 6, 2, 9),
                                            datetime(2026, 6, 3))


@pytest.mark.parametrize("lang,text,hour,minute", [
    ("de", "morgen um 10 vor 12 Gäste", 11, 50),
    ("nl", "morgen om 10 voor 12 gasten", 11, 50),
    ("sv", "imorgon klockan tio över tolv gäster kommer", 12, 10),
    ("en", "tomorrow at ten to twelve guests come", 11, 50),
    ("sq", "nesër në orën 10 fëmijë", 10, 0),
])
def test_a_clock_before_a_counted_noun_stays(lang, text, hour, minute):
    assert read(lang, text)[0] == datetime(2026, 6, 2, hour, minute)


@pytest.mark.parametrize("lang,text", [
    ("de", "fünf vor zwölf Gäste gingen"), ("sv", "fem i tolv gäster gick"),
    ("en", "ten past twelve people left"), ("fr", "dix heures trente personnes"),
    ("en", "at exactly ten to twelve people cheered"),
    ("pt", "pelas 10 e 20 crianças dormem"),
    ("pt", "por volta das 10 e 30 pessoas"),
    ("gl", "polas 10 e 20 persoas"),
])
def test_a_minute_clock_is_no_range(lang, text):
    assert read(lang, text) is not None


@pytest.mark.parametrize("lang,text", [
    ("it", "domani dalle 9 alle 12 ragazzi in palestra"),
    ("ast", "mañana de les 9 a les 12 persones trabayen"),
    ("it", "domani tra le 9 e le 12 ragazzi in palestra"),
    ("sq", "nesër nga ora 9 deri në 12 njerëz"),
    ("es", "mañana de las 9 a las 12 personas trabajan"),
])
def test_a_word_of_the_hours_keeps_the_range(lang, text):
    hours = datetime(2026, 6, 2, 9), datetime(2026, 6, 2, 12, 1)
    assert read(lang, text) == hours


def test_both_functions_read_a_count_behind_an_hour_word_alike():
    text = "nesër nga ora 9 deri në 12 njerëz"
    found, = extract_timespans(text, "sq", ANCHOR)
    assert found.span == extract_timespan(text, "sq", ANCHOR).span
    assert found.span.start.datetime() == datetime(2026, 6, 2, 9)


def test_a_count_leaves_the_week_after_it():
    monday = datetime(2026, 6, 8)
    assert read("en", "from 10 to 12 people next week") == (
        monday, monday + timedelta(days=7))


@pytest.mark.parametrize("lang,text", [
    ("it", "dalle 10 al 12"), ("it", "dal 10 al 12 mattina"),
    ("es", "del 10 al 12 de la mañana"), ("es", "del 10 al 12 por la tarde"),
])
def test_a_sign_of_the_hours_keeps_two_hours(lang, text):
    start, end = read(lang, text)
    assert (start.hour, end) == (10, start.replace(hour=12, minute=1))


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("en", "at the party tomorrow from 10 to 12 people"),
    ("it", "alla festa domani da 10 a 12 persone"),
    ("pl", "w restauracji jutro od 10 do 12 osób"),
])
def test_a_place_before_the_range_keeps_the_day(lang, text, hour):
    found = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert found.span.start.datetime() == datetime(2026, 6, 2)
    assert found.span.end.datetime() == datetime(2026, 6, 3)


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,day", [
    ("happy hour friday from 5 to 7 friends welcome", 5),
    ("opening hours saturday from 9 to 5 kids eat free", 6),
    ("visiting hours sunday from 2 to 4 children welcome", 7),
    ("rush hour tomorrow from 5 to 7 people wait", 2),
    ("office hours friday from 10 to 12 people", 5),
    ("office hours monday from 10 to 12 people", 1),
])
def test_an_hour_word_before_the_day_keeps_the_day(text, day, hour):
    found = extract_timespan(text, "en", datetime(2026, 6, 1, hour))
    assert found.span.start.datetime() == datetime(2026, 6, day)
    assert found.span.end.datetime() == datetime(2026, 6, day + 1)


def test_a_since_marker_of_two_words_keeps_the_range():
    assert read("ca", "des de 2 al 4 euros") == (datetime(2026, 6, 2, 2),
                                                 datetime(2026, 6, 2, 4, 1))


def test_days_that_fall_are_hours():
    assert read("es", "mañana de 9 al 5") == (datetime(2026, 6, 2, 9),
                                              datetime(2026, 6, 2, 17, 1))
