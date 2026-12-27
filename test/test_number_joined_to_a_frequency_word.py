"""A number or a prefix written onto a frequency word: de "14-täglich".

Duden, s.v. "-täglich", "-wöchentlich", "-monatlich" and "-jährlich": the number counts
the periods between two times.  "-tägig" names a length.  The joined words of a locale
without such a source give no rule, because "2-weekly" is not every week.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got if got is None else (got[0].to_string(), got[1])


@pytest.mark.parametrize("text, lang, expected", [
    ("14-täglich", "de", ("FREQ=WEEKLY;INTERVAL=2", "")),
    ("14\u2011täglich", "de", ("FREQ=WEEKLY;INTERVAL=2", "")),
    ("14täglich", "de", ("FREQ=WEEKLY;INTERVAL=2", "")),
    ("14-täglich dienstags", "de", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("dienstags 14-täglich um 9 Uhr", "de",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;BYHOUR=9", "")),
    ("6-täglich", "de", ("FREQ=DAILY;INTERVAL=6", "")),
    ("mittwochs 3-wöchentlich Müll rausbringen", "de",
     ("FREQ=WEEKLY;INTERVAL=3;BYDAY=WE", "Müll rausbringen")),
    ("3-monatlich am 5.", "de", ("FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=5", "")),
    ("8-jährlich", "de", ("FREQ=YEARLY;INTERVAL=8", "")),
    ("sechstäglich", "de", ("FREQ=DAILY;INTERVAL=6", "")),
    ("achttäglich", "de", ("FREQ=DAILY;INTERVAL=8", "")),
    ("sechswöchentlich dienstags", "de", ("FREQ=WEEKLY;INTERVAL=6;BYDAY=TU", "")),
    ("dreimonatlich", "de", ("FREQ=MONTHLY;INTERVAL=3", "")),
    ("2-wekelijks op dinsdag", "nl", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("tweemaandelijks", "nl", ("FREQ=MONTHLY;INTERVAL=2", "")),
    ("2-jaarlijks", "nl", ("FREQ=YEARLY;INTERVAL=2", "")),
])
def test_the_number_counts_the_periods(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang", [
    # a range of periods is no one rhythm
    ("2- bis 3-täglich", "de"), ("1-2-täglich", "de"),
    ("zwei- bis dreiwöchentlich", "de"), ("0-täglich", "de"),
    ("3 bis 4-wöchentlich", "de"), ("2 oder 3-wöchentlich", "de"),
    ("2 bis 3-wöchentlich dienstags", "de"), ("2 tot 3-wekelijks", "nl"),
    ("2 of 3-wekelijks", "nl"), ("montags 2 oder 3-täglich", "de"),
    # a length
    ("14-tägiger Urlaub", "de"), ("eine 3-wöchige Reise", "de"),
    ("3-monatige Probezeit", "de"), ("een 14-daags verblijf", "nl"),
    # no reader takes "half" or "a quarter"
    ("halbjährlich", "de"), ("vierteljährlich", "de"), ("halb-jährlich", "de"),
    ("halfjaarlijks", "nl"),
    ("2-weekly", "en"), ("2-weekly on tuesdays", "en"), ("3-monthly", "en"),
    ("semi-weekly", "en"), ("bi-monthly on mondays", "en"),
    ("14-dagelijks", "nl"), ("2-ukentlig", "nb"), ("14-dagligt", "da"),
    ("2-veckovis", "sv"), ("2-tygodniowo", "pl"), ("14-denně", "cs"),
    ("2-hetente", "hu"), ("four-weekly on mondays", "en"),
    ("on mondays, semi-weekly", "en"), ("montags 2- bis 3-täglich", "de"),
])
def test_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.parametrize("text, lang, expected", [
    ("fortnightly on tuesdays", "en", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("on tuesdays, biweekly", "en", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("bi-weekly meeting on mondays at 9", "en",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;BYHOUR=9", "meeting")),
    ("dienstags vierzehntäglich", "de", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("keddenként kéthetente", "hu", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    # the word belongs to another clause or another word
    ("on mondays we meet and fortnightly we eat out", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "we meet and fortnightly we eat out")),
    ("on mondays i get paid fortnightly", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "i get paid fortnightly")),
])
def test_every_two_weeks_on_a_weekday(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("COVID-19 täglich testen", "de", ("FREQ=DAILY", "COVID-19 testen")),
    ("Raum 14 - täglich geöffnet", "de", ("FREQ=DAILY", "Raum 14 geöffnet")),
    ("2-mal täglich", "de", ("FREQ=DAILY", "2-mal")),
    ("once-daily medication", "en", ("FREQ=DAILY", "once medication")),
    ("alle 14 Tage", "de", ("FREQ=DAILY;INTERVAL=14", "")),
])
def test_a_number_that_is_not_joined_keeps_the_rule(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("on tuesdays at 9 send the bi-monthly report", "en",
     ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=9", "send the bi-monthly report")),
    ("on mondays read the semi-weekly newsletter", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "read the semi-weekly newsletter")),
    ("wir treffen uns montags, die Pumpe wird 2- bis 3-täglich geprüft", "de",
     ("FREQ=WEEKLY;BYDAY=MO", "wir treffen uns die Pumpe wird 2- bis 3-täglich geprüft")),
])
def test_an_unread_word_of_another_clause_keeps_the_weekday(text, lang, expected):
    assert rule(text, lang) == expected
