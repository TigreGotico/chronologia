# -*- coding: utf-8 -*-
"""es "el cuarto de huéspedes" is the guest room, not a date.

Anchor: Tuesday 2017-06-27 13:04.  An ordinal or numeral before "de" and a
noun that names no month or year is no day of a month, so it does not
refuse the date elsewhere in the sentence.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("text, day", [
    ("Mi prima llega de Medellín dentro de dos días y ya le tengo listo el cuarto de huéspedes.",
     datetime(2017, 6, 29).date()),
    ("Mi prima llega de Medellín dentro de cinco días, así que toca arreglar el cuarto de huéspedes, parce.",
     datetime(2017, 7, 2).date()),
    ("Dentro de seis días llega mi prima desde Medellín, así que toca arreglar el cuarto de huéspedes.",
     datetime(2017, 7, 3).date()),
])
def test_offset_beside_guest_room(text, day):
    found = extract_timespan(text, "es-CO", ANCHOR)
    assert found is not None, f"no reading for {text!r}"
    assert found.span.start.datetime().date() == day
    assert "cuarto de huéspedes" in found.remainder

