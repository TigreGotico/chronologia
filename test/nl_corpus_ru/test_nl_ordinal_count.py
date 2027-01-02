# -*- coding: utf-8 -*-
"""Ordinal counting from the anchor (ru). "weekend after next" = skip one
weekend, take the following one. Anchor 2017-06-27 (Tue, weekend_start Sat);
this week's weekend is 2017-07-01/02, so after-next is 2017-07-15 (+2 weeks)."""
from datetime import timedelta
from ._corpus import span


def test_weekend_after_next():
    s = span("выходные после следующих")
    assert (s.start.year, s.start.month, s.start.day) == (2017, 7, 15)
    assert s.width == timedelta(days=2)
