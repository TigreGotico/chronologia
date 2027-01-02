"""The orders of a locale in one table, sorted by precedence."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

from chronologia.extract.model import LangSpec, SlotElement, SlotOrder

# Which construction wins when two matches have the same length: the lower rank.  A
# longer match wins before any rank counts (``ConstructionMatcher._select``).
PRECEDENCE: Dict[str, int] = {
    "era_date": 0,
    "named_period": 0,
    "deep_time": 0,
    "era_bc": 1,
    "era_ad": 1,
    "era_bp": 1,
    # "the 3rd century bc", before ``scoped_ordinal``, which leaves the era
    "scoped_bc": 1,
    "scoped_ad": 1,
    # "the 300s bc".  The year word of "los años 80 a. C." also opens an ``era_bc``.
    "decade_bc": 0,
    "regnal_date": 1,
    "roman_date": 1,
    "era_auc": 1,
    "era_saka": 1,
    "era_byzantine": 1,
    "era_holocene": 1,
    "era_anno_mundi": 1,
    "era_french_republican": 1,
    "era_buddhist": 1,
    "era_buddhist_be": 1,
    "era_hijri": 1,
    "era_solar_hijri": 1,
    "roman_eve": 1,
    "olympiad_ref": 1,
    "archon_ref": 1,
    "roman_classical": 1,
    # Behind the other calendars: "ramadan 1446" is a month of the Hijri year, and
    # ``holiday_ref`` would read a year 1446 of ours.
    "holiday_ref": 6,
    # "new year" is no surface of ``holiday_ref``: one token would hide
    # ``hebrew_new_year``
    "new_year_ref": 6,
    # "1500 hours" is no 1500th hour
    "military_time": 1,
    "scoped_ordinal": 2,
    "weekend_of_month": 2,
    "month_fuzzy": 2,
    "season_fuzzy": 2,
    "half_period": 2,
    "quarter_of_month": 2,
    "month_day_ref": 2,
    # "Q3 2026", "week 32", before a bare year
    "quarter_ref": 2,
    "iso_week_ref": 2,
    "fuzzy_period": 2,
    # "the 1990s", before a bare year
    "decade_ref": 2,
    "solar_event": 2,
    "season_ref": 3,
    "iso_date": 4,
    "iso_week_date": 4,
    "numeric_date": 4,
    "numeric_day_month": 4,
    "spoken_numeric_date": 4,
    "hebrew_new_year": 1,
    "reckoned_date": 5,
    "nongregorian_date": 5,
    "calendar_date": 6,
    "subdivision_time": 6,
    "year_ref": 6,
    "clock_time": 7,
    "clock_this_daypart": 7,
    "weekday_ref": 8,
    "weekday_of_week": 8,
    "cycle_ref": 8,
    "rel_period": 8,
    "rel_span": 7,
    "rel_span_quarter": 7,
    "rel_span_weekend": 7,
    "daypart_ref": 8,
    "weekend_ref": 8,
    "named_day_after": 8,
    "named_day_before": 8,
    "weekday_offset": 8,
    "named_day_span_idiom": 8,
    "named_day_offset_from": 8,
    "day_week_idiom": 8,
    "sametime_shift": 8,
    "before_last": 8,
    "after_next": 8,
    "weekday_ago": 8,
    "unit_ago_weekday": 8,
    "holiday_eve": 5,
    "relative_offset": 9,
    "named_day": 10,
}

# constructions with a name and no resolver
UNIMPLEMENTED = frozenset({"era_date"})


def parse_order(construction: str, raw: str) -> SlotOrder:
    """Parse an order string (``"MONTH DAY? YEAR?"``) into a SlotOrder."""
    elements = []
    for tok in raw.split():
        optional = tok.endswith("?")
        name = tok[:-1] if optional else tok
        elements.append(SlotElement(name=name, optional=optional,
                                    is_slot=name.isupper()))
    return SlotOrder(construction=construction,
                     elements=tuple(elements), raw=raw)


@dataclass(frozen=True)
class CompiledSpec:
    """A language's matcher table: precedence-sorted construction orders."""
    spec: LangSpec
    # (precedence, construction, order) sorted by precedence
    table: Tuple[Tuple[int, str, SlotOrder], ...]


class ConstructionCompiler:
    """Keeps one :class:`CompiledSpec` for each language."""

    def __init__(self):
        # with the spec that it comes from: a caller can load another one for the
        # same language
        self._cache: Dict[str, Tuple[LangSpec, CompiledSpec]] = {}

    def compile(self, spec: LangSpec) -> CompiledSpec:
        cached = self._cache.get(spec.lang)
        if cached is not None and cached[0] is spec:
            return cached[1]
        entries = [(PRECEDENCE.get(name, 99), name, order)
                   for name, orders in spec.orders.items()
                   for order in orders]
        entries.sort(key=lambda e: e[0])
        compiled = CompiledSpec(spec=spec, table=tuple(entries))
        self._cache[spec.lang] = (spec, compiled)
        return compiled
