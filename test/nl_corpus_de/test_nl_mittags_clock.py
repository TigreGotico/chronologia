"""«mittags» after a clock puts the hour on the side of noon it is nearer.

DWDS, «mittags»: «am Mittag»; DWDS, «Uhr», Bedeutung 2: «Punkt zwölf Uhr
mittags».  Gold is calendar arithmetic on the anchor (Tuesday 2017-06-27
13:04): 11:00, noon and 13:00 have passed, so all fall on Wednesday;
14:00 is still ahead on Tuesday.
"""
import pytest

from ._corpus import start


@pytest.mark.parametrize("text, hour", [
    ("Um zwölf Uhr mittags läutet die Kirchenglocke.", 12),
    ("Um 12 Uhr mittags gibt es Suppe.", 12),
    ("Um ein Uhr mittags macht der Laden zu.", 13),
    ("Um elf Uhr mittags kommt der Postbote.", 11),
])
def test_mittags_after_a_clock(text, hour):
    got = start(text)
    assert (got.month, got.day, got.hour, got.minute) == (6, 28, hour, 0)


def test_two_oclock_mittags_is_this_afternoon():
    got = start("Um zwei Uhr mittags beginnt die Probe.")
    assert (got.month, got.day, got.hour, got.minute) == (6, 27, 14, 0)
