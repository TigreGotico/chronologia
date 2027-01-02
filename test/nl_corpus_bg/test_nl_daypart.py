# -*- coding: utf-8 -*-
"""Bulgarian time-of-day dayparts (CLDR 47 day-period bands, locale bg).

On ``dev`` these deictic phrases SILENTLY returned the whole day and stranded
the daypart word; this file pins the correct CLDR band. Bands and the cited
single-token surfaces are wired in chronologia/dayparts.py and the
``daypart_*_bg.voc`` vocabulary. Anchor: Tuesday 2017-06-27 13:04.
"""
from datetime import datetime

import pytest

from chronologia.astrodate import BASIS_RECONSTRUCTED

from ._corpus import AstroDate, parse, span  # noqa: F401

#: pinned to the mission anchor (Tuesday 13:04) so the asserted bands are
#: reproducible regardless of the corpus helper's own default anchor.
A = datetime(2017, 6, 27, 13, 4)


_BANDS = [
    # CLDR: morning1 of bg is 04:00 to 11:00
    pytest.param('днес сутрин', AstroDate(2017, 6, 27, 4, 0), AstroDate(2017, 6, 27, 11, 0),
                 marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason="https://github.com/TigreGotico/chronologia/issues/2743")),
    ('вчера вечер', AstroDate(2017, 6, 26, 18, 0), AstroDate(2017, 6, 26, 22, 0)),
    ('утре следобед', AstroDate(2017, 6, 28, 14, 0), AstroDate(2017, 6, 28, 18, 0)),
    ('нощем', AstroDate(2017, 6, 27, 22, 0), AstroDate(2017, 6, 28, 4, 0)),
]


@pytest.mark.parametrize("text,start,end", _BANDS)
def test_daypart_band(text, start, end):
    s = span(text, A)
    assert (s.start, s.end) == (start, end), f"{text!r} resolved to {s}"
    assert s.basis == BASIS_RECONSTRUCTED, f"{text!r} basis {s.basis!r}"


@pytest.mark.parametrize("text", ['', '   ', '!!!', 'zzz qqq', '1234567890'])
def test_adversarial_never_raises(text):
    parse(text, A)
