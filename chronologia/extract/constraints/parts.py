"""The time that each hour names beside a part of the day, read from the locale data."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import List, Mapping, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.constraints.days import on_date
from chronologia.extract.constraints.values import (DAY_BREAK, DaySet, Fact, Kind,
                                                     PartOfDay)
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import (Resolver, _daypart_pm_side,
                                          _hour_in_daypart, _night_word,
                                          compose_daypart_clock,
                                          daypart_follows_evening,
                                          evening_or_night_word)

#: said hour 0..23 -> (hour 0..23, days after the named day: 0 or 1), or None
SaidHours = Mapping[int, Optional[Tuple[int, int]]]

#: the hours that a night word refuses (ruling 20)
_AFTERNOON = range(13, 18)

#: the hours that ruling 40 leaves open: a night that starts after midnight holds them in
#: the morning, nl "vannacht om 7 uur"
_MORNING = range(6, 9)

#: The spec stays beside its table, so that no other spec takes its ``id``.
_SAID_HOURS: dict[tuple[int, str], tuple[LangSpec, SaidHours]] = {}


def said_hours(spec: LangSpec, word: str) -> SaidHours:
    """The time that each said hour from 0 to 23 names beside the part-of-day ``word``, a
    key of ``spec.meridiems`` or ``spec.dayparts``: the hour, and the days from the named
    day to it, as a word of the DAY: "at 2 friday night" is ``(2, 1)`` (ruling 40).
    "Halb eins abends" is said with the hour 12.

    ``None`` stands for an hour that the language does not say with the word (Danish
    "klokken otte om natten"), a 24-hour clock that contradicts it (ruling 20), and an hour
    from 1 to 11 beside a noon word ("mittags").
    """
    key = id(spec), word
    if key not in _SAID_HOURS:
        if word not in spec.meridiems and _hour_in_daypart(spec.dayparts[word], 0):
            # pt "madrugadas" starts the day, as "madrugada" does
            word = next((other for other, name in spec.dayparts.items()
                         if name == spec.dayparts[word] and _is_morning_mark(spec, other)), word)
        hours = {hour: _twelve_hour_clock(spec, word, hour) if 1 <= hour <= 12
                 else _twenty_four_hour_clock(spec, word, hour)
                 for hour in range(24)}
        _SAID_HOURS[key] = spec, MappingProxyType(hours)
    return _SAID_HOURS[key][1]


def _is_morning_mark(spec: LangSpec, word: str) -> bool:
    return (spec.meridiems.get(word) == 0 and word not in spec.night_meridiems
            and word not in spec.am_night_meridiems)


def part_of_day(spec: LangSpec, word: str, answer: DateSpan, offset: int) -> PartOfDay:
    """A morning has noon at twelve as a word of the day, and midnight as a word of the
    clock.  One that holds midnight (pt "madrugada") has midnight in both.  A noon word
    says nothing about the hours from 1 to 11."""
    hours, twelve = said_hours(spec, word), None
    if word in spec.noon_meridiems:
        hours = {said: read for said, read in hours.items() if not 1 <= said <= 11}
    if (_is_morning_mark(spec, word) and word in spec.dayparts
            and not _hour_in_daypart(spec.dayparts[word], 0)):
        hours, twelve = {**hours, 12: (12, 0)}, hours[12]
    return PartOfDay(word, answer, offset, hours, twelve,
                     yields_to=_AFTERNOON if is_night(spec, word) else range(0))


def _twelve_hour_clock(spec: LangSpec, word: str,
                       hour: int, of_day: bool = False) -> Optional[Tuple[int, int]]:
    if word in spec.noon_meridiems and hour != 12:
        return None
    if word in spec.meridiems and not of_day:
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
    if is_night(spec, word) and hour < spec.conventions.night_am_until:
        read = hour     # also where the band ends at 04:00 (ruling 40)
    ends_day = is_night(spec, word) or evening_or_night_word(spec, word)
    # 9 to 11 are in the evening also where the band starts at midnight (ruling 40)
    if ends_day and read < 12 and hour not in _MORNING and _hour_in_daypart("night", read + 12):
        read += 12
    return read, int(ends_day and read < 12)


def _twenty_four_hour_clock(spec: LangSpec, word: str,
                            hour: int) -> Optional[Tuple[int, int]]:
    """Ruling 20: the clock keeps its hour, or contradicts the word."""
    name = spec.dayparts.get(word)
    in_band = name is not None and _hour_in_daypart(name, hour)
    if is_night(spec, word):
        agrees = hour not in _AFTERNOON
    elif (spec.meridiems.get(word) == 12
          or name is not None and _daypart_pm_side(name)):
        agrees = hour != 0 and (word not in spec.band_meridiems or in_band)
    else:
        agrees = hour == 0 or in_band
    return (hour, int(hour == 0 and is_night(spec, word))) if agrees else None


def is_night(spec: LangSpec, word: str) -> bool:
    """Whether ``word`` names a night, and not the small hours that start a day
    (es "madrugada")."""
    return (word in spec.am_night_meridiems
            or _night_word(spec, word) and evening_or_night_word(spec, word))


def is_this_behind(tokens: Sequence[Token], at: int, spec: LangSpec) -> bool:
    """Whether ``tokens[at]`` is a "this" that stands behind its part of the day: vi "chiều
    | nay".  Not "friday evening | this is", nor da "fredag aften | i 2027"."""
    return (at < len(tokens) and tokens[at].text in spec.connectors.get("thisdeixis", ())
            and tokens[at].text not in spec.rel_markers
            and not any(tokens[at].text in spec.connectors.get(key, ())
                        for key in ("on", "in", "at", "of")))


def part_facts(match: Match, resolution: Resolution, spec: LangSpec,
                anchor: datetime, of_today: bool = False) -> List[Fact]:
    """The part of the day, and the day when its words name one: "tonight"."""
    word = match.slots["DAYPART"].text
    follows = int(daypart_follows_evening(spec.dayparts[word]))
    part = part_of_day(spec, word, resolution.value, follows)
    if is_night(spec, word):
        # nl "vannacht om 7 uur", and not "om 7 uur 's nachts"
        part = replace(part, hours={**part.hours, **{
            hour: _twelve_hour_clock(spec, word, hour, of_day=True) for hour in _MORNING}})
    facts = [Fact(Kind.PART, match, resolution, part=part)]
    if (of_today or match.slots.keys() & {"REL_MARKER", "DPDEIX"}
            or match.slots["DAYPART"].raw.lower() in spec.clockless_dayparts
            or word in spec.daypart_today_words | spec.daypart_yesterday_words
            | spec.tonight_words):
        named = on_date(resolution.value.start, -follows)
        spans = (named,)
        if (anchor.hour < DAY_BREAK and is_night(spec, word)
                and named == on_date(AstroDate.from_datetime(anchor))):
            spans += (on_date(named.start, -1),)
        elif _hour_in_daypart(spec.dayparts[word], 0) and not of_today \
                and not is_night(spec, word):
            spans += (on_date(named.start, 1),)     # pt "esta madrugada às 3"
        facts.append(Fact(Kind.DAY, match, resolution, days=DaySet(spans)))
    return facts


def is_form_of_part(word: str, spec: LangSpec) -> bool:
    """Whether the word looks like a part of the day with another ending or beginning: sr
    "поподневним", hr "večer" beside "navečer".  de "Abendessen" is a thing,
    and sv "dagen" is the end of "eftermiddagen"."""
    return word not in spec.named_days and word not in spec.day_or_longer and any(
        len(name) > 4 and len(word) - len(name) <= 3
        and word.startswith(name[:-2] if len(name) > 6 else name)
        or len(name) > 4 and word.endswith(name)
        or len(word) > 4 and name.endswith(word)
        for phrase in (*spec.dayparts, *spec.meridiems) for name in phrase.split())
