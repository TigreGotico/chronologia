"""What each match of a text allows."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from datetime import datetime, time, timedelta
from itertools import islice
from typing import List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.parts import is_night, part_of_day
from chronologia.extract.constraints.values import DaySet, Fact, Kind, PartOfDay
from chronologia.extract.constraints.words import touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import (Resolver, _week_span,
                                          daypart_follows_evening,
                                          ends_named_day, scoped_ordinal_n)
from chronologia.extract.vetoes import _SUBDAY_OFFSET_UNITS

#: a digit clock that can be in both halves of the day
_DIGIT_CLOCK = re.compile(r"([1-9]|1[01]):[0-5]\d")

#: "at 8 this morning"
_THIS_PART = "clock_this_daypart"

#: constructions that name a time of the day and no day
_CLOCKS = frozenset({"clock_time", "military_time", _THIS_PART, "subdivision_time"})

#: units of a count that reaches a calendar week
_WEEK_COUNT_UNITS = frozenset({"week", "fortnight"})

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
            others = [other for other, _ in resolved if other is not match]
            if not _counts_next_word(match, spec, tokens, others):
                facts += _clock_facts(match, resolution, spec, tokens, anchor, text, others)
        elif match.construction == "daypart_ref":
            facts += _part_facts(match, resolution, spec, anchor)
        elif match.construction == "year_ref" and len(resolved) > 1 and tokens[
                match.slots["GYEAR"].index - 1].text in spec.connectors.get("at", ()):
            facts += _four_digit_clock(match, resolution, anchor)
        else:
            fact = Fact(Kind.DAY, match, resolution,
                        days=_day_set(match, resolution, spec, anchor))
            facts += (_weekday_facts(fact, resolved, spec, tokens)
                      if match.construction == "weekday_ref" else [fact])
    return facts + _day_numbers(facts, resolved, spec, tokens, anchor)


def _day_numbers(facts: Sequence[Fact], resolved: Sequence[Tuple[Match, Resolution]],
                 spec: LangSpec, tokens: Sequence[Token],
                 anchor: datetime) -> List[Fact]:
    """The day of the month that no match reads, where only function words part it from a
    clock or a month: "the 24th at 23:00", de "am 24. um 23 Uhr", "january the third".

    An unread word beside the number can be the thing that it counts ("5. Stock", "he
    finished 5th"), so none stands behind it, and only an article or a word that leads
    a date in front.  A number that is no ordinal needs the word that leads a date:
    ro "pe 24 la ora 23".
    """
    beside = [fact.match.span for fact in facts if fact.kind is Kind.CLOCK
              or fact.kind is Kind.DAY and fact.days == DaySet(month=fact.days.month)]
    # with the ordinal of "second monday", which its fact holds and its match does not
    matches = [match for match, _ in resolved] + [fact.match for fact in facts]
    read = {at for match in matches for at in range(*match.span)}
    numbers = [at for at, token in enumerate(tokens) if token.is_number
               and at not in read and token.value in range(1, 32)] if beside else []
    if not numbers:
        return []
    words = words_of(spec)
    found = []
    for at in numbers:
        number, end = tokens[at], at + 1
        if number.trailing_hyphen and end < len(tokens) and not tokens[end].is_number:
            end += 1    # ru "24-го"
        lead = tokens[at - 1].text if at else ""
        if not (number.ordinal or number.day_ordinal or number.trailing_hyphen
                or lead in words.date_leads):
            continue
        if at and at - 1 not in read and not number.break_before \
                and lead not in words.ordinal_leads:
            continue
        if end < len(tokens) and end not in read and not tokens[end].break_before \
                and tokens[end].text not in words.glue:
            continue
        if not any(touches((at, end), span, tokens, words) for span in beside):
            continue
        start = at
        while start and start - 1 not in read and not tokens[start].break_before \
                and tokens[start - 1].text in words.ordinal_leads:
            start -= 1
        days = DaySet(day=int(number.value))
        coming = next((day for day in days.candidates(anchor)
                       if day.end > AstroDate.from_datetime(anchor.replace(tzinfo=None))))
        found.append(Fact(Kind.DAY, Match("month_day_ref", (start, end), {"DAY": number}),
                          Resolution(coming, tuple(token.index for token in tokens[start:end])),
                          days=days))
    return found


def _four_digit_clock(match: Match, resolution: Resolution,
                      anchor: datetime) -> List[Fact]:
    """The clock of "friday at 1500", or nothing for "friday at 1575"."""
    hour, minute = divmod(resolution.value.start.year, 100)
    if hour > 23 or minute > 59:
        return []
    start = AstroDate(anchor.year, anchor.month, anchor.day, hour, minute)
    clock = Resolution(DateSpan(start, start + timedelta(minutes=1)), resolution.consumed)
    return [Fact(Kind.CLOCK, match, clock, times=(time(hour, minute),))]


def _counts_next_word(match: Match, spec: LangSpec, tokens: Sequence[Token],
                      others: Sequence[Match]) -> bool:
    """Whether a lone hour belongs to the word behind it: de "um eine Besprechung zu
    planen", "in the second half"."""
    end = match.span[1]
    if match.slots.keys() != {"HOUR"} or match.slots["HOUR"].index != end - 1 \
            or end == len(tokens) or tokens[end].break_before \
            or any(other.span[0] <= end < other.span[1] for other in others):
        return False
    hour, word = tokens[end - 1], tokens[end]
    return (hour.spelled in spec.connectors.get("minute_article", ())
            or hour.ordinal and spec.clock_fractions.get(word.text) == 30)


def _on_date(start: AstroDate, shift: int = 0) -> DateSpan:
    """The whole civil day of ``start``, moved by ``shift`` days."""
    day = civil_add(AstroDate(start.year, start.month, start.day), days=shift)
    return DateSpan(day, civil_add(day, days=1))


def _day_set(match: Match, resolution: Resolution, spec: LangSpec,
             anchor: datetime) -> DaySet:
    slots, start = match.slots, resolution.value.start
    if (match.construction == "relative_offset"
            and _unit(match, spec) not in {None, *_SUBDAY_OFFSET_UNITS}):
        return DaySet(_counted_days(match, _on_date(start), spec))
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
    if slots.keys() & {"REL_MARKER", "YEAR", "ERA"}:
        return None
    if match.construction == "scoped_ordinal" and slots.keys() >= {"WEEKDAY", "MONTH"}:
        return DaySet(weekday=start.weekday(), month=start.month,
                      nth=scoped_ordinal_n(match))
    if slots.keys() & {"NTOLAST", "PENULT"}:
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


def _weekday_facts(fact: Fact, resolved: Sequence[Tuple[Match, Resolution]],
                   spec: LangSpec, tokens: Sequence[Token]) -> List[Fact]:
    """The weekday ``fact`` with the ordinal in front of it that no match reads:
    "second monday in may".  Beside a period that is no month ("first monday in
    summer") the ordinal cannot be read, and there is no weekday: another monday
    would be wrong.  "last monday" and "second monday" alone stay as they are."""
    weekday = fact.match.slots.get("WEEKDAYFULL") or fact.match.slots["WEEKDAY"]
    word = tokens[weekday.index - 1]
    is_last = word.text in spec.connectors.get("ordlast", ())
    if (weekday.index == 0 or tokens[weekday.index].break_before
            or not is_last and not word.ordinal):
        return [fact]
    span = min(word.index, fact.match.span[0]), fact.match.span[1]
    for other, period in resolved:
        if (period.value.end <= civil_add(period.value.start, days=1)
                or not touches(span, other.span, tokens, words_of(spec))):
            continue
        if period.value.end != civil_add(period.value.start, months=1):
            return []
        consumed = tuple(sorted({word.index, *fact.resolution.consumed}))
        return [replace(fact, match=replace(fact.match, span=span),
                        resolution=replace(fact.resolution, consumed=consumed),
                        days=DaySet(weekday=spec.weekdays[weekday.text],
                                    nth=-1 if is_last else int(word.value)))]
    return [fact]


def _unit(match: Match, spec: LangSpec) -> Optional[str]:
    slots = match.slots
    return (spec.singular_units.get(slots["USG"].text) if "USG" in slots
            else spec.units.get(slots["UNIT"].text) if "UNIT" in slots else None)


def _counted_days(match: Match, day: DateSpan, spec: LangSpec) -> Tuple[DateSpan, ...]:
    """The day that a count reaches, and the seven days in which a weekday beside it
    falls: "friday in two weeks" is in the calendar week of that day, "friday in a
    month" is the first one from that day."""
    unit = _unit(match, spec)
    if unit in _WEEK_COUNT_UNITS:
        return day, _week_span(day.start, spec.conventions.week_start)
    if unit in ("month", "year") and spec.directions[match.slots["MARKER"].text] > 0:
        return day, DateSpan(day.start, civil_add(day.start, days=7))
    return (day,)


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
        own, alone = _split_match(match, meridiem, spec, tokens)
        band = Resolver(spec).resolve(alone, anchor)
        consumed = tuple(i for i in resolution.consumed if i not in band.consumed)
        return [replace(clock, match=own, resolution=replace(resolution, consumed=consumed)),
                *_part_facts(alone, band, spec, anchor,
                             of_today=match.construction == _THIS_PART)]
    if len(clock.times) == 2 and word:
        # "ein Uhr mittags"
        return [clock, Fact(Kind.PART, match, resolution, part=part_of_day(
            spec, word, resolution.value, 0).on_the_date())]
    if len(clock.times) == 2:
        beside = _unread_part(match, spec, tokens, others)
        if beside is None:
            return [clock]
        own = Match("daypart_ref", (beside.index, beside.index + 1), {"DAYPART": beside})
        return [clock, Fact(Kind.PART, own, Resolution(resolution.value, (beside.index,)),
                            part=part_of_day(spec, beside.text, resolution.value, 0))]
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


def _clause_breaks(tokens: Sequence[Token], at: int, spec: LangSpec) -> bool:
    """Whether punctuation stands before the token, but for the stop of a shortened
    word: ru "в 3 час. ночи"."""
    return tokens[at].break_before and tokens[at - 1].text + "." not in (
        spec.connectors.get("abbreviation", ()))


def _split_match(match: Match, meridiem: Token, spec: LangSpec,
                 tokens: Sequence[Token]) -> Tuple[Match, Match]:
    """The clock and the part of the day of one clock match, each with its own words;
    the function words between them go with the part, up to a comma."""
    slots = {name: token for name, token in match.slots.items() if token is not meridiem}
    first, end = match.span
    rest = [token.index for token in slots.values()]
    if meridiem.index > max(rest):
        cut = max(rest) + 1
        cut = next((at for at in range(cut, meridiem.index + 1)
                    if _clause_breaks(tokens, at, spec)), cut)
        spans = (first, cut), (cut, end)
    else:
        cut = next((at for at in range(meridiem.index + 1, min(rest) + 1)
                    if _clause_breaks(tokens, at, spec)), meridiem.index + 1)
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
    if (match.construction == _THIS_PART or meridiem.text in spec.daypart_today_words
            or any(_clause_breaks(tokens, at, spec) for at in range(first + 1, end))):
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
    # pt "às 9:30 am", where the locale has no such word; de "am" is "on the"
    if any(token.text == "am" for token in tokens[match.span[1]:match.span[1] + 1]) \
            and not any("am" in words for words in spec.connectors.values()):
        return True
    # "8h30" and a spelled clock reach this place as "8:30"
    said_form = unicodedata.normalize("NFKC", text[clock.char_start:clock.char_end])
    return said_form.lower() != clock.raw


def _unread_part(match: Match, spec: LangSpec, tokens: Sequence[Token],
                 others: Sequence[Match]) -> Optional[Token]:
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
        return tokens[i]
    return None


def _part_facts(match: Match, resolution: Resolution, spec: LangSpec,
                anchor: datetime, of_today: bool = False) -> List[Fact]:
    """The part of the day, and the day when its words name one: "tonight"."""
    word = match.slots["DAYPART"].text
    follows = int(daypart_follows_evening(spec.dayparts[word]))
    facts = [Fact(Kind.PART, match, resolution, part=part_of_day(
        spec, word, resolution.value, follows))]
    if (of_today or match.slots.keys() & {"REL_MARKER", "DPDEIX"}
            or word in spec.daypart_today_words | spec.daypart_yesterday_words
            | spec.tonight_words):
        named = _on_date(resolution.value.start, -follows)
        spans = (named,)
        if (anchor.hour < _DAY_BREAK and is_night(spec, word)
                and named == _on_date(AstroDate.from_datetime(anchor))):
            spans += (_on_date(named.start, -1),)
        facts.append(Fact(Kind.DAY, match, resolution, days=DaySet(spans)))
    return facts
