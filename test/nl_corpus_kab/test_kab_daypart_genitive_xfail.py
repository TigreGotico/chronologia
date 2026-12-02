# -*- coding: utf-8 -*-
"""A daypart phrase followed by the genitive "n" and a noun is no reading.

TigreGotico/chronologia#1683.  "Lmilad" as Christmas has no source, so the
expected value is no reading, not 2017-12-24.  Anchor Tuesday 2017-06-27.
"""
import pytest

from chronologia import extract_timespan

from ._corpus import ANCHOR, LANG


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="TigreGotico/chronologia#1683")
def test_night_noun_phrase_is_no_reading():
    text = "Nebɣa ad nemlil akk ɣer wexxam n yemma i yimensi n yiḍ n Lmilad d-iteddun."
    assert extract_timespan(text, LANG, ANCHOR) is None
