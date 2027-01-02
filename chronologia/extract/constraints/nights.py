"""The clock from 21:00 beside a night that starts after midnight: de "Nacht" (ruling 36)."""
from __future__ import annotations

from typing import Optional, Sequence, Tuple

from chronologia.extract.constraints.gaps import Event, names_period
from chronologia.extract.constraints.solve import SMALL_HOURS_END
from chronologia.extract.constraints.values import Fact, Kind
from chronologia.extract.constraints.words import Words, is_repeated
from chronologia.extract.model import Match, Token

#: from this hour a clock is in the evening and not in de "Nacht"
_LATE = 21
#: a feast, whose night is the one before it: fr "la nuit de Noël"
_FEASTS = frozenset({"holiday_ref", "new_year_ref"})


def late_night(event: Event) -> Optional[Tuple[Match, Match]]:
    """The clock and the night of de "in der Nacht um 23 Uhr", where the band of the night
    starts after midnight and its words name no day of their own.  An evening beside them
    holds the clock: "am Freitagabend in der Nacht um 23 Uhr"."""
    dated = [fact.match for fact in event if fact.kind is Kind.DAY]
    if sum(fact.kind is Kind.PART for fact in event) > 1:
        return None
    return next(((clock.match, night.match) for night in event for clock in event
                 if clock.kind is Kind.CLOCK and clock.times[0].hour >= _LATE
                 and night.kind is Kind.PART and night.part.yields_to
                 and night.part.answer.start.hour < SMALL_HOURS_END
                 and night.match not in dated), None)


def holds_clock(clock: Match, night: Match, near: Sequence[Fact],
                tokens: Sequence[Token], words: Words) -> bool:
    """Whether a late clock surely belongs to the ``night``: of one day beside it, as in
    "Freitag Nacht" and "in der Nacht am Freitag", or a night with no other name, in a text
    with no unread number and no unread word for a day or longer."""
    # de "jede Nacht um 23 Uhr bis Dezember" is not in december
    days = {} if is_repeated(night, tokens, words.spec) else {
        fact.match.span: fact for fact in near if fact.match not in (clock, night)}
    if len(days) > 1 or not days and not _is_plain_night(clock, night, tokens, words):
        return False
    for (first, end), day in days.items():
        behind = first > night.span[0]
        start, stop = (night.span[1], first) if behind else (end, night.span[0])
        links = words.of | words.articles | words.day_articles if behind else words.glue
        if (day.kind is not Kind.DAY or names_period((day,))
                # ar "ليلة الجمعة" is the night before friday
                or behind and (start == stop and day.match.construction != "named_day"
                               or day.match.construction in _FEASTS)
                or any(token.text not in links for token in tokens[start:stop])
                or any(token.break_before for token in tokens[start:stop + 1])):
            return False
        if start == stop and not behind:
            return True
    weekdays = tuple(words.spec.weekday_full)
    read = {at for fact in near for at in range(*fact.match.span)}
    return not any(
        token.is_number or not words.spec.day_or_longer.isdisjoint(token.text.split())
        or token.text.startswith(weekdays)      # sv "på lördagar på natten"
        for at, token in enumerate(tokens) if at not in read
        # the article "einen", which the tokens write as 1
        and not (token.value == 1 and not token.ordinal
                 and token.char_end - token.char_start > 1))


def _is_plain_night(clock: Match, night: Match, tokens: Sequence[Token],
                    words: Words) -> bool:
    """Whether the night has no other name: "in der Nacht um 23 Uhr", not "in der
    vorletzten Nacht" or "in der Nacht vor der Hochzeit".  The locale must list its
    words for a day or longer."""
    behind = all(token.text in words.glue | words.operators | words.source
                 for token in tokens[night.span[1]:clock.span[0]])
    if is_repeated(night, tokens, words.spec):
        return behind
    at = night.slots["DAYPART"].index
    lead = at - 1
    if lead > 0 and tokens[lead].text in words.day_articles:
        lead -= 1
    opens = (at in (0, clock.span[1]) or tokens[at].break_before
             or not words.of.isdisjoint((tokens[at - 1].text, tokens[lead].text))
             or tokens[lead].text in words.on | words.date_leads - words.day_articles)
    return bool(words.spec.day_or_longer) and opens and behind
