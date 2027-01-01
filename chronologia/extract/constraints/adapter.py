"""The composer of the readers: the constraint core and the parts of the old
composer that it still needs."""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from chronologia.extract.constraints.gaps import (dates_a_noun, names_clock_range,
                                                  opens_at_hour)
from chronologia.extract.constraints.read import read_event
from chronologia.extract.constraints.values import Fact, Kind
from chronologia.extract.constraints.words import words_of


def adapter(old: Callable, fold_year_holiday: Callable,
            fold_apposed_weekday: Callable, as_written: Callable[[], bool],
            is_night_of_clock: Callable,
            fold_period: Callable) -> Callable:
    """A function with the signature of the composer ``old``.

    ``old`` reads a range of hours, each part of a range, and the hours of a rule, which
    are ``as_written``: "every day from 9 to 5", and a count beside a day.  The two passes
    make one date of two matches: "this year at christmas" and "tomorrow, sunday".
    ``is_night_of_clock`` tells whether de "Nacht" takes a clock from 21:00 (ruling 36)."""

    def read_or_old(resolved, engine, tokens, anchor=None, text=None, endpoint=False,
                    from_joins=True, no_range=False):
        spec = engine.spec
        if not no_range or as_written() or names_clock_range(tokens, spec) \
                or opens_at_hour(resolved, tokens, spec) or _counts_from_a_day(resolved):
            return old(resolved, engine, tokens, anchor, text, endpoint, from_joins,
                       no_range)
        resolved = fold_year_holiday(resolved, engine, tokens)
        resolved, apposed = fold_apposed_weekday(resolved, spec, tokens, text)
        if resolved is None:
            return None, set(), None
        if len(resolved) > 2 and not _dates_a_thing(resolved, tokens, spec):
            # a weekday, its time and a period
            read, week = fold_period(resolved, spec, tokens, text)
            if not week and len(read) < len(resolved):
                # "friday evening in october" is october
                return old(resolved, engine, tokens, anchor, text, endpoint, from_joins,
                           no_range)
        if apposed:     # "tomorrow, friday, at 9 am we leave": the day word holds the weekday
            resolved = [(replace(match, span=(match.span[0], max(apposed) + 1))
                         if match.construction == "named_day" else match, res)
                        for match, res in resolved]
        winner, joining, match = read_event(resolved, spec, tokens, anchor, text, is_night_of_clock)
        return winner, joining | apposed, match
    return read_or_old


def _dates_a_thing(resolved, tokens, spec) -> bool:
    """Whether a past period stands behind a noun and a word such as "from": ru "счета за
    прошлый месяц".  Behind "of" the period stays the time: "the invoices of last december"."""
    words, read = words_of(spec), {at for match, _ in resolved for at in range(*match.span)}
    return any(dates_a_noun((Fact(Kind.DAY, match, res),), tokens, words)
               and any(at not in read and tokens[at].text not in words.glue | words.source
                       for at in range(match.span[0]))
               and words.of.isdisjoint(
                   token.text for token in tokens[max(match.span[0] - 1, 0):match.span[0] + 1])
               for match, res in resolved)


def _counts_from_a_day(resolved) -> bool:
    """Whether the text is a count beside a weekday or a day word, with no time: pt "daqui
    a uma semana, sexta-feira 30 de outubro", "today in an hour"."""
    names = {match.construction for match, _ in resolved}
    return "relative_offset" in names and not names.isdisjoint(("weekday_ref", "named_day")) \
        and names.isdisjoint(("clock_time", "daypart_ref"))
