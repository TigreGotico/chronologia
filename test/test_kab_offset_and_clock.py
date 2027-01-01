# -*- coding: utf-8 -*-
"""kab "deg N wussan ɣef <hour> n tmeddit": in N days, at the hour.

Anchor: Tuesday 2017-06-27 13:04.  The count takes the plural noun with no
"n" in Hanoteau (1906), Essai de grammaire kabyle: "sin oussan" (two days),
"thletha oussan" (three days), "seltsa oussan" (six days), "sebaa oussan"
(seven days).  A phrase that names a day and a clock, where only one part
can be read, has no reading: the other part would come from the anchor.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)

READ = [
    ("Tamezgunt n taddart ad tebdu deg sin wussan ɣef sebɛa n tmeddit.",
     datetime(2017, 6, 29, 19, 0)),
    ("Ad nemlil deg tlata wussan ɣef sebɛa n tmeddit, ur ttɛeṭṭil ara.",
     datetime(2017, 6, 30, 19, 0)),
    ("Ad nemlil deg ṛebɛa wussan ɣef tesɛa n yiḍ, ur ttɛeṭṭil ara.",
     datetime(2017, 7, 1, 21, 0)),
    ("Tiddukla n taddart ad tejmeɛ deg xemsa wussan ɣef ṛebɛa n tmeddit.",
     datetime(2017, 7, 2, 16, 0)),
    ("Tamsirt n uzawan ad tebdu deg seṭṭa wussan ɣef xemsa n tmeddit, ihi ur tettɛeṭṭileḍ ara.",
     datetime(2017, 7, 3, 17, 0)),
    # "seld N wussan": native answer, marker_future.voc
    ("Tirni n yilmeẓyen ad tebdu seld xemsa wussan ɣef seṭṭa n tmeddit deg uxxam n yidles.",
     datetime(2017, 7, 2, 18, 0)),
]


@pytest.mark.parametrize("text, when", READ)
def test_offset_and_clock(text, when):
    found = extract_timespan(text, "kab", ANCHOR)
    assert found is not None, f"no reading for {text!r}"
    assert found.span.start.datetime() == when


NO_SOURCE = "kab form with no saved source; ask the native reviewer"

DECLINED = [
    # "ɣef ssaɛa N" (at hour N): no source prints the hour noun before the count
    ("Tamlilt n wegraw n tejmaɛt ad tili deg seṭṭa wussan, ɣef ssaɛa ṛebɛa n tmeddit.",
     datetime(2017, 7, 3, 16, 0)),
    # "ɣer" as the clock "at": Dallet p. 620 gives only «vers»
    ("Ad nemlil deg tlata wussan ɣer sebɛa n tmeddit, ur ttɛeṭṭil ara.",
     datetime(2017, 6, 30, 19, 0)),
    # "seg N wussan" as "in N days"
    pytest.param("Tamlilt n twacult ad tili seg sin wussan ɣef sebɛa n tmeddit, ihi heggit iman-nwen.",
     datetime(2017, 6, 29, 19, 0), marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=NO_SOURCE)),
    # "telt" as a lone "three" before a noun
    pytest.param("Imeddukal-nneɣ ad d-mlilen deg telt wussan ɣef ɛecṛa n yiḍ zdat lǧameɛ n taddart.",
     datetime(2017, 6, 30, 22, 0), marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=NO_SOURCE)),
]


@pytest.mark.parametrize("text, when", DECLINED)
def test_one_part_unread_gives_no_reading(text, when):
    assert extract_timespan(text, "kab", ANCHOR) is None


@pytest.mark.parametrize("text, when", DECLINED)
def test_one_part_unread_reads_later(text, when):
    found = extract_timespan(text, "kab", ANCHOR)
    assert found is not None, f"no reading for {text!r}"
    assert found.span.start.datetime() == when


def test_deffir_before_a_count_is_no_offset():
    # Dallet p. 132 gives "deffir" as spatial only, and the native answer
    # (marker_future.voc) refuses it: "Bare deffir N wussan shouldn't be added
    # as a future offset".
    assert extract_timespan(
        "Ad nemlil ar teflut n tsednan deffir ṛebɛa wussan ɣef xemsa n tmeddit.",
        "kab", ANCHOR) is None


def test_offset_alone():
    found = extract_timespan("deg 3 wussan", "kab", ANCHOR)
    assert found is not None, "no reading for 'deg 3 wussan'"
    assert found.span.start.datetime() == datetime(2017, 6, 30, 13, 4)


def test_counted_days_with_relative_clause_are_no_offset():
    found = extract_timespan(
        "Gma d nekk ad nesseɣ axxam n jeddi deg sebɛa wussan i d-yeqqimen i yennayer.",
        "kab", ANCHOR)
    assert found is not None
    assert found.span.start.datetime() == datetime(2018, 1, 1)


def test_story_opener_one_day_is_no_date():
    assert extract_timespan("Deg yiwen wass, yekcem s axxam.", "kab",
                            ANCHOR) is None


def test_story_opener_guard_stays_in_kabyle():
    # Danish "om en dag" is "in one day"; kab "deg yiwen wass" is no date.
    found = extract_timespan("Om en dag lander min søster i København.",
                             "da", ANCHOR)
    assert found is not None
    assert found.span.start.datetime() == datetime(2017, 6, 28, 13, 4)


def test_day_and_clock_guard_stays_in_kabyle():
    # Catalan sets no "day_and_clock_apart" guard, so the offset stands.
    found = extract_timespan(
        "La meva àvia diu que d'aquí a cinc dies podrem collir les primeres tomaques de l'hort.",
        "ca", ANCHOR)
    assert found is not None
    assert found.span.start.datetime() == datetime(2017, 7, 2, 13, 4)
