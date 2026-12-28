"""The short written form of a date, a clock time or a length of time, for a
screen.

Each function takes a BCP 47 tag and gives digits, names and marks in the
format of the locale: "6:30 PM", "18:30", "24.12.2026". The data is
``chronologia/locale/<lang>/written.json``, which ``tools/written_data.py``
builds from Unicode CLDR. A region that the data does not list falls back to
the language (RFC 4647 lookup). The digits are always 0 to 9.

A language or a script with no data raises :class:`UnsupportedForm`, a
``ValueError``. A value out of range or a date that does not exist raises
``ValueError``.
"""
import json
import math
import os
import re
from datetime import timedelta
from functools import lru_cache
from typing import Optional, Union

from chronologia.langtag import locales, resolve_tag
from chronologia.spoken import UnsupportedForm, _check_date, _seconds

_LOCALE_DIR = os.path.join(os.path.dirname(__file__), "locale")
_ORDERS = {"DMY": ("day", "month", "year"), "MDY": ("month", "day", "year"),
           "YMD": ("year", "month", "day"), "YDM": ("year", "day", "month")}
_WIDTHS = ("short", "abbreviated", "long")
_DATE_FIELD = re.compile(r"\{(?:long_|abbreviated_)?(day|month|year)"
                         r"(?:_alone)?(?::02)?\}")
_MONTH_NAME = re.compile(r"\{(?:long|abbreviated)_month(?:_alone)?\}")
_MONTHS, _WEEKDAYS = (
    [f"{width}_{kind}{alone}" for width in ("long", "abbreviated")
     for alone in ("", "_alone")] for kind in ("month", "weekday"))


@lru_cache(maxsize=None)
def _language_data(language: str) -> dict:
    path = os.path.join(_LOCALE_DIR, language, "written.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def _data(tag: str, form: str) -> dict:
    """The language data with the block of the script and region over it."""
    tag = tag.strip()
    language, _, region = resolve_tag(tag, "written.json").partition("-")
    if language not in locales("written.json"):
        raise UnsupportedForm(tag, form, "this language")
    data = _language_data(language)
    region = region.upper()
    second = re.match(r"[A-Za-z]+[-_]([A-Za-z]{4})(?![A-Za-z0-9])", tag)
    script = second[1].title() if second \
        else data["region_scripts"].get(region, data["script"])
    regions = data["regions"]
    if script == data["script"]:
        block = regions.get(region, {})
    else:
        block = regions.get(f"{script}-{region}", regions.get(script))
        if block is None:
            raise UnsupportedForm(tag, form, f"the script {script}")
    if isinstance(block, str):
        block = regions[block]
    return {**data, **block}


def _check_time(hour: int, minute: Optional[int], second: Optional[int]):
    if second is not None and minute is None:
        raise ValueError("a second needs a minute")
    if not all(isinstance(v, int) for v in (hour, minute or 0, second or 0)):
        raise ValueError("a clock time has whole numbers")
    if not 0 <= hour <= 23 or not 0 <= (minute or 0) <= 59 \
            or not 0 <= (second or 0) <= 59:
        raise ValueError(f"{hour}:{minute}:{second} is not a clock time")


def _period(data: dict, hour: int) -> str:
    return [text for start, text in data["periods"] if hour >= start][-1]


def written_time(tag: str, hour: int, minute: Optional[int] = None,
                 second: Optional[int] = None, *,
                 clock: Optional[str] = None, period: bool = True) -> str:
    """The clock time in digits: "6:30 PM", "18:30". With no minute, the
    hour alone: "6 PM", "18 Uhr".

    ``clock`` is "24h", "12h" or None for the clock of the locale.
    ``period=False`` leaves AM and PM out of a 12-hour time.
    """
    data = _data(tag, "written time")
    _check_time(hour, minute, second)
    if clock not in (None, "24h", "12h"):
        raise ValueError(f"unknown clock {clock!r}")
    fields = (minute is not None) + (second is not None)
    template = data[clock or data["clock"]][fields]
    if not period:
        template = template.replace("{period}", "").strip()
    return template.format(hour=hour, hour12=hour % 12 or 12,
                           hour11=hour % 12, minute=minute, second=second,
                           period=_period(data, hour))


def written_day_period(tag: str, hour: int, minute: int = 0) -> str:
    """The text that a 12-hour time has for the part of the day: "PM",
    "abends"."""
    data = _data(tag, "written day period")
    _check_time(hour, minute, None)
    return _period(data, hour)


def _keeps(template: str, order: str) -> bool:
    fields = [field[1] for field in _DATE_FIELD.finditer(template)]
    return fields == [field for field in _ORDERS[order] if field in fields]


def _in_order(template: str, order: str) -> str:
    """The template with its digits in the order. The marks between the
    fields keep their places."""
    if _keeps(template, order):
        return template
    found = {field[1]: field[0] for field in _DATE_FIELD.finditer(template)}
    wanted = [field for field in _ORDERS[order] if field in found]
    # bg "d.MM.y г.": the word stays only behind the year
    if wanted[-1] != "year":
        template = re.sub(r" \w+\.$", "", template)
    fields = iter(wanted)
    return _DATE_FIELD.sub(lambda _: found[next(fields)], template)


def _template_in_order(tag: str, key: str, order: str) -> Optional[str]:
    """The first template with the order: of the tag, of the language, then of
    the language in the world (en-001)."""
    language = resolve_tag(tag, "written.json").partition("-")[0]
    for source in (tag, language, f"{language}-001"):
        template = _data(source, "written date")[key]
        if _keeps(template, order):
            return template
    return None


def written_date(tag: str, *, day: Optional[int] = None,
                 month: Optional[int] = None, year: Optional[int] = None,
                 weekday: Optional[int] = None, order: Optional[str] = None,
                 width: str = "short", beside_day: bool = False) -> str:
    """The full or partial date. ``weekday`` is 0 for Monday.

    ``width`` is "short" (digits, "24.12.2026"), "abbreviated" (short names,
    "24. Dez. 2026") or "long" (full names, "24. Dezember 2026").
    ``order`` is "DMY", "MDY", "YMD", "YDM" or None for the order of the
    locale. The short width takes each order, with the separator and the zero
    padding of the locale. The other widths take an order that the language
    has: English has "December 24" and "24 December".
    ``beside_day`` gives a month alone the form that it has beside a day, for a
    screen that shows the two apart: ru "декабря", not "декабрь".
    """
    data = _data(tag, "written date")
    _check_date(day, month, year, weekday)
    if width not in _WIDTHS:
        raise ValueError(f"unknown width {width!r}")
    if order is not None and order not in _ORDERS:
        raise ValueError(f"unknown order {order!r}")
    form = "".join(letter for letter, value in
                   (("w", weekday), ("d", day), ("m", month), ("y", year))
                   if value is not None)
    if beside_day and (form != "m" or width == "short"):
        raise ValueError("beside_day takes the name of a month alone")
    key = f"{width}_{form}"
    template = data.get(key)
    if template is None:
        raise UnsupportedForm(tag, "written date", f"the width {width!r}")
    if order is not None and width == "short":
        template = _in_order(template, order)
    elif order is not None:
        template = _template_in_order(tag, key, order)
        if template is None:
            raise UnsupportedForm(tag, "written date",
                                  f"the width {width!r} in the order {order}")
    if beside_day:
        # oc has no date with a month name, and bg "24.12" has no name in it
        name = _MONTH_NAME.search(data.get(f"{width}_dm") or "")
        template = name[0] if name else template
    names = {}
    if month is not None:
        names = {key: data[key][month - 1] for key in _MONTHS if key in data}
    if weekday is not None:
        names |= {key: data[key][weekday] for key in _WEEKDAYS if key in data}
    return template.format(day=day, month=month, year=year, **names)


def written_duration(tag: str, seconds: Union[int, float, timedelta]) -> str:
    """A length of time as a clock: "1:30", "1:00:00", "1d 2:00:00".

    A fraction rounds to the nearest second, and a half rounds up. A negative
    length starts with "-". Only a length of a day or more has a sign that
    depends on the language.
    """
    seconds = _seconds(seconds)
    whole = int(abs(seconds) + 0.5)
    sign = "-" if seconds < 0 and whole else ""
    minutes, secs = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if not days:
        return f"{sign}{hours}:{minutes:02}:{secs:02}" if hours \
            else f"{sign}{minutes}:{secs:02}"
    data = _data(tag, "written duration")
    endings = data.get("days_other_endings")
    one = days % 10 not in endings if endings else days == 1
    count = data["days"][0 if one else 1].format(days)
    return f"{sign}{count} {hours}:{minutes:02}:{secs:02}"
