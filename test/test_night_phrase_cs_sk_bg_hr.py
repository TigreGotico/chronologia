"""The Czech, Slovak, Bulgarian and Croatian phrase for "at night" beside a clock.

1 to 5 are small hours, 9 to 11 are in the evening and twelve is midnight
(rulings 36 and 40).  6, 7 and 8 are open, a number after "in" counts hours,
and a phrase after a comma can belong to the next clause.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan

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


@pytest.mark.parametrize("lang,text,start,end", [
    ("cs", "zítra v noci", at(28, 22), at(29, 4)),
    ("sk", "zajtra v noci", at(28, 22), at(29, 4)),
    ("bg", "утре през нощта", at(28, 22), at(29, 4)),
    ("hr", "u petak u noći", at(30, 21), datetime(2017, 7, 1, 4)),
])
def test_a_night_phrase_with_a_day_is_the_night_of_that_day(lang, text, start, end):
    """The band is the CLDR 47 rule of the locale."""
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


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


@pytest.mark.parametrize("lang,text,start,remainder", [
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
])
def test_a_range_of_night_hours(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)


URL = "https://github.com/TigreGotico/chronologia/issues/"


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param("cs", "od 11 v noci do 6", at(27, 23), at(28, 6, 1),
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2150")),
    pytest.param("sk", "od desiatej do jedenástej v noci", at(27, 22),
                 at(27, 23, 1),
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2150")),
    pytest.param("cs", "v noci na sobotu", at(30, 22),
                 datetime(2017, 7, 1, 4),
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True, reason=URL + "2152")),
])
def test_known_wrong_night_spans(lang, text, start, end):
    span = extract_timespan(text, lang, NOON).span
    assert (span.start.datetime(), span.end.datetime()) == (start, end)
