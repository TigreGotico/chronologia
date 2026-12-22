"""French numbers that name no clock (issues #1568 and #1593).

Sources:

* Larousse, conjugaison du verbe "avoir": "il a" is the 3rd person singular
  present.  Unaccented "a" is the verb; the clock preposition is "à"
  (Académie française, 9th edition, s.v. "à").
* TLFi (CNRTL) s.v. "en", duration sense: "Il a fait le trajet en deux heures".
  "en N heures" counts hours.
* TLFi s.v. "entre": "Entre ... et ..." marks the two limits of an interval.

Expected values are hand-computed from the calendar, never read back from the
parser.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, ad, nomatch, parse

THU = datetime(2026, 11, 26, 10, 0)   # a Thursday


@pytest.mark.parametrize("text", [
    "il a 8 ans",
    "il a huit ans",
    "il a huit chats et quinze chiens",
    "elle a vingt euros",
    "on a 3 enfants",
    "il a fini en huit heures",
    "en huit heures",
    "en 8 heures",
])
def test_no_clock_in_text_with_no_date(text):
    nomatch(text)


def test_trap_clock_preposition_with_accent_still_reads():
    # 13:04 has passed 08:00, so "à 8h" is 08:00 tomorrow, 28 June 2017
    r = parse("à 8h")
    assert (r.span.start, r.span.end) == (ad(datetime(2017, 6, 28, 8, 0)),
                                          ad(datetime(2017, 6, 28, 8, 1)))


def test_trap_weekday_at_clock_still_reads():
    # Thursday 26 November 2026 10:00: 08:00 has passed, so the next Thursday
    r = parse("jeudi à huit heures", THU)
    assert (r.span.start, r.span.end) == (ad(datetime(2026, 12, 3, 8, 0)),
                                          ad(datetime(2026, 12, 3, 8, 1)))


@pytest.mark.parametrize("text, upper", [
    ("entre 8 jours et 15 jours", timedelta(days=15)),
    ("entre 3 heures et 5 heures", timedelta(hours=5)),
    ("entre 10 minutes et 20 minutes", timedelta(minutes=20)),
])
def test_between_two_lengths_reads_the_upper_bound(text, upper):
    assert extract_duration(text, "fr").duration == upper


@pytest.mark.parametrize("text, total", [
    # no "entre": the "et" joins the parts of one length
    ("deux heures et quinze minutes", timedelta(hours=2, minutes=15)),
    ("3 jours et 2 heures", timedelta(days=3, hours=2)),
])
def test_trap_and_without_between_still_sums(text, total):
    assert extract_duration(text, "fr").duration == total


@pytest.mark.xfail(strict=True, reason="#1568: bare 'de 8 à 15' reads 15:00")
def test_bare_number_range_is_no_clock():
    nomatch("le match de 8 à 15")


@pytest.mark.xfail(strict=True,
                   reason="#1568: weekday with a clock range loses the range")
def test_weekday_with_clock_range():
    # Monday after Thursday 3 December 2026 is 7 December
    r = parse("lundi de 10h à 11h", datetime(2026, 12, 3, 9))
    assert (r.span.start, r.span.end) == (ad(datetime(2026, 12, 7, 10, 0)),
                                          ad(datetime(2026, 12, 7, 11, 0)))
