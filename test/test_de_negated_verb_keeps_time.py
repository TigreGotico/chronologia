"""German «nicht» before a time phrase that ends in an infinitive negates the
verb, not the time ("sollte nicht um 18 Uhr einschalten").  A contrast
(«sondern») or a clause that ends on the time keeps the exclusion.

Anchor: Tuesday 2017-06-27 13:04 at UTC+01:00.  Values by hand: 18 Uhr is the
same day at 18:00+01:00; «am Montag» is Monday 2017-07-03.
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import Reason
from chronologia.extract import extract_timespan

CET = timezone(timedelta(hours=1))
ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=CET)
SIX_PM = "2017-06-27T18:00"
MONDAY = "2017-07-03T00:00"

READS = [
    ("Wer die Podiumsdiskussion zur Zukunft der Stadtbibliothek verpassen möchte, "
     "sollte besser nicht um 18 Uhr CET einschalten.", SIX_PM),
    ("Du solltest nicht um 18 Uhr anrufen", SIX_PM),
    ("Bitte nicht um 18 Uhr klingeln", SIX_PM),
    ("Wir können leider nicht um 18 Uhr anfangen", SIX_PM),
    ("Du darfst nicht um 18 Uhr kommen", SIX_PM),
    ("Er will nicht um 18 Uhr aufstehen", SIX_PM),
    ("Ich möchte nicht um 18 Uhr essen", SIX_PM),
    ("Sie können nicht um 18 Uhr abreisen", SIX_PM),
    ("Wir sollten nicht um 18 Uhr beginnen", SIX_PM),
    ("Man sollte nicht am Montag arbeiten", MONDAY),
]

STILL_REFUSED = [
    "nicht am Montag",
    "nicht am Montag, sondern am Dienstag",
    "nicht um 18 Uhr, sondern um 19 Uhr",
    "Du solltest nicht um 18 Uhr sondern um 19 Uhr anrufen",
    "Ich möchte nicht um 18 Uhr essen, sondern um 19 Uhr",
    "Nicht um 18 Uhr",
    "Treffen nicht am Montag",
    "Er kommt nicht am Montag",
    "Das ist nicht um 18 Uhr",
    "Nicht morgen, sondern übermorgen",
    "nicht morgen",
    "außer am Montag",
    "Das Treffen findet nicht um 18 Uhr statt",
    "Ich habe nicht am Montag Zeit",
]


@pytest.mark.parametrize("refuse", [frozenset(Reason), frozenset()])
@pytest.mark.parametrize("text,want", READS)
def test_negated_verb_keeps_the_time(text, want, refuse):
    got = extract_timespan(text, "de", ANCHOR, refuse=refuse)
    assert got is not None and got.span.start.isoformat()[:16] == want


@pytest.mark.parametrize("text", STILL_REFUSED)
def test_negated_time_stays_refused(text):
    assert extract_timespan(text, "de", ANCHOR) is None


def test_bounds_still_resolve():
    got = extract_timespan("ich komme nicht vor 18 Uhr", "de", ANCHOR)
    assert got.span.start.isoformat()[:16] == "2017-06-27T18:00"
    got = extract_timespan("nicht vor Montag", "de", ANCHOR)
    assert got.span.start.isoformat()[:10] == "2017-07-03"


def test_zone_of_the_issue_sentence_is_kept():
    got = extract_timespan("sollte besser nicht um 18 Uhr CET einschalten.", "de", ANCHOR)
    assert got.span.start == datetime(2017, 6, 27, 17, 0, tzinfo=timezone.utc)
    assert got.span.start.utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize("text", [
    "Wir können uns jeden Tag außer am Montag treffen",
    "Wir können uns jeden Tag außer Montag treffen",
    "Ich kann außer am Montag immer kommen",
    "Außer am Montag können wir uns treffen",
    "Ich kann jeden Tag ausser am Montag kommen",
    "Kein Montag ohne Kaffee trinken",
    "Nicht am Montag. Wir gehen am Dienstag schwimmen",
    "Bitte nicht am Montag. Ich muss da arbeiten",
    "Nicht um 18 Uhr! Wir wollen später essen",
    "Nicht um 18 Uhr; wir wollen später essen",
    "Nicht um 18 Uhr. Wir essen",
    "Nicht am Montag kommen, nur am Dienstag",
    "Nicht um 18 Uhr kommen, erst um 19 Uhr",
    "Nicht am Montag… wir gehen schwimmen",
    "Nicht am Montag – wir gehen schwimmen",
    "Nicht am Montag — wir wollen am Dienstag essen",
    "Nicht am Montag: wir gehen schwimmen",
    "Nicht am Montag (wir gehen schwimmen)",
    "nicht am montag wir gehen am dienstag schwimmen",
    "bitte nicht am montag ich muss arbeiten",
    "nicht um 18 uhr wir wollen später essen",
    "nicht am montag am dienstag können wir uns treffen",
    "nicht heute morgen",
    "bitte nicht heute morgen",
    "Ich komme nicht heute morgen",
    "nicht gestern morgen",
    "nicht am Freitag morgen",
    "nicht am montag morgen",
    "Ich komme nicht Montag morgen",
    "Wir sehen uns nicht am Dienstag morgen",
])
def test_an_exclusion_that_is_no_verb_negation_keeps_the_veto(text):
    assert extract_timespan(text, "de", ANCHOR) is None
