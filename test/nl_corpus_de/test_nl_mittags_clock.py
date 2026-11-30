"""«mittags» after a clock names the noon half of the day.

DWDS, «mittags»: «am Mittag»; DWDS, «Uhr», Bedeutung 2: «Punkt zwölf Uhr
mittags».  Gold is calendar arithmetic on the anchor (Tuesday 2017-06-27
13:04): noon and 13:00 have passed, so both fall on Wednesday.
"""
import pytest

from ._corpus import start


@pytest.mark.parametrize("text, hour", [
    ("Um zwölf Uhr mittags läutet die Kirchenglocke.", 12),
    ("Um 12 Uhr mittags gibt es Suppe.", 12),
    ("Um ein Uhr mittags macht der Laden zu.", 13),
])
def test_mittags_after_a_clock(text, hour):
    got = start(text)
    assert (got.month, got.day, got.hour, got.minute) == (6, 28, hour, 0)
