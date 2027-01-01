"""A round number before a counted noun is a count, not a year (#2459).

Ruling 22 of docs/rulings.md, for years: "a town with 1000 residents" reads
nothing, and "in 2000 people left" keeps the year, because "in" opens a year.
"""
from datetime import date, datetime

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHORS = [datetime(2026, 6, 1, hour) for hour in (9, 14, 22)]
TOMORROW = [(date(2026, 6, 2), date(2026, 6, 3))]

#: language, a count, "tomorrow"
COUNTS = [
    ("en", "a town with 1000 residents", "tomorrow"),
    ("en", "a town of 1000 residents", "tomorrow"),
    ("en", "2000 people", "tomorrow"),
    ("en", "from 1000 to 2000 people", "tomorrow"),
    ("en", "between 1000 and 2000 visitors", "tomorrow"),
    ("de", "eine Stadt mit 1000 Einwohnern", "morgen"),
    ("de", "mehr als 2000 Menschen", "morgen"),
    ("de", "von 1000 bis 2000 Besuchern", "morgen"),
    ("be", "горад з 1000 жыхароў", "заўтра"),
    ("be", "з 2000 рублёў", "заўтра"),
    ("be", "больш за 1000 чалавек", "заўтра"),
    ("ru", "город с 1000 жителей", "завтра"),
    ("ru", "с 2000 рублей", "завтра"),
    ("ru", "от 1000 до 2000 человек", "завтра"),
    ("uk", "місто з 1000 жителів", "завтра"),
    ("uk", "з 2000 гривень", "завтра"),
    ("pl", "miasto z 1000 mieszkańców", "jutro"),
    ("pl", "od 2000 osób", "jutro"),
    ("pl", "od 1000 do 2000 dzieci", "jutro"),
    ("mk", "град со 1000 жители", "утре"),
    ("mk", "над 2000 луѓе", "утре"),
    ("es", "un pueblo de 1000 personas", "mañana"),
    ("es", "de 1000 a 2000 personas", "mañana"),
    ("pt", "mais de 2000 pessoas", "amanhã"),
    ("fr", "une ville de 1000 personnes", "demain"),
    ("it", "un paese di 1000 persone", "domani"),
    ("it", "tra 1000 e 2000 persone", "domani"),
    ("nl", "een dorp met 1000 mensen", "morgen"),
    ("ca", "un poble de 1000 persones", "demà"),
    ("gl", "unha aldea de 1000 persoas", "mañá"),
    ("ast", "un pueblu de 1000 persones", "mañana"),
    ("oc", "un vilatge de 1000 personas", "deman"),
    ("sl", "mesto z 1000 oseb", "jutri"),
    ("sq", "një qytet me 1000 veta", "nesër"),
    ("sv", "en stad med 1000 personer", "imorgon"),
    ("ar", "مدينة بها 1000 شخص", "غدا"),
    ("en", "1900 or 2000 people", "tomorrow"),
    ("de", "1900 oder 2000 Einwohner", "morgen"),
    ("it", "1500 o 2000 persone", "domani"),
    ("ar", "1500 أو 2000 شخص", "غدا"),
    ("ast", "1500 o 2000 persones", "mañana"),
    ("pt", "1500 ou 2000 pessoas", "amanhã"),
    ("nl", "1500 of 2000 mensen", "morgen"),
    ("sv", "1500 eller 2000 personer", "imorgon"),
    ("mk", "1500 или 2000 луѓе", "утре"),
    ("en", "circa 2000 people", "tomorrow"),
    ("fr", "dès 1000 personnes", "demain"),
    ("en", "1900/2000 people", "tomorrow"),
    ("en", "1000-2000 people", "tomorrow"),
    ("en", "1000\u20132000 people", "tomorrow"),
]

#: language, text, first day, day after the last, words left over
YEARS = [
    ("en", "in 2000 people left the town", 2000, 2001, "people left the town"),
    ("en", "in 1990 people left the town", 1990, 1991, "people left the town"),
    ("en", "after 2000 people left", 2000, 2001, "after people left"),
    ("en", "the year 2000 people left", 2000, 2001, "people left"),
    ("en", "people left in 2000", 2000, 2001, "people left"),
    ("en", "in 2000, people left", 2000, 2001, "people left"),
    ("en", "in 1900, 2000 people left", 1900, 1901, "2000 people left"),
    ("en", "1990/2000 people left", 1990, 2001, "people left"),
    ("en", "the 1990 election", 1990, 1991, "the election"),
    ("en", "the 2000 election", 2000, 2001, "the election"),
    ("en", "the world cup 2026 tickets", 2026, 2027, "the world cup tickets"),
    ("en", "from 1990 to 2000 people left", 1990, 2001, "people left"),
    ("de", "im Jahr 2000 Menschen", 2000, 2001, "Menschen"),
    ("de", "1900 verließ er England", 1900, 1901, "verließ er England"),
    ("de", "das Haus wurde um 1900 gebaut", 1900, 1901,
     "das Haus wurde um gebaut"),
    ("mk", "во 2000 луѓе", 2000, 2001, "луѓе"),
    ("ca", "el 2000 persones", 2000, 2001, "persones"),
    ("it", "nel 2000 persone", 2000, 2001, "persone"),
    ("es", "en 2000 personas", 2000, 2001, "personas"),
    ("pt", "em 2000 pessoas", 2000, 2001, "pessoas"),
    ("fr", "en 2000 personnes", 2000, 2001, "personnes"),
    ("sq", "në 2000 veta", 2000, 2001, "në veta"),
    ("pl", "w 2000 dzieci", 2000, 2001, "w dzieci"),
    ("es", "antes de 1900 personas usaban caballos", 1900, 1901,
     "antes de personas usaban caballos"),
    ("es", "después de 2000 personas", 2000, 2001, "después de personas"),
    ("pt", "depois de 2000 pessoas", 2000, 2001, "depois de pessoas"),
    ("en", "prior to 1900 people used horses", 1900, 1901,
     "prior to people used horses"),
    ("en", "throughout 2000 people left", 2000, 2001, "throughout people left"),
    ("fr", "vers 1900 personnes", 1900, 1901, "vers personnes"),
    ("uk", "наприкінці 2000 студентів", 2000, 2001, "наприкінці студентів"),
    ("mk", "на почетокот на 1900 луѓе", 1900, 1901, "на почетокот на луѓе"),
]


def days(span):
    return span.start.datetime().date(), span.end.datetime().date()


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,count,tomorrow", COUNTS)
def test_a_count_is_no_year_for_any_reader(lang, count, tomorrow, anchor):
    assert extract_timespan(count, lang, anchor) is None
    assert extract_timespans(count, lang, anchor) == []
    assert extract_event(count, lang, anchor) is None
    assert extract_recurrence(count, lang, anchor) is None
    assert extract_candidates(count, lang, anchor) == []
    for text in (f"{count} {tomorrow}", f"{tomorrow} {count}"):
        found = extract_timespan(text, lang, anchor)
        assert [days(found.span)] == TOMORROW, text
        assert found.remainder == count
        assert [days(m.span) for m in extract_timespans(text, lang, anchor)
                ] == TOMORROW, text
        assert days(extract_event(text, lang, anchor).span) == TOMORROW[0], text
        assert [days(c.span) for c in extract_candidates(text, lang, anchor)
                ] == TOMORROW, text


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,text,first,end,left", YEARS)
def test_a_sign_of_a_year_keeps_the_year(lang, text, first, end, left, anchor):
    found = extract_timespan(text, lang, anchor)
    assert days(found.span) == (date(first, 1, 1), date(end, 1, 1))
    assert found.remainder == left
    assert days(extract_candidates(text, lang, anchor)[0].span) == days(found.span)
    assert date(first, 1, 1) in [days(m.span)[0] for m in
                                 extract_timespans(text, lang, anchor)]


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,text,first,left", [
    ("en", "since 2000 people left", 2000, "people left"),
    ("en", "since 1990 people left", 1990, "people left"),
    ("en", "since 2000 prices rose", 2000, "prices rose"),
    ("ru", "с 2000 цены выросли", 2000, "цены выросли"),
    ("be", "з 1995", 1995, ""),
    ("es", "desde 2000 personas", 2000, "personas"),
])
def test_since_a_year_before_a_noun(lang, text, first, left, anchor):
    found = extract_timespan(text, lang, anchor)
    assert found.span.start.datetime() == datetime(first, 1, 1)
    assert found.span.end.datetime() == anchor
    assert found.remainder == left


def test_a_calendar_word_before_the_number_keeps_its_year():
    for text, start in (("in may 2000 people left", date(2000, 5, 1)),
                        ("on june 5 2000 people left", date(2000, 6, 5)),
                        ("at the end of 2000 people left", date(2000, 9, 1)),
                        ("in early 2000 people left", date(2000, 1, 1))):
        found = extract_timespan(text, "en", ANCHORS[0])
        assert days(found.span)[0] == start, text


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,text,day,hour,end,left", [
    ("en", "tomorrow at 9 visitors arrive", 2, 9, None, "visitors arrive"),
    ("en", "friday from 2 to 4 students meet", 5, 2, 4, "students meet"),
    ("de", "morgen um 9 Besucher empfangen", 2, 9, None, "Besucher empfangen"),
    ("de", "morgen um 8 Besucher abholen", 2, 8, None, "Besucher abholen"),
    ("de", "freitag um 6 Studenten treffen", 5, 6, None, "Studenten treffen"),
    ("pl", "jutro od 9 do 17 widzów wpuszczają", 2, 9, 17, "widzów wpuszczają"),
])
def test_an_hour_before_a_noun_of_the_year_list_is_a_clock(
        lang, text, day, hour, end, left, anchor):
    found = extract_timespan(text, lang, anchor)
    assert found.span.start.datetime() == datetime(2026, 6, day, hour)
    if end:
        assert found.span.end.datetime() == datetime(2026, 6, day, end, 1)
    assert found.remainder == left


@pytest.mark.parametrize("anchor,day,hour", [
    (ANCHORS[0], 1, 20), (ANCHORS[1], 1, 20), (ANCHORS[2], 2, 8)])
def test_the_object_of_a_german_reminder_stands_behind_the_hour(anchor, day, hour):
    found = extract_timespan("um 8 Besucher abholen", "de", anchor)
    assert found.span.start.datetime() == datetime(2026, 6, day, hour)
    assert found.remainder == "Besucher abholen"


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,text,title", [
    ("ru", "завтра в 9 встреча для первых гостей", "встреча для первых гостей"),
    ("ru", "завтра урок для третьих учеников", "урок для третьих учеников"),
    ("uk", "завтра урок для третіх учнів", "урок для третіх учнів"),
    ("be", "заўтра ўрок для першых вучняў", "ўрок для першых вучняў"),
    ("pl", "jutro spotkanie dla drugich uczniów", "spotkanie dla drugich uczniów"),
    ("pl", "jutro spotkanie dla pierwszych gości", "spotkanie dla pierwszych gości"),
    ("ru", "завтра купить первый или второй том", "купить первый или второй том"),
    ("be", "заўтра прачытаць трэці ці чацвёрты раздзел",
     "прачытаць трэці ці чацвёрты раздзел"),
    ("pl", "jutro obejrzeć trzeci lub czwarty odcinek",
     "obejrzeć trzeci lub czwarty odcinek"),
    ("sl", "jutri kupiti prvi ali drugi zvezek", "kupiti prvi ali drugi zvezek"),
])
def test_an_ordinal_before_a_listed_noun_or_an_or_stays_a_word(lang, text, title,
                                                              anchor):
    assert extract_event(text, lang, anchor).summary == title


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang,text,hour,left", [
    ("en", "tomorrow at 5 pm residents meet", 17, "residents meet"),
    ("en", "tomorrow at 17:00 residents meet", 17, "residents meet"),
    ("en", "residents meet tomorrow at 5 pm", 17, "residents meet"),
    ("de", "morgen um 17 Uhr Einwohner treffen", 17, "Einwohner treffen"),
    ("de", "Einwohner treffen morgen um 17 Uhr", 17, "Einwohner treffen"),
])
def test_a_complete_clock_before_a_listed_noun_stays(lang, text, hour, left,
                                                     anchor):
    found = extract_timespan(text, lang, anchor)
    assert found.span.start.datetime() == datetime(2026, 6, 2, hour)
    assert found.remainder == left


@pytest.mark.parametrize("anchor", ANCHORS)
def test_an_ordinal_before_an_or_is_no_hour(anchor):
    text, tomorrow = "позвонить завтра в третью или пятую школу", (
        date(2026, 6, 2), date(2026, 6, 3))
    left = "позвонить в третью или пятую школу"
    got = extract_timespan(text, "ru", anchor)
    assert (days(got.span), got.remainder) == (tomorrow, left)
    assert [days(r.span) for r in extract_timespans(text, "ru", anchor)] == [tomorrow]
    assert days(extract_candidates(text, "ru", anchor)[0].span) == tomorrow
    event = extract_event(text, "ru", anchor)
    assert (days(event.span), event.summary) == (tomorrow, left)
    assert extract_recurrence(text, "ru", anchor) is None

    for vague in ("в пятом или шестом часу", "в восьмом или девятом часу"):
        assert extract_timespan(vague, "ru", anchor) is None


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang, text", [
    ("de", "bis zu 2000 Menschen morgen"), ("de", "bis zu 50 Menschen morgen"),
    ("uk", "до 2000 людей завтра"), ("uk", "до 50 людей завтра"),
])
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#2500: \"up to\" before a count reads as \"until\"")
def test_up_to_a_count_is_no_end_of_a_range(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert days(got.span) == (date(2026, 6, 2), date(2026, 6, 3))


_OR_GAP = pytest.mark.xfail(strict=True, raises=AssertionError,
                            reason="#2482: a file with the word for \"or\" makes "
                                   "a number of each ordinal before that word")


@pytest.mark.parametrize("anchor", ANCHORS)
@pytest.mark.parametrize("lang, text", [
    pytest.param("pl", "1500 lub 2000 osób jutro", marks=_OR_GAP),
    ("ru", "1500 или 2000 человек завтра"),
    pytest.param("be", "1500 або 2000 жыхароў заўтра", marks=_OR_GAP),
    pytest.param("sl", "1500 ali 2000 oseb jutri", marks=_OR_GAP),
])
def test_an_or_between_two_counts_in_a_slavic_language(lang, text, anchor):
    got = extract_timespan(text, lang, anchor)
    assert days(got.span) == (date(2026, 6, 2), date(2026, 6, 3))


@pytest.mark.parametrize("anchor", ANCHORS[:2])
@pytest.mark.parametrize("text, left, title", [
    ("постав будильник на сьому або восьму вечора", "постав або восьму вечора",
     "постав або 8 вечора"),
    ("будильник на сьому або восьму", "або восьму", "або 8"),
    ("постав будильник на сьому або пізніше", "постав або пізніше",
     "постав або пізніше"),
])
def test_an_alarm_before_an_or_keeps_its_hour(text, left, title, anchor):
    seven = datetime(2026, 6, 1, 19), datetime(2026, 6, 1, 19, 1)

    def clock(result):
        return result.span.start.datetime(), result.span.end.datetime()

    got = extract_timespan(text, "uk", anchor)
    assert (clock(got), got.remainder) == (seven, left)
    assert [clock(m) for m in extract_timespans(text, "uk", anchor)] == [seven]
    assert clock(extract_candidates(text, "uk", anchor)[0]) == seven
    event = extract_event(text, "uk", anchor)
    assert (clock(event), event.summary) == (seven, title)
    assert extract_recurrence(text, "uk", anchor) is None
