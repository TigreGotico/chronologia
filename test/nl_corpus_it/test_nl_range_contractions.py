"""Ranges with "a" and "da" joined to an article: "dalla mattina alla sera"."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

WEDNESDAY = datetime(2026, 6, 10, 9)


@pytest.mark.parametrize("text, start, end", [
    ("dalla mattina alla sera", "2026-06-10 06:00", "2026-06-11 00:00"),
    ("da venerdì alla fine della settimana", "2026-06-12 00:00", "2026-06-15 00:00"),
    ("da domani alla fine di questo mese", "2026-06-11 00:00", "2026-07-01 00:00"),
    ("dal 3 all'11 giugno", "2026-06-03 00:00", "2026-06-12 00:00"),
    ("dall'8 al 10 giugno", "2026-06-08 00:00", "2026-06-11 00:00"),
    ("dagli anni 80 agli anni 90", "1980-01-01 00:00", "2000-01-01 00:00"),
    ("da Natale all'Epifania", "2026-12-25 00:00", "2027-01-07 00:00"),
])
def test_range(text, start, end):
    span, remainder = extract_timespan(text, "it", WEDNESDAY)
    assert (span.start_datetime, span.end_datetime, remainder) == (
        datetime.fromisoformat(start), datetime.fromisoformat(end), "")


@pytest.mark.parametrize("text, start, remainder", [
    ("ricordami lunedì di andare alla posta alle 10", "2026-06-15 10:00",
     "ricordami di andare alla posta"),
    ("vado dai nonni domani alle 9", "2026-06-11 09:00", "vado dai nonni"),
    ("pranzo dalla nonna domenica a mezzogiorno", "2026-06-14 12:00", "pranzo dalla nonna"),
    ("sabato alla fine della partita alle 18", "2026-06-13 18:00", "alla fine della partita"),
])
def test_no_range_around_a_place(text, start, remainder):
    got = extract_timespan(text, "it", WEDNESDAY)
    assert (got.span.start_datetime, got.span.width.total_seconds(), got.remainder) == (
        datetime.fromisoformat(start), 60, remainder)
