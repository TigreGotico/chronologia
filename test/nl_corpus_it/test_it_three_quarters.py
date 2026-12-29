# -*- coding: utf-8 -*-
"""it: "e tre quarti" after the hour is forty-five minutes past it.

Italian names the minutes after the hour with "e": "le nove e un quarto" is
21:15 (a lone hour takes its next twelve-hour reading, ruling 17).  "e tre
quarti" is the same construction at three quarters of an hour: "le nove e tre
quarti" is 21:45, not 21:03 with "quarti" left over.

Source: GDLI, s.v. "quarto" ("E un quarto; e tre quarti: nelle indicazioni
dell'ora, quindici o quarantacinque minuti oltre le ore intere"), and Crusca
consulenza 24272, quoting Zingarelli 2022 s.v. quarto ("sono le nove e tre
quarti, o le dieci meno un quarto").  These are the citations the locale's
spoken.json already carries for this form.

Anchor: Tuesday 2017-06-27 13:04.
"""
import pytest

from ._corpus import ANCHOR, AstroDate, parse, span
from ruling17 import moved

_QUARTER_TO = [
    ("le nove e tre quarti", 2017, 6, 27, 21, 45),
    ("alle nove e tre quarti", 2017, 6, 27, 21, 45),
    ("le nove e tre quarti di sera", 2017, 6, 27, 21, 45),
    # 15:45 is still ahead of the anchor
    ("le tre e tre quarti", 2017, 6, 27, 15, 45),
    # a lone hour 1 takes its next twelve-hour reading at or after the anchor
    # (ruling 17): 01:45 has passed at 13:04, 13:45 has not, as "l'una e un
    # quarto" reads 13:15
    ("l'una e tre quarti", 2017, 6, 27, 13, 45),
    ("una e tre quarti", 2017, 6, 27, 13, 45),
    # "di mattina" pins the morning; 08:45 has passed, so tomorrow
    ("alle otto e tre quarti di mattina", 2017, 6, 28, 8, 45),
]


@pytest.mark.parametrize("text,y,mo,d,h,mi", _QUARTER_TO)
def test_three_quarters_past_the_hour(text, y, mo, d, h, mi):
    assert span(text).start == moved(AstroDate(y, mo, d, h, mi), ANCHOR)


@pytest.mark.parametrize("text", [
    "le nove e tre quarti",
    "le tre e tre quarti",
    "le nove e tre quarti di sera",
    "alle otto e tre quarti di mattina",
])
def test_three_quarters_leaves_nothing_over(text):
    r = parse(text)
    assert r is not None
    assert r[1] == "", f"{text!r} left {r[1]!r} over"


@pytest.mark.parametrize("text,y,mo,d,h,mi", [
    ("le nove e un quarto", 2017, 6, 27, 21, 15),
    ("le nove meno un quarto", 2017, 6, 27, 20, 45),
    ("le nove e mezza", 2017, 6, 27, 21, 30),
])
def test_other_clock_fractions_unchanged(text, y, mo, d, h, mi):
    assert span(text).start == moved(AstroDate(y, mo, d, h, mi), ANCHOR)
