"""What the words of a day allow: a weekday, a date, a count of days, a day number."""
from __future__ import annotations

from calendar import mdays
from dataclasses import replace
from datetime import datetime, timedelta
from difflib import get_close_matches
from itertools import islice
from typing import List, Optional, Sequence, Tuple

from numtag import SpokenForm, spell

from chronologia.astrodate import AstroDate, DateSpan, civil_add
from chronologia.extract.constraints.values import DAY_BREAK, DaySet, Fact, Kind
from chronologia.extract.constraints.words import Words, touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import _week_span, scoped_ordinal_n
from chronologia.extract.vetoes import (_SUBDAY_OFFSET_UNITS,
                                         _exclusion_governing_veto)

#: units of a count that reaches a calendar week
_WEEK_COUNT_UNITS = frozenset({"week", "fortnight"})


def on_date(start: AstroDate, shift: int = 0) -> DateSpan:
    """The whole civil day of ``start``, moved by ``shift`` days."""
    day = civil_add(AstroDate(start.year, start.month, start.day), days=shift)
    return DateSpan(day, civil_add(day, days=1))


def day_set(match: Match, resolution: Resolution, spec: LangSpec,
             anchor: datetime) -> DaySet:
    slots, start = match.slots, resolution.value.start
    if (match.construction == "relative_offset"
            and _unit(match, spec) not in {None, *_SUBDAY_OFFSET_UNITS}):
        return DaySet(_counted_days(match, on_date(start), spec))
    if (match.construction == "named_day" and anchor.hour < DAY_BREAK
            and spec.named_days[slots["DAY_WORD"].text] == 1
            and resolution.value == on_date(start)):    # not "an hour before tomorrow at 9"
        return DaySet((resolution.value, on_date(start, -1)))
    repeating = _repeating_day(match, start)
    # a pass after the resolver can have moved the span: "the week of june 15",
    # "since march".  The resolver itself gives no day that is over
    if repeating and resolution.value.end > AstroDate.from_datetime(anchor.replace(tzinfo=None)) \
            and resolution.value in islice(repeating.candidates(anchor), 2):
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


def names_year(fact: Fact) -> bool:
    """Whether the days are longer than any month."""
    return fact.resolution.value.end - fact.resolution.value.start > timedelta(days=31)


def is_instant(match: Match, spec: LangSpec) -> bool:
    """Whether a count of hours or minutes reaches a time and no day: "in two hours"."""
    return (match.construction == "relative_offset"
            and _unit(match, spec) in _SUBDAY_OFFSET_UNITS)


def counts_days(match: Match, spec: LangSpec) -> bool:
    """Whether a count of days reaches one day: "in two days", not "in two weeks"."""
    return match.construction == "relative_offset" and _unit(match, spec) == "day"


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


def weekday_facts(fact: Fact, resolved: Sequence[Tuple[Match, Resolution]],
                   spec: LangSpec, tokens: Sequence[Token]) -> List[Fact]:
    """The weekday ``fact`` with the ordinal in front of it that no match reads:
    "second monday in may".  Beside a period that is no month ("first monday in
    summer") the ordinal cannot be read, and there is no weekday: another monday
    would be wrong.  "last monday" and "second monday" alone stay as they are."""
    weekday = fact.match.slots.get("WEEKDAYFULL") or fact.match.slots["WEEKDAY"]
    word = tokens[weekday.index - 1]
    if any(other is not fact.match and word.index in range(*other.span)
           for other, _ in resolved):
        return [fact]       # fr "du mois dernier vendredi"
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


def is_of_unread_noun(day: Match, resolved: Sequence[Tuple[Match, Resolution]],
                      tokens: Sequence[Token], words: Words) -> bool:
    """Whether "of" and a misspelt month stand behind a day number: pt "dia cinco | de
    septimbro", and not "dia doze | do meu calendário"."""
    end = day.span[1]
    read = {at for match, _ in resolved for at in range(*match.span)}
    return end + 1 < len(tokens) and tokens[end].text in words.of and not any(
        token.break_before for token in tokens[end:end + 2]) \
        and end + 1 not in read \
        and tokens[end + 1].text not in words.glue | words.spec.months.keys() \
        and bool(get_close_matches(
            # not a name: "do dia 20 | da Maria" (março), es "de Julia"
            tokens[end + 1].text, words.spec.months, 1, 0.82))


def day_numbers(facts: Sequence[Fact], resolved: Sequence[Tuple[Match, Resolution]],
                spec: LangSpec, tokens: Sequence[Token],
                anchor: datetime, text: str) -> List[Fact]:
    """The day of the month that no match reads, where only function words part it from a
    clock or a month: "the 24th at 23:00", de "am 24. um 23 Uhr", "january the third".
    An unread word behind the number is the thing that it counts: "5. Stock".
    """
    words = words_of(spec)
    # fr "le 5 à 7" and it "il 3 a 2" are no clocks on a day
    clocks = [fact.match.span for fact in facts if fact.kind is Kind.CLOCK
              and not (fact.match.slots.keys() == {"HOUR"} and len(fact.resolution.consumed) == 2
                       and tokens[fact.match.span[0]].text
                       in words.ends - spec.hour_leads)]
    beside = clocks + [fact.match.span for fact in facts if fact.kind is Kind.DAY
                       and fact.days == DaySet(month=fact.days.month)]
    # with the ordinal of "second monday", which its fact holds and its match does not
    matches = [match for match, _ in resolved] + [fact.match for fact in facts]
    read = {at for match in matches for at in range(*match.span)}
    numbers = [at for at, token in enumerate(tokens) if token.is_number
               and at not in read and token.value in range(1, 32)
               and "/" not in token.raw
               # "the 31st of february" is no day
               and not any(token.value > mdays[spec.months[after.text]]
                           for after in tokens[at + 1:at + 3] if after.text in spec.months)
               ] if beside else []
    if not numbers:
        return []
    found = []
    for at in numbers:
        number, end = tokens[at], at + 1
        if number.trailing_hyphen and end < len(tokens) and not tokens[end].is_number:
            end += 1    # ru "24-го"
        start = at
        while start and start - 1 not in read and not tokens[start].break_before \
                and tokens[start - 1].text in words.day_articles:
            start -= 1
        lead = "" if not start or start - 1 in read or tokens[start].break_before \
            else tokens[start - 1].text
        # ruling 7: ru "24-го в 23:00"; "пятого в 9" can count any noun
        genitive = end - at == 2 and tokens[at + 1].text in words.day_genitives and any(
            touches((at, end), clock, tokens, words) for clock in clocks)
        neuter = lead in words.neuter_leads and _is_neuter_ordinal(number, spec, text)
        if not (genitive or neuter or _names_day(start, at, lead, tokens, facts, words, text)) \
                or end < len(tokens) and end not in read \
                and not tokens[end].break_before and tokens[end].text not in words.glue \
                or not any(touches((at, end), span, tokens, words) for span in beside):
            continue
        if lead in words.date_leads:
            start -= 1
        days = DaySet(day=int(number.value))
        if tokens[max(start - 1, 0)].text in spec.day_excluders or _exclusion_governing_veto(
                tokens, set(range(start, end)), text, spec):
            continue    # it "mai il 24 alle 9"
        # "i'm on the third at 8 pm tomorrow", fr "l'année prochaine le 24": no month
        if any(fact.days.spans and (names_year(fact) or not any(
                day for span in fact.days.spans for day in days.within(span, anchor)))
               and not any(token.break_before for token in tokens[
                   min(end, fact.match.span[1]):max(start, fact.match.span[0]) + 1])
               for fact in facts if fact.kind is Kind.DAY):
            continue
        coming = next((day for day in days.candidates(anchor)
                       if day.end > AstroDate.from_datetime(anchor.replace(tzinfo=None))))
        found.append(Fact(Kind.DAY, Match("month_day_ref", (start, end), {"DAY": number}),
                          Resolution(coming, tuple(token.index for token in tokens[start:end])),
                          days=days))
    return found


def _is_neuter_ordinal(number: Token, spec: LangSpec, text: str) -> bool:
    """Whether the words of ``number`` are the accusative neuter of its ordinal: ru
    "пятое", not "пятом" or "пятый"."""
    said = text[number.char_start:number.char_end].lower()
    return number.ordinal and said == spell(
        int(number.value), spec.lang, form=SpokenForm.ORDINAL, gender="neuter",
        case="accusative", first=True)[0].text


def _names_day(start: int, at: int, lead: str, tokens: Sequence[Token],
               facts: Sequence[Fact], words: Words, text: str) -> bool:
    """Whether the number at ``at``, with its articles from ``start``, can only be a day.

    A word that leads a date says so ("on the third", "for the third"), and so does the
    weekday or the month in front of it.  Else an ordinal can count anything: "the first at 8
    am".  One in digits is still a day where it opens its clause: "the 5th at 9 am", not de
    "in der 3. um 9 Uhr" or the number of a list, "1. Um 9 Uhr Zahnarzt".
    """
    number, opens = tokens[at], not start or tokens[start].break_before
    # the token of a word is as long as the word
    in_digits = number.ordinal and number.char_end - number.char_start == len(number.raw)
    # a date with an article has a cardinal, but fr "le 1er": "le 5e", it "il primo" count
    if number.ordinal and not (in_digits and number.value == 1) \
            and at and tokens[at - 1].text in words.spec.connectors.get("day_article", ()):
        return False
    # es "sube a 22", "9:30 a 11": "a" is a date lead, and "to" as well
    leads = words.date_leads - words.ends
    if lead in leads or any(token.text in leads for token in tokens[start:at]):
        return True
    if not (number.ordinal or number.day_ordinal or number.trailing_hyphen):
        return False
    if lead in words.of and any(fact.match.span[1] == start - 1 for fact in facts
                                if fact.kind is Kind.PART):
        return True     # "the night of the 24th"
    if lead in words.planned_for or not opens and any(
            fact.match.span[1] == start and (
                fact.is_weekday() or fact.days == DaySet(month=fact.days.month))
            for fact in facts if fact.kind is Kind.DAY):
        return True
    is_listed = start == at and "." in text[number.char_start:number.char_end + 1] and (
        not start or tokens[start].sentence_break_before
        or "\n" in text[tokens[start - 1].char_end:number.char_start])
    return in_digits and not lead and not is_listed
