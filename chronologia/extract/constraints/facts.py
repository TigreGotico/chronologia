"""What a word of the text allows, read from the locale data."""
from __future__ import annotations

from datetime import timedelta
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import (Resolver, _daypart_pm_side,
                                          _hour_in_daypart, _night_word,
                                          compose_daypart_clock,
                                          evening_or_night_word)

#: said hour 0..23 -> (hour 0..23, days after the named day: 0 or 1), or None
SaidHours = Mapping[int, Optional[Tuple[int, int]]]

#: The spec stays beside its table, so that no other spec takes its ``id``.
_SAID_HOURS: dict[tuple[int, str], tuple[LangSpec, SaidHours]] = {}


def said_hours(spec: LangSpec, word: str) -> SaidHours:
    """The time that each said hour from 0 to 23 names beside the part-of-day
    ``word``, a key of ``spec.meridiems`` or ``spec.dayparts``.

    A value is the hour from 0 to 23 and the days from the named day to it.  It is
    ``None`` where the two give no time: an hour that the language does not say
    with the word (Danish "klokken otte om natten"), a 24-hour clock that
    contradicts it ("15:00 da manhã", ruling 20), and an hour from 1 to 11 beside
    a noon word ("mittags"), which sets no half of the day.

    The days are those of a word that belongs to the DAY: "at 2 friday night" is
    ``(2, 1)``, Saturday 02:00 (ruling 40).  Where the word belongs to the CLOCK,
    the caller sets the days to 0, but not for the said hour 12: "friday at 2 at
    night" is Friday 02:00, and "friday at 12 at night" is the midnight that ends
    Friday.

    Minutes change nothing: "half past twelve at night" takes the entry of 12.  A
    clock counted back from one ("halb eins abends") is said with the hour 12,
    not with the 0 that the resolver gives it.
    """
    key = id(spec), word
    if key not in _SAID_HOURS:
        hours = {hour: _twelve_hour_clock(spec, word, hour) if 1 <= hour <= 12
                 else _twenty_four_hour_clock(spec, word, hour)
                 for hour in range(24)}
        _SAID_HOURS[key] = spec, MappingProxyType(hours)
    return _SAID_HOURS[key][1]


def _twelve_hour_clock(spec: LangSpec, word: str,
                       hour: int) -> Optional[Tuple[int, int]]:
    if word in spec.noon_meridiems and hour != 12:
        return None
    if word in spec.meridiems:
        clock = Resolver(spec)._clock_hms(Match("clock_time", (0, 2), {
            "HOUR": Token(str(hour), str(hour), 0, is_number=True, value=hour),
            # the extent says that the word is in the text
            "MERIDIEM": Token(word, word, 1, char_start=0, char_end=len(word))}))
        if clock is None:
            return None
        read = clock[0]
    else:
        start = AstroDate(2000, 1, 1, hour)
        bare = Resolution(DateSpan(start, start + timedelta(minutes=1)), ())
        read = compose_daypart_clock(spec, bare, bare, word,
                                     False).value.start.hour
    if _is_night(spec, word) and hour < spec.conventions.night_am_until:
        read = hour     # also where the band ends at 04:00 (ruling 40)
    ends_day = _is_night(spec, word) or evening_or_night_word(spec, word)
    # 9 to 11 are in the evening also where the band starts at midnight (ruling 40)
    if ends_day and read < 12 and _hour_in_daypart("night", read + 12):
        read += 12
    return read, int(ends_day and read < 12)


def _twenty_four_hour_clock(spec: LangSpec, word: str,
                            hour: int) -> Optional[Tuple[int, int]]:
    """Ruling 20: the clock keeps its hour, or contradicts the word."""
    name = spec.dayparts.get(word)
    in_band = name is not None and _hour_in_daypart(name, hour)
    if _is_night(spec, word):
        agrees = not 13 <= hour <= 17
    elif (spec.meridiems.get(word) == 12
          or name is not None and _daypart_pm_side(name)):
        agrees = hour != 0 and (word not in spec.band_meridiems or in_band)
    else:
        agrees = hour == 0 or in_band
    return (hour, int(hour == 0 and _is_night(spec, word))) if agrees else None


def _is_night(spec: LangSpec, word: str) -> bool:
    """Whether ``word`` names a night, and not the small hours that start a day
    (es "madrugada")."""
    return (word in spec.am_night_meridiems
            or _night_word(spec, word) and evening_or_night_word(spec, word))
