"""What stands between two facts, and what the words of one event name."""
from __future__ import annotations

from datetime import timedelta
from typing import Sequence, Tuple

from chronologia.extract.constraints.values import Fact, Kind
from chronologia.extract.constraints.words import Words
from chronologia.extract.model import LangSpec, Token

Event = Tuple[Fact, ...]

#: the longest span that names one day
_ONE_DAY = timedelta(hours=36)


def has(event: Event, kind: Kind) -> bool:
    return any(fact.kind is kind for fact in event)


def sentence_ends(last: Fact, first: Fact, tokens, text: str) -> bool:
    end = last.match.span[1]
    ends = [at for at in range(end, first.match.span[0] + 1)
            if tokens[at].sentence_break_before]
    # de "am Freitag dem 13. um 9": the stop is of the ordinal, and its token holds it
    if ends[:1] == [end] and last.kind is Kind.DAY and tokens[end - 1].ordinal \
            and not text[tokens[end - 1].char_end:tokens[end].char_start].strip():
        ends = ends[1:]
    return bool(ends)


def labels(event: Event, part: Event, tokens, words: Words) -> bool:
    """A weekday beside a written date, or behind a day word (ruling 15a), names
    the same day; a comma or a part of the day may stand between: "friday, july 13",
    "friday evening, july 13"."""
    days = [[fact for fact in side if fact.kind is Kind.DAY] for side in (event, part)]
    if [len(found) for found in days] != [1, 1]:
        return False
    (last,), (first,) = days
    names = last.match.construction, first.match.construction
    between = range(last.match.span[1], first.match.span[0])
    parts = {at for fact in (*event, *part) if fact.kind is Kind.PART
             for at in range(*fact.match.span)}
    return (names[0] == "weekday_ref" and first.is_written_date()
            or names[1] == "weekday_ref" and (
                last.is_written_date() or names[0] == "named_day")) \
        and all(at in parts or tokens[at].text in words.glue for at in between)


def names_past(fact: Fact, words: Words) -> bool:
    return any(token.text in words.past for token in fact.match.slots.values())


def dates_a_noun(last: Fact, tokens, words: Words) -> bool:
    """Whether a past period says which thing is meant, and no time: "send the
    invoices of last month on friday"; not "last week on friday"."""
    start = last.match.span[0]
    if not names_past(last, words) or not names_period((last,)):
        return False
    phrase = [token.text for token in tokens[:start + 1]]
    while phrase and phrase[-1] not in words.of:
        if len(phrase) <= start and phrase[-1] not in words.glue:
            return False
        phrase.pop()
    return len(phrase) > 1 and phrase[-2] not in words.glue


def is_frame(event: Event, tokens, words: Words) -> bool:
    """Whether the clause up to the end of ``event`` holds a day or a part of the
    day and nothing else: "on friday, we meet at 8" is one clause."""
    if has(event, Kind.CLOCK):
        return False
    named = {at for fact in event for at in range(*fact.match.span)}
    for at in reversed(range(event[-1].match.span[1])):
        if at not in named and tokens[at].text not in words.glue:
            return False
        if tokens[at].break_before and at <= event[0].match.span[0]:
            return True
    return True


def names_period(event: Event) -> bool:
    """Whether the days of ``event`` are a week, a month or a season, so that no
    one day holds the clock."""
    spans = [fact.resolution.value for fact in event if fact.kind is Kind.DAY]
    return bool(spans) and all(span.end - span.start > _ONE_DAY for span in spans)


def names_clock_range(tokens: Sequence[Token], spec: LangSpec) -> bool:
    """Whether the text has a range of hours: "from 7:30 to 9", "between ten and
    twelve", "from noon to three"."""
    def surfaces(*keys):
        return {word for key in keys for word in spec.connectors.get(key, ())}

    def hour_behind(at):
        """An hour or a noon word, with at most one function word in front."""
        return any(token.is_number or token.text in spec.noon_meridiems
                   for token in tokens[at + 1:at + 3])

    ends = surfaces("to", "until")
    for lead, closing in (("from", ends), ("between", ends | surfaces("and"))):
        opening = surfaces(lead)
        for at, token in enumerate(tokens):
            if token.text in opening and hour_behind(at) and any(
                    tokens[to].text in closing and hour_behind(to)
                    for to in range(at + 2, min(at + 9, len(tokens)))):
                return True
    return False
