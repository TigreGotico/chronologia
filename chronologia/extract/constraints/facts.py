"""What a word of the text allows, read from the locale data."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from datetime import datetime, time, timedelta
from itertools import islice
from types import MappingProxyType
from typing import List, Mapping, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import (DaySet, Fact, Kind,
                                                    PartOfDay)
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import (Resolver, _daypart_pm_side,
                                          _hour_in_daypart, _night_word,
                                          compose_daypart_clock,
                                          daypart_follows_evening,
                                          ends_named_day,
                                          evening_or_night_word)
from chronologia.extract.vetoes import _SUBDAY_OFFSET_UNITS

#: a digit clock that can be in both halves of the day
_DIGIT_CLOCK = re.compile(r"([1-9]|1[01]):[0-5]\d")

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


def _part_of_day(spec: LangSpec, word: str, answer: DateSpan, offset: int) -> PartOfDay:
    """A morning has noon at twelve as a word of the day, and midnight as a word of the
    clock.  One that holds midnight (pt "madrugada") has midnight in both."""
    hours, twelve = _hours_beside(spec, word), None
    if (_is_morning_mark(spec, word) and word in spec.dayparts
            and not _hour_in_daypart(spec.dayparts[word], 0)):
        hours, twelve = {**hours, 12: (12, 0)}, hours[12]
    return PartOfDay(word, answer, offset, hours, twelve)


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


#: constructions that name a time of the day and no day
_CLOCKS = frozenset({"clock_time", "clock_this_daypart", "subdivision_time"})

#: until this hour "tomorrow" and "tonight" can still count from the day before
_DAY_BREAK = 4


def facts_of(resolved: Sequence[Tuple[Match, Resolution]], spec: LangSpec,
             tokens: Sequence[Token], anchor: datetime,
             text: Optional[str] = None) -> List[Fact]:
    """The facts of every match, in the order of the text.

    A match that names two things gives two facts with the same ``match``:
    "tonight" is a day and a part of the day.  A match that is no day, no clock
    and no part of the day ("next week", "in an hour") is a day fact that holds
    its span as it is.

    A part of the day is read as a word of the DAY; where it belongs to the
    clock or to a date, the caller takes :meth:`PartOfDay.on_the_date`.
    """
    facts: List[Fact] = []
    for match, resolution in sorted(resolved, key=lambda pair: pair[0].span):
        if match.construction in _CLOCKS:
            facts += _clock_facts(match, resolution, spec, tokens, anchor, text,
                                  [other for other, _ in resolved if other is not match])
        elif match.construction == "daypart_ref":
            facts += _part_facts(match, resolution, spec, anchor)
        else:
            facts.append(Fact(Kind.DAY, match, resolution,
                              days=_day_set(match, resolution, spec, anchor)))
    return facts


def _on_date(start: AstroDate, shift: int = 0) -> DateSpan:
    """The whole civil day of ``start``, moved by ``shift`` days."""
    day = civil_add(AstroDate(start.year, start.month, start.day), days=shift)
    return DateSpan(day, civil_add(day, days=1))


def _day_set(match: Match, resolution: Resolution, spec: LangSpec,
             anchor: datetime) -> DaySet:
    slots, start = match.slots, resolution.value.start
    if match.construction == "relative_offset" and _offset_is_day_or_coarser(match, spec):
        # "in two days" is a day for the clock beside it; alone it keeps the span
        # of the resolution
        return DaySet((_on_date(start),))
    if (match.construction == "named_day" and anchor.hour < _DAY_BREAK
            and spec.named_days[slots["DAY_WORD"].text] == 1):
        return DaySet((resolution.value, _on_date(start, -1)))
    repeating = _repeating_day(match, start)
    # a pass after the resolver can have moved the span: "the week of june 15",
    # "since march"
    if repeating and resolution.value in islice(repeating.candidates(anchor), 2):
        return repeating
    return DaySet((resolution.value,))


def _repeating_day(match: Match, start: AstroDate) -> Optional[DaySet]:
    """The days that the words of ``match`` name when no word of them says which."""
    slots = match.slots
    if slots.keys() & {"REL_MARKER", "YEAR", "ERA", "NTOLAST", "PENULT"}:
        return None
    if match.construction == "weekday_ref":
        return DaySet(weekday=start.weekday())
    if match.construction == "month_day_ref":
        return DaySet(day=start.day, weekday=start.weekday()
                      if "WEEKDAYFULL" in slots else None)
    if match.construction == "calendar_date":
        return DaySet(month=start.month, day=start.day if "DAY" in slots else None)
    if match.construction == "numeric_day_month":
        return DaySet(month=start.month, day=start.day)
    return None


def _offset_is_day_or_coarser(match: Match, spec: LangSpec) -> bool:
    if "USG" in match.slots:
        unit = spec.singular_units.get(match.slots["USG"].text)
    else:
        unit = spec.units.get(match.slots["UNIT"].text) if "UNIT" in match.slots else None
    return unit is not None and unit not in _SUBDAY_OFFSET_UNITS


def _written_hour(match: Match) -> Optional[int]:
    """The hour on the dial that the text gives; ``None`` for a landmark or a
    clock that is written for 24 hours ("0900")."""
    slots = match.slots
    if "HOUR" in slots:
        return int(slots["HOUR"].value)
    if "CLOCK" in slots:
        return int(slots["CLOCK"].text.split(":")[0])
    dotted = slots.get("DOTCLOCK") or slots.get("PADCLOCK")
    return int(dotted.raw.split(".")[0]) if dotted else None


def _decides_half(meridiem: Optional[Token], match: Match, spec: LangSpec) -> bool:
    """A noon word ("mittags") names the half of the day for twelve only."""
    if meridiem is None:
        return False
    if meridiem.text not in spec.noon_meridiems:
        return True
    hour = match.slots.get("HOUR")
    return hour is not None and hour.is_number and hour.value == 12


def _clock_facts(match: Match, resolution: Resolution, spec: LangSpec,
                 tokens: Sequence[Token], anchor: datetime, text: Optional[str],
                 others: Sequence[Match]) -> List[Fact]:
    """The clock, and the day and the part of the day that its own words name:
    "at 2 tonight", "at 12 at night"."""
    start = resolution.value.start
    said = time(start.hour, start.minute, start.second, tzinfo=start.tzinfo)
    meridiem = match.slots.get("MERIDIEM")
    word = meridiem.text if meridiem else ""
    written = _written_hour(match)
    on_dial = written is not None and 1 <= written <= 12
    apart = meridiem is not None and _is_word_apart(match, meridiem, spec, tokens, others)
    if on_dial and (apart or not _decides_half(meridiem, match, spec)):
        # "quarter to one" is 00:45 for the resolver and twelve on the dial
        said = said.replace(hour=said.hour % 12 or 12)
        clock = Fact(Kind.CLOCK, match, resolution,
                     times=(said, said.replace(hour=(said.hour + 12) % 24)),
                     as_written=_reads_as_written(match, said, spec, tokens, text))
    else:
        clock = Fact(Kind.CLOCK, match, resolution, times=(said,))
    if apart:
        own, alone = _split_match(match, meridiem, tokens)
        band = Resolver(spec).resolve(alone, anchor)
        consumed = tuple(i for i in resolution.consumed if i not in band.consumed)
        return [replace(clock, match=own, resolution=replace(resolution, consumed=consumed)),
                *_part_facts(alone, band, spec, anchor)]
    if len(clock.times) == 2:
        # "ein Uhr mittags", or a word that no match reads
        word = word or _unread_part(match, spec, tokens, others)
        return [clock] if not word else [clock, Fact(
            Kind.PART, match, resolution,
            part=_part_of_day(spec, word, resolution.value, 0))]
    facts = [clock]
    own_day = word in spec.daypart_today_words | spec.daypart_yesterday_words
    offset = int(ends_named_day(spec, match, resolution)
                 or own_day and word in spec.night_meridiems and said.hour < 6)
    if offset:
        # the clock is on the date after the day that the words name
        facts.append(Fact(Kind.PART, match, resolution, part=PartOfDay(
            word, resolution.value, 0, {said.hour: (said.hour, 1)})))
    if own_day:
        facts.append(Fact(Kind.DAY, match, resolution,
                          days=DaySet((_on_date(start, -offset),))))
    return facts


def _split_match(match: Match, meridiem: Token,
                 tokens: Sequence[Token]) -> Tuple[Match, Match]:
    """The clock and the part of the day of one clock match, each with its own words;
    the function words between them go with the part, up to a comma."""
    slots = {name: token for name, token in match.slots.items() if token is not meridiem}
    first, end = match.span
    rest = [token.index for token in slots.values()]
    if meridiem.index > max(rest):
        cut = max(rest) + 1
        cut = next((at for at in range(cut, meridiem.index + 1)
                    if tokens[at].break_before), cut)
        spans = (first, cut), (cut, end)
    else:
        cut = next((at for at in range(meridiem.index + 1, min(rest) + 1)
                    if tokens[at].break_before), meridiem.index + 1)
        spans = (cut, end), (first, cut)
    return (replace(match, span=spans[0], slots=slots),
            Match("daypart_ref", spans[1], {"DAYPART": meridiem}))


def _is_word_apart(match: Match, meridiem: Token, spec: LangSpec,
                   tokens: Sequence[Token], others: Sequence[Match]) -> bool:
    """Whether the part of the day in a clock match can belong to a day or to
    another clause: "at 2 tonight", "at 2 in the night of friday", "at 9, in the
    evening we celebrate"."""
    if meridiem.text not in spec.dayparts:
        return False
    first, end = match.span
    if (meridiem.text in spec.daypart_today_words
            or any(token.break_before for token in tokens[first + 1:end])):
        return True
    # sv "i" is both "of" and "in"
    words = spec.connectors
    of = set(words.get("of", ())).difference(
        *(words.get(name, ()) for name in ("on", "in", "at")))
    at = end
    while at < len(tokens) and tokens[at].text in of | set(words.get("article", ())):
        at += 1
    return (any(token.text in of for token in tokens[end:at])
            and any(other.span[0] == at for other in others))


def _reads_as_written(match: Match, said: time, spec: LangSpec,
                      tokens: Sequence[Token], text: Optional[str]) -> bool:
    """Whether the words of a clock settle its half of the day when no part of the
    day does (rulings 17 and 23)."""
    slots, conventions = match.slots, spec.conventions
    if ("ZONE" in slots or "LANDMARK" in slots
            or said.hour == 12 and conventions.lone_twelve_noon):
        return True
    direction = slots.get("CLOCKDIR")
    adds_minutes = (conventions.clock_word_minutes_24h and "MINUTE" in slots
                    and direction is not None and spec.clock_dirs[direction.text] > 0)
    if (conventions.clock_word_24h and "FRACTION" not in slots
            and (direction is None or adds_minutes)
            and any(token.text in spec.connectors.get("oclock", ())
                    for token in tokens[match.span[0]:match.span[1] + 1])):
        return True
    hour, clock = slots.get("HOUR"), slots.get("CLOCK")
    if hour is not None:
        # the letter h marks the 24-hour form
        return (re.search(r"\d\s*[h:]", hour.raw.lower()) is not None
                or any(token.text == "h"
                       for token in tokens[hour.index + 1:hour.index + 2]))
    if (clock is None or text is None or clock.char_start is None
            or not _DIGIT_CLOCK.fullmatch(clock.raw)):
        return True
    # "8h30" and a spelled clock reach this place as "8:30"
    said_form = unicodedata.normalize("NFKC", text[clock.char_start:clock.char_end])
    return said_form.lower() != clock.raw


def _unread_part(match: Match, spec: LangSpec, tokens: Sequence[Token],
                 others: Sequence[Match]) -> Optional[str]:
    """The am, pm or night word beside a clock that no match reads, with only the
    small words of a clock between them (ruling 27): es "madrugada a las 4:30"."""
    glue = {word for name in ("at", "clock_lead", "oclock", "hours", "clock_of",
                              "of", "article", "s")
            for word in spec.connectors.get(name, ())}
    read = {i for other in others for i in range(*other.span)}
    for step, i in ((1, match.span[1]), (-1, match.span[0] - 1)):
        while 0 <= i < len(tokens) and tokens[i].text in glue:
            i += step
        if (not 0 <= i < len(tokens) or i in read
                or tokens[i].text not in spec.meridiems
                or tokens[i].text in spec.noon_meridiems):
            continue
        # after another word of its clause es "tarde" is the adverb "late"
        if (step < 0 and i > 0 and not tokens[i].break_before
                and tokens[i].text in spec.late_meridiems):
            continue
        return tokens[i].text
    return None


def _part_facts(match: Match, resolution: Resolution, spec: LangSpec,
                anchor: datetime) -> List[Fact]:
    """The part of the day, and the day when its words name one: "tonight"."""
    word = match.slots["DAYPART"].text
    follows = int(daypart_follows_evening(spec.dayparts[word]))
    facts = [Fact(Kind.PART, match, resolution, part=_part_of_day(
        spec, word, resolution.value, follows))]
    if (match.slots.keys() & {"REL_MARKER", "DPDEIX"}
            or word in spec.daypart_today_words | spec.daypart_yesterday_words
            | spec.tonight_words):
        named = _on_date(resolution.value.start, -follows)
        spans = (named,)
        if (anchor.hour < _DAY_BREAK and _is_night(spec, word)
                and named == _on_date(AstroDate.from_datetime(anchor))):
            spans += (_on_date(named.start, -1),)
        facts.append(Fact(Kind.DAY, match, resolution, days=DaySet(spans)))
    return facts


def _hours_beside(spec: LangSpec, word: str) -> SaidHours:
    """:func:`said_hours`, with no entry for the hours that a noon word says
    nothing about."""
    hours = said_hours(spec, word)
    if word not in spec.noon_meridiems:
        return hours
    return {said: read for said, read in hours.items() if not 1 <= said <= 11}
