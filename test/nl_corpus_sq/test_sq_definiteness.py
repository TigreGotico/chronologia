"""Definiteness and case on the counted noun, construction by construction.

Albanian does not have one word for "day" that fits everywhere.  ``pas``
governs the ablative, ``më parë``/``para`` leave the noun indefinite,
``këtë``/``çdo`` take it bare, and only the fused ``e kaluar`` /
``e ardhshëm`` frame puts it in the definite accusative.  The gold below is
CLDR 47's ``dateFields.json`` for ``sq`` (which spells one pattern per
construction) cross-checked against en.wiktionary.org's declension tables.
"""
import pytest

from ._corpus import start, start_end


@pytest.mark.parametrize("text,days", [
    ("pas një dite", 1), ("pas tri ditësh", 3), ("pas shtatë ditësh", 7),
])
def test_the_ablative_after_pas_parses(text, days):
    from datetime import timedelta

    from ._corpus import ANCHOR
    assert start(text).day == (ANCHOR + timedelta(days=days)).day


@pytest.mark.parametrize("text,days", [
    ("një ditë më parë", 1), ("tri ditë më parë", 3),
    ("shtatë ditë më parë", 7),
])
def test_the_indefinite_before_more_pare_parses(text, days):
    from datetime import timedelta

    from ._corpus import ANCHOR
    assert start(text).day == (ANCHOR - timedelta(days=days)).day


@pytest.mark.parametrize("text,first_of_month", [
    ("këtë muaj", 6), ("muajin e kaluar", 5), ("muajin e ardhshëm", 7),
])
def test_the_bare_and_definite_month_frames_parse(text, first_of_month):
    s, _ = start_end(text)
    assert (s.month, s.day) == (first_of_month, 1)


def test_the_bare_noun_and_the_definite_noun_are_different_words():
    """"këtë javë" and "javën e ardhshme" name adjacent weeks with DIFFERENT
    forms of the same noun; a locale shipping one form everywhere would parse
    only one of the two."""
    this_week, _ = start_end("këtë javë")
    next_week, _ = start_end("javën e ardhshme")
    assert (this_week.year, this_week.month, this_week.day) == (2017, 6, 26)
    assert (next_week.year, next_week.month, next_week.day) == (2017, 7, 3)
