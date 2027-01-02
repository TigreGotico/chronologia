"""Ruling 1: "the month" at the end of a range is the month of its start date."""
from datetime import datetime

import pytest

from chronologia import extract_timespan


@pytest.mark.parametrize("lang, anchor, text, start, end", [
    ("en", "2026-06-15", "from july 3 to the end of the month", "2026-07-03", "2026-08-01"),
    ("en", "2027-01-01", "from july 3 to the end of the month", "2027-07-03", "2027-08-01"),
    ("en", "2026-06-15", "from march 3 2027 to the end of the month", "2027-03-03", "2027-04-01"),
    ("en", "2026-06-15", "july 3 to the 20th of the month", "2026-07-03", "2026-07-21"),
    ("en", "2026-12-28", "from sunday to the 31st of the month", "2027-01-03", "2027-02-01"),
    ("es", "2026-06-15", "del 3 de julio al final del mes", "2026-07-03", "2026-08-01"),
    ("de", "2026-06-15", "vom 3. Juli bis zum Ende des Monats", "2026-07-03", "2026-08-01"),
    ("fr", "2026-06-15", "du 3 juillet à la fin du mois", "2026-07-03", "2026-08-01"),
    ("pt", "2026-06-15", "de 3 de julho até ao fim do mês", "2026-07-03", "2026-08-01"),
    # the same month, no start date, and another month
    ("en", "2026-06-15", "from monday to the end of the month", "2026-06-15", "2026-07-01"),
    ("en", "2026-06-15", "until the end of the month", "2026-06-15", "2026-07-01"),
    ("en", "2026-10-01", "from september 28 to the 3rd of the month", "2026-09-28", "2026-10-04"),
    ("en", "2026-06-15", "from july 3 to the end of next month", "2026-07-03", "2026-08-01"),
])
def test_the_month_is_that_of_the_start(lang, anchor, text, start, end):
    span = extract_timespan(text, lang, datetime.fromisoformat(anchor + "T00:00")).span
    assert (f"{span.start.datetime():%Y-%m-%d}", f"{span.end.datetime():%Y-%m-%d}") == (start, end)
