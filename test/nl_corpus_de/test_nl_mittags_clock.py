"""«mittags» after twelve o'clock names noon.

DWDS, «Uhr», Bedeutung 2: «Punkt zwölf Uhr mittags»; DWDS, «mittags»: «am
Mittag».  Only twelve is sourced, so beside any other hour «mittags» decides
nothing and the hour reads as if it stood alone.  Gold is calendar arithmetic
on the anchor (Tuesday 2017-06-27 13:04): noon has passed, so it is
Wednesday noon.
"""
import pytest

from ._corpus import start


@pytest.mark.parametrize("text", [
    "Um zwölf Uhr mittags läutet die Kirchenglocke.",
    "Um 12 Uhr mittags gibt es Suppe.",
])
def test_twelve_mittags_is_noon(text):
    got = start(text)
    assert (got.month, got.day, got.hour, got.minute) == (6, 28, 12, 0)


@pytest.mark.parametrize("hour", ["sechs", "elf", "ein"])
def test_mittags_moves_no_other_hour(hour):
    assert start(f"Um {hour} Uhr mittags kommt er.") == start(
        f"Um {hour} Uhr kommt er.")
