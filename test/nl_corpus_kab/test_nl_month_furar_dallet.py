# -*- coding: utf-8 -*-
"""Kabyle "furaṛ" (February) from Dallet 1982, Dictionnaire kabyle-français,
p. 219: "furaṛ ... Février du calendrier agricole traditionnel solaire".

Gold is calendar arithmetic from the anchor, Tuesday 2017-06-27: February has
passed in 2017, so the next one is 2018-02-01 up to 2018-03-01.
"""
import pytest

from ._corpus import span, nomatch

FEB = ("2018-02-01", "2018-03-01")


def _bounds(text):
    s = span(text)
    f = lambda d: f"{d.year:04d}-{d.month:02d}-{d.day:02d}"
    return f(s.start), f(s.end)


@pytest.mark.parametrize("text", [
    "Ixf n furaṛ, ad nerzu ɣer yimawlan-nneɣ di taddart.",
    "furaṛ",
    "Furaṛ",
    "deg furaṛ ad nruḥ ɣer taddart",
    "ixf n furaṛ",
])
def test_furaṛ_is_february(text):
    assert _bounds(text) == FEB


def test_fur_alone_is_no_month():
    nomatch("ad fur")
