"""A "week of" phrase before "en hverdag" is no lead.

Only ``marker_business_lead.voc`` entries of more than one token count as a
lead, so "Ugen med en hverdag mindre" ("the week with one weekday less")
names no date.
"""
from ._corpus import nomatch


def test_week_with_one_weekday_less_is_no_date():
    nomatch("Ugen med en hverdag mindre.")
