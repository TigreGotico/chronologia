"""The composer of the readers, made of the constraint core and the parts of the old
composer that it still needs."""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from chronologia.extract.constraints.compose import compose
from chronologia.extract.constraints.gaps import names_clock_range


def adapter(old: Callable, fold_year_holiday: Callable,
            fold_apposed_weekday: Callable) -> Callable:
    """A function with the signature of the composer ``old``.

    ``old`` reads a range of hours and each part of a range.  The two passes make one
    date of two matches: "this year at christmas" and "tomorrow, sunday"."""

    def core(resolved, engine, tokens, anchor=None, text=None, endpoint=False,
             from_joins=True, no_range=False):
        spec = engine.spec
        if not no_range or names_clock_range(tokens, spec):
            return old(resolved, engine, tokens, anchor, text, endpoint, from_joins,
                       no_range)
        resolved = fold_year_holiday(resolved, engine, tokens)
        resolved, apposed = fold_apposed_weekday(resolved, spec, tokens, text)
        if resolved is None:
            return None, set(), None
        if apposed:     # "tomorrow, friday, at 9 am we leave": the day word holds the weekday
            resolved = [(replace(match, span=(match.span[0], max(apposed) + 1))
                         if match.construction == "named_day" else match, res)
                        for match, res in resolved]
        winner, joining, match = compose(resolved, spec, tokens, anchor, text)
        return winner, joining | apposed, match
    return core
