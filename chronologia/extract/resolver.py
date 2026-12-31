"""Match + anchor + Conventions -> Resolution.  All date math lives here.

A ``relative_offset`` takes its sign from the marker's ``spec.directions``,
never from the language.  An impossible date returns ``None`` and never raises.
"""
from __future__ import annotations

import calendar
import math
import re
from decimal import Decimal
from datetime import date, datetime, timedelta
from typing import Optional

from numtag import Reason as NumberReason

from chronologia.astrodate import (AstroDate, DateSpan,
                                   _days_in_month, civil_add, is_leap_year)
from chronologia.extract.impossible import (bad_day, decline, no_such, ordinal,
                                          ordinal_cap, recorded, scope_name)
from chronologia.civil_holidays import is_civil_holiday
from chronologia.dayparts import daypart_span, lookup as daypart_lookup
from chronologia.calendars import (CALENDARS, gregorian_to_jdn,
                                        jdn_to_gregorian)
from chronologia.cycles import (DAY_CYCLES, DAY_SUBDIVISIONS, US_PER_DAY,
                                     resolve_cycle_day)
from chronologia.regnal import REGNAL_SEQUENCES
from chronologia.roman import roman_to_julian
from chronologia.extract.compiler import UNIMPLEMENTED
from chronologia.extract.matcher import (GYEAR_MAX, GYEAR_MIN, spoken_value,
                                         week_idiom_weeks)
from chronologia.extract.model import (Conventions, LangSpec, Match,
                                           Resolution, Token)
from chronologia.extract.pipeline import consumed_extent
from chronologia.extract.ranges import (_ABSOLUTE, _UNIT_OF_CENTURY,
                                        _UNIT_OF_MILLENNIUM, _UNIT_OF_MONTH,
                                        _UNIT_OF_YEAR,
                                        Hemisphere, Season, get_date_ordinal,
                                        current_season_date,
                                        last_season_date, next_season_date,
                                        season_to_date)


def _window_two_digit_year(n: int, anchor_year: int) -> int:
    """Resolve a bare two-digit year ``n`` (00-99) to a full year via an **anchor-relative
    sliding-window pivot**. Rather than the fixed POSIX ``%y`` cut at 68/69 (which ages
    badly and mis-centuries recent years -- "'42" -> 2042, "'20" would read the wrong
    century), the year takes ICU's default window: the 100-year span ``[anchor_year -
    80, anchor_year + 19]`` (ICU4J SimpleDateFormat: "within 80 years before and 20
    years after the time the SimpleDateFormat instance is created")."""
    first = anchor_year - 80
    return first + (n - first) % 100


def _pivot_two_digit_year(tok, anchor_year: int) -> int:
    """Read a ``YEAR`` slot token as an integer year, pivoting a *bare two-digit* run
    through the anchor-relative window of :func:`_window_two_digit_year`."""
    n = int(tok.value)
    raw = tok.raw.lstrip("'").rstrip(".")
    if raw.isdigit() and len(raw) == 2:
        return _window_two_digit_year(n, anchor_year)
    return n


#: ``ERA`` slot surface -> era registry key, for the OFFSET eras a bare
#: Gregorian YEAR slot may compose with (see the ``ERA`` slot's docstring in
#: :mod:`chronologia.extract.matcher` for why this is BC/AD only).
_YEAR_ERA_KEYS = ("before_christ", "common_era")
_YEAR_ERA_CONNECTORS = {"before_christ": "bc", "common_era": "ad"}


def _era_key_for_token(spec, tok) -> Optional[str]:
    """Which era registry key an ``ERA`` slot token names, or ``None``."""
    for key in _YEAR_ERA_KEYS:
        if tok.text in spec.connectors.get(_YEAR_ERA_CONNECTORS[key],
                                           frozenset()):
            return key
    return None


def _year_with_era(year_tok, era_tok, spec) -> int:
    """Read an era-qualified ``YEAR`` slot as an astronomical year ("500 BC" -> -499, "44
    AD" -> 44, "2560 BE" -> 2017)."""
    n = int(year_tok.value)
    from chronologia.eras import ERAS, EraCounting
    key = _era_key_for_token(spec, era_tok)
    if key is None:
        return n
    era = ERAS[key]
    if era.counting == EraCounting.YEARS_BEFORE:
        return era.epoch.year - n
    return era.epoch.year + n - 1


def _era_scope(month: int, year_tok, era_tok) -> str:
    """"February 4 BC": the month and the era year as the speaker wrote them."""
    return f"{scope_name(month, None)} {year_tok.raw} {era_tok.raw.upper()}"


def _nth_weekday_of_month_astro(year: int, month: int, weekday: int,
                                n: int) -> Optional["AstroDate"]:
    """Same as :func:`_nth_weekday_of_month` but returns an
    :class:`~chronologia.astrodate.AstroDate` and supports years outside
    ``datetime.date``'s 1..9999 range (BC years) -- needed so an era-qualified "the last
    weekend of june 500 BC" can compose without routing through stdlib ``date``, which
    cannot represent astronomical year -499 at all."""
    last = _days_in_month(year, month)
    days = [d for d in range(1, last + 1)
            if AstroDate(year, month, d).weekday() == weekday]
    idx = n if n < 0 else n - 1
    if not -len(days) <= idx < len(days):
        return None
    return AstroDate(year, month, days[idx])


def _pivot_year_str(raw: str, anchor_year: int) -> int:
    """The same anchor-relative window pivot as :func:`_pivot_two_digit_year`, but for a
    bare digit *substring* (the year component of a numeric slash/dash date) rather than
    a slot token: exactly two digits pivot through the window; three or four digits are
    the explicit year as written."""
    n = int(raw)
    if len(raw) == 2:
        return _window_two_digit_year(n, anchor_year)
    return n


def _nth_weekday_of_month(year: int, month: int, weekday: int,
                          n: int) -> Optional[date]:
    """The ``n``-th ``weekday`` (Mon=0) of ``month``/``year``; ``n < 0`` counts from the
    end (``-1`` = last)."""
    last = calendar.monthrange(year, month)[1]
    days = [d for d in range(1, last + 1)
            if date(year, month, d).weekday() == weekday]
    idx = n if n < 0 else n - 1
    if not -len(days) <= idx < len(days):
        return None
    return date(year, month, days[idx])


def _nth_weekday_of_year(year: int, weekday: int, n: int) -> Optional[date]:
    """The ``n``-th ``weekday`` (Mon=0) WITHIN calendar ``year`` (Jan 1 through Dec 31);
    ``n < 0`` counts from the end (``-1`` = last)."""
    jan1 = date(year, 1, 1)
    first = jan1 + timedelta(days=(weekday - jan1.weekday()) % 7)
    count = ((date(year, 12, 31) - first).days // 7) + 1
    idx = n if n < 0 else n - 1
    if not -count <= idx < count:
        return None
    if idx < 0:
        idx += count
    return first + timedelta(days=7 * idx)


def _date_ordinal(n: int, ref_date: date, resolution) -> Optional[date]:
    """:func:`get_date_ordinal`, or ``None`` when the scope has no such ordinal (a 30th day
    of February, a 366th day of a common year)."""
    try:
        return get_date_ordinal(n, ref_date, resolution)
    except ValueError:
        return None


def _nth_iso_week_of_year(year: int, n: int) -> Optional[date]:
    """Monday of the ``n``-th ISO 8601 week of ``year``; ``n < 0`` counts from the end
    (``-1`` = the last week, the one that holds 28 December)."""
    last = date(year, 12, 28).isocalendar()[1]
    w = n if n > 0 else last + n + 1
    if not 1 <= w <= last:
        return None
    return date.fromisocalendar(year, w, 1)


def _add_months(dt: datetime, months: int) -> datetime:
    total = dt.month - 1 + months
    year = dt.year + total // 12
    month = total % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


#: week-start convention name -> Python weekday index (Monday=0)
_WEEK_START = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
               "friday": 4, "saturday": 5, "sunday": 6}


class ResolverInvariant(Exception):
    """A handler reached a state that a consistent grammar/locale should make unreachable.

    Not a ValueError/KeyError on purpose: the degrade-to-None guard in the
    dispatch must not catch it, so a mis-mapped unit fails loudly in tests."""

#: the parts of an ISO-8601 week designator token ("2026-W01", "2026-W1-3")
_ISOWEEK_PARTS = re.compile(r"(?P<year>\d{4})-[wW](?P<week>\d{1,2})"
                            r"(?:-(?P<weekday>\d))?")


def _shift_units(dt: datetime, kind: str, n: int):
    """Shift ``dt`` by ``n`` whole units of ``kind`` (n may be negative)."""
    if kind == "day":
        return dt + timedelta(days=n)
    if kind == "week":
        return dt + timedelta(weeks=n)
    if kind == "fortnight":
        return dt + timedelta(weeks=2 * n)
    if kind == "month":
        return _add_months(dt, n)
    month_steps = {"year": 12, "decade": 120, "century": 1200,
                   "millennium": 12000}
    if kind in month_steps:
        return _add_months(dt, n * month_steps[kind])
    return None


#: How many years a bare day-and-month may be rolled forward while looking for a year
#: that actually holds it: the widest 29 February gap, 1896 to 1904.  A day no year
#: holds (Feb 30) runs the range out and is declined.  The bound is also wider than
#: the gaps the Hebrew 19-year and Hijri 30-year cycles leave between two
#: occurrences of the same date.
_ROLL_YEAR_LIMIT = 9


def _midnight(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


_POINT_WIDTH = {
    "second": timedelta(seconds=1), "minute": timedelta(minutes=1),
    "quarter_hour": timedelta(minutes=15), "hour": timedelta(hours=1),
    "day": timedelta(days=1), "week": timedelta(days=7),
    "fortnight": timedelta(days=14)}
_POINT_MONTHS = {"month": 1, "year": 12, "decade": 120, "century": 1200,
                 "millennium": 12000}


def _point_span(dt: datetime, unit: str) -> DateSpan:
    """Half-open span of one ``unit`` starting at ``dt``; calendar units advance by months."""
    if unit in _POINT_WIDTH:
        end = dt + _POINT_WIDTH[unit]
    elif unit in _POINT_MONTHS:
        end = _add_months(dt, _POINT_MONTHS[unit])
    else:
        raise ResolverInvariant(f"unsupported offset unit {unit!r}")
    return DateSpan(AstroDate.from_datetime(dt), AstroDate.from_datetime(end))


def _naive_end(span) -> datetime:
    """The end of ``span`` as a naive datetime, to compare with the anchor."""
    return span.end.datetime().replace(tzinfo=None)


def _day_span(dt: datetime) -> DateSpan:
    """Day-wide span ``[midnight(dt), next midnight)``."""
    start = AstroDate.from_datetime(_midnight(dt))
    return DateSpan(start, start + timedelta(days=1))


def _next_day_month(month: int, day: int, anchor: datetime) -> Optional[datetime]:
    """The next time a day and a month with no year come round."""
    for y in range(anchor.year, anchor.year + _ROLL_YEAR_LIMIT):
        try:
            value = datetime(y, month, day)
        except ValueError:
            continue                        # no such day that year
        if value >= _midnight(anchor):
            return value
    return decline(bad_day(None, month, day))


def _last_day_month(month: int, day: int, anchor: datetime) -> Optional[datetime]:
    """The latest day and month with no year that came round before the anchor's day ("last
    March 5")."""
    for y in range(anchor.year, anchor.year - _ROLL_YEAR_LIMIT, -1):
        try:
            value = datetime(y, month, day)
        except ValueError:
            continue                        # no such day that year
        if value < _midnight(anchor):
            return value
    return decline(bad_day(None, month, day))


def _week_span(start_astro: AstroDate, week_start_name: str) -> DateSpan:
    """The locale-aligned seven-day week containing ``start_astro``."""
    idx = _WEEK_START.get(week_start_name, 0)
    day = AstroDate(start_astro.year, start_astro.month, start_astro.day)
    back = (day.weekday() - idx) % 7
    s = AstroDate.fromordinal(day.toordinal() - back)
    return DateSpan(s, s + timedelta(days=7))


#: constructions that name a *date* (a day or a wider calendar period); a
#: clock_time in the same text composes onto the day these select.
DATE_CONSTRUCTIONS = frozenset({
    "calendar_date", "reckoned_date", "nongregorian_date", "iso_date",
    "numeric_date", "numeric_day_month", "spoken_numeric_date",
    "weekday_ref", "weekday_of_week", "named_day", "season_ref", "solar_event",
    "scoped_ordinal",
    # the named-day offset idioms ("the day after tomorrow", "the day before
    # yesterday") resolve to a whole day, so a further stranded "the day
    # after/before" pre-amble composes onto them exactly as onto any other
    # date -- letting the double nest "the day after the day after tomorrow"
    # step one more day past the inner result instead of stranding the outer.
    "named_day_after", "named_day_before",
    # fr "jeudi en huit" is a whole day too, so "samedi en huit au soir" and
    # "jeudi en huit à 10h" narrow it like any other date
    "day_week_idiom",
    "scoped_bc", "scoped_ad", "decade_bc",
    "regnal_date", "roman_date", "era_date",
    "era_bc", "era_ad", "era_bp", "era_auc", "era_buddhist",
    "era_buddhist_be", "era_hijri", "era_solar_hijri",
    "olympiad_ref", "archon_ref",
    "roman_classical", "deep_time", "named_period",
    # a day-of-month reference ("on the 15th", "by the 15th") resolves to a
    # whole day (its own prefer-future month choice); it composes with a lone
    # clock exactly as any other date does, so "5pm on the 15th" places the
    # clock on that day instead of dropping the day and timing the anchor's.
    "month_day_ref",
    "holiday_ref", "new_year_ref",
    # a bare calendar year ("2020", "in 1995") resolves to a year-wide span
    # exactly like era_bc/era_ad -- without this the anchored-offset pass
    # (chronologia/extract/anchored.py) silently skips it, stranding "100
    # years before" in the remainder instead of composing onto the year's
    # start ("100 years before 2020" -> 1920-01-01, day-wide, same convention
    # as "100 years before june 2020" and "100 years before 44 BC").
    "year_ref"})


def compose_date_clock(date_res: Resolution, clock_res: Resolution,
                       next_day: bool = False) -> Resolution:
    """Intersect a date span with a clock span: the clock time (minute-wide, or an hour
    wide for an ordinal hour) placed on the day the date construction selected."""
    d = date_res.value.start
    if next_day:
        d = civil_add(d, days=1)
    c = clock_res.value.start
    start = AstroDate(d.year, d.month, d.day,
                      c.hour, c.minute, c.second, c.microsecond,
                      tzinfo=c.tzinfo)
    consumed = tuple(sorted(set(date_res.consumed) | set(clock_res.consumed)))
    width = clock_res.value.end - clock_res.value.start
    return Resolution(DateSpan(start, start + width), consumed)


def _daypart_band(day: AstroDate, name: str,
                  after_evening: bool = False) -> DateSpan:
    """The conventional time-of-day band ``name`` on the civil ``day``. The boundaries come
    from :func:`chronologia.dayparts.daypart_span` (Unicode CLDR 47 day-period rules,
    locale ``en``): morning ``[06:00, 12:00)``, afternoon ``[12:00, 18:00)``, evening
    ``[18:00, 21:00)``, night ``[21:00, 06:00)`` (crossing midnight into the next civil
    day)."""
    if after_evening and daypart_lookup(name).follows_evening:
        day = civil_add(day, days=1)
    return daypart_span(AstroDate(day.year, day.month, day.day), name)


def compose_date_daypart(date_res: Resolution, daypart_res: Resolution,
                         name: str, after_evening: bool = False) -> Resolution:
    """Narrow a resolved day to the ``name`` day-part band on that day."""
    d = date_res.value.start
    band = _daypart_band(d, name, after_evening)
    consumed = tuple(sorted(set(date_res.consumed) | set(daypart_res.consumed)))
    return Resolution(band, consumed)


def daypart_follows_evening(name: str) -> bool:
    """Whether ``name`` is a small-hours night band named from the day before it (ru
    "сегодня ночью" said in the afternoon is the coming night)."""
    return daypart_lookup(name).follows_evening


def _daypart_pm_side(name: str) -> bool:
    """Whether the day-part ``name`` sits on the PM side of noon -- its band starts
    at/after 12:00, or it crosses midnight (a "night"-shaped band, whatever the locale's
    own name for it). Read from the same CLDR-derived band :func:`_daypart_band` already
    uses, so the check is locale-agnostic: it works for a locale's own canonical daypart
    key (``"vecher_ru"``) exactly as for the English ``"evening"``."""
    band = _daypart_band(AstroDate(2000, 1, 1), name)
    return band.end.day != band.start.day or band.start.hour >= 12


def _hour_in_daypart(name: str, hour: int) -> bool:
    """Whether the wall-clock ``hour`` falls inside the day-part ``name``'s band, read from
    the same CLDR-derived bands everything else here uses."""
    band = _daypart_band(AstroDate(2000, 1, 1), name)
    lo, hi = band.start.hour, band.end.hour
    if band.end.day != band.start.day:
        return hour >= lo or hour < hi
    return lo <= hour < hi


def _small_night_hour(name: str, hour: int) -> bool:
    """Whether ``hour`` is a small hour that the band ``name`` holds only on the AM side,
    when the band holds midnight (03:00 in a night band, never 15:00)."""
    return (_hour_in_daypart(name, 0) and _hour_in_daypart(name, hour)
            and hour < 12 and not _hour_in_daypart(name, hour + 12))


def _daypart_wraps_midnight(name: str) -> bool:
    """Whether the day-part ``name``'s band crosses midnight into the next civil day (a
    "night"-shaped band) -- the only kind that legitimately covers the literal hour 0."""
    band = _daypart_band(AstroDate(2000, 1, 1), name)
    return band.end.day != band.start.day


def evening_or_night_word(spec: LangSpec, word: str) -> bool:
    """Whether the part-of-day ``word`` names an evening or a night, whose small
    hours follow the named day.

    The word decides, not its band: es "madrugada" and de "Nacht" both hold
    00:00, but a word of the morning list names the hours that start a day.
    """
    if word in spec.night_meridiems:
        return True
    if (spec.meridiems.get(word) == 0
            and word not in spec.am_night_meridiems):
        return False
    if word in spec.connectors.get("meridiem_evening", ()):
        return True
    name = spec.dayparts.get(word)
    return name is not None and (
        _daypart_band(AstroDate(2000, 1, 1), name).start.hour >= 17
        or _hour_in_daypart(name, 0))


def is_abbreviated_meridiem(spec: LangSpec, word: str) -> bool:
    """Whether ``word`` is a mark such as "am", and not a word such as
    "morning": the locale also lists its letters with dots, "a.m."."""
    letters = word.replace(".", "").replace(" ", "")
    return any("." in form and form.replace(".", "").replace(" ", "") == letters
               for form in spec.meridiems)


def _names_hour_only(spec: LangSpec, word: str) -> bool:
    """Whether the am ``word`` belongs to the hour that is said and not to the
    time that is meant: "a quarter to twelve am" is 23:45.  A mark does, and a
    word of the small hours (es "madrugada")."""
    name = spec.dayparts.get(word)
    return (is_abbreviated_meridiem(spec, word)
            or name is not None and _hour_in_daypart(name, 1)
            or word in spec.connectors.get("meridiem_named_hour", ()))


def _late_night_hour(spec: LangSpec, word: str, hour: int) -> bool:
    """Whether the written ``hour`` beside the night ``word`` is 9, 10 or 11 of the
    evening, which a band that starts at midnight leaves out (de "Nacht", nl
    "nacht"): "um elf Uhr in der Nacht" is 23:00, as "elf Uhr nachts" (ruling 40).
    A night named from the day before it (ru "ночью") is on another date, and stays out."""
    return (hour < 12 and _hour_in_daypart("night", hour + 12)
            and is_night_from_midnight(spec, word))


def is_night_from_midnight(spec: LangSpec, word: str) -> bool:
    """Whether the part-of-day ``word`` is a night whose band leaves its evening
    hours out (de "Nacht")."""
    name = spec.dayparts[word]
    return (not daypart_follows_evening(name)
            and evening_or_night_word(spec, word)
            and _hour_in_daypart(name, 0)
            and not _hour_in_daypart(name, 23))


def _twelve_is_midnight(spec: LangSpec, word: str) -> bool:
    """Whether twelve beside the evening or night ``word`` is midnight; beside
    the PM marker of ar it is noon."""
    return (evening_or_night_word(spec, word)
            and word not in spec.connectors.get("meridiem_twelve_noon", ()))


def _night_word(spec: LangSpec, word: str) -> bool:
    """Whether the clock's part-of-day word names a night, past midnight."""
    name = spec.dayparts.get(word)
    return (word in spec.night_meridiems
            or name is not None and _hour_in_daypart(name, 0))


def ends_named_day(spec: LangSpec, match: Match, res: Resolution,
                   daypart: Optional[str] = None) -> bool:
    """Whether the clock ``res`` is the midnight that ends a day: a written
    hour 24, or another written hour than 0 read as 00:xx beside an evening or
    night word ("heute Abend um 12").  ``daypart`` is the word of a separate
    day-part."""
    hour, clock = match.slots.get("HOUR"), match.slots.get("CLOCK")
    written = (int(clock.text.split(":")[0]) if clock
               else hour.value if hour else 0)
    if res.value.start.hour != 0 or not written:
        return False
    # DPD, "hora", 2.2: "24:00 h (como final del día presente)"
    if written == 24:
        return True
    meridiem = match.slots.get("MERIDIEM")
    word = daypart if meridiem is None else meridiem.text
    return word is not None and evening_or_night_word(spec, word)


def compose_daypart_clock(spec: LangSpec, clock_res: Resolution,
                          daypart_res: Resolution, word: str,
                          has_explicit_meridiem: bool,
                          force_today: bool = False,
                          anchor: Optional[datetime] = None,
                          own_night: bool = False,
                          small_hours: bool = True,
                          late_hours: bool = False
                          ) -> Optional[Resolution]:
    """Apply the day-part ``word`` next to a clock as a meridiem hint: "evening at 9" is 21:00.
    An already-pinned hour (explicit am/pm, hour >= 13, or midnight 0) must agree with
    the day-part's side of noon; a clash ("morning at 9pm") returns ``None``, as a
    contradictory clock does (R57). A bare day-part ("evening at 3") keeps the clock's
    roll only when the shifted hour has passed at ``anchor`` too (R117). A bare hour
    already inside the band keeps its value, and the shift applies only outside it ("3
    at night" is 03:00, "9 at night" is 21:00), whatever the order of the two words
    (ruling 40).  ``own_night`` says that the night word belongs to the clock, so
    that 9, 10 and 11 are in the evening also where the band starts at midnight.
    ``small_hours`` says that the small hours of the night agree with its word:
    "tonight at 2 am", and ``late_hours`` that 21, 22 and 23 do so where the band
    starts at midnight: de "heute Nacht um 23 Uhr", as "heute Nacht um 11"."""
    name = spec.dayparts[word]
    c = clock_res.value.start
    hour = c.hour
    is_pm_daypart = _daypart_pm_side(name)
    if has_explicit_meridiem or hour >= 13 or hour == 0:
        # already a definite 24-hour reading -- the day-part must agree.
        if hour == 0:
            if not _daypart_wraps_midnight(name):
                return None
        elif is_pm_daypart != (hour >= 12) and not (
                small_hours and _small_night_hour(name, hour)
                or late_hours and hour >= 13
                and _late_night_hour(spec, word, hour - 12)):
            return None
        new_hour = hour
    else:
        # bare 1..12 hour, no meridiem of its own: let the day-part supply
        # the AM/PM side.
        in_band = _hour_in_daypart(name, hour)
        new_hour = ((hour % 12) + 12
                    if is_pm_daypart and hour != 12 and not in_band
                    or own_night and _late_night_hour(spec, word, hour)
                    else hour)
        # noon is in no evening, night or small hours: "tonight at 12" and nl
        # "vanavond om 12" are midnight
        if hour == 12 and (_hour_in_daypart(name, 0)
                           or _twelve_is_midnight(spec, word)):
            new_hour = 0
    new_start = c.replace(hour=new_hour)
    # twelve read as midnight is the next one after the anchor, or the one
    # that ends the day before it ("last night at 12")
    midnight = hour == 12 and new_hour == 0
    if midnight and anchor is not None and not force_today:
        year, month, day = min((d.year, d.month, d.day)
                               for d in (daypart_res.value.start, anchor))
        new_start = new_start.replace(year=year, month=month, day=day)
        # said at 00:20 or 00:30, "12:30 at night" is in the night still
        # running; twelve itself is the midnight that ends the day (ruling 40)
        now = AstroDate.from_datetime(anchor.replace(tzinfo=None))
        said = new_start.replace(tzinfo=None)
        if not (_hour_in_daypart(name, 0)
                and (said > now or said == now and said.minute)):
            new_start = new_start + timedelta(days=1)
    if force_today:
        d = daypart_res.value.start
        new_start = new_start.replace(year=d.year, month=d.month, day=d.day)
        # midnight ends the evening or night that the word names (ruling 10);
        # the other small hours move on only when they have passed
        if (new_hour == 0 and evening_or_night_word(spec, word)
                or _small_night_hour(name, new_hour) and (
                    anchor is None
                    or new_start.replace(tzinfo=None).datetime()
                    < anchor.replace(tzinfo=None))):
            new_start = new_start + timedelta(days=1)
    elif (anchor is not None and new_hour
          and new_start.date() == anchor.date() + timedelta(days=1)):
        today = new_start.replace(year=anchor.year, month=anchor.month,
                                  day=anchor.day)
        if today.replace(tzinfo=None).datetime() >= anchor.replace(tzinfo=None):
            new_start = today
    consumed = tuple(sorted(set(clock_res.consumed) | set(daypart_res.consumed)))
    width = clock_res.value.end - clock_res.value.start
    return Resolution(DateSpan(new_start, new_start + width), consumed)


def _astro_add_years(start: AstroDate, years: int) -> AstroDate:
    """``start`` advanced by whole years (day/month preserved, Feb 29 clamped)."""
    day = 28 if (start.month == 2 and start.day == 29
                 and not is_leap_year(start.year + years)) else start.day
    return start.replace(year=start.year + years, day=day)


def _unit_end(start: AstroDate, kind: str) -> AstroDate:
    """Half-open end of a one-``kind``-wide span starting at ``start``."""
    if kind == "day":
        return start + timedelta(days=1)
    if kind == "week":
        return start + timedelta(days=7)
    if kind == "month":
        nyear, nmonth = (start.year + 1, 1) if start.month == 12 \
            else (start.year, start.month + 1)
        return AstroDate(nyear, nmonth, 1)
    steps = {"year": 1, "decade": 10, "century": 100, "millennium": 1000}
    if kind in steps:
        return _astro_add_years(AstroDate(start.year, start.month, start.day),
                                steps[kind])
    raise ResolverInvariant(f"unsupported scoped unit {kind!r}")


def _gregorian_month_span(year: int, month: int) -> DateSpan:
    """Month-wide span ``[first of month, first of next month)``."""
    start = AstroDate(year, month, 1)
    nyear, nmonth = (year + 1, 1) if month == 12 else (year, month + 1)
    return DateSpan(start, AstroDate(nyear, nmonth, 1))


def _is_business_day(day, weekend_start: int,
                     jurisdiction: Optional[str]) -> bool:
    """True when ``day`` is neither a weekend day nor (with a jurisdiction) a public
    holiday of that jurisdiction."""
    wd = day.weekday()
    if wd == weekend_start or wd == (weekend_start + 1) % 7:
        return False
    if jurisdiction and is_civil_holiday(day, jurisdiction,
                                         categories=("public",)):
        return False
    return True


def scoped_ordinal_n(match: Match) -> Optional[int]:
    """The signed ordinal of a ``scoped_ordinal`` match (-1 is the last), or ``None`` for
    an unsupported "<ordinal> to last" idiom."""
    # ``DORD`` is ``ORD`` restricted to an ordinal that kept its written
    # dot -- the same number, read from an order that must not accept a
    # bare count (see the slot's note in ``matcher``).
    ord_tok = match.slots.get("ORD") or match.slots.get("DORD")
    ntolast_tok = match.slots.get("NTOLAST")
    penult_tok = match.slots.get("PENULT")
    if penult_tok is not None:
        # "penultimate" -- a fixed synonym for "second-to-last" (-2).
        n = -2
    elif ntolast_tok is not None:
        # an "<ordinal> to last" / "next to last" idiom: ``ORD`` present means
        # "Nth-to-last" (-N), absent means the "next to last" idiom (-2).
        if ord_tok is not None:
            v = int(ord_tok.value)
            if not 2 <= v <= 4:
                return None
            n = -v
        else:
            n = -2
    else:
        n = int(ord_tok.value) if ord_tok is not None else -1
    return None if scoped_ordinal_split(match) else n


def scoped_ordinal_split(match: Match) -> bool:
    """Whether a punctuation mark splits "every month on the 15th, monday": a day of the
    month, then a weekday of another clause."""
    every, ord_tok, wd_tok = (match.slots.get(k)
                              for k in ("EVERY", "ORD", "WEEKDAY"))
    return (every is not None and ord_tok is not None and wd_tok is not None
            and every.index < ord_tok.index
            and wd_tok.char_start - ord_tok.char_end > 1)


class Resolver:
    """Configured once from a :class:`LangSpec`."""

    def __init__(self, spec: LangSpec):
        self.spec = spec
        self.conventions: Conventions = spec.conventions

    def resolve(self, match: Match, anchor: datetime,
                scale_mode: str = "short",
                jurisdiction: Optional[str] = None) -> Optional[Resolution]:
        if match.construction in UNIMPLEMENTED:
            raise NotImplementedError(
                f"construction {match.construction!r} is declared but not "
                f"resolved in the engine-core phase; it lands with its own "
                f"migration wave")
        handler = self._HANDLERS.get(match.construction)
        if handler is None:
            raise NotImplementedError(
                f"no resolver for construction {match.construction!r}")
        found = recorded()
        before = 0 if found is None else len(found)
        try:
            # deep time is the only construction whose reading depends on the
            # dialect short/long scale (the billion-cognate is 10^9 short, 10^12
            # long); every other handler ignores the mode.
            if match.construction == "deep_time":
                return self._resolve_deep_time(match, anchor, scale_mode)
            if match.construction == "scoped_ordinal":
                res = self._resolve_scoped_ordinal(match, anchor, jurisdiction)
            else:
                res = handler(self, match, anchor)
            if res is None and found is not None and len(found) > before:
                chars = consumed_extent(match.slots.values())
                for refusal in found[before:]:
                    if refusal.chars is None:
                        refusal.chars = chars
            return res
        except (ValueError, OverflowError, KeyError):
            # "This reading does not resolve to a real date" -- an out-of-range or
            # calendar-invalid value (day 31 of a 30-day month, a year beyond
            # datetime's reach: ValueError/OverflowError), or a slot whose surface has
            # no entry in the map a handler consults (KeyError is load-bearing decline
            # control flow in several handlers, e.g. a cross-slot lookup that
            # legitimately misses).
            return None

    def _scale_factor(self, surface: str, scale_mode: str) -> int:
        """The multiplier of a SCALE surface under the active dialect scale."""
        by_mode = self.spec.scales_by_mode.get(scale_mode, {})
        if surface in by_mode:
            return by_mode[surface]
        return self.spec.scales[surface]

    def _consumed(self, match: Match):
        return tuple(range(*match.span))

    # -- constructions -----------------------------------------------------

    def _offset_quantity(self, match):
        """The count of a relative offset: an explicit NUM, else a quantifier ("a"=1,
        "couple"=2, "half"=0.5), else an implicit 1 ("a week ago")."""
        num_tok = match.slots.get("NUM")
        quant_tok = match.slots.get("QUANT")
        # A NUM and a QUANT together read as a product of the two ("three
        # quarters of an hour" = 3 x 0.25 hour); a lone slot is taken as-is,
        # and a bare unit ("in a week", "через неделю") is an implicit one.
        if num_tok is not None and quant_tok is not None:
            return float(num_tok.value) * self.spec.quantifiers[quant_tok.text]
        if num_tok is not None:
            return float(num_tok.value)
        if quant_tok is not None:
            return self.spec.quantifiers[quant_tok.text]
        return 1.0

    _CALENDAR_GRAIN_MONTHS = {
        "month": 1, "year": 12, "decade": 120, "century": 1200,
        "millennium": 12000,
    }

    def _calendar_grain_offset(self, anchor, unit, step):
        """A possibly fractional offset of a calendar-grain unit -> a datetime, or ``None``
        with no defensible reading."""
        months_per_unit = self._CALENDAR_GRAIN_MONTHS[unit]
        if unit == "month":
            whole = math.trunc(step)
            frac = step - whole
            if frac == 0:
                return _add_months(anchor, whole)
            sign = 1 if frac > 0 else -1
            mag = abs(frac)
            if math.isclose(mag, 0.5, abs_tol=1e-9):
                extra_days = 15
            elif math.isclose(mag, 0.25, abs_tol=1e-9):
                extra_days = 7
            else:
                return None
            return _add_months(anchor, whole) + timedelta(days=sign * extra_days)
        total_months = step * months_per_unit
        rounded = round(total_months)
        if not math.isclose(total_months, rounded, abs_tol=1e-9):
            return None
        return _add_months(anchor, rounded)

    def _resolve_relative_offset(self, match, anchor):
        qty = self._offset_quantity(match)
        usg_tok = match.slots.get("USG")
        if usg_tok is not None:
            unit = self.spec.singular_units[usg_tok.text]
        else:
            unit = self.spec.units[match.slots["UNIT"].text]
        sign = self.spec.directions[match.slots["MARKER"].text]
        step = sign * qty
        if unit == "minute":
            value = anchor + timedelta(minutes=step)
        elif unit == "quarter_hour":
            value = anchor + timedelta(minutes=15 * step)
        elif unit == "hour":
            value = anchor + timedelta(hours=step)
        elif unit == "day":
            value = anchor + timedelta(days=step)
        elif unit == "week":
            value = anchor + timedelta(weeks=step)
        elif unit == "fortnight":
            value = anchor + timedelta(weeks=2 * step)
        elif unit == "second":
            value = anchor + timedelta(seconds=step)
        elif unit in ("month", "year", "decade", "century", "millennium"):
            value = self._calendar_grain_offset(anchor, unit, step)
            if value is None:
                return None
        else:
            raise ResolverInvariant(f"unsupported offset unit {unit!r}")
        return Resolution(_point_span(value, unit), self._consumed(match))

    def _resolve_named_day(self, match, anchor):
        offset = self.spec.named_days[match.slots["DAY_WORD"].text]
        value = _midnight(anchor) + timedelta(days=offset)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_daypart_ref(self, match, anchor):
        """A time-of-day band ("morning", "night") on a deictically-selected day."""
        name = self.spec.dayparts[match.slots["DAYPART"].text]
        dpx_tok = match.slots.get("DPDEIX")
        if dpx_tok is not None:
            # deictic daypart ("tadi pagi"/"nanti malam"): the marker names the
            # NEAREST past/future occurrence of the band, so the day it lands on
            # depends on whether today's band edge has passed the anchor.
            kind = self.spec.daypart_deictics[dpx_tok.text]
            now = AstroDate.from_datetime(anchor)
            band = _daypart_band(AstroDate.from_datetime(_midnight(anchor)), name)
            if kind == "past" and band.start > now:
                band = _daypart_band(
                    AstroDate.from_datetime(_midnight(anchor) - timedelta(days=1)),
                    name)
            elif kind == "future" and band.start < now:
                band = _daypart_band(
                    AstroDate.from_datetime(_midnight(anchor) + timedelta(days=1)),
                    name)
            return Resolution(band, self._consumed(match))
        rel_tok = match.slots.get("REL_MARKER")
        off = self.spec.rel_markers[rel_tok.text] if rel_tok is not None else 0
        if match.slots["DAYPART"].text in self.spec.daypart_yesterday_words:
            off = -1
        day = AstroDate.from_datetime(_midnight(anchor) + timedelta(days=off))
        band = _daypart_band(day, name, after_evening=True)
        if rel_tok is not None and rel_tok.text in self.spec.upcoming:
            # "komende avond": the first band that has not begun.
            day = AstroDate.from_datetime(_midnight(anchor))
            band = _daypart_band(day, name, after_evening=True)
            if band.start <= AstroDate.from_datetime(anchor):
                day = AstroDate.from_datetime(_midnight(anchor)
                                              + timedelta(days=1))
                band = _daypart_band(day, name, after_evening=True)
        return Resolution(band, self._consumed(match))

    def _named_day_offset(self, match, anchor, step):
        """"the day after/before <named day>": one day past/short of a named day ("the day
        after tomorrow" -> +2, "the day before yesterday" -> -2). Only the day unit
        shifts a named day by a whole day -- the grammar's ``DAYUNIT`` slot (see
        ``matcher._bind``) already restricts the bound token to "day", so this check is
        a defensive belt-and-braces guard, not the primary gate (that lives at bind time
        now)."""
        if self.spec.units[match.slots["DAYUNIT"].text] != "day":
            return None
        offset = self.spec.named_days[match.slots["DAY_WORD"].text] + step
        return Resolution(_day_span(_midnight(anchor) + timedelta(days=offset)),
                          self._consumed(match))

    def _resolve_named_day_after(self, match, anchor):
        return self._named_day_offset(match, anchor, +1)

    def _resolve_named_day_before(self, match, anchor):
        return self._named_day_offset(match, anchor, -1)

    def _resolve_weekday_offset(self, match, anchor):
        """"a week from tuesday", "two weeks from monday", "two days from friday": N
        whole-day units after the named weekday's next occurrence, which is today when
        said on that weekday, as a bare weekday reads."""
        days = self._DAY_UNIT_DAYS.get(self.spec.units[match.slots["UNIT"].text])
        if days is None:
            return None
        qty = int(self._offset_quantity(match))
        target = self.spec.weekdays[match.slots["WEEKDAY"].text]
        ahead = (target - anchor.weekday()) % 7
        value = _midnight(anchor) + timedelta(days=ahead + days * qty)
        return Resolution(_day_span(value), self._consumed(match))

    #: whole-day offset units (a named-day idiom only shifts by whole days).
    _DAY_UNIT_DAYS = {"day": 1, "week": 7, "fortnight": 14}

    def _named_day_base(self, match, anchor):
        """Midnight of the day a DAY_WORD ("today"/"tomorrow"/...) names."""
        offset = self.spec.named_days[match.slots["DAY_WORD"].text]
        return _midnight(anchor) + timedelta(days=offset)

    def _resolve_named_day_span_idiom(self, match, anchor):
        """British/Irish idiom "a week today", "a fortnight tomorrow", "two weeks today": N
        whole-day units *after* the day a DAY_WORD names: "a week tomorrow" is one week
        from tomorrow (Cambridge/Collins)."""
        unit_kind = self.spec.units[match.slots["UNIT"].text]
        days = self._DAY_UNIT_DAYS.get(unit_kind)
        if days is None:                            # only day-granular units
            return None
        qty = self._offset_quantity(match)
        value = self._named_day_base(match, anchor) + timedelta(days=days * qty)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_day_week_idiom(self, match, anchor):
        """fr "jeudi en huit", "demain en quinze": the named day, counted as day one, then
        the same day one or two weeks on (TLFi s.v. "huit": "En huit. Le même jour de la
        semaine suivante"). There the coming weekday plus a week is also the weekday of
        next week (Larousse s.v. "huit": "Lundi, mardi en huit, lundi, mardi de la
        semaine prochaine").

        A weekday reads only on or after the anchor's weekday in the locale's week: only
        there do the two readings (Larousse, TLFi) name the same day; before it they are
        a week apart, so the phrase refuses."""
        weeks = week_idiom_weeks(match.slots["WEEK_IDIOM"], self.spec)
        if weeks is None:
            return None
        day_tok = match.slots.get("DAY_WORD")
        if day_tok is not None:
            # only the day words the locale lists for the idiom
            # (``marker_week_idiom_day.voc``: fr "aujourd'hui", "demain")
            if day_tok.text not in self.spec.connectors.get(
                    "week_idiom_day", frozenset()):
                return None
            base = _midnight(anchor) + timedelta(
                days=self.spec.named_days[day_tok.text])
        else:
            target = self.spec.weekdays[match.slots["WEEKDAY"].text]
            first = _WEEK_START.get(self.conventions.week_start, 0)
            if (target - first) % 7 < (anchor.weekday() - first) % 7:
                return None
            base = _midnight(anchor) + timedelta(
                days=(target - anchor.weekday()) % 7)
        return Resolution(_day_span(base + timedelta(weeks=weeks)),
                          self._consumed(match))

    def _resolve_named_day_offset_from(self, match, anchor):
        """"a month from tomorrow", "two months from today", "a week from tomorrow": N
        units after the day a DAY_WORD names -- the named-day counterpart of "3 weeks
        from monday"."""
        unit_kind = self.spec.units[match.slots["UNIT"].text]
        qty = self._offset_quantity(match)
        base = self._named_day_base(match, anchor)
        if unit_kind == "month":
            value = _add_months(base, int(qty))
        elif unit_kind == "year":
            value = _add_months(base, int(qty) * 12)
        else:
            days = self._DAY_UNIT_DAYS.get(unit_kind)
            if days is None:
                return None
            value = base + timedelta(days=days * qty)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_sametime_shift(self, match, anchor):
        """"this time last year", "this time next week", "this time tomorrow": the anchor's
        exact instant (its time-of-day preserved) shifted by the named period -- a
        minute-wide moment, like any other time-carrying reference."""
        dw_tok = match.slots.get("DAY_WORD")
        if dw_tok is not None:
            value = anchor + timedelta(days=self.spec.named_days[dw_tok.text])
            return Resolution(_point_span(value, "minute"),
                              self._consumed(match))
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        wd_tok = match.slots.get("WEEKDAY")
        if wd_tok is not None:                       # "this time next monday"
            target = self.spec.weekdays[wd_tok.text]
            if rel > 0:
                shift = (target - anchor.weekday()) % 7 or 7
            elif rel < 0:
                shift = -((anchor.weekday() - target) % 7 or 7)
            else:
                shift = (target - anchor.weekday()) % 7
            value = anchor + timedelta(days=shift)
            return Resolution(_point_span(value, "minute"),
                              self._consumed(match))
        kind = self.spec.units[match.slots["UNIT"].text]
        if kind == "day":
            value = anchor + timedelta(days=rel)
        elif kind == "week":
            value = anchor + timedelta(weeks=rel)
        elif kind == "fortnight":
            value = anchor + timedelta(weeks=2 * rel)
        elif kind == "month":
            value = _add_months(anchor, rel)
        elif kind == "year":
            value = _add_months(anchor, rel * 12)
        else:
            return None
        return Resolution(_point_span(value, "minute"), self._consumed(match))

    def _resolve_holiday_eve(self, match, anchor):
        """"the eve of christmas", "eve of the new year": the day before a named holiday."""
        holiday = self._resolve_holiday_ref(match, anchor)
        if holiday is None:
            return None
        span = holiday.value
        return Resolution(
            DateSpan(span.start - timedelta(days=1), span.end - timedelta(days=1)),
            self._consumed(match))

    def _resolve_weekday_ref(self, match, anchor):
        wd_tok = match.slots.get("WEEKDAY") or match.slots["WEEKDAYFULL"]
        target = self.spec.weekdays[wd_tok.text]
        rel_tok = match.slots.get("REL_MARKER")
        base = _midnight(anchor)
        ntolast_tok = match.slots.get("NTOLAST")
        penult_tok = match.slots.get("PENULT")
        if ntolast_tok is not None or penult_tok is not None:
            # "second-to-last/penultimate <weekday>", no "of <scope>" -- the
            # unscoped sibling of ``_resolve_scoped_ordinal``'s "<ordinal>
            # to last WEEKDAY of MONTH" reading, using the SAME -N-from-last
            # math, just anchored on today's week instead of a named scope:
            # each extra step back from "last" costs one more whole week.
            if penult_tok is not None:
                n = -2
            else:
                ord_tok = match.slots.get("ORD")
                v = int(ord_tok.value) if ord_tok is not None else 2
                if not 2 <= v <= 4:
                    return None
                n = -v
            back = (anchor.weekday() - target) % 7 or 7
            value = base - timedelta(days=back + (-n - 1) * 7)
            return Resolution(_day_span(value), self._consumed(match))
        # A bare weekday ("friday") names the next occurrence, and the anchor's own
        # day when it is that weekday: a day is a span, and a span that contains the
        # anchor is the current one, as a bare month is.
        if rel_tok is None:
            value = base + timedelta(days=(target - anchor.weekday()) % 7)
            return Resolution(_day_span(value), self._consumed(match))
        rel = self.spec.rel_markers[rel_tok.text]
        if rel > 0:      # next
            ahead = (target - anchor.weekday()) % 7 or 7
            value = base + timedelta(days=ahead)
        elif rel < 0:    # last
            back = (anchor.weekday() - target) % 7 or 7
            value = base - timedelta(days=back)
        else:            # this: the first such weekday on or after today
            value = base + timedelta(days=(target - anchor.weekday()) % 7)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_weekday_of_week(self, match, anchor):
        """"friday of next week", "next week friday": the named weekday of the calendar
        week (locale ``week_start``) that the relative marker shifts to."""
        if self.spec.units.get(match.slots["UNIT"].text) != "week":
            return None
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        target = self.spec.weekdays[match.slots["WEEKDAYFULL"].text]
        base = _midnight(anchor)
        start_idx = _WEEK_START.get(self.conventions.week_start, 0)
        week_start = (base - timedelta(days=(anchor.weekday() - start_idx) % 7)
                      + timedelta(weeks=rel))
        value = week_start + timedelta(days=(target - start_idx) % 7)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_before_last(self, match, anchor):
        """"the <X> before last" -- the X two occurrences into the past: the most recent
        past X, then one whole period earlier."""
        if self.spec.rel_markers[match.slots["REL_MARKER"].text] != -1:
            return None
        base = _midnight(anchor)
        wd_tok = match.slots.get("WEEKDAY")
        if wd_tok is not None:
            target = self.spec.weekdays[wd_tok.text]
            back = (anchor.weekday() - target) % 7 or 7          # last occurrence
            value = base - timedelta(days=back + 7)              # one more back
            return Resolution(_day_span(value), self._consumed(match))
        dp_tok = match.slots.get("DAYPART")
        if dp_tok is not None:
            name = self.spec.dayparts[dp_tok.text]
            day = AstroDate.from_datetime(base - timedelta(days=2))
            return Resolution(_daypart_band(day, name), self._consumed(match))
        kind = self.spec.units.get(match.slots["UNIT"].text)
        span = self._period_span(kind, -2, anchor)
        if span is None:
            return None
        return Resolution(span, self._consumed(match))

    def _resolve_after_next(self, match, anchor):
        """"the <X> after next" -- skip one occurrence ahead (next-next): "the day after
        next" is the anchor + 2 days, "the morning after next" the morning of that day,
        "the week after next" the week after *next* week."""
        if self.spec.rel_markers[match.slots["REL_MARKER"].text] != 1:
            return None
        base = _midnight(anchor)
        dp_tok = match.slots.get("DAYPART")
        if dp_tok is not None:
            name = self.spec.dayparts[dp_tok.text]
            day = AstroDate.from_datetime(base + timedelta(days=2))
            return Resolution(_daypart_band(day, name), self._consumed(match))
        kind = self.spec.units.get(match.slots["UNIT"].text)
        if kind == "day":
            return Resolution(_day_span(base + timedelta(days=2)),
                              self._consumed(match))
        # Coarser "the <unit> after next" (week/month) is a DEFERRED gap: the repo
        # deliberately returns None for "the week after next" (an offset the grammar
        # does not spell -- see test_nl_gap_residue), so declining the reading here
        # preserves that contract rather than fabricating a span.
        return None

    def _resolve_weekday_ago(self, match, anchor):
        """"a <weekday> ago" -- the most recent PAST occurrence of the weekday, the same
        reckoning as "last <weekday>" ("a Monday ago" == "last Monday")."""
        target = self.spec.weekdays[match.slots["WEEKDAY"].text]
        back = (anchor.weekday() - target) % 7 or 7              # strictly past
        value = _midnight(anchor) - timedelta(days=back)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_unit_ago_weekday(self, match, anchor):
        """"a week ago Tuesday", "a fortnight ago Monday" -- the named weekday of the week
        that was N units ago."""
        kind = self.spec.units.get(match.slots["UNIT"].text)
        weeks = {"week": 1, "fortnight": 2}.get(kind)
        if weeks is None:
            return None
        qty = int(self._offset_quantity(match))
        base = _midnight(anchor) - timedelta(weeks=weeks * qty)
        target = self.spec.weekdays[match.slots["WEEKDAY"].text]
        start_idx = _WEEK_START.get(self.conventions.week_start, 0)
        week_start = base - timedelta(days=(base.weekday() - start_idx) % 7)
        value = week_start + timedelta(days=(target - start_idx) % 7)
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_rel_period(self, match, anchor):
        """"next/last/this <period unit>": the whole calendar period that contains the
        anchor -- the week, month, year, decade, ... -- shifted by the relative marker."""
        kind = self.spec.units.get(match.slots["UNIT"].text)
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        span = self._period_span(kind, rel, anchor)
        if span is None:
            return None
        return Resolution(span, self._consumed(match))

    def _resolve_rel_span(self, match, anchor):
        """"the next/last <N> <units>": a rolling span of N whole units forward
        (next/coming) or backward (last/past) from the anchor DAY -- "the next 3 weeks"
        is ``[today, today + 21 days)``, "the last 2 months" is ``[2 months ago,
        today)``."""
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        num = int(match.slots["NUM"].value)
        kind = self.spec.units.get(match.slots["UNIT"].text)
        if rel == 0 or num < 1:
            return None
        base = _midnight(anchor)
        far = _shift_units(base, kind, num if rel > 0 else -num)
        if far is None:
            return None
        lo, hi = (base, far) if rel > 0 else (far, base)
        return Resolution(DateSpan(AstroDate.from_datetime(lo),
                                   AstroDate.from_datetime(hi)),
                          self._consumed(match))

    def _resolve_rel_span_quarter(self, match, anchor):
        """"the next/last <N> quarters": calendar-aligned, unlike the day-anchored
        :meth:`_resolve_rel_span`."""
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        num = int(match.slots["NUM"].value)
        if rel == 0 or num < 1:
            return None
        cur = (anchor.month - 1) // 3          # 0-based current quarter
        cur_abs = anchor.year * 4 + cur         # absolute quarter index

        def _quarter_start(abs_idx):
            year, q = divmod(abs_idx, 4)
            return datetime(year, 3 * q + 1, 1)

        if rel > 0:
            lo = _quarter_start(cur_abs + 1)
            hi = _quarter_start(cur_abs + 1 + num)
        else:
            lo = _quarter_start(cur_abs - num)
            hi = _quarter_start(cur_abs)
        return Resolution(DateSpan(AstroDate.from_datetime(lo),
                                   AstroDate.from_datetime(hi)),
                          self._consumed(match))

    def _resolve_rel_span_weekend(self, match, anchor):
        """"the next/last <N> weekends": the *covering* span from the start of the nearest
        upcoming weekend through the end of the Nth ("the next 2 weekends" is Sat-start
        of the imminent weekend to Sun-end of the one after it), or from the start of
        the Nth-back weekend through the end of the most recently ended one ("the last 2
        weekends")."""
        rel = self.spec.rel_markers[match.slots["REL_MARKER"].text]
        num = int(match.slots["NUM"].value)
        if rel == 0 or num < 1:
            return None
        base = _midnight(anchor)
        start_idx = _WEEK_START.get(self.conventions.week_start, 0)
        wknd_idx = self.conventions.weekend_start
        week_start = base - timedelta(days=(anchor.weekday() - start_idx) % 7)
        first = week_start + timedelta(days=(wknd_idx - start_idx) % 7)
        if rel > 0:
            if first < base:
                first += timedelta(weeks=1)
            lo = first
            hi = first + timedelta(weeks=num - 1) + timedelta(days=2)
        else:
            if first + timedelta(days=2) > base:
                first -= timedelta(weeks=1)
            hi = first + timedelta(days=2)
            lo = first - timedelta(weeks=num - 1)
        return Resolution(DateSpan(AstroDate.from_datetime(lo),
                                   AstroDate.from_datetime(hi)),
                          self._consumed(match))

    def _period_span(self, kind, rel, anchor):
        """The whole calendar period of ``kind`` containing the anchor, shifted by ``rel``
        whole units."""
        if kind == "week":
            base = _midnight(anchor)
            start_idx = _WEEK_START.get(self.conventions.week_start, 0)
            back = (anchor.weekday() - start_idx) % 7
            week_start = base - timedelta(days=back) + timedelta(weeks=rel)
            s = AstroDate.from_datetime(week_start)
            return DateSpan(s, s + timedelta(days=7))
        if kind == "day":
            value = _midnight(anchor) + timedelta(days=rel)
            return _day_span(value)
        if kind == "month":
            base = _add_months(_midnight(anchor).replace(day=1), rel)
            return _gregorian_month_span(base.year, base.month)
        steps = {"year": 1, "decade": 10, "century": 100, "millennium": 1000}
        if kind in steps:
            step = steps[kind]
            start_year = (anchor.year // step) * step + rel * step
            s = AstroDate(start_year, 1, 1)
            return DateSpan(s, _unit_end(s, kind))
        return None

    def _resolve_fuzzy_period(self, match, anchor):
        """"early/mid/late" (or "beginning/end of") a calendar period naming a UNIT -- "the
        beginning of the month", "early next week", "late this year"."""
        from chronologia import subdivide
        kind = self.spec.units.get(match.slots["UNIT"].text)
        if kind not in ("week", "month", "year", "decade", "century",
                        "millennium"):
            return None
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok is not None else 0
        parent = self._period_span(kind, rel, anchor)
        if parent is None:
            return None
        part = self.spec.period_parts[match.slots["PART"].text]
        # Snap the interior thirds of an era-scale period (decade/century/ millennium)
        # to whole years so a coarse-precision phrase yields no fractional-day
        # boundaries; week/month/year keep their finer native cuts.
        snap = {"decade": "year", "century": "year",
                "millennium": "year"}.get(kind)
        span = subdivide(parent, part, snap=snap)
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    #: month index a calendar quarter (1..4) begins on.
    def _resolve_quarter_ref(self, match, anchor):
        """A calendar quarter: "Q3 2026", "the third quarter of 2026", "the third quarter"
        (anchor year), "next/this/last quarter"."""
        rel_tok = match.slots.get("REL_MARKER")
        num_tok = match.slots.get("ORD") or match.slots.get("NUM")
        if rel_tok is not None:
            rel = self.spec.rel_markers[rel_tok.text]
            cur = (anchor.month - 1) // 3               # 0-based current quarter
            total = cur + rel
            year = anchor.year + total // 4
            q = total % 4 + 1
        elif num_tok is not None:
            q = int(num_tok.value)
            if not 1 <= q <= 4:
                return None
            year_tok = match.slots.get("YEAR")
            era_tok = match.slots.get("ERA")
            if era_tok is not None and year_tok is None:
                # a stray era marker with no YEAR bound alongside it -- see the
                # identical guard in ``_resolve_calendar_date`` for why this refuses
                # rather than silently falling back to the anchor's year.
                return None
            if year_tok is not None and era_tok is not None:
                # an era-qualified year ("the first quarter of 500 BC") composes
                # through the same era registry the bare era_bc/ era_ad constructions
                # use -- see the ``ERA`` slot's docstring.
                year = _year_with_era(year_tok, era_tok, self.spec)
            else:
                year = (_pivot_two_digit_year(year_tok, anchor.year)
                        if year_tok is not None else anchor.year)
        else:                                           # bare "the quarter"
            q = (anchor.month - 1) // 3 + 1              # anchor's own quarter
            year = anchor.year
        m = 3 * (q - 1) + 1
        end_year, end_month = (year + 1, 1) if m + 3 > 12 else (year, m + 3)
        span = DateSpan(AstroDate(year, m, 1), AstroDate(end_year, end_month, 1))
        part_tok = match.slots.get("PART")
        if part_tok is not None:
            from chronologia import subdivide
            span = subdivide(span, self.spec.period_parts[part_tok.text])
            return Resolution(DateSpan(span.start, span.end),
                              self._consumed(match))
        unit_tok = match.slots.get("UNIT")               # "last day of ..."
        if unit_tok is not None and self.spec.units.get(unit_tok.text) == "day":
            last = span.end + timedelta(days=-1)
            return Resolution(DateSpan(last, span.end), self._consumed(match))
        return Resolution(span, self._consumed(match))

    def _resolve_iso_week_ref(self, match, anchor):
        """An ISO-8601 week: "week 32", "week 32 of 2026", "the 10th week of 2024" ->
        ``[Monday, next Monday)``. ISO weeks start on Monday whatever the locale's
        ``week_start``; week 1 holds the year's first Thursday."""
        ord_tok = match.slots.get("ORD")
        if ord_tok is not None and not ord_tok.ordinal:
            return None
        num_tok = match.slots.get("NUM") or ord_tok
        year_tok = match.slots.get("YEAR")
        # a two-digit / apostrophe year ("week 5 of '24") pivots through the
        # anchor-relative window like every other year slot; reading it raw gave
        # ISO year 24 AD.
        year = (_pivot_two_digit_year(year_tok, anchor.year)
                if year_tok is not None else anchor.year)
        monday = _nth_iso_week_of_year(
            year, int(num_tok.value) if num_tok is not None else -1)
        if monday is None:
            return None
        s = AstroDate.from_date(monday)
        return Resolution(DateSpan(s, s + timedelta(days=7)),
                          self._consumed(match))

    def _resolve_iso_week_date(self, match, anchor):
        """The ISO 8601 §4.4.4.2 week literal ``YYYY-Www`` (a week) or ``YYYY-Www-D`` (day
        1 = Monday .. 7 = Sunday). The year is the ISO week-numbering year: ``2020-W53``
        starts 2020-12-28. :meth:`datetime.date.fromisocalendar` does the arithmetic."""
        raw = match.slots["ISOWEEK"].text
        # the week number is one or two digits (the standard pads it, real
        # writing often does not), so the parts are read by shape rather than
        # by fixed offsets into the literal.
        parts = _ISOWEEK_PARTS.fullmatch(raw)
        year, week = int(parts["year"]), int(parts["week"])
        weekday = parts["weekday"]
        if weekday:
            d = int(weekday)
            if not 1 <= d <= 7:
                return decline(f"there is no ISO weekday {d}")
            if _nth_iso_week_of_year(year, week) is None:
                return decline(f"{year} has no ISO week {week}")
            day = date.fromisocalendar(year, week, d)   # ValueError -> None
            s = AstroDate.from_date(day)
            return Resolution(DateSpan(s, s + timedelta(days=1)),
                              self._consumed(match))
        if _nth_iso_week_of_year(year, week) is None:
            return decline(f"{year} has no ISO week {week}")
        monday = date.fromisocalendar(year, week, 1)
        s = AstroDate.from_date(monday)
        return Resolution(DateSpan(s, s + timedelta(days=7)),
                          self._consumed(match))

    def _resolve_weekend_ref(self, match, anchor):
        """"this/next/last weekend": the two-day weekend of the anchor's week, shifted a
        whole week per the relative marker."""
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok is not None else 0
        base = _midnight(anchor)
        start_idx = _WEEK_START.get(self.conventions.week_start, 0)
        week_start = base - timedelta(days=(anchor.weekday() - start_idx) % 7)
        wknd_idx = self.conventions.weekend_start
        first = week_start + timedelta(days=(wknd_idx - start_idx) % 7)
        if rel_tok is not None and rel_tok.text in self.spec.upcoming:
            # "komend weekend": the first weekend that has not begun.
            rel = 0 if first > base else 1
        first = first + timedelta(weeks=rel)
        s = AstroDate.from_datetime(first)
        return Resolution(DateSpan(s, s + timedelta(days=2)),
                          self._consumed(match))

    def _resolve_weekend_of_month(self, match, anchor):
        """"the first/second/.../last weekend of <month> [year]": the Nth (or, with
        ``ordlast``, the last) weekend WITHIN that month -- the Saturday/Sunday pair
        whose Saturday (the locale's ``weekend_start`` day) falls in the named month,
        reusing the same weekend-opens-the-day machinery as :meth:`_resolve_weekend_ref`
        / :meth:`_resolve_rel_span_weekend` (:func:`_nth_weekday_of_month` with the
        weekend's opening day). The month's year follows the rule of a bare month
        (ruling 1, :meth:`_month_year`): an explicit YEAR wins; otherwise a month that
        holds the anchor is this one and a month that has ended is next year's -- "the
        first weekend of june" said in December names June of the next year."""
        ord_tok = match.slots.get("ORD")
        n = int(ord_tok.value) if ord_tok is not None else -1
        month = self.spec.months[match.slots["MONTH"].text]
        year_tok = match.slots.get("YEAR")
        era_tok = match.slots.get("ERA")
        if era_tok is not None and year_tok is None:
            # a stray era marker with no YEAR bound alongside it means the number that
            # should have been the year instead got swallowed by a DIFFERENT slot --
            # e.g. "march 5 BC", where DAY takes the "5" a month-less reading would
            # have given YEAR and the ERA marker is left dangling on its own.
            return None
        if year_tok and era_tok is not None:
            # an era-qualified year ("the last weekend of june 500 BC") composes
            # through the same era registry the bare era_bc/era_ad constructions use
            # -- see the ``ERA`` slot's docstring.
            year = _year_with_era(year_tok, era_tok, self.spec)
            start = _nth_weekday_of_month_astro(
                year, month, self.conventions.weekend_start, n)
            if start is None:                         # no such Nth weekend
                return decline(no_such(_era_scope(month, year_tok, era_tok),
                                       n, "weekend"))
            return Resolution(DateSpan(start, start + timedelta(days=2)),
                              self._consumed(match))
        year, bare = self._part_month_year(match, month, anchor)
        weekend_start = self.conventions.weekend_start

        def weekend_end(y):
            day = _nth_weekday_of_month(y, month, weekend_start, n)
            return (None if day is None
                    else datetime(day.year, day.month, day.day)
                    + timedelta(days=2))

        year = self._part_year(year, bare, month, anchor, weekend_end)
        value = _nth_weekday_of_month(year, month, weekend_start, n)
        if value is None:                            # no such Nth weekend
            # a year the speaker did not name is only the anchor's: some
            # other year may hold the weekend
            return decline(ordinal_cap(n, "weekend", month,
                                       year if year_tok else None))
        start = AstroDate.from_date(value)
        return Resolution(DateSpan(start, start + timedelta(days=2)),
                          self._consumed(match))

    def _resolve_calendar_date(self, match, anchor):
        month_tok = match.slots["MONTH"]
        month = self.spec.months[month_tok.text]
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
        day_tok = match.slots.get("DAY")
        year_tok = match.slots.get("YEAR")
        era_tok = match.slots.get("ERA")
        day = int(day_tok.value) if day_tok else 1
        prefer_future = self.spec.construction_flags.get(
            "calendar_date", {}).get("prefer_future", False)
        if era_tok is not None and year_tok is None:
            # a stray era marker with no YEAR bound alongside it: the number that
            # should have been the year instead got swallowed by DAY -- e.g. "march 5
            # BC", where DAY takes the "5" and the ERA marker is left dangling on its
            # own.
            return None
        if year_tok and era_tok is not None:
            # an era-qualified year ("1st january 500 BC") composes through
            # the same era registry the bare era_bc/era_ad constructions use,
            # rather than reading "500" as the Gregorian year AD 500 and
            # stranding "BC" as remainder -- see the ``ERA`` slot's docstring.
            year = _year_with_era(year_tok, era_tok, self.spec)
            if bad_day(year, month, day):
                return decline(f"{_era_scope(month, year_tok, era_tok)} "
                               f"has no {ordinal(day)}")
            astro = AstroDate(year, month, day)
            span = DateSpan(astro, astro + timedelta(days=1)) if day_tok \
                else _gregorian_month_span(year, month)
            return Resolution(span, self._consumed(match))
        # a year phrase after the month ("march of this year", "5 марта
        # прошлого года", "noviembre del año que viene") names the year
        # outright; only "marzo pasado" has the marker right after the month
        year_phrase = (rel_tok is not None and rel_tok.index > month_tok.index
                       and (match.span[1] > rel_tok.index + 1
                            or rel_tok.index > month_tok.index + 1))
        if year_tok:
            year = _pivot_two_digit_year(year_tok, anchor.year)
        else:
            year = anchor.year
            if year_phrase:
                year += rel
            elif rel < 0:
                # "last October": the latest such month that has ended
                if month >= anchor.month:
                    year -= 1
            elif rel > 0:
                # "next July": the first such month after the anchor's
                if month <= anchor.month:
                    year += 1
            elif prefer_future and not day_tok and month < anchor.month:
                # A bare month names its next occurrence as a span: the month
                # that holds the anchor is this one, a month that has already
                # ended is next year's.
                year += 1
        if year_tok or year_phrase:
            if reason := bad_day(year, month, day):
                return decline(reason)
            value = datetime(year, month, day)
        elif day_tok and rel < 0:
            # "last March 5": the latest such day before today
            value = _last_day_month(month, day, anchor)
            if value is None:
                return None
            year = value.year
        elif prefer_future and day_tok:
            value = _next_day_month(month, day, anchor)
            if value is None:
                return None
            year = value.year
        else:
            if bad_day(year, month, day):
                # the anchor's year lacks the day; report only a day no year has
                return decline(bad_day(None, month, day))
            value = datetime(year, month, day)
        span = _day_span(value) if day_tok \
            else _gregorian_month_span(year, month)
        return Resolution(span, self._consumed(match))

    def _resolve_reckoned_date(self, match, anchor):
        """Reckoned date over a registered calendar ("5 Tishrei 5785", "15 Sha'ban"): the
        unified family the design folds ``era_date`` and ``nongregorian_date`` into."""
        cal_key = match.calendar
        surface = match.slots["CAL_MONTH"].text
        month = self.spec.calendar_months[cal_key][surface]
        calendar = CALENDARS[cal_key]
        day_tok = match.slots.get("DAY")
        year_tok = match.slots.get("YEAR")
        day = int(day_tok.value) if day_tok else 1
        prefer_future = self.spec.construction_flags.get(
            match.construction, {}).get("prefer_future", False)
        anchor_jdn = gregorian_to_jdn(anchor.year, anchor.month, anchor.day)
        if year_tok:
            year = _pivot_two_digit_year(year_tok, anchor.year)
        else:
            year = calendar.from_jdn(anchor_jdn)[0]     # anchor's calendar year
            if prefer_future and not day_tok:
                # A bare month names its next occurrence, as on the Gregorian path: a
                # month that has already ended is next year's.
                nyear, nmonth = (year, month + 1) \
                    if month < calendar.month_count else (year + 1, 1)
                if calendar.to_jdn(nyear, nmonth, 1) <= anchor_jdn:
                    year += 1
        if not year_tok and prefer_future and day_tok:
            # Same walk as the Gregorian path, in calendar space: a bare day-and-month
            # names the next time that day comes round, and the Hijri and Hebrew years
            # skip days the Gregorian one never does -- a 30th of a month that is 29
            # days long this year, or any day of Adar II in a common Hebrew year.
            for y in range(year, year + _ROLL_YEAR_LIMIT):
                try:
                    cand = calendar.to_jdn(y, month, day)
                except ValueError:
                    continue                            # no such day that year
                if calendar.from_jdn(cand) != (y, month, day):
                    continue
                if cand >= anchor_jdn:
                    year, jdn = y, cand
                    break
            else:
                return decline(f"{surface} never has a day {day}")
        else:
            jdn = calendar.to_jdn(year, month, day)     # raises on impossible
        if calendar.from_jdn(jdn) != (year, month, day):
            return decline(f"{surface} {year} has no day {day}")
        start = AstroDate(*jdn_to_gregorian(jdn))       # ValueError -> None
        if day_tok:
            span = DateSpan(start, start + timedelta(days=1))
        else:
            # month-wide: convert this month's first day AND next month's
            # first day through the calendar's own JDN hub, so the span tiles
            month_count = calendar.month_count
            nyear, nmonth = (year, month + 1) if month < month_count \
                else (year + 1, 1)
            end = AstroDate(*jdn_to_gregorian(calendar.to_jdn(nyear, nmonth, 1)))
            span = DateSpan(start, end)
        return Resolution(span, self._consumed(match))

    # ``nongregorian_date`` is the legacy construction name kept as an alias
    # for the unified ``reckoned_date`` family (zz/ar/he lang.json still use it)
    _resolve_nongregorian_date = _resolve_reckoned_date

    def _resolve_iso_date(self, match, anchor):
        """An ISO-8601 year-first literal: full date or day-less year-month.

        ``YYYY-MM-DD`` / ``YYYY/MM/DD`` / ``YYYY.MM.DD`` (the Hungarian civil form) is
        day-wide; ``YYYY-MM`` (dash only) is month-wide, as "June 2027" is."""
        parts = re.split(r"[/.-]", match.slots["ISO"].text)
        if len(parts) == 2:                              # year-month, no day
            y, m = int(parts[0]), int(parts[1])
            if not 1 <= m <= 12:
                return None
            return Resolution(_gregorian_month_span(y, m),
                              self._consumed(match))
        y, m, d = (int(p) for p in parts)
        if not 1 <= m <= 12:
            return decline(f"{y} has no month {m}")
        if reason := bad_day(y, m, d):
            return decline(reason)
        start = AstroDate(y, m, d)
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    def _resolve_numeric_date(self, match, anchor):
        """A numeric date ("12/11/2024", "5-6-24", "15.06.2020"), day-wide.

        The locale's ``dmy`` decides the order, except that a month component
        above 12 swaps with a valid one ("13/12/2024" is 13 December), as
        dateutil's dayfirst heuristic does."""
        # the dotted civil date may be written with a space after each dot ("15. 6.
        # 2020"); strip the separator's surrounding whitespace so each component is
        # bare digits and the two-digit year pivot still measures length correctly.
        a, b, y = re.split(r"\s*[/.-]\s*", match.slots["NUMDATE"].text.strip())
        year = _pivot_year_str(y, anchor.year)
        first, second = int(a), int(b)
        if self.spec.conventions.dmy:
            day, month = first, second
        else:
            month, day = first, second
        # unambiguous swap: the flagged month can't be a month but the other
        # component is a valid one -> the surface must be day-first here
        if month > 12 and day <= 12:
            day, month = month, day
        if not 1 <= month <= 12:
            return None
        if reason := bad_day(year, month, day):
            return decline(reason)
        start = AstroDate(year, month, day)
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    def _resolve_spoken_numeric_date(self, match, anchor):
        """Day, month and year said as three numbers ("cinque tre duemilaventisei"), in
        that order, day-wide."""
        slots = match.slots
        year = int(slots["SPYEAR"].value)
        if "SPDAYMONTH" in slots:
            # a joined tens and unit: 23 is day 20, month 3
            day, month = divmod(int(slots["SPDAYMONTH"].value), 10)
            day *= 10
        else:
            day, month = (int(spoken_value(slots[name]))
                          for name in ("SPDAY", "SPMONTH"))
        if reason := bad_day(year, month, day):
            return decline(reason)
        start = AstroDate(year, month, day)
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    def _resolve_numeric_day_month(self, match, anchor):
        """A slash day and month with no year ("25/12"): the next time that day comes
        round, as a bare day-and-month reads (class 3). A locale declares the
        construction when CLDR writes its numeric day and month that way:
        CLDR 49 gives pt and pt-PT the pattern "dd/MM" for the skeletons ``Md`` and ``MMdd``
        (``availableFormats``)."""
        tok = match.slots.get("DAYMONTH") or match.slots["PADDAYMONTH"]
        first, second = (int(part) for part in tok.text.split("/"))
        day, month = ((first, second) if self.spec.conventions.dmy
                      else (second, first))
        value = _next_day_month(month, day, anchor)
        if value is None:
            return None
        return Resolution(_day_span(value), self._consumed(match))

    def _resolve_hebrew_new_year(self, match, anchor):
        """"the hebrew new year N": Rosh Hashanah of Hebrew year N -- 1 Tishrei (month 7 in
        the Nisan-first month numbering this calendar uses), day-wide, converted through
        the Hebrew calendar's JDN hub."""
        year = _pivot_two_digit_year(match.slots["YEAR"], anchor.year)
        cal = CALENDARS["hebrew"]
        start = AstroDate(*jdn_to_gregorian(cal.to_jdn(year, 7, 1)))
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    def _resolve_year_ref(self, match, anchor):
        """A bare calendar year ("2027", "in 1995", "the year 2000"): a year-wide span
        ``[Jan 1 y, Jan 1 y+1)``."""
        gyear = match.slots.get("GYEAR")
        smallyear = match.slots.get("SMALLYEAR")
        if gyear is not None:
            # an apostrophe two-digit GYEAR ("'99", "in '05") pivots through the
            # anchor-relative window; a full digit year is taken as written.
            year = (_window_two_digit_year(int(gyear.value), anchor.year)
                    if gyear.apostrophe
                    and len(gyear.raw.rstrip(".")) == 2 else int(gyear.value))
        elif smallyear is not None:
            # "in year 5"/"the year 5": an explicit year_word licenses a
            # small (< GYEAR_MIN) bare year as the absolute year N -- the
            # only alternative reading in play ("in a year" + a stranded
            # count) is never acceptable, so a below-window numeral bound to
            # year_word is taken literally rather than refused.
            year = int(smallyear.value)
        else:
            year = int(match.slots["NUM"].value) * self.spec.scales[
                match.slots["SCALE"].text]
            if not GYEAR_MIN <= year <= GYEAR_MAX:
                return None
        # Dual-calendar locales (fa) read a bare full-digit year on their PRIMARY
        # civil calendar, not literal Gregorian: contemporary Persian "1402" is
        # Solar-Hijri 1402 (2023-03-21..2024-03-21), never medieval Gregorian 1402 AD.
        flags = self.spec.construction_flags.get("year_ref", {})
        cal_key = flags.get("calendar")
        lo, hi = flags.get("calendar_year_range", (0, -1))
        if (cal_key and gyear is not None and not gyear.apostrophe
                and lo <= year <= hi):
            calendar = CALENDARS[cal_key]
            start = AstroDate(*jdn_to_gregorian(calendar.to_jdn(year, 1, 1)))
            end = AstroDate(*jdn_to_gregorian(calendar.to_jdn(year + 1, 1, 1)))
            span = DateSpan(start, end)
        else:
            span = DateSpan(AstroDate(year, 1, 1), AstroDate(year + 1, 1, 1))
        # An optional early/mid/late PART narrows the year to that third
        # ("late 2017"), the same span-native narrowing decade/month fuzzy use.
        part_tok = match.slots.get("PART")
        if part_tok is not None:
            from chronologia import subdivide
            span = subdivide(span, self.spec.period_parts[part_tok.text])
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    def _decade_start(self, decade_tok, num_tok, anchor):
        """The Gregorian year a decade phrase begins on."""
        if decade_tok is not None:
            tens = self.spec.decade_words[decade_tok.text]
        elif num_tok.count:                     # it "tra 1000 e 2000 persone"
            return None
        else:
            n = int(num_tok.value)
            if n >= 1000:                       # explicit 4-digit decade
                return n - n % 10
            if n % 10 or not 0 <= n <= 90:      # a bare tens must be a multiple
                return None
            tens = n
        base = (anchor.year // 100) * 100 + tens
        return base - 100 if base > anchor.year else base

    def _resolve_decade_ref(self, match, anchor):
        """A decade span ("the 1990s", "the nineties", "the 90s"): ten years wide."""
        base = self._decade_start(match.slots.get("DECADE"),
                                  match.slots.get("NUM")
                                  or match.slots.get("DNUM"), anchor)
        if base is None:
            return None
        span = DateSpan(AstroDate(base, 1, 1), AstroDate(base + 10, 1, 1))
        part_tok = match.slots.get("PART")
        if part_tok is not None:
            from chronologia import subdivide
            span = subdivide(span, self.spec.period_parts[part_tok.text],
                             snap="year")
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    def _month_year(self, month, anchor):
        """The year of a named month with no year, as ruling 1 reads it."""
        if month < anchor.month and self._rolls():
            return anchor.year + 1
        return anchor.year

    def _rolls(self):
        return self.spec.construction_flags.get(
            "calendar_date", {}).get("prefer_future", False)

    def _part_month_year(self, match, month, anchor):
        """``(year, bare)`` for the named month of a part of a month. With neither, the
        month is the bare month of ruling 1, and ``bare`` is true: the part itself then
        rolls once it has ended (:meth:`_part_year`)."""
        year_tok = match.slots.get("YEAR")
        if year_tok is not None:
            return _pivot_two_digit_year(year_tok, anchor.year), False
        month_tok = match.slots["MONTH"]
        rel_tok = match.slots.get("REL_MARKER")
        if rel_tok is None or rel_tok.index < month_tok.index:
            return self._month_year(month, anchor), rel_tok is None
        rel = self.spec.rel_markers[rel_tok.text]
        if (match.span[1] > rel_tok.index + 1
                or rel_tok.index > month_tok.index + 1):
            return anchor.year + rel, False         # a year phrase
        if rel < 0:                                 # "janvier dernier"
            return anchor.year - (month >= anchor.month), False
        if rel > 0:                                 # "janvier prochain"
            return anchor.year + (month <= anchor.month), False
        return anchor.year, False

    def _part_year(self, year, bare, month, anchor, end_of):
        """The year of a part of a month with no year or marker of its own. Ruling C reads
        the part as a span: it is the first one whose end is after the anchor."""
        if not bare or not self._rolls():
            return year
        now = anchor.replace(tzinfo=None)
        for y in (year - 1, year, year + 1):
            end = end_of(y)
            if end is None:
                if y >= year:
                    return y
                continue
            if end > now:
                return y
        return year

    def _resolve_month_fuzzy(self, match, anchor):
        """"early/mid/late <month>": the early/mid/late third of that month, sliced by
        :func:`chronologia.subdivide`."""
        from chronologia import subdivide
        month = self.spec.months[match.slots["MONTH"].text]
        part = self.spec.period_parts[match.slots["PART"].text]
        year, bare = self._part_month_year(match, month, anchor)
        year = self._part_year(
            year, bare, month, anchor,
            lambda y: _naive_end(subdivide(_gregorian_month_span(y, month),
                                           part)))
        span = subdivide(_gregorian_month_span(year, month), part)
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    def _resolve_month_day_ref(self, match, anchor):
        """"the first of the month" / "on the 3rd": the Nth day of the current month,
        rolled to next month when that day has already passed (prefer_future)."""
        ord_tok = (match.slots.get("ORD") or match.slots.get("WORDORD")
                   or match.slots.get("NORD") or match.slots["DORD"])
        day = int(ord_tok.value)
        if "WEEKDAYFULL" in match.slots:
            return self._weekday_with_day(match, anchor, day)
        rel_tok = match.slots.get("REL_MARKER")
        # A marker before the day ("o próximo dia 5") names the next day with
        # that number, not a month: it rolls like the bare day, strictly after
        # the anchor's own day.
        strict = False
        if rel_tok is not None and rel_tok.index < ord_tok.index:
            if self.spec.rel_markers[rel_tok.text] <= 0:
                return None
            rel_tok, strict = None, True
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
        base = _add_months(datetime(anchor.year, anchor.month, 1), rel)
        prefer_future = self.spec.construction_flags.get(
            "month_day_ref", {}).get("prefer_future", False)
        try:
            value = datetime(base.year, base.month, day)
        except ValueError:
            value = None                            # day absent in this month
        # an explicit this/next/last marker names the month outright; only the bare
        # "the Nth of the month" rolls forward -- to the next month that actually HAS
        # this day-of-month -- when the day is absent this month or has already
        # passed.
        roll = rel_tok is None and prefer_future and (
            value is None or value < _midnight(anchor)
            or (strict and value == _midnight(anchor)))
        if roll:
            for step in range(1, 13):
                nxt = _add_months(datetime(base.year, base.month, 1), step)
                try:
                    value = datetime(nxt.year, nxt.month, day)
                    break
                except ValueError:
                    continue
            else:
                return None
        if value is None:                           # no roll and day is absent
            # a bare "the 31st" names no month, so another month may hold it
            return decline(bad_day(base.year, base.month, day) if rel_tok else None)
        return Resolution(_day_span(value), self._consumed(match))

    def _weekday_with_day(self, match, anchor, day):
        """"friday the 13th": the nearest month whose 13th is a friday, the
        anchor's own day included. "next" and "last" leave that day out.

        A day of the month returns to its weekday in 14 months, the 31st in 20."""
        target = self.spec.weekdays[match.slots["WEEKDAYFULL"].text]
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
        today = _midnight(anchor)
        for step in range(21):
            month = _add_months(datetime(anchor.year, anchor.month, 1),
                                -step if rel < 0 else step)
            try:
                value = month.replace(day=day)
            except ValueError:                      # the month has no such day
                continue
            if value.weekday() == target and (
                    value < today if rel < 0 else value > today if rel > 0
                    else value >= today):
                return Resolution(_day_span(value), self._consumed(match))
        return None

    #: scope-word kind -> that period's length in whole years.
    _HALF_SCOPES = {"decade": 10, "century": 100, "millennium": 1000}

    def _resolve_half_period(self, match, anchor):
        """"the first/second half of <period>": the calendar half of a year, decade,
        century or millennium, or the half of a named month."""
        num_tok = match.slots.get("NUM")
        n = int(num_tok.value) if num_tok is not None else 2
        if n not in (1, 2):
            return None
        month_tok = match.slots.get("MONTH")
        if month_tok is not None:
            from chronologia import subdivide
            month = self.spec.months[month_tok.text]
            year_tok = match.slots.get("YEAR")
            era_tok = match.slots.get("ERA")
            if era_tok is not None and year_tok is None:
                # a stray era marker with no YEAR bound alongside it -- see
                # ``_resolve_calendar_date``'s identical guard: composing here would
                # silently substitute the anchor's year for the (unreadable) named
                # one, so this reading is refused rather than guessed.
                return None
            if year_tok is not None and era_tok is not None:
                # an era-qualified year ("first half of august 44 BC")
                # composes through the same era registry the bare
                # era_bc/era_ad constructions and calendar_date/
                # weekend_of_month use -- see the ``ERA`` slot's docstring.
                year = _year_with_era(year_tok, era_tok, self.spec)
            part = "first_half" if n == 1 else "second_half"
            if year_tok is None or era_tok is None:
                year, bare = self._part_month_year(match, month, anchor)
                year = self._part_year(
                    year, bare, month, anchor,
                    lambda y: _naive_end(subdivide(
                        _gregorian_month_span(y, month), part)))
            span = subdivide(_gregorian_month_span(year, month), part)
            return Resolution(DateSpan(span.start, span.end),
                              self._consumed(match))
        year_tok = match.slots.get("GYEAR")
        if year_tok is not None or "SCOPE_UNIT" not in match.slots:
            # ``year_tok is None`` here means a bare ``year_word`` order with its
            # optional ``GYEAR`` absent ("the first half of the year"): ``year_word``
            # is a literal connector, never a slot, and the only orders binding
            # neither MONTH nor GYEAR nor SCOPE_UNIT are those, so reaching here
            # already identifies them.
            y = (_pivot_two_digit_year(year_tok, anchor.year)
                 if year_tok is not None else anchor.year)
            rel_tok = match.slots.get("REL_MARKER")
            if rel_tok is not None:
                y += self.spec.rel_markers[rel_tok.text]
            if n == 1:
                span = DateSpan(AstroDate(y, 1, 1), AstroDate(y, 7, 1))
            else:
                span = DateSpan(AstroDate(y, 7, 1), AstroDate(y + 1, 1, 1))
            return Resolution(span, self._consumed(match))
        length = self._HALF_SCOPES[self._scope_kind(match.slots["SCOPE_UNIT"])]
        base = (anchor.year // length) * length
        # a "this/next/last" marker shifts the scope one whole unit ("the first
        # half of NEXT century" is the coming century's first half); a bare
        # scope ("... of THE century") stays on the anchor's own.
        rel_tok = match.slots.get("REL_MARKER")
        if rel_tok is not None:
            base += self.spec.rel_markers[rel_tok.text] * length
        h = length // 2
        if n == 1:
            span = DateSpan(AstroDate(base, 1, 1), AstroDate(base + h, 1, 1))
        else:
            span = DateSpan(AstroDate(base + h, 1, 1),
                            AstroDate(base + length, 1, 1))
        return Resolution(span, self._consumed(match))

    _QUARTER_PARTS = {1: "first_quarter", 2: "second_quarter",
                      3: "third_quarter", 4: "fourth_quarter"}

    def _resolve_quarter_of_month(self, match, anchor):
        """"the first/second/third/fourth quarter of <month>": a quarter of a NAMED MONTH's
        span, sliced by :func:`chronologia.subdivide`'s exact elapsed-microsecond
        convention (the same one ``half_period``'s month order and ``month_fuzzy``'s
        thirds use). Deliberately MONTH-only (see ``base_grammar.py``'s
        ``quarter_of_month`` comment): a GYEAR order would collide with
        ``quarter_ref``'s pre-existing "last quarter" anchor-relative reading, so that
        YEAR case is left untouched."""
        num_tok = match.slots.get("NUM")
        n = int(num_tok.value) if num_tok is not None else 4
        part = self._QUARTER_PARTS.get(n)
        if part is None:
            return None
        from chronologia import subdivide
        month = self.spec.months[match.slots["MONTH"].text]
        year_tok = match.slots.get("YEAR")
        era_tok = match.slots.get("ERA")
        if era_tok is not None and year_tok is None:
            # a stray era marker with no YEAR bound alongside it -- see
            # ``_resolve_calendar_date``'s identical guard.
            return None
        if year_tok is not None and era_tok is not None:
            # an era-qualified year ("third quarter of february 44 BC")
            # composes through the same era registry ``half_period``'s MONTH
            # order and calendar_date/weekend_of_month use.
            year = _year_with_era(year_tok, era_tok, self.spec)
        else:
            year, bare = self._part_month_year(match, month, anchor)
            year = self._part_year(
                year, bare, month, anchor,
                lambda y: _naive_end(subdivide(
                    _gregorian_month_span(y, month), part)))
        span = subdivide(_gregorian_month_span(year, month), part)
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    # -- scoped_ordinal ----------------------------------------------------

    def _scope_kind(self, tok):
        return self.spec.scope_units.get(tok.text) or self.spec.units[tok.text]

    def _scoped_business_day(self, match, anchor, n, jurisdiction):
        """The ``n``-th business day of a month ("the 3rd working day of march", "the last
        business day of next month")."""
        ord_tok = match.slots.get("ORD")
        if ord_tok is not None and not ord_tok.ordinal:
            return None     # "5 business days of the month" counts days
        weekend_start = self.conventions.weekend_start

        def nth(year, month):
            days = [date(year, month, d)
                    for d in range(1, calendar.monthrange(year, month)[1] + 1)
                    if _is_business_day(date(year, month, d), weekend_start,
                                        jurisdiction)]
            return days[n - 1 if n > 0 else n] if abs(n) <= len(days) else None

        month_tok = match.slots.get("MONTH")
        year_tok = match.slots.get("YEAR")
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
        if month_tok is not None:
            month = self.spec.months[month_tok.text]
            fixed = year_tok is not None or rel_tok is not None
            year = (_pivot_two_digit_year(year_tok, anchor.year) if year_tok
                    else anchor.year + rel)
            months = [(year + k, month) for k in range(1 if fixed else 28)]
        elif self.spec.units.get(match.slots["SCOPE_UNIT"].text) == "month":
            month = None
            fixed = rel_tok is not None
            base = _add_months(_midnight(anchor).replace(day=1), rel)
            months = [(m.year, m.month) for m in
                      (_add_months(base, k) for k in range(1 if fixed else 24))]
        else:
            return None
        if not fixed:
            reason = ordinal_cap(n, "business day", month, zero=True)
            if reason:
                return decline(reason)
        for year, mon in months:
            value = nth(year, mon)
            if value is not None and (fixed or value >= anchor.date()):
                start = AstroDate.from_date(value)
                return Resolution(DateSpan(start, start + timedelta(days=1)),
                                  self._consumed(match))
        year, mon = months[0]
        return decline(ordinal_cap(n, "business day", mon,
                                   year if fixed else None))

    def _resolve_scoped_ordinal(self, match, anchor, jurisdiction=None):
        """"Nth UNIT of SCOPE" nesting, absolute periods, last-ordinal (-1)."""
        n = scoped_ordinal_n(match)
        if n is None or ("EVERY" in match.slots
                         and "REL_MARKER" in match.slots):
            return None

        # A scoped-ordinal selection ("the Nth <unit> of ...") names ONE unit and is
        # grammatically SINGULAR in every language, so a PLURAL selected unit is a
        # bare COUNT, never the ordinal day-of-month the ORD slot read.
        sel_tok = (match.slots.get("UNIT") or match.slots.get("SEL_UNIT"))
        if sel_tok is not None and sel_tok.text in self.spec.plural_units:
            return None
        # "two centuries" folds "two" to the same ORD token as "the 2nd century";
        # a plural SCOPE_UNIT is a bare COUNT, so it refuses like SEL_UNIT above.
        scope_tok = match.slots.get("SCOPE_UNIT")
        if (scope_tok is not None and scope_tok.text in self.spec.plural_units
                and "EVERY" not in match.slots):
            return None

        if match.slots.get("BDAY") is not None:
            return self._scoped_business_day(match, anchor, n, jurisdiction)

        # "un día de marzo": an article before "day" is no ordinal
        ord_tok = match.slots.get("ORD")
        unit_tok = match.slots.get("UNIT") or match.slots.get("SEL_UNIT")
        if (ord_tok is not None and not ord_tok.ordinal
                and unit_tok is not None
                and self.spec.units.get(unit_tok.text) == "day"
                and ord_tok.mention is not None
                and NumberReason.ARTICLE in ord_tok.mention.reasons):
            return None

        wd_tok = match.slots.get("WEEKDAY")
        if wd_tok is not None:                      # nth weekday of a month
            target = self.spec.weekdays[wd_tok.text]
            cap_month = cap_year = None
            cap_per = "month"
            month_tok = match.slots.get("MONTH")
            gyear_tok = match.slots.get("GYEAR")
            if month_tok is not None:               # named month ("... of June")
                month = self.spec.months[month_tok.text]
                year_tok = match.slots.get("YEAR")
                # a relative year phrase ("of november next year", "de
                # noviembre del año que viene") shifts the anchor's year
                rel_tok = match.slots.get("REL_MARKER")
                year, bare = self._part_month_year(match, month, anchor)

                def weekday_end(y):
                    day = _nth_weekday_of_month(y, month, target, n)
                    return (None if day is None
                            else datetime(day.year, day.month, day.day)
                            + timedelta(days=1))

                year = self._part_year(year, bare, month, anchor, weekday_end)
                value = _nth_weekday_of_month(year, month, target, n)
                cap_month, cap_year = month, year if year_tok else None
            elif gyear_tok is not None:              # bare year, no month:
                # "the first/last <weekday> of <YEAR>" -- the Nth (or, with
                # ``ordlast``, final) occurrence of that weekday WITHIN the calendar
                # year, not the month-scoped reading above.
                year = int(gyear_tok.value)
                value = _nth_weekday_of_year(year, target, n)
                cap_year, cap_per = year, "year"
            else:
                scope_tok = match.slots.get("SCOPE_UNIT")
                scope_kind = (self.spec.units.get(scope_tok.text)
                              if scope_tok is not None else None)
                if scope_kind == "month":
                    # "... of (the|this|next|last) month": the scope word
                    # names the anchor's own calendar month, shifted by an
                    # optional this/next/last marker, NOT a named month.
                    rel_tok = match.slots.get("REL_MARKER")
                    rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
                    base = _add_months(_midnight(anchor).replace(day=1), rel)
                    year, month = base.year, base.month
                    value = _nth_weekday_of_month(year, month, target, n)
                    if rel_tok:
                        cap_month, cap_year = month, year
                    # "the first tuesday of the month", with no marker, names the next
                    # such day once this month's has passed, in the next month that
                    # has it ("the fifth friday" skips the months with four); "of this
                    # month" keeps the anchor's month.
                    if rel_tok is None and (value is None
                                            or value < anchor.date()):
                        for step in range(1, 13):
                            nxt = _add_months(base, step)
                            value = _nth_weekday_of_month(nxt.year, nxt.month,
                                                          target, n)
                            if value is not None:
                                break
                elif scope_kind == "year":
                    # "the last monday of the year" / "of this year": sibling of the
                    # plain UNIT branch's ``scope_kind == "year"`` case a few lines
                    # below.
                    rel_tok = match.slots.get("REL_MARKER")
                    rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
                    year = anchor.year + rel
                    value = _nth_weekday_of_year(year, target, n)
                    if ("EVERY" in match.slots and value is not None
                            and value < anchor.date()):
                        value = _nth_weekday_of_year(year + 1, target, n)
                    cap_year = year if rel_tok else None
                    cap_per = "year"
                elif scope_tok is None:
                    # "the first <weekday> of the year": only the year_word orders
                    # bind WEEKDAY with none of MONTH/GYEAR/SCOPE_UNIT, and
                    # ``year_word`` is a connector, so it is absent from match.slots.
                    value = _nth_weekday_of_year(anchor.year, target, n)
                    cap_per = "year"
                else:                                # week/decade/... -> no fit
                    return None
            if value is None:                       # no such Nth weekday
                # a period the speaker did not name is only the anchor's, and
                # another one may hold the weekday: report an ordinal beyond all
                return decline(ordinal_cap(n, target, month=cap_month,
                                           year=cap_year, per=cap_per))
            start = AstroDate.from_date(value)
            return Resolution(DateSpan(start, start + timedelta(days=1)),
                              self._consumed(match))

        sord = match.slots.get("SORD")
        if sord is not None:                        # nested one level
            unit_kind = self._scope_kind(match.slots["SEL_UNIT"])
            scope_kind = self._scope_kind(match.slots["SCOPE_UNIT"])
            scope_ref = get_date_ordinal(int(sord.value),
                                         resolution=_ABSOLUTE[scope_kind])
            table = (_UNIT_OF_CENTURY if scope_kind == "century"
                     else _UNIT_OF_MILLENNIUM)
            res = table[unit_kind]
            value = get_date_ordinal(n, scope_ref, res)
            return self._ordinal_result(value, unit_kind, match)

        unit_tok = match.slots.get("UNIT") or match.slots.get("DMUNIT")
        if unit_tok is None:                        # absolute period
            # SCOPE_UNIT (preposed "the 21st century") or CMUNIT (postposed
            # Romance "século XII") -- same absolute-period resolution
            kind = self._scope_kind(
                match.slots.get("SCOPE_UNIT") or match.slots["CMUNIT"])
            value = get_date_ordinal(n, resolution=_ABSOLUTE[kind])
            part_tok = match.slots.get("PART")
            if part_tok is not None:
                # "the mid-20th century": narrow the whole period to its
                # early/mid/late third, interior cuts snapped to whole years (a
                # century is only century-precise -- no fractional-day boundaries).
                from chronologia import subdivide
                start = value if isinstance(value, AstroDate) \
                    else AstroDate.from_date(value)
                whole = DateSpan(start, _unit_end(start, kind))
                span = subdivide(whole, self.spec.period_parts[part_tok.text],
                                 snap="year")
                return Resolution(DateSpan(span.start, span.end),
                                  self._consumed(match))
            return self._ordinal_result(value, kind, match)

        unit_kind = self.spec.units[unit_tok.text]
        cap_month = cap_year = None
        cap_per = "month"
        year_tok = match.slots.get("YEAR") or match.slots.get("GYEAR")
        year = _pivot_two_digit_year(year_tok, anchor.year) if year_tok else anchor.year
        month_tok = match.slots.get("MONTH")
        scope_tok = match.slots.get("SCOPE_UNIT")
        if month_tok is not None:                   # month-scoped (named month)
            month = self.spec.months[month_tok.text]
            res = _UNIT_OF_MONTH[unit_kind]
            if year_tok is None:
                year, bare = self._part_month_year(match, month, anchor)

                def unit_end(y):
                    day = _date_ordinal(n, date(y, month, 1), res)
                    return (None if day is None else _unit_end(
                        AstroDate.from_date(day), unit_kind).datetime())

                year = self._part_year(year, bare, month, anchor, unit_end)
            value = _date_ordinal(n, date(year, month, 1), res)
            # A year-less "Nth day of <month>" names the date its digit form
            # names: the next such day, as ``calendar_date`` reads "15 march".
            if (unit_kind == "day" and year_tok is None and 1 <= n <= 31
                    and "REL_MARKER" not in match.slots
                    and self.spec.construction_flags.get(
                        "calendar_date", {}).get("prefer_future", False)):
                nxt = _next_day_month(month, n, anchor)
                value = nxt.date() if nxt is not None else None
            cap_month, cap_year = month, year if year_tok else None
        elif scope_tok is not None:                 # anchor-relative period
            # "the last day of (the|this|next|last) month/year": the scope word
            # names the anchor's own calendar period, shifted by an optional
            # this/next/last marker, NOT a named month.
            scope_kind = self.spec.units.get(scope_tok.text)
            rel_tok = match.slots.get("REL_MARKER")
            rel = self.spec.rel_markers[rel_tok.text] if rel_tok else 0
            if scope_kind == "month":
                base = _add_months(_midnight(anchor).replace(day=1), rel)
                value = _date_ordinal(n, date(base.year, base.month, 1),
                                      _UNIT_OF_MONTH[unit_kind])
                if rel_tok:
                    cap_month, cap_year = base.month, base.year
                # With no marker, a day or week of "the month" that ended
                # before the anchor is next month's ("the first day of the
                # month" said on the 17th); "of this month" never rolls.
                if rel_tok is None and value is not None:
                    start = (value if isinstance(value, AstroDate)
                             else AstroDate.from_date(value))
                    if _unit_end(start, unit_kind) <= AstroDate.from_datetime(
                            anchor):
                        base = _add_months(base, 1)
                        value = _date_ordinal(
                            n, date(base.year, base.month, 1),
                            _UNIT_OF_MONTH[unit_kind])
            elif scope_kind == "year" and unit_kind == "week":
                value = _nth_iso_week_of_year(anchor.year + rel, n)
                cap_year = anchor.year + rel if rel_tok else None
                cap_per = "year"
            elif scope_kind == "year":
                value = _date_ordinal(n, date(anchor.year + rel, 1, 1),
                                      _UNIT_OF_YEAR[unit_kind])
                cap_year = anchor.year + rel if rel_tok else None
                cap_per = "year"
            else:                                   # week/decade/... -> no fit
                return None
        elif unit_kind == "week":                   # year-scoped (year_word)
            value = _nth_iso_week_of_year(year, n)
            cap_year = year if year_tok else None
            cap_per = "year"
        else:
            res = _UNIT_OF_YEAR[unit_kind]
            value = _date_ordinal(n, date(year, 1, 1), res)
            cap_year = year if year_tok else None
            cap_per = "year"
        if value is None:
            return decline(ordinal_cap(n, unit_kind, month=cap_month,
                                       year=cap_year, per=cap_per))
        return self._ordinal_result(value, unit_kind, match)

    def _ordinal_result(self, value, kind, match):
        start = value if isinstance(value, AstroDate) \
            else AstroDate.from_date(value)
        return Resolution(DateSpan(start, _unit_end(start, kind)),
                          self._consumed(match))

    # -- scoped period on an era axis ("the 3rd century bc", "2nd century ad")

    #: scope-word kind -> that period's length in whole years.
    _SCOPE_YEARS = {"decade": 10, "century": 100, "millennium": 1000}

    def _resolve_scoped_ad(self, match, anchor):
        """"Nth SCOPE ad/ce": an explicit-AD scoped period."""
        n = int(match.slots["ORD"].value)
        kind = self._scope_kind(match.slots["SCOPE_UNIT"])
        value = get_date_ordinal(n, resolution=_ABSOLUTE[kind])
        part_tok = match.slots.get("PART")
        if part_tok is not None:                    # "the mid 3rd century AD"
            return self._scoped_part(value, kind, part_tok, match)
        return self._ordinal_result(value, kind, match)

    def _scoped_part(self, value, kind, part_tok, match):
        """Narrow an absolute scoped period to its early/mid/late third, interior cuts
        snapped to whole years (shared by the AD and BC axes)."""
        from chronologia import subdivide
        start = value if isinstance(value, AstroDate) \
            else AstroDate.from_date(value)
        whole = DateSpan(start, _unit_end(start, kind))
        span = subdivide(whole, self.spec.period_parts[part_tok.text],
                         snap="year")
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    def _counts_centuries(self, number: Token, unit: Token) -> bool:
        """Whether the number before a century word counts: "3 centuries
        before Christ", "три століття до нашої ери".

        A digit with no ordinal mark is the usual written ordinal in some
        languages ("12 ст. до н. е.",
        https://esu.com.ua/article-14754); the ``bare_number_counts_centuries``
        guard names the languages that write the mark ("MÖ 3. yüzyıl").
        """
        # an ordinal names the last of a pair too: "the 5th and 4th centuries"
        if number.index > unit.index or number.ordinal or number.trailing_dot:
            return False
        if unit.text in self.spec.plural_units or number.mention is not None:
            return True
        # a Roman numeral keeps its capital, and a written suffix ("3-cü")
        # stands between the number and the unit
        return (bool(self.spec.guards.get("bare_number_counts_centuries"))
                and not number.cap and unit.index == number.index + 1)

    def _resolve_scoped_bc(self, match, anchor):
        """"Nth SCOPE bc/bce": a scoped period on the *BC axis*."""
        from chronologia import resolve_era
        number = match.slots["ORD"]
        n = int(number.value)
        unit_tok = match.slots.get("SCOPE_UNIT") or match.slots["CMUNIT"]
        if self._counts_centuries(number, unit_tok):
            return None
        kind = self._scope_kind(unit_tok)
        length = self._SCOPE_YEARS[kind]
        start = self._as_astro(resolve_era("before_christ", length * n))
        end = self._as_astro(resolve_era("before_christ", length * (n - 1)))
        part_tok = match.slots.get("PART")
        if part_tok is not None:                    # "the early 5th century BC"
            from chronologia import subdivide
            # "early" is chronologically-first (the oldest years); subdivide by
            # wall-time gives that -- the earlier third sits at the span start.
            span = subdivide(DateSpan(start, end),
                             self.spec.period_parts[part_tok.text], snap="year")
            return Resolution(DateSpan(span.start, span.end),
                              self._consumed(match))
        return Resolution(DateSpan(start, end), self._consumed(match))

    def _resolve_decade_bc(self, match, anchor):
        """"the 300s bc": the BC years 309..300 as a base-number decade."""
        from chronologia import resolve_era
        n = int(match.slots["NUM"].value)
        if n < 10 or n % 10:
            return None
        start = self._as_astro(resolve_era("before_christ", n + 9))
        end = self._as_astro(resolve_era("before_christ", n - 1))
        return Resolution(DateSpan(start, end), self._consumed(match))

    @staticmethod
    def _as_astro(d) -> AstroDate:
        return d if isinstance(d, AstroDate) else AstroDate.from_date(d)

    # -- regnal_date -------------------------------------------------------

    def _resolve_regnal_date(self, match, anchor):
        """"<era-name> N" / "the Nth year of <era-name>" -> the Gregorian year span that
        regnal year occupies inside its reign segment."""
        seqkey, segname = self.spec.regnal_names[match.slots["ERANAME"].text]
        seq = REGNAL_SEQUENCES[seqkey]
        num_tok = match.slots.get("NUM") or match.slots.get("ORD")
        n = int(num_tok.value) if num_tok is not None else 1   # bare eponym
        span = seq.year_span(segname, n)
        if span is None:
            return None
        # an adjacent calendar month ("Reiwa 2 May") narrows the reign-year
        # span to that Gregorian month of the resolved year, the same
        # named-month binding "May 2020" uses.
        narrowed = self._narrow_to_month(DateSpan(*span), match)
        return Resolution(narrowed, self._consumed(match))

    # -- roman_date (Kalends / Nones / Ides) -------------------------------

    def _resolve_roman_date(self, match, anchor):
        """"a.d. III Kal. Apr." / "pridie Idus Martias" / "Idibus Martiis": inclusive
        backward counting from a monthly anchor, over the Julian calendar (see
        :mod:`chronologia.roman`)."""
        anchor_name = self.spec.roman_anchors[match.slots["ANCHOR_DAY"].text]
        month = self.spec.months[match.slots["MONTH"].text]
        if "ORD" in match.slots:
            count = int(match.slots["ORD"].value)
        elif "PRIDIE" in match.slots:
            count = 2
        else:
            count = 1                       # bare ablative: the anchor day
        ymd = roman_to_julian(anchor.year, month, anchor_name, count)
        if ymd is None:
            return None
        start = AstroDate(*ymd)             # Julian-calendar labels
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    def _resolve_archon_ref(self, match, anchor):
        """"in the archonship of Eucleides": the midsummer-to-midsummer span of that
        eponymous archon-year (403/402 BC), from the attested Attic archon table
        (:data:`chronologia.archons.ARCHONS`)."""
        from chronologia.archons import ARCHONS
        key = self.spec.archon_names[match.slots["ARCHON"].text]
        start, end = ARCHONS[key]
        return Resolution(DateSpan(start, end), self._consumed(match))

    def _resolve_roman_classical(self, match, anchor):
        """Raw-Latin date formula ("ante diem III kalends of april"): the same
        inclusive-backward reckoning as :meth:`_resolve_roman_date`, exposed as a
        separate construction so the ``classical`` group flag can gate it OFF by default
        (the a.d.-count Latin surface is opt-in)."""
        return self._resolve_roman_date(match, anchor)

    # -- cycle_ref (generalised weekday over any named day cycle) ----------

    def _resolve_cycle_ref(self, match, anchor):
        """"next/last/this <cycle-day>" over an arbitrary named day cycle."""
        surface = match.slots["CYCLE_DAY"].text
        cycle = DAY_CYCLES[self.spec.day_cycles[surface]]
        position = self.spec.cycle_positions[surface]
        rel_tok = match.slots.get("REL_MARKER")
        rel = self.spec.rel_markers[rel_tok.text] if rel_tok is not None else 0
        anchor_jdn = gregorian_to_jdn(anchor.year, anchor.month, anchor.day)
        target = resolve_cycle_day(cycle, position, rel, anchor_jdn)
        if target is None:
            return None
        start = AstroDate(*jdn_to_gregorian(target))
        return Resolution(DateSpan(start, start + timedelta(days=1)),
                          self._consumed(match))

    # -- season_ref --------------------------------------------------------

    def _season_year(self, season, hemi, year):
        """Calendar year the named season starts in.

        Southern summer starts in December; where ``season_year`` is ``end``
        «verão de 2027» is the summer that ends in 2027 (INMET/INPE Nota
        Técnica "Prognóstico climático de verão" 2026: December 2025 to March
        2026 is «verão de 2026»; Perfil: "verano 2026-2027" is "verano 2027").
        """
        if (hemi == Hemisphere.SOUTH and season == Season.SUMMER
                and self.conventions.season_year == "end"):
            return year - 1
        return year

    def _resolve_season_ref(self, match, anchor):
        """Hemisphere-aware meteorological season, next/last/this, "of YYYY"."""
        season = Season[self.spec.seasons[match.slots["SEASON"].text].upper()]
        hemi = (Hemisphere.SOUTH if self.conventions.hemisphere == "south"
                else Hemisphere.NORTH)
        ref = anchor.date()
        year_tok = match.slots.get("YEAR")
        rel_tok = match.slots.get("REL_MARKER")
        if year_tok is not None:
            start = season_to_date(season, self._season_year(
                season, hemi, _pivot_two_digit_year(year_tok, anchor.year)), hemi)
        elif rel_tok is not None and self.spec.rel_markers[rel_tok.text] > 0:
            start = next_season_date(season, ref, hemi)
        elif rel_tok is not None and self.spec.rel_markers[rel_tok.text] < 0:
            start = last_season_date(season, ref, hemi)
        else:                                       # this / bare
            start = current_season_date(season, ref, hemi)
        start_dt = datetime(start.year, start.month, start.day)
        span_start = AstroDate.from_datetime(start_dt)
        end = AstroDate.from_datetime(_add_months(start_dt, 3))
        return Resolution(DateSpan(span_start, end), self._consumed(match))

    def _resolve_season_fuzzy(self, match, anchor):
        """"early/mid/late <season> [year]": the early/mid/late third of that season's
        3-month span, sliced by :func:`chronologia.subdivide`."""
        from chronologia import subdivide
        season = Season[self.spec.seasons[match.slots["SEASON"].text].upper()]
        part = self.spec.period_parts[match.slots["PART"].text]
        hemi = (Hemisphere.SOUTH if self.conventions.hemisphere == "south"
                else Hemisphere.NORTH)
        year_tok = match.slots.get("YEAR")
        if year_tok is not None:
            start = season_to_date(season, self._season_year(
                season, hemi, _pivot_two_digit_year(year_tok, anchor.year)), hemi)
        else:
            start = current_season_date(season, anchor.date(), hemi)
        start_dt = datetime(start.year, start.month, start.day)
        season_span = DateSpan(AstroDate.from_datetime(start_dt),
                               AstroDate.from_datetime(_add_months(start_dt, 3)))
        span = subdivide(season_span, part)
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    # -- solar_event (equinoxes / solstices) -------------------------------

    _MONTH_CARDINAL = {3: "march", 6: "june", 9: "september", 12: "december"}

    def _resolve_solar_event(self, match, anchor):
        """"the summer solstice", "vernal equinox 2017", "march equinox 2000": the civil
        day of the event. The instant comes from Meeus ch. 27 in
        :mod:`chronologia.equinoxes`."""
        from chronologia.equinoxes import (CARDINAL_KIND, equinox_instant,
                                           season_cardinal)
        kind = self.spec.solar_events[match.slots["EVENT"].text]
        hemi = ("south" if self.conventions.hemisphere == "south"
                else "north")
        month_tok = match.slots.get("MONTH")
        if month_tok is not None:
            which = self._MONTH_CARDINAL.get(self.spec.months[month_tok.text])
            if which is None:
                return None
        else:
            qual_tok = match.slots.get("SEASON")
            if qual_tok is not None:
                season = self.spec.seasons[qual_tok.text]
            else:
                season = self.spec.solar_quals[match.slots["SOLARQUAL"].text]
            which = season_cardinal(season, hemi)
        if CARDINAL_KIND[which] != kind:
            return None
        year_tok = match.slots.get("YEAR")
        if year_tok is not None:
            year = _pivot_two_digit_year(year_tok, anchor.year)
        else:
            ref = anchor.date()
            inst = equinox_instant(ref.year, which)
            year = (ref.year if date(inst.year, inst.month, inst.day) >= ref
                    else ref.year + 1)
        inst = equinox_instant(year, which)
        return Resolution(_day_span(datetime(inst.year, inst.month, inst.day)),
                          self._consumed(match))

    # -- era_date family (BC / AD / before-present), year-wide -------------

    def _era_span(self, era, n):
        from chronologia import resolve_era
        from chronologia.eras import ERAS, Era, resolve_era_year_span
        era_obj = era if isinstance(era, Era) else ERAS[era]
        if era_obj.calendar:
            # A CALENDAR-BACKED era (Anno Mundi numbers the Hebrew calendar's own,
            # variable-length years) does NOT start its next year on the same
            # Gregorian month/day one year later, so a naive +1 Gregorian year gives a
            # span that is days too long.
            start, end = resolve_era_year_span(era_obj, n)
            return DateSpan(start, end)
        # a plain offset era (BC/AD, BP, Saka, Holocene, Buddhist, AUC) steps
        # exactly one Gregorian year.
        d = resolve_era(era, n)
        start = d if isinstance(d, AstroDate) else AstroDate.from_date(d)
        end = AstroDate(start.year + 1, start.month, start.day)
        return DateSpan(start, end)

    def _resolve_era_bc(self, match, anchor):
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("before_christ", n),
                          self._consumed(match))

    def _resolve_era_ad(self, match, anchor):
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("common_era", n),
                          self._consumed(match))

    def _resolve_era_bp(self, match, anchor):
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("before_present", n),
                          self._consumed(match))

    def _resolve_era_auc(self, match, anchor):
        """"753 ab urbe condita" / "AUC 753": the year-wide Gregorian span of that
        ab-urbe-condita year, Varronian epoch (AUC 1 == 753 BC)."""
        n = int((match.slots.get("NUM") or match.slots.get("ORD")).value)
        return Resolution(self._era_span("ab_urbe_condita", n),
                          self._consumed(match))

    def _resolve_era_saka(self, match, anchor):
        """"in Saka 1900": the Gregorian year-span of that Saka year, resolved through the
        era registry's epoch (Saka 1 == AD 78), so the epoch offset is applied instead
        of reading the literal number as a Gregorian year."""
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("saka", n), self._consumed(match))

    def _resolve_era_byzantine(self, match, anchor):
        """"the year 6260 of the Byzantine era": the Byzantine (Creation) Anno Mundi year,
        resolved through its epoch (AM 1 == 5509 BC), not the literal number."""
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("byzantine_am", n),
                          self._consumed(match))

    def _resolve_era_holocene(self, match, anchor):
        """"the Holocene year 12026": the Human/Holocene Era year (HE == CE + 10000),
        resolved through the registry to its CE year."""
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("holocene", n), self._consumed(match))

    def _resolve_era_anno_mundi(self, match, anchor):
        """"anno mundi 5786": the (Hebrew) Anno Mundi / year-of-Creation year, resolved
        through its epoch (AM 1 == 3761 BC, the Hebrew calendar's Tishrei-based year),
        not the literal number."""
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("anno_mundi", n),
                          self._consumed(match))

    def _resolve_era_french_republican(self, match, anchor):
        """"l'an II de la République": the French Republican calendar's own year numbering,
        resolved through its epoch (An I == 22 September 1792, the calendar's own
        Vendémiaire-based year), not the literal number read as a Gregorian year."""
        n = int(match.slots["NUM"].value)
        return Resolution(self._era_span("french_republican", n),
                          self._consumed(match))

    def _resolve_era_buddhist(self, match, anchor):
        """"Buddhist Era 2560" / "2560 BE": the Gregorian year-span of that Buddhist-Era
        year, resolved through the registry's epoch (BE == CE + 543, so BE 2560 == AD
        2017), not the literal number."""
        n = int(match.slots["NUM"].value)
        span = self._era_span("buddhist", n)
        return Resolution(self._narrow_to_month(span, match),
                          self._consumed(match))

    def _resolve_era_buddhist_be(self, match, anchor):
        """"2540 BE": the bare "BE" Buddhist-Era abbreviation, wired SUFFIX-ONLY (``NUM
        be``, never ``be NUM``)."""
        n = int(match.slots["NUM"].value)
        span = self._era_span("buddhist", n)
        return Resolution(self._narrow_to_month(span, match),
                          self._consumed(match))

    def _resolve_era_hijri(self, match, anchor):
        """"1447 AH" / "AH 1447" / "Anno Hegirae 1447": the Gregorian year-span of that
        Islamic (lunar) Hijri year, resolved through the registry's epoch (AH 1 ==
        622-07-19, the tabular civil-Hijri calendar), never the literal number read as a
        Gregorian year."""
        n = int(match.slots["NUM"].value)
        span = self._era_span("hijri", n)
        return Resolution(self._narrow_to_month(span, match),
                          self._consumed(match))

    def _resolve_era_solar_hijri(self, match, anchor):
        """"1404 Solar Hijri" / "S.H. 1404": the Gregorian year-span of that Iranian Solar
        Hijri (Jalali) year, resolved through the registry's epoch (SH 1 == 622-03-21,
        vernal-equinox Nowruz), not the literal number."""
        n = int(match.slots["NUM"].value)
        span = self._era_span("solar_hijri", n)
        return Resolution(self._narrow_to_month(span, match),
                          self._consumed(match))

    def _narrow_to_month(self, span, match):
        """Narrow a whole-year era span to a single month when the match carries a MONTH
        slot; otherwise return the year span unchanged."""
        month_tok = match.slots.get("MONTH")
        if month_tok is None:
            return span
        month = self.spec.months[month_tok.text]
        return _gregorian_month_span(span.start.year, month)

    def _resolve_roman_eve(self, match, anchor):
        """"the eve of the Ides of March": the day before a Roman-anchor date."""
        roman = self._resolve_roman_date(match, anchor)
        if roman is None:
            return None
        span = roman.value
        return Resolution(
            DateSpan(span.start - timedelta(days=1),
                     span.end - timedelta(days=1)),
            self._consumed(match))

    def _resolve_olympiad_ref(self, match, anchor):
        """"the third olympiad" / "olympiad 87": the 4-year span of Olympiad N from the 776
        BC epoch."""
        from chronologia.eras import resolve_era_year_span
        onum = match.slots.get("ORD") or match.slots.get("NUM")
        n = int(onum.value)
        start, end = resolve_era_year_span("olympiad", n)
        year_tok = match.slots.get("SORD")   # inner "Nth year of" ordinal
        if year_tok is not None:
            # year k of the 4-year Olympiad (1..4): the single year span
            k = int(year_tok.value)
            if not 1 <= k <= 4:
                return None
            start = AstroDate(start.year + k - 1, start.month, start.day)
            end = AstroDate(start.year + 1, start.month, start.day)
        return Resolution(DateSpan(start, end), self._consumed(match))

    # -- deep_time ("66 million years ago", "4.5 billion years ago") ------

    #: scale multiplier -> chronologia SI-prefixed Before-Present unit.
    _BP_SCALE_UNITS = {1_000: "ka", 1_000_000: "Ma", 1_000_000_000: "Ga"}

    def _resolve_deep_time(self, match, anchor, scale_mode="short"):
        """Numeric deep time via the radiocarbon before-present convention. The value is
        ``NUM x SCALE`` years before present (1950)."""
        from chronologia import resolve_bp
        num = match.slots["NUM"]
        factor = self._scale_factor(match.slots["SCALE"].text, scale_mode)
        if num.article:
            # the indefinite-article form ("a million years ago") is a colloquial
            # count-from-now offset, not a geological measurement: a single-year point
            # at ``anchor.year - count*scale``, never the numeral form's sig-fig span.
            year = anchor.year - int(num.value) * factor
            start = AstroDate(year, anchor.month, anchor.day,
                              anchor.hour, anchor.minute)
            end = AstroDate(year + 1, anchor.month, anchor.day,
                            anchor.hour, anchor.minute)
            return Resolution(DateSpan(start, end), self._consumed(match))
        # the written digits give the width, unless the point groups ("2.500" in de)
        unit = self._BP_SCALE_UNITS.get(factor)
        count = Decimal(str(num.value))
        if re.fullmatch(r"\d+(\.\d+)?", num.text) and \
                Decimal(num.text) == count:
            count = Decimal(num.text)
        elif count == int(count):
            count = Decimal(int(count))
        if unit is None:
            count, unit = count.scaleb(len(str(factor)) - 1), "a"
        elif "/" in num.text:
            return None  # "2 1/2 million": the whole part stands apart
        span = resolve_bp(count, unit)
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    # -- named_period ("during the jurassic", "the late cretaceous") ------

    def _resolve_named_period(self, match, anchor):
        from chronologia import PERIODS, subdivide
        key = self.spec.periods[match.slots["PERIOD"].text]
        period = PERIODS[key]
        part_tok = match.slots.get("PART")
        if part_tok is not None:
            span = subdivide(period, self.spec.period_parts[part_tok.text])
        else:
            span = period.span
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    # -- holiday_ref -------------------------------------------------------

    def _known_holiday(self, match):
        from chronologia.civil_holidays import (JURISDICTION_KNOWN_BY_KEY_LANG,
                                                 WELL_KNOWN_BY_KEY)
        key = self.spec.holidays.get(match.slots["HOLIDAY"].text)
        wk = WELL_KNOWN_BY_KEY.get(key) if key is not None else None
        if wk is None and key is not None:
            # Second tier: the rule is chosen by the locale's jurisdiction
            # default (mother's/father's day differ by country).
            wk = JURISDICTION_KNOWN_BY_KEY_LANG.get((key, self.spec.lang))
        return wk

    def holiday_in_year(self, match, year, consumed):
        """The ``holiday_ref`` match's occurrence in ``year`` ("this year at christmas"),
        or None."""
        wk = self._known_holiday(match)
        got = wk.span_for(year) if wk is not None else None
        if got is None:
            return None
        span = got[0]
        return Resolution(DateSpan(span.start, span.end), tuple(consumed))

    def _resolve_holiday_ref(self, match, anchor):
        """"christmas" / "when is easter" / "next christmas" / "last easter" / "natal 2020"
        -> the holiday's own :class:`DateSpan`."""
        wk = self._known_holiday(match)
        if wk is None:
            return None
        year_tok = match.slots.get("YEAR")
        rel_tok = match.slots.get("REL_MARKER")
        if year_tok is not None:
            year = _pivot_two_digit_year(year_tok, anchor.year)
        else:
            rel = (self.spec.rel_markers[rel_tok.text]
                   if rel_tok is not None else None)
            year = self._holiday_year(wk, anchor.date(), rel)
            if year is None:
                return None
        got = wk.span_for(year)
        if got is None:
            return None
        span, _basis = got
        return Resolution(DateSpan(span.start, span.end), self._consumed(match))

    def _resolve_new_year_ref(self, match, anchor):
        """Bare "new year" / "new years" -> New Year's Day (Jan 1), the occurrence on or
        after the anchor date -- the same choice a bare holiday reference makes. Kept a
        construction of its own (order ``new year_word``) rather than a multiword
        holiday surface: folding "new year" into a single token would shadow
        :meth:`_resolve_hebrew_new_year` ("the hebrew new year 5786"), whose grammar
        needs "new" and "year" as SEPARATE slots."""
        from chronologia.extract.timespan import _new_year_span
        # an explicit year ("new year 2030", "new year in 2027") names THAT
        # year's Jan 1, not the prefer-future occurrence -- bind and pivot it
        # like hebrew_new_year does, instead of dropping it to the remainder.
        year_tok = match.slots.get("YEARANY")
        if year_tok is not None:
            y = _pivot_two_digit_year(year_tok, anchor.year)
            start = AstroDate(y, 1, 1)          # New Year's DAY of that year,
            return Resolution(DateSpan(start, start + timedelta(days=1)),  # day-wide
                              self._consumed(match))
        return Resolution(_new_year_span(anchor), self._consumed(match))

    @staticmethod
    def _holiday_year(wk, anchor_date, rel):
        """The Gregorian year of the occurrence selected by ``rel`` (or bare)."""
        def occ(y):
            got = wk.date_for(y)
            if got is None:
                return None
            d = got[0]
            return date(d.year, d.month, d.day)

        y = anchor_date.year
        this_year = occ(y)
        if this_year is None:
            return None
        if rel is None:                       # bare: next on-or-after anchor
            return y if this_year >= anchor_date else y + 1
        if rel > 0:                           # next: strictly future
            return y if this_year > anchor_date else y + 1
        if rel < 0:                           # last: most recent strictly past
            return y if this_year < anchor_date else y - 1
        return y                              # this: this anchor year

    # -- clock_time --------------------------------------------------------

    def _resolve_clock_time(self, match, anchor):
        """Resolve a clock reference to a **minute-wide** span anchored on the
        resolved-or-anchor date."""
        hms = self._clock_hms(match)
        if hms is None:
            return None
        hour, minute, second = hms
        if not (0 <= minute <= 59 and 0 <= second <= 59):
            return None
        if hour == 24 and minute == 0 and second == 0:
            hour = 0
        if not 0 <= hour <= 23:
            return None
        base = _midnight(anchor)
        dt = base.replace(hour=hour, minute=minute, second=second)
        width = timedelta(minutes=1)
        if "HOURSPAN" in match.slots:
            # ru "в восьмом часу": the N-th hour of the clock face runs from
            # N-1 o'clock to N o'clock.
            ordinal = match.slots["HOUR"]
            if not ordinal.ordinal or not 1 <= ordinal.value <= 12:
                return None
            dt -= timedelta(hours=1)
            width = timedelta(hours=1)
        prefer_future = self.spec.construction_flags.get(
            match.construction, {}).get("prefer_future", False)
        meridiem = match.slots.get("MERIDIEM")
        today_word = (meridiem is not None
                      and meridiem.text in self.spec.daypart_today_words)
        if meridiem is not None and meridiem.text in self.spec.daypart_yesterday_words:
            dt -= timedelta(days=1)
        elif prefer_future and dt < anchor and not today_word:
            dt = dt + timedelta(days=1)
        # "a las 2 esta noche" or "at 2 tonight" said by day: tonight's small hours
        # fall on the next calendar day.
        if ((match.construction == "clock_this_daypart" or today_word)
                and meridiem.text in self.spec.night_meridiems
                and (hour == 0 or hour < 6 and (6 <= anchor.hour or dt < anchor))):
            dt = dt + timedelta(days=1)
        start = AstroDate.from_datetime(dt)
        # "12 abends": the midnight that ends the anchor's day, or yesterday's.
        # Said at 00:20 or 00:30, "halb eins nachts" is 00:30 of the night
        # still running
        coming_night = (meridiem is not None and not today_word
                        and _night_word(self.spec, meridiem.text)
                        and (dt > anchor or dt == anchor and minute))
        if not coming_night and ends_named_day(
                self.spec, match,
                Resolution(DateSpan(start, start + width), ())):
            day = base - timedelta(days=meridiem is not None and meridiem.text
                                   in self.spec.daypart_yesterday_words)
            start = AstroDate.from_datetime(day.replace(minute=minute,
                                                        second=second)
                                            + timedelta(days=1))
        tz = self._zone_tzinfo(match.slots.get("ZONE"))
        if tz is not None:
            start = start.replace(tzinfo=tz)
        return Resolution(DateSpan(start, start + width),
                          self._consumed(match))

    def _zone_tzinfo(self, zone_tok):
        """Parse a bound ZONE token into a tzinfo, or ``None`` when no zone is present.

        Three shapes give a fixed offset: "utc"/"gmt" with an optional signed tail
        ("utc+2"); a curated abbreviation ("est", "cet") from the
        ``clock_zone_<minutes>.voc`` tables, with ambiguous ones (IST, ACST) left out;
        and a signed numeric offset ("-0500", "+05:30").  A city phrase from
        ``zone_cities.json`` ("new york time") gives a DST-aware ZoneInfo."""
        if zone_tok is None:
            return None
        from datetime import timezone
        text = zone_tok.text
        city_zone = self.spec.zone_cities.get(text)
        if city_zone is not None:
            from zoneinfo import ZoneInfo
            return ZoneInfo(city_zone)
        # bare signed numeric offset: no acronym, sign + digits only.
        num = re.fullmatch(r"([+-])(\d{1,2}):?(\d{2})", text)
        if num is not None:
            sign = 1 if num.group(1) == "+" else -1
            off = sign * (int(num.group(2)) * 60 + int(num.group(3)))
            return timezone(timedelta(minutes=off))
        m = re.match(r"([a-z]+)([+-])?(\d{1,2})?:?(\d{2})?$", text)
        base_min = self.spec.clock_zones.get(
            m.group(1), self.spec.capital_zones.get(m.group(1), 0))
        off = base_min
        if m.group(2) is not None:
            hh = int(m.group(3) or 0)
            mm = int(m.group(4) or 0)
            sign = 1 if m.group(2) == "+" else -1
            off = base_min + sign * (hh * 60 + mm)
        return timezone(timedelta(minutes=off))

    #: military "HHMM hours" / bare "0600" reuse the clock resolver verbatim.
    _resolve_military_time = _resolve_clock_time

    #: "<hour[:min]> this <daypart>" ("2:30 this afternoon", "3 this morning"): the
    #: daypart word binds the MERIDIEM slot (afternoon/evening -> pm, morning -> am),
    #: so the reading resolves through the shared clock path.
    _resolve_clock_this_daypart = _resolve_clock_time

    def _resolve_subdivision_time(self, match, anchor):
        """A clock reading in an alternative day subdivision, rescaled to civil time by
        exact day-fraction arithmetic."""
        sub = DAY_SUBDIVISIONS[self.spec.day_subdivision]
        subh = int(match.slots["SUBH"].value)
        subm_tok = match.slots.get("SUBM")
        subs_tok = match.slots.get("SUBS")
        subm = int(subm_tok.value) if subm_tok else 0
        subs = int(subs_tok.value) if subs_tok else 0
        start_us = sub.units_to_us(subh, subm, subs)
        if not 0 <= start_us < US_PER_DAY:
            return None
        smallest = "second" if subs_tok else "minute" if subm_tok else "hour"
        width_us = sub.unit_width_us(smallest)
        base = _midnight(anchor)
        start_dt = base + timedelta(microseconds=start_us)
        start = AstroDate.from_datetime(start_dt)
        end = start + timedelta(microseconds=width_us)
        return Resolution(DateSpan(start, end), self._consumed(match))

    def _clock_hms(self, match):
        # the hour AS SPOKEN, captured before any subtractive "to"/bare-half
        # rollback in the spelled-clock paths below; None here means the branch
        # never rolls the hour back (digit/military clocks), so the meridiem can
        # safely read it as the final hour (defaulted just before that block).
        spoken_hour = None
        clock = match.slots.get("CLOCK")
        miltime = (match.slots.get("MILTIME") or match.slots.get("MILTIMEZ")
                   or match.slots.get("MILTIMENZ"))
        landmark = match.slots.get("LANDMARK")
        dotclock = match.slots.get("DOTCLOCK") or match.slots.get("PADCLOCK")
        if clock is not None:
            parts = [int(p) for p in clock.text.split(":")]
            hour, minute = parts[0], parts[1]
            second = parts[2] if len(parts) > 2 else 0
            # A trailing spoken fraction after a folded CLOCK hour: Arabic tells the
            # hour first ("الساعة الثالثة" -> CLOCK 3:00) and hangs the fraction off
            # it in HOUR-CLOCKDIR-FRACTION order -- "الثالثة والنصف" (three and-a-half
            # == 03:30), "العاشرة والربع" (ten and-a-quarter == 10:15), "الواحدة إلا
            # ربع" (one less-a-quarter == 00:45).
            frac_tok = match.slots.get("FRACTION")
            dir_tok = match.slots.get("CLOCKDIR")
            if frac_tok is not None and dir_tok is not None:
                spoken_hour = hour
                offset = self.spec.clock_fractions[frac_tok.text]
                if self.spec.clock_dirs[dir_tok.text] > 0:      # past ("و")
                    minute += offset
                else:                                           # to ("إلا")
                    hour -= 1
                    minute = 60 - offset
                    # 12-hour reckoning spells the pre-one hour as twelve
                    # ("الواحدة إلا ربع" == 12:45); the default 24-hour reckoning
                    # keeps 00:45.  A landmark base never reaches 0 here.
                    if hour == 0 and self.spec.conventions.toward_hour_12h:
                        hour = 12
                    elif hour < 0:
                        hour += 24
        elif dotclock is not None:
            # the timetable "HH.MM" -- read the wall clock from the dotted raw
            # the tokenizer preserved (the number reading truncated it to HH)
            hh, mm = dotclock.raw.split(".")
            hour, minute, second = int(hh), int(mm), 0
        elif miltime is not None:
            raw = miltime.raw.rstrip(".")
            hour, minute, second = int(raw[:2]), int(raw[2:]), 0
        elif match.slots.get("QUARTS") is not None:
            # Catalan *sistema de campanar* counts quarters struck toward the named
            # hour: (hour - 1) + N*15 minutes, so "un quart de deu" is 09:15 and
            # "un quart d'una" 12:15 (campanar is a 12-hour reckoning).
            # Source: Optimot / Nova gramatica (IEC), "Les hores en catala: sistema de
            # campanar i sistema de rellotge",
            # https://aplicacions.llengua.gencat.cat/llc/AppJava/index.html?action=Principal&method=detall&input_cercar=hores&numPagina=1&database=FITXES_PUB&idFont=12802&idHit=12802&tipusFont=Fitxes+de+l%27Optimot
            # and Diputacio de Barcelona, "Sistema tradicional o de campanar",
            # https://llengua.diba.cat/sistema-tradicional-o-de-campanar
            second = 0
            quarters = int(match.slots["QUARTS"].value or 0)
            hour = int(match.slots["HOUR"].value)
            # There is no fourth quarter -- four quarters is simply the hour itself
            # ("una hora"), and no zeroth quarter exists either.
            if not 1 <= quarters <= 3 or not 1 <= hour <= 12:
                return None
            spoken_hour = hour
            hour -= 1
            # "un quart d'una" counts from twelve, so twelve names the half
            if hour == 0:
                hour = spoken_hour = 12
            minute = quarters * 15
            # minutes after the quarter, fewer than the next quarter: "un
            # quart de nou del vespre i cinc minuts" is 20.20 (IEC, Criteris
            # lingüístics 5.1.2, taula 2)
            past = match.slots.get("MINUTE")
            if past is not None:
                if not 1 <= past.value <= 14:
                    return None
                minute += int(past.value)
        else:
            second = 0
            # base hour/minute: a landmark ("midnight" 0, "noon" 720) or a
            # bare hour ("at ten") -- the fraction/minute offset applies on top
            if landmark is not None:
                hour, minute = divmod(self.spec.clock_landmarks[landmark.text], 60)
            else:
                hour, minute = int(match.slots["HOUR"].value), 0
            # the meridiem attaches to the spoken hour, before any subtractive
            # "to"/bare-half rollback decrements it ("a quarter to twelve pm" is
            # a quarter to NOON = 11:45, not 23:45).
            spoken_hour = hour
            frac_tok = match.slots.get("FRACTION")
            min_tok = match.slots.get("MINUTE")
            clockmin_tok = match.slots.get("CLOCKMIN")
            dir_tok = match.slots.get("CLOCKDIR")
            half_tok = match.slots.get("HALF")
            if half_tok is not None:
                # minutes around the half hour before the stated hour: "tien voor half
                # negen" is 8.20, "tien over half negen" 8.40 (Team Taaladvies,
                # "Kloktijden: acht uur zeventien / zeventien over acht / dertien voor
                # halfnegen").
                offset = (self.spec.clock_fractions[frac_tok.text]
                          if frac_tok is not None else int(min_tok.value))
                if offset >= 30:
                    return None
                hour -= 1
                minute = 30 + (offset if self.spec.clock_dirs[dir_tok.text] > 0
                               else -offset)
            elif dir_tok is not None and (frac_tok is not None or min_tok is not None
                                           or clockmin_tok is not None):
                offset = (self.spec.clock_fractions[frac_tok.text] if frac_tok is not None
                          else self.spec.clock_dir_minutes[clockmin_tok.text]
                          if clockmin_tok is not None else int(min_tok.value))
                if self.spec.clock_dirs[dir_tok.text] > 0:      # past
                    minute += offset
                else:                                           # to (before)
                    hour -= 1
                    minute = 60 - offset
                    # 12-hour reckoning: minutes/quarter *to* one o'clock are spoken
                    # as twelve-something ("une heure moins le quart" = 12:45), so the
                    # hour that rolls back from 1 to 0 surfaces as 12, not 00 -- but
                    # only where the locale reckons the clock in 12 hours (French),
                    # not the Germanic 24-hour "kvart i ett" == 00:45. A landmark base
                    # (noon 12 -> 11, midnight 0 -> -1 -> 23) never lands on 0 here,
                    # so this only ever fires for the spelled hour 1.
                    if hour == 0 and self.spec.conventions.toward_hour_12h:
                        hour = 12
                        spoken_hour = 12
            elif min_tok is not None and dir_tok is None:
                # An ADDITIVE minute count with no direction word at all: Korean
                # writes 세 시 십 분 -- "three hour ten minute" -- and the minutes simply
                # belong to the hour just named, exactly as a digit clock's do.
                minute = int(min_tok.value)
            elif (frac_tok is not None and dir_tok is None
                    and frac_tok.text in self.spec.clock_fractions_prev):
                # a fraction word that names its own direction: Hindi "पौने" ("a
                # quarter less") counts BACK from the hour it is followed by, so "पौने
                # दस" is 09:45 -- while the very same locale's "साढ़े"/"सवा" count
                # forward from theirs.
                hour -= 1
                minute = self.spec.clock_fractions_prev[frac_tok.text]
            elif (frac_tok is not None and dir_tok is None
                    and self.spec.conventions.bare_half_past):
                # British-colloquial additive bare half: "half nine" == 09:30, i.e.
                # half *past* the stated hour (the opposite of the
                # Continental-Germanic "halb neun" == 08:30).  "quarter nine" is not
                # English, so a bare quarter refuses unless the locale opts in
                # (bare_quarter_past: "सवा एक" == 01:15).
                offset = self.spec.clock_fractions[frac_tok.text]
                if offset != 30 and not self.spec.conventions.bare_quarter_past:
                    return None
                minute = offset
            elif (frac_tok is not None and dir_tok is None
                    and self.spec.conventions.bare_half_to):
                # Continental-Germanic "halb neun"/"halv nio" == the half *before*
                # nine (08:30).  A bare quarter ("viertel neun") is regionally
                # ambiguous and refuses, unless the locale counts toward the hour
                # (bare_quarter_to: Hungarian "negyed kilenc" == 08:15).
                offset = self.spec.clock_fractions[frac_tok.text]
                if offset != 30 and not self.spec.conventions.bare_quarter_to:
                    return None
                hour -= 1
                minute = offset
                # Slavic/12h reckoning: half toward the first hour is 12:30,
                # not 00:30 ("pol enih", "polovina pervogo") -- the previous
                # hour is spoken as twelve.
                if hour == 0 and self.spec.conventions.toward_hour_12h:
                    hour = 12
                    spoken_hour = 12
            if hour < 0:            # "quarter to midnight" underflows -> 23:45
                hour += 24
        meridiem = match.slots.get("MERIDIEM")
        if meridiem is not None:
            # digit/military clocks never roll the hour back, so their spoken hour IS
            # the final hour.
            bare_12h = spoken_hour is not None
            if spoken_hour is None:
                spoken_hour = hour
            if meridiem.text in self.spec.night_meridiems:
                # NIGHT is a daypart BAND that crosses midnight, not a uniform +12 PM
                # shift. The AM/PM cut at 5|6 follows Arabic usage, where ليل covers
                # the small hours as AM and the late evening as PM (cf. CLDR
                # day-period bands for ar: night starts at 00:00 and morning at
                # ~06:00).
                # 13 to 17 is the afternoon, never the night ("às 15 da noite").
                if 13 <= spoken_hour <= 17:
                    return None
                # Below the locale's night floor an evening hour is not the
                # night either: Danish "klokken otte om natten" names no time.
                am_until = self.spec.conventions.night_am_until
                if am_until <= spoken_hour < self.spec.conventions.night_pm_floor:
                    return None
                if hour == 12:
                    hour = 0
                elif am_until <= hour <= 11:
                    hour += 12
                # hours below ``night_am_until`` keep their AM value
            elif meridiem.text in self.spec.noon_meridiems:
                # "zwölf Uhr mittags" is noon; the noon word moves no hour.
                pass
            elif meridiem.text in self.spec.around_noon_meridiems:
                # the hour nearest noon: "la una del mediodía" is 13:00,
                # "las once del mediodía" 11:00.
                if hour < 6:
                    hour += 12
            else:
                # a 12-hour am/pm marker only qualifies a valid 12-hour SPOKEN hour,
                # 1..12. A bare spoken hour of 0 or >=13 combined with a meridiem is
                # contradictory ("13 pm", "0 am") and names no time -- decline,
                # exactly as the numeric literal overflow guards do ("13:60" -> None),
                # rather than silently drop the meridiem and return a confident wrong
                # hour.  A day-part word is not an am/pm marker: Finnish "kello 21
                # illalla" is 21:00, refused only when the hour is outside the band.
                dp_name = self.spec.dayparts.get(meridiem.text)
                # A morning, evening or night word places the time that is meant:
                # "halb zwölf abends" is 23:30, counted back from twelve.  An am/pm
                # mark stays with the named hour ("a quarter to twelve pm", 11:45),
                # and so does an afternoon word.
                if (spoken_hour == 12 and hour == 11
                        and (dp_name is not None and _hour_in_daypart(dp_name, 11)
                             or evening_or_night_word(self.spec, meridiem.text)
                             or self.spec.meridiems[meridiem.text] == 0
                             and not _names_hour_only(
                                 self.spec, meridiem.text))):
                    spoken_hour = hour
                if bare_12h and not 1 <= spoken_hour <= 12:
                    # the hour 0 is in the morning half: "0 Uhr 30 am Morgen"
                    if dp_name is not None and (
                            _hour_in_daypart(dp_name, hour)
                            or hour >= 13
                            and meridiem.text in self.spec.open_meridiems
                            or hour == 0
                            and self.spec.meridiems[meridiem.text] == 0):
                        return hour, minute, second
                    return None
                off = self.spec.meridiems[meridiem.text]
                in_band = dp_name is not None and _hour_in_daypart(dp_name,
                                                                   hour)
                # Only a 24-hour clock reaches here with an hour of 0 or from 13. A
                # morning marker past noon ("15:00 da manhã", "15:30 am") is as
                # contradictory as the spoken "às 15 da manhã" above, unless the hour
                # lies in the marker's own day-part band.  A night word on the am
                # half keeps the evening from 18:00 ("23:30 nachts").
                if off == 0 and spoken_hour >= 13 and not in_band and not (
                        meridiem.text in self.spec.am_night_meridiems
                        and spoken_hour >= 18):
                    return None
                # An afternoon or evening marker never holds midnight ("0h da tarde",
                # "00:30 pm"). A word whose band a usage source pins does not hold a
                # 24-hour clock outside it ("22h da tarde"). A CLDR day-period band is
                # a formatting label, not a usage limit, so any other word keeps the
                # clock ("22:30 evening", "15:30 pm").
                if off == 12 and (spoken_hour == 0 or (
                        meridiem.text in self.spec.band_meridiems
                        and spoken_hour >= 13 and not in_band)):
                    return None
                # decide the +/-12 shift from the SPOKEN hour's 12h meaning, then
                # apply it to the (possibly rolled-back) hour, so a subtractive "to
                # twelve pm/am" lands the right side of noon/midnight.
                if off == 12 and spoken_hour < 12:
                    hour = (hour + 12) % 24
                # "12 this morning" is noon, as "this morning at 12" is.
                elif (off == 0 and spoken_hour == 12
                      and meridiem.text not in self.spec.twelve_noon_meridiems
                      and match.construction != "clock_this_daypart"):
                    hour = (hour - 12) % 24
                elif (off == 0 and hour < 12
                        and meridiem.text in self.spec.am_night_meridiems
                        and not _hour_in_daypart("night", hour)
                        and _hour_in_daypart("night", hour + 12)):
                    hour += 12
                # noon is in no evening: "12 abends" and "halb eins abends"
                # are past midnight. A meridiem that the engine adds to a
                # range bound (no extent in the text) says nothing
                if (off == 12 and hour == 12 and meridiem.char_start is not None
                        and _twelve_is_midnight(self.spec, meridiem.text)):
                    hour = 0
        return hour, minute, second

    # construction name -> handler
    _HANDLERS = {
        "relative_offset": _resolve_relative_offset,
        "named_day": _resolve_named_day,
        "daypart_ref": _resolve_daypart_ref,
        "named_day_after": _resolve_named_day_after,
        "named_day_before": _resolve_named_day_before,
        "weekday_offset": _resolve_weekday_offset,
        "named_day_span_idiom": _resolve_named_day_span_idiom,
        "named_day_offset_from": _resolve_named_day_offset_from,
        "day_week_idiom": _resolve_day_week_idiom,
        "sametime_shift": _resolve_sametime_shift,
        "holiday_eve": _resolve_holiday_eve,
        "weekday_ref": _resolve_weekday_ref,
        "weekday_of_week": _resolve_weekday_of_week,
        "before_last": _resolve_before_last,
        "after_next": _resolve_after_next,
        "weekday_ago": _resolve_weekday_ago,
        "unit_ago_weekday": _resolve_unit_ago_weekday,
        "rel_period": _resolve_rel_period,
        "rel_span": _resolve_rel_span,
        "rel_span_quarter": _resolve_rel_span_quarter,
        "rel_span_weekend": _resolve_rel_span_weekend,
        "fuzzy_period": _resolve_fuzzy_period,
        "quarter_ref": _resolve_quarter_ref,
        "iso_week_ref": _resolve_iso_week_ref,
        "iso_week_date": _resolve_iso_week_date,
        "weekend_ref": _resolve_weekend_ref,
        "weekend_of_month": _resolve_weekend_of_month,
        "calendar_date": _resolve_calendar_date,
        "reckoned_date": _resolve_reckoned_date,
        "iso_date": _resolve_iso_date,
        "numeric_date": _resolve_numeric_date,
        "numeric_day_month": _resolve_numeric_day_month,
        "spoken_numeric_date": _resolve_spoken_numeric_date,
        "hebrew_new_year": _resolve_hebrew_new_year,
        "year_ref": _resolve_year_ref,
        "decade_ref": _resolve_decade_ref,
        "month_fuzzy": _resolve_month_fuzzy,
        "month_day_ref": _resolve_month_day_ref,
        "half_period": _resolve_half_period,
        "quarter_of_month": _resolve_quarter_of_month,
        "scoped_ordinal": _resolve_scoped_ordinal,
        "scoped_ad": _resolve_scoped_ad,
        "scoped_bc": _resolve_scoped_bc,
        "decade_bc": _resolve_decade_bc,
        "regnal_date": _resolve_regnal_date,
        "roman_date": _resolve_roman_date,
        "archon_ref": _resolve_archon_ref,
        "roman_classical": _resolve_roman_classical,
        "cycle_ref": _resolve_cycle_ref,
        "season_ref": _resolve_season_ref,
        "season_fuzzy": _resolve_season_fuzzy,
        "solar_event": _resolve_solar_event,
        "era_bc": _resolve_era_bc,
        "era_ad": _resolve_era_ad,
        "era_bp": _resolve_era_bp,
        "era_auc": _resolve_era_auc,
        "era_saka": _resolve_era_saka,
        "era_byzantine": _resolve_era_byzantine,
        "era_holocene": _resolve_era_holocene,
        "era_anno_mundi": _resolve_era_anno_mundi,
        "era_french_republican": _resolve_era_french_republican,
        "era_buddhist": _resolve_era_buddhist,
        "era_buddhist_be": _resolve_era_buddhist_be,
        "era_hijri": _resolve_era_hijri,
        "era_solar_hijri": _resolve_era_solar_hijri,
        "roman_eve": _resolve_roman_eve,
        "olympiad_ref": _resolve_olympiad_ref,
        "deep_time": _resolve_deep_time,
        "named_period": _resolve_named_period,
        "holiday_ref": _resolve_holiday_ref,
        "new_year_ref": _resolve_new_year_ref,
        "clock_time": _resolve_clock_time,
        "subdivision_time": _resolve_subdivision_time,
        "nongregorian_date": _resolve_nongregorian_date,
        "military_time": _resolve_military_time,
        "clock_this_daypart": _resolve_clock_this_daypart,
    }
