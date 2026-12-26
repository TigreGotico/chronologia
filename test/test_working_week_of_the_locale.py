"""Every working day is a weekly rule for the days outside the weekend.

The weekend of each locale comes from CLDR 47 weekData: Friday and Saturday for
IL and EG, the default Saturday and Sunday for the others.  fa has Thursday and
Friday, the five-day week of the public offices in Iran (docs/languages/fa.md).
"""
from datetime import date, datetime

import pytest
from dateutil.rrule import rrulestr

from chronologia import extract_recurrence

THU, FRI, SAT, SUN = 3, 4, 5, 6


@pytest.mark.parametrize("lang,text,weekend", [
    ("he", "כל יום עבודה", {FRI, SAT}),
    ("he", "כל יום עסקים", {FRI, SAT}),
    ("he", "כל ימי העבודה", {FRI, SAT}),
    ("ar", "كل يوم عمل", {FRI, SAT}),
    ("ar", "كل أيام العمل", {FRI, SAT}),
    ("ar-EG", "كل يوم عمل", {FRI, SAT}),
    ("fa", "هر روز کاری", {THU, FRI}),
    ("en", "every weekday", {SAT, SUN}),
    ("en", "on weekdays", {SAT, SUN}),
    ("pt", "todos os dias úteis", {SAT, SUN}),
])
def test_every_working_day_skips_the_weekend_of_the_locale(lang, text, weekend):
    found = extract_recurrence(text, lang, datetime(2026, 12, 1, 9))
    assert found.remainder == ""
    days = rrulestr(found.recurrence.to_string(), dtstart=datetime(2026, 12, 1)).between(
        datetime(2026, 12, 1), datetime(2026, 12, 31), inc=True)
    assert [d.date() for d in days] == [
        date(2026, 12, d) for d in range(1, 32) if date(2026, 12, d).weekday() not in weekend]


@pytest.mark.parametrize("lang,text", [("he", "כל יום"), ("ar", "كل يوم"), ("fa", "هر روز")])
def test_every_day_is_still_each_day(lang, text):
    assert extract_recurrence(text, lang)[0].to_string() == "FREQ=DAILY"


def test_a_working_day_keeps_its_clock():
    found = extract_recurrence("هر روز کاری ساعت ۸", "fa")
    assert found.recurrence.to_string() == "FREQ=WEEKLY;BYDAY=MO,TU,WE,SA,SU;BYHOUR=8"
    assert found.remainder == ""


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2107")
def test_he_yom_hol_is_each_day_but_the_sabbath():
    """Hebrew Wikipedia, "יום חול": a day that is not Sabbath, a feast or
    "חול המועד", so Friday is one too."""
    found = extract_recurrence("כל יום חול", "he")
    assert found.recurrence.to_string() == "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR,SU"
