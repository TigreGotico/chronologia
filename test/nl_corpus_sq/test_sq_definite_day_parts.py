"""The day part after an Albanian hour, with the linking article "të".

After a preposition the hour is not in the nominative, so the article that
links the day part is "të": "në orën 8.00 të mëngjesit" (Peace Corps Albania
1992, ERIC ED402763).  "e mëngjesit" follows the nominative "ora 8".

The sentences of ``MASSIVE`` come from the ``sq-AL`` part of MASSIVE 1.1
(FitzGerald et al. 2022, https://github.com/alexa/massive), licence CC BY 4.0.
The times are worked out by hand from the anchor, Tuesday 27 June 2017, 13:04.
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import nomatch, parse, start, start_end

MASSIVE = [
    # a morning hour has passed at 13:04, so it is tomorrow's
    ("më zgjo në pesë të mëngjesit", (6, 28, 5)),
    ("vendos alarm në tetë të mëngjesit", (6, 28, 8)),
    ("vendos një alarm në orën dhjetë të mëngjesit", (6, 28, 10)),
    ("ndaloje alarmin e orës shtatë të mëngjesit", (6, 28, 7)),
    ("fshi alarmin tim të orës katër të mëngjesit", (6, 28, 4)),
    ("vendos alarmin për në pesë në mëngjes", (6, 28, 5)),
    ("telefono infosoft dhe rezervo një taksi për orën tre në mëngjes", (6, 28, 3)),
    ("vendos alarm në dy të mëngjesit", (6, 28, 2)),
    ("bëj kafenë në tetë të mëngjesit", (6, 28, 8)),
    ("hiq alarmin tim gjashtë të mëngjesit", (6, 28, 6)),
    ("alarm i ri për gjashtë të mëngjesit", (6, 28, 6)),
    ("fillo vakumin në nëntë të mëngjesit", (6, 28, 9)),
    ("më gjej një bar të hapur deri në dy të mëngjesit në vlorë", (6, 28, 2)),
    ("më telefono një taksi për në aeroport në pesë të mëngjesit", (6, 28, 5)),
    # a named day
    ("dua të zgjohem nesër në gjashtë të mëngjesit", (6, 28, 6)),
    ("krijo një alarm nesër në orën katër të mëngjesit", (6, 28, 4)),
    ("vendos alarmin tim në orën gjashtë të mëngjesit nesër", (6, 28, 6)),
    ("më kujto për mbledhjen time nesër në dhjetë në mëngjes", (6, 28, 10)),
    ("krijoni një alarm për sot në dhjetë të mëngjesit", (6, 27, 10)),
    ("më zgjo të premten në nëntë të mëngjesit", (6, 30, 9)),
    ("vendose zgjimin të enjten në shtatë të mëngjesit", (6, 29, 7)),
    ("vendos një alarm për të martën në tetë të mëngjesit", (7, 4, 8)),
    ("më duhet një alarm për të dielën në pesë të mëngjesit", (7, 2, 5)),
    ("vendos alarm për stërvitjen e futbollit të shtunën në tetë të mëngjesit", (7, 1, 8)),
    # the evening is still to come
    ("më duhet një alarm për në nëntë të darkës", (6, 27, 21)),
    ("vendos një alarm për në orën nëntë të darkës", (6, 27, 21)),
    ("të lutem vendos një alarm në dhjetë të darkës", (6, 27, 22)),
    ("më kujto në tetë të mbrëmjes për lojën", (6, 27, 20)),
    ("përgjigjuni emailit të shefave të mi me fjalën se do të jem në orën katër të mbrëmjes", (6, 27, 16)),
    ("a ke shtuar një takim me tonin nesër në nëntë të darkës", (6, 28, 21)),
    ("unë dua të shkoj te ditëlindja e erës të shtunën në dhjetë të darkës", (7, 1, 22)),
    ("brisilda cilat filma luhen sonte në nëntë të darkës te imperiali", (6, 27, 21)),
    ("gjej një shofer taksie në dispozicion për sonte në dhjetë të darkës", (6, 27, 22)),
    # twelve and one at night
    ("luaje këtë këngë në dymbëdhjetë të natës", (6, 28, 0)),
    ("më kujto të shkoj në shtrat para orës një të natës çdo ditë", (6, 28, 1)),
]


@pytest.mark.parametrize("text,when", MASSIVE)
def test_massive_sentences(text, when):
    assert start(text).datetime() == datetime(2017, *when)


@pytest.mark.parametrize("text,when", [
    ("në orën 8 të mbrëmjes", (6, 27, 20)),
    ("në ora 5 të mbrëmjes", (6, 27, 17)),
    ("në orën 10:15 të mbrëmjes", (6, 27, 22, 15)),
    ("në orën 11:55 të paradites", (6, 28, 11, 55)),
    ("në orën 10 paradite", (6, 28, 10)),
    ("në orën 2 të pasdites", (6, 27, 14)),
    ("në orën 3 pasdite", (6, 27, 15)),
    ("në orën 5:00 mbasdite", (6, 27, 17)),
    ("dy pasdite", (6, 27, 14)),
    ("në orën një pasdite", (6, 28, 13)),
    ("në një pasdite", (6, 28, 13)),
    ("në orën tetë në mbrëmje", (6, 27, 20)),
    ("në tetë e gjysmë të mëngjesit", (6, 28, 8, 30)),
    ("tetë pa çerek të mbrëmjes", (6, 27, 19, 45)),
    ("në orën tetë", (6, 27, 20)),
    ("në orën 14:30", (6, 27, 14, 30)),
    ("në orën 12 të mesditës", (6, 28, 12)),
    ("ora 12 e mesditës", (6, 28, 12)),
    ("në orën 1 të mesditës", (6, 28, 13)),
])
def test_forms_of_the_day_part(text, when):
    span, rest = parse(text)
    assert (span.start.datetime(), rest) == (datetime(2017, *when), "")


@pytest.mark.parametrize("text,when", [
    ("në orën 3 të natës", (6, 28, 3)),
    ("një e natës", (6, 28, 1)),
    ("në orën 6 të natës", (6, 27, 18)),
    ("në orën 7 të natës", (6, 27, 19)),
    ("në orën 8 të natës", (6, 27, 20)),
    ("në orën 11 të natës", (6, 27, 23)),
    ("në orën 12 të natës", (6, 28, 0)),
    ("në orën 3 natën", (6, 28, 3)),
    ("nesër në orën 11 natën", (6, 28, 23)),
])
def test_an_hour_at_night_reads_as_with_the_nominative(text, when):
    assert start(text).datetime() == datetime(2017, *when)
    if text.startswith("në orën "):
        nominative = text.replace("në orën", "ora").replace("të natës", "e natës")
        assert start(nominative).datetime() == datetime(2017, *when)


@pytest.mark.parametrize("text", ["në 12 të mbrëmjes", "ora 12 e darkës", "në orën 12 në mbrëmje"])
def test_twelve_in_the_evening_is_midnight(text):
    assert start(text).datetime() == datetime(2017, 6, 28)


@pytest.mark.parametrize("text,first,last", [
    ("nga dhjetë pasdite deri në nëntë të mëngjesit", (6, 27, 22), (6, 28, 9, 1)),
    ("nga ora 8 e mëngjesit deri në ora 5 të mbrëmjes", (6, 28, 8), (6, 28, 17, 1)),
    ("sot pasdite nga ora dy deri në orën katër", (6, 27, 14), (6, 27, 16, 1)),
    ("a kam se ku të shkoj midis tetë të mëngjesit dhe pesë pasdite sot", (6, 27, 8), (6, 27, 17, 1)),
    ("midis orës dhjetë pasdite dhe nëntë të mëngjesit përgjigju të gjithë emaileve të marra",
     (6, 27, 22), (6, 28, 9, 1)),
])
def test_a_range_of_hours_reads_both_ends(text, first, last):
    s, e = start_end(text)
    assert (s.datetime(), e.datetime()) == (datetime(2017, *first), datetime(2017, *last))


@pytest.mark.parametrize("text", ["midis e hënë dhe e premte", "nga e hënë deri e premte"])
def test_a_range_of_weekdays_is_the_next_one(text):
    s, e = start_end(text)
    assert (s.datetime(), e.datetime()) == (datetime(2017, 7, 3), datetime(2017, 7, 8))


@pytest.mark.parametrize("text,day", [("pasdite", 27), ("këtë pasdite", 27), ("nesër pasdite", 28)])
def test_the_afternoon_without_an_hour_is_its_band(text, day):
    s, e = start_end(text)
    assert (s.datetime(), e.datetime()) == (datetime(2017, 6, day, 12), datetime(2017, 6, day, 18))


@pytest.mark.parametrize("text,first,last", [
    ("cilat janë lajmet këtë mëngjes", 4, 12),
    ("më duhet të mbaj një çadër këtë mbrëmje", 18, 24),
])
def test_this_morning_and_this_evening_are_their_bands(text, first, last):
    s, e = start_end(text)
    day = datetime(2017, 6, 27)
    assert (s.datetime() - day, e.datetime() - day) == (timedelta(hours=first), timedelta(hours=last))


@pytest.mark.parametrize("text,when", [
    ("sonte në nëntë", (6, 27, 21)),
    ("sonte në nëntë të darkës", (6, 27, 21)),
    ("sonte ora 9 e darkës", (6, 27, 21)),
    ("sonte në orën 11 të natës", (6, 27, 23)),
    ("sonte në orën 12", (6, 28, 0)),
    ("sonte në orën 2", (6, 28, 2)),
    ("në orën dy këtë pasdite", (6, 27, 14)),
    ("ora dy këtë pasdite", (6, 27, 14)),
    ("në 2 këtë pasdite", (6, 27, 14)),
    ("këtë pasdite në orën dy", (6, 27, 14)),
    ("në orën tetë këtë mbrëmje", (6, 27, 20)),
    ("këtë mbrëmje në orën tetë", (6, 27, 20)),
    ("këtë mëngjes në orën tetë", (6, 27, 8)),
    ("ora 8 këtë mëngjes", (6, 27, 8)),
    ("në orën 2 këtë natë", (6, 28, 2)),
    ("në orën nëntë këtë natë", (6, 27, 21)),
    ("sonte në orën 2 të natës", (6, 28, 2)),
    ("sonte në dy të natës", (6, 28, 2)),
])
def test_a_part_of_today_beside_the_hour(text, when):
    span, rest = parse(text)
    assert (span.start.datetime(), rest) == (datetime(2017, *when), "")


@pytest.mark.parametrize("text", [
    "natën e mirë",
    "këtë natë të Krishtlindjes",
    "një natë",
    "lexo audiolibrin një natë pa hënë",
    "si është një natë në tiranë",
    "shkova në plazh një pasdite",
    "kaluam një pasdite të mrekullueshme",
    "një paradite",
    "një mbasdite",
    "dy orë",
    "dy orë të mëngjesit",
    "të mëngjesit",
    "në orën",
    "kemi tre fëmijë në mëngjes",
    "sonte në nëntë të mëngjesit",
])
def test_no_clock_without_an_hour(text):
    nomatch(text)


@pytest.mark.parametrize("text,when", [
    ("ora 8 e mëngjesit", (6, 28, 8)),
    ("ora 9 e darkës", (6, 27, 21)),
    ("7 e 25 e mëngjesit", (6, 28, 7, 25)),
    ("e mesditës", (6, 28, 12)),
    ("më 3 mars", (3, 3)),
])
def test_forms_with_the_nominative_and_dates(text, when):
    year = 2018 if len(when) == 2 else 2017
    assert start(text).datetime() == datetime(year, *when)
