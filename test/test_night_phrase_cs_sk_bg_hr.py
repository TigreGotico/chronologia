"""The Czech, Slovak, Bulgarian and Croatian phrase for "at night" beside a clock.

1 to 5 are small hours, 9 to 11 are in the evening and twelve is midnight
(rulings 36 and 40).  The phrase is read only directly beside its clock, and
elsewhere the sentence reads as if the phrase were unknown.  6, 7 and 8 are
open, a number after "in" counts hours, and a phrase after a comma can belong to
the next clause.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans

NOON = datetime(2017, 6, 27, 13, 4)


def at(day, hour, minute=0):
    return datetime(2017, 6, day, hour, minute)


CLOCKS = [
    ("cs", "vlak odjíždí ve 2 v noci", at(28, 2), "vlak odjíždí"),
    ("cs", "ve dvě hodiny v noci", at(28, 2), ""),
    ("cs", "vzbuď mě zítra ve 3 v noci", at(28, 3), "vzbuď mě"),
    ("cs", "ve 2:30 v noci", at(28, 2, 30), ""),
    ("cs", "půl třetí v noci", at(28, 2, 30), ""),
    ("cs", "ve čtvrt na tři v noci", at(28, 2, 15), ""),
    ("cs", "zítra v 11 hodin v noci", at(28, 23), ""),
    ("cs", "v 11 v noci zítra", at(28, 23), ""),
    ("cs", "v noci v 11", at(27, 23), ""),
    ("cs", "dnes v noci v 11", at(27, 23), ""),
    ("cs", "zítra v noci v 11", at(28, 23), ""),
    ("cs", "ve 12 v noci", at(28, 0), ""),
    ("sk", "vlak odchádza o 2 v noci", at(28, 2), "vlak odchádza"),
    ("sk", "zobuď ma o druhej v noci", at(28, 2), "zobuď ma"),
    ("sk", "zajtra o 11 v noci", at(28, 23), ""),
    ("sk", "v noci o 2", at(28, 2), ""),
    ("sk", "zajtra v noci o 11", at(28, 23), ""),
    ("sk", "o 12 hodine v noci", at(28, 0), ""),
    ("bg", "влакът тръгва в 2 през нощта", at(28, 2), "влакът тръгва"),
    ("bg", "в два през нощта", at(28, 2), ""),
    ("bg", "утре в 11 часа през нощта", at(28, 23), ""),
    ("bg", "утре през нощта в 11", at(28, 23), ""),
    ("bg", "през нощта в 2", at(28, 2), ""),
    ("bg", "в 12 през нощта", at(28, 0), ""),
    ("bg", "десет и половина през нощта", at(27, 22, 30), ""),
    ("bg", "два и четвърт през нощта", at(28, 2, 15), ""),
    ("hr", "vlak polazi u 2 u noći", at(28, 2), "vlak polazi"),
    ("hr", "u tri u noći", at(28, 3), ""),
    ("hr", "sutra u 11 sati u noći", at(28, 23), ""),
    ("hr", "u noći u 2", at(28, 2), ""),
    ("hr", "sutra u noći u 11", at(28, 23), ""),
    ("hr", "u 12 u noći", at(28, 0), ""),
]


@pytest.mark.parametrize("lang,text,start,remainder", CLOCKS)
def test_a_night_phrase_sets_the_half_of_the_clock(lang, text, start, remainder):
    found = extract_timespan(text, lang, NOON)
    assert found.span.start.datetime() == start
    assert found.span.end.datetime() == start + timedelta(minutes=1)
    assert found.remainder == remainder


@pytest.mark.parametrize("lang,text", [
    ("cs", "za 2 hodiny v noci"), ("cs", "za dvě hodiny v noci"),
    ("sk", "za 2 hodiny v noci"), ("sk", "za dve hodiny večer"),
    ("bg", "след 2 часа през нощта"), ("bg", "след два часа през нощта"),
    ("hr", "za 2 sata u noći"), ("hr", "za 2 sata navečer"),
])
def test_a_number_after_in_counts_hours(lang, text):
    found = extract_timespan(text, lang, NOON)
    assert found.span.start.datetime() == at(27, 15, 4)


JULY = datetime(2017, 7, 1)


@pytest.mark.parametrize("lang,text,start", [
    ("cs", "zítra v noci", at(28, 0)),
    ("sk", "zajtra v noci", at(28, 0)),
    ("bg", "утре през нощта", at(28, 0)),
    ("hr", "u petak u noći", at(30, 0)),
    # the night between two days
    ("cs", "v noci na sobotu", JULY),
    ("cs", "v noci ze soboty na neděli", JULY),
    ("cs", "v noci ze soboty na neděli ve 3 se mění čas", JULY),
    ("sk", "v noci zo soboty na nedeľu", JULY),
    ("hr", "u noći sa subote na nedjelju", JULY),
    ("bg", "през нощта срещу събота", JULY),
    ("cs", "v noci z 29. června na 30. června", at(29, 0)),
    # "not until the night"
    ("sk", "Minulý piatok som sa vrátil až neskoro v noci", at(23, 0)),
    ("cs", "minulý pátek jsem přišel domů až v noci", at(23, 0)),
    ("cs", "v pátek přijedeme až v noci", at(30, 0)),
    ("bg", "миналия петък се прибрах до късно през нощта", at(23, 0)),
])
def test_a_day_beside_a_night_phrase_with_no_clock_is_the_whole_day(lang, text, start):
    span = extract_timespan(text, lang, NOON).span
    assert span.start.datetime() == start
    assert span.end.datetime() == start + timedelta(days=1)


@pytest.mark.parametrize("lang,text", [
    ("cs", "v noci"), ("sk", "v noci"), ("bg", "през нощта"), ("hr", "u noći"),
])
def test_a_night_phrase_alone_is_unread(lang, text):
    assert extract_timespan(text, lang, NOON) is None


@pytest.mark.parametrize("lang,text,start", [
    ("cs", "v noci na sobotu ve 2", JULY.replace(hour=2)),
    ("cs", "v noci na neděli v 1", datetime(2017, 7, 2, 1)),
    ("sk", "v noci na sobotu o 2", JULY.replace(hour=2)),
    ("hr", "u noći na subotu u 2", JULY.replace(hour=2)),
    ("cs", "ve 2 v noci na sobotu", JULY.replace(hour=2)),
])
def test_the_night_before_a_day_keeps_the_clock_on_that_day(lang, text, start):
    assert extract_timespan(text, lang, NOON).span.start.datetime() == start


@pytest.mark.parametrize("lang,text,rule", [
    ("cs", "každý pátek v 11 v noci", "FREQ=WEEKLY;BYDAY=FR;BYHOUR=23"),
    ("cs", "každý den ve 2 v noci", "FREQ=DAILY;BYHOUR=2"),
    ("sk", "každý deň o 2 v noci", "FREQ=DAILY;BYHOUR=2"),
    ("bg", "всеки ден в 2 през нощта", "FREQ=DAILY;BYHOUR=2"),
    ("hr", "svaki dan u 2 u noći", "FREQ=DAILY;BYHOUR=2"),
])
def test_a_rule_keeps_the_half_of_its_clock(lang, text, rule):
    assert extract_recurrence(text, lang, NOON)[0].to_string() == rule


@pytest.mark.parametrize("lang,text,start", [
    ("cs", "2 noci v Praze", None), ("cs", "dvě noci", None),
    ("cs", "jednou v noci jsem se probudil", None),
    ("hr", "jednom u noći", None),
    ("cs", "v 7 ráno", at(28, 7)), ("cs", "v 8 večer", at(27, 20)),
    ("cs", "ve 2 hodiny", at(27, 14)),
    ("cs", "dobrou noc, zítra v 9", at(28, 9)),
    ("sk", "o 7 ráno", at(28, 7)), ("sk", "2 noci v Prahe", None),
    ("bg", "в 7 сутринта", at(28, 7)), ("bg", "две нощи", None),
    ("hr", "u 7 ujutro", at(28, 7)), ("hr", "noć u hotelu", None),
])
def test_other_words_keep_their_reading(lang, text, start):
    found = extract_timespan(text, lang, NOON)
    assert (found and found.span.start.datetime()) == start


def test_a_number_before_ago_counts_hours():
    found = extract_timespan("преди 2 часа през нощта", "bg", NOON)
    assert found.span.start.datetime() == at(27, 11, 4)


@pytest.mark.parametrize("lang,text,start,remainder", [
    ("cs", "přijď ve 2 a v noci nespím", at(27, 14), "přijď a v noci nespím"),
    ("cs", "oběd ve 2 a v noci vlak", at(27, 14), "oběd a v noci vlak"),
    ("cs", "schůzka v 5 a v noci koncert", at(27, 17), "schůzka a v noci koncert"),
    ("cs", "schůzka v 10 a v noci párty", at(27, 22), "schůzka a v noci párty"),
    ("cs", "vlak jede v 9 večer a v noci v 11", at(27, 21), "vlak jede a v noci v 11"),
    ("sk", "obed o 2 a v noci vlak", at(27, 14), "obed a v noci vlak"),
    ("bg", "обяд в 2 и през нощта влак", at(27, 14), "обяд и през нощта влак"),
    ("hr", "ručak u 2 i u noći vlak", at(27, 14), "ručak i u noći vlak"),
    ("cs", "vlak jede v 9 a v noci v 11", at(27, 21), "vlak jede a v noci v 11"),
    ("cs", "v noci ve 2 a v 6 ráno", at(28, 2), "v noci a v 6 ráno"),
    ("cs", "v noci v 11 a v 5", at(27, 23), "v noci a v 5"),
    ("cs", "v noci v 11 a zítra v 5", at(27, 23), "v noci a zítra v 5"),
    ("cs", "přijedu v noci v 11. V 5 odjedu", at(27, 23), "přijedu v noci V 5 odjedu"),
    ("sk", "v noci o 2 a o 6 ráno", at(28, 2), "v noci a o 6 ráno"),
    ("bg", "през нощта в 2 и в 6 сутринта", at(28, 2), "през нощта и в 6 сутринта"),
    ("hr", "u noći u 2 i u 6 ujutro", at(28, 2), "u noći i u 6 ujutro"),
    ("cs", "v 11 v noci, zítra v 9 jedeme", at(27, 23), "zítra v 9 jedeme"),
    ("cs", "přijď ve 2, v noci nespím", at(27, 14), "přijď v noci nespím"),
    ("sk", "príď o 2, v noci nespím", at(27, 14), "príď v noci nespím"),
    ("bg", "ела в 2, през нощта не спя", at(27, 14), "ела през нощта не спя"),
    ("hr", "dođi u 2, u noći ne spavam", at(27, 14), "dođi u noći ne spavam"),
    ("cs", "v 11 v noci, zítra jedeme", at(27, 23), "zítra jedeme"),
    ("cs", "v 11 v noci. V pátek jedeme", at(27, 23), "V pátek jedeme"),
    ("sk", "o 11 v noci. Zajtra ideme", at(27, 23), "Zajtra ideme"),
    ("bg", "в 11 през нощта. Утре тръгваме", at(27, 23), "Утре тръгваме"),
    ("hr", "u 11 u noći, sutra idemo", at(27, 23), "sutra idemo"),
    # with no words behind it the phrase or the day belongs to the clock
    ("cs", "přijď ve 2, v noci", at(28, 2), "přijď"),
    ("cs", "v 11 v noci, zítra", at(28, 23), ""),
])
def test_the_next_clause_does_not_change_the_clock(lang, text, start, remainder):
    found = extract_timespan(text, lang, NOON)
    assert found.span.start.datetime() == start
    assert found.remainder == remainder


@pytest.mark.parametrize("lang,text,start,remainder", [
    ("cs", "v 6 v noci", at(27, 18), "v noci"),
    ("cs", "zítra v 7 hodin v noci", at(28, 7), "v noci"),
    ("cs", "zítra v 6:30 v noci", at(28, 6, 30), "v noci"),
    ("cs", "zítra v noci v 6", at(28, 6), "v noci"),
    ("sk", "zajtra o 8 v noci", at(28, 8), "v noci"),
    ("bg", "утре в 6 през нощта", at(28, 6), "през нощта"),
    ("hr", "sutra u 6 u noći", at(28, 6), "u noći"),
])
def test_an_open_hour_leaves_the_night_phrase_unread(lang, text, start, remainder):
    found = extract_timespan(text, lang, NOON)
    assert found.span.start.datetime() == start
    assert found.remainder == remainder


@pytest.mark.parametrize("lang,text,start,end", [
    ("cs", "od 9 do 11 v noci", at(27, 21), at(27, 23, 1)),
    ("cs", "od 11 v noci do 2", at(27, 23), at(28, 2, 1)),
    ("sk", "od 10 v noci do 6 ráno", at(27, 22), at(28, 6, 1)),
    ("bg", "от 10 през нощта до 6 сутринта", at(27, 22), at(28, 6, 1)),
    ("hr", "od 10 u noći do 6 ujutro", at(27, 22), at(28, 6, 1)),
    ("cs", "od 3 do 6 v noci", at(28, 3), at(28, 6, 1)),
    ("cs", "od 10 do 2 v noci", at(27, 22), at(28, 2, 1)),
    ("cs", "od 9 večer do 2 v noci", at(27, 21), at(28, 2, 1)),
    ("cs", "bar má otevřeno od 6 večer do 3 v noci", at(27, 18), at(28, 3, 1)),
    ("cs", "od desáté do druhé v noci", at(27, 22), at(28, 2, 1)),
    ("sk", "od desiatej do jedenástej v noci", at(27, 22), at(27, 23, 1)),
    ("sk", "od 10 do druhej v noci", at(27, 22), at(28, 2, 1)),
    ("sk", "od 22 do druhej v noci", at(27, 22), at(28, 2, 1)),
    ("bg", "от 22 до два през нощта", at(27, 22), at(28, 2, 1)),
    ("hr", "od deset do dva u noći", at(27, 22), at(28, 2, 1)),
])
def test_a_range_of_night_hours(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    (lang, text.format(*hours), start, end)
    for lang, text in [("cs", "od {} do {}"), ("sk", "od {} do {}"),
                       ("bg", "от {} до {}"), ("hr", "od {} do {}"),
                       ("hr", "radimo od {} do {}"), ("hr", "između {} i {}"),
                       ("hr", "sutra od {} do {}")]
    for hours, start, end in [((9, 5), at(28, 9), at(28, 17, 1)),
                              ((10, 12), at(28, 10), at(28, 12, 1))]
] + [
    ("hr", "u petak od 10 do 2", at(30, 10), at(30, 14, 1)),
    ("hr", "otvoreno od 9 do 5, nedjeljom zatvoreno", at(27, 9), at(27, 17, 1)),
])
def test_a_range_with_no_night_word_is_in_the_day(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


@pytest.mark.parametrize("lang,text,start,end", [
    ("cs", "od roku 2010 v noci nespím", datetime(2010, 1, 1), NOON),
    ("cs", "v roce 2025 v noci pršelo", datetime(2025, 1, 1), datetime(2026, 1, 1)),
    ("cs", "v létě 2025 v noci pršelo", datetime(2025, 6, 1), datetime(2025, 9, 1)),
    ("cs", "v červnu 2025 v noci pršelo", datetime(2025, 6, 1), datetime(2025, 7, 1)),
    ("sk", "od roku 2010 v noci nespím", datetime(2010, 1, 1), NOON),
    ("sk", "v roku 2025 v noci pršalo", datetime(2025, 1, 1), datetime(2026, 1, 1)),
    ("bg", "от 2010 през нощта не спя", datetime(2010, 1, 1), NOON),
    ("bg", "през 2025 през нощта валеше", datetime(2025, 1, 1), datetime(2026, 1, 1)),
    ("hr", "od 2010. u noći ne spavam", datetime(2010, 1, 1), NOON),
])
def test_a_year_is_no_clock(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    ("bg", "в 10 и 5 през нощта", at(27, 22)),
    ("bg", "в 11 и 20 през нощта", at(27, 23)),
    ("bg", "в 10 без 5 през нощта", at(27, 22)),
    ("bg", "в 9 и 11 през нощта", at(27, 21)),
    ("bg", "в 9 или 10 през нощта", at(27, 21)),
    ("cs", "v 9 a 11 v noci", at(27, 21)),
    ("cs", "v 9 a v 11 v noci", at(27, 21)),
    ("cs", "v 10 nebo 11 v noci", at(27, 22)),
    ("cs", "v 10 nebo v 11 v noci", at(27, 22)),
    ("sk", "o 9 a 11 v noci", at(27, 21)),
    ("sk", "o 10 alebo 11 v noci", at(27, 22)),
    ("hr", "u 9 ili 11 u noći", at(27, 21)),
])
def test_two_numbers_before_the_phrase_keep_the_first_clock(lang, text, start):
    assert extract_timespan(text, lang, NOON).span.start.datetime() == start


@pytest.mark.parametrize("text", ["v 13 v noci", "ve 14:30 v noci"])
def test_an_afternoon_hour_leaves_the_phrase_unread(text):
    assert extract_timespan(text, "cs", NOON).remainder == "v noci"


@pytest.mark.parametrize("lang,text,starts", [
    ("cs", "schůzka v 11 v noci, zítra jedeme", [at(27, 23), at(28, 0)]),
    ("cs", "přiletí v 11 v noci, v sobotu odletí", [at(27, 23), JULY]),
    ("cs", "let v 11 v noci, v pátek schůzka", [at(27, 23), at(30, 0)]),
    ("cs", "v 11 v noci, zítra v 9 jedeme", [at(27, 23), at(28, 9)]),
    ("cs", "schůzka v 11 v noci. Zítra jedeme", [at(27, 23), at(28, 0)]),
    ("sk", "schôdzka o 11 v noci, zajtra ideme", [at(27, 23), at(28, 0)]),
    ("sk", "príde o 11 v noci, v sobotu odíde", [at(27, 23), JULY]),
    ("bg", "среща в 11 през нощта, утре тръгваме", [at(27, 23), at(28, 0)]),
    ("bg", "идва в 11 през нощта, в събота заминава", [at(27, 23), JULY]),
    ("hr", "sastanak u 11 u noći, sutra idemo", [at(27, 23), at(28, 0)]),
    ("hr", "dolazi u 11 u noći, u subotu odlazi", [at(27, 23), JULY]),
    ("cs", "zítra v 11 v noci", [at(28, 23)]),
    ("cs", "v pátek 30. června 11 v noci", [at(30, 0)]),
    ("sk", "v piatok piateho v noci", [at(30, 0)]),
])
def test_every_mention_beside_a_night_phrase(lang, text, starts):
    assert [m.span.start.datetime()
            for m in extract_timespans(text, lang, NOON)] == starts


URL = "https://github.com/TigreGotico/chronologia/issues/"


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("cs", "od 11 v noci do 6", at(27, 23), at(28, 6, 1),
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2150")),
    *[pytest.param(lang, text, at(27, 22), at(27, 23, 1),
                   marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2171"))
      for lang, text in [("cs", "mezi 10 a 11 v noci"), ("sk", "medzi 10 a 11 v noci"),
                         ("bg", "между 10 и 11 през нощта"), ("hr", "između 10 i 11 u noći")]],
    pytest.param("cs", "v noci na sobotu", at(30, 22),
                 datetime(2017, 7, 1, 4),
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2152")),
])
def test_known_wrong_night_spans(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


@pytest.mark.parametrize("lang,text,start", [
    pytest.param("hr", "u 2 sata u noći", at(28, 2), marks=pytest.mark.xfail(
        raises=AssertionError, strict=True, reason=URL + "2159")),
])
def test_known_wrong_clocks(lang, text, start):
    assert extract_timespan(text, lang, NOON).span.start.datetime() == start
