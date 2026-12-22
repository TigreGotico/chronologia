"""A weekday before "morgen" names that weekday's morning, nb.

The apposed weekday follows the day word ("i morgen, søndag").  Before it,
"morgen" is the noun: Bokmålsordboka "mandag" and "tirsdag" give "mandag
morgen" and "tirsdag morgen" (https://ordbokene.no/bm/36806,
https://ordbokene.no/bm/61112), NAOB "søndag" gives "søndag morgen"
(https://naob.no/ordbok/s%C3%B8ndag).  The phrase is the weekday's 06:00 band
start (Unicode CLDR 47, locale no).

Anchors Saturday 2026-10-17 and Monday 2026-10-19, 12:00.  Gold is datetime
arithmetic on the anchor: the next Tuesday is 3 days after the Saturday and
1 day after the Monday, the next Sunday 1 day after the Saturday.
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import ad, parse

SATURDAY = datetime(2026, 10, 17, 12, 0)
MONDAY = datetime(2026, 10, 19, 12, 0)


@pytest.mark.parametrize("text,anchor,offset,rest", [
    ("tirsdag morgen", SATURDAY, 3, ""),
    ("søndag morgen", SATURDAY, 1, ""),
    ("tirsdag morgen", MONDAY, 1, ""),
])
def test_weekday_before_morgen_is_its_morning(text, anchor, offset, rest):
    day = anchor.replace(hour=6) + timedelta(days=offset)
    r = parse(text, anchor)
    assert r is not None, f"{text!r} did not parse"
    assert r[0].start == ad(day)
    assert r[1] == rest
