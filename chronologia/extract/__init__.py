"""Natural-language date extraction: text -> :class:`~chronologia.DateSpan`.

The declarative construction engine that turns a date written the way a
human writes it ("the 15th of Ramadan 1446", "next winter", "66 million
years ago") into the *referential width* of the phrase -- a half-open
:class:`~chronologia.astrodate.DateSpan`, not a single collapsed instant.

The public edge is :func:`extract_timespan`; :func:`explain` opens a debug
window over the same pipeline.  Every language is data only -- a
``chronologia/locale/<code>/`` directory of ``.voc`` vocabulary files plus
one ``lang.json`` stanza; the engine core (tokenizer, normaliser,
compiler, matcher, resolver, loader) is shared and language-agnostic.

This package ``__init__`` is a thin facade: the single-span implementation
(``extract_timespan`` / ``extract_candidates``, the range and open-range
families, the scale-mode policy, the vetoes, and the :class:`DateTimeEngine`
facade with its lazy engine cache) lives in :mod:`chronologia.extract.timespan`,
and the n-series edges (durations, multi-mention, recurrence) in
:mod:`chronologia.extract.nseries`; both are re-exported here so
``chronologia.extract`` stays the single public edge.
"""
from __future__ import annotations

from chronologia.extract.explain import ExplainTrace, explain
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.model import Reason
from chronologia.extract.timespan import (
    Candidate, DateSpanResult, DateTimeEngine,
    extract_candidates, extract_timespan)

# N-series edges (durations, multi-mention, recurrence) live in their own
# module; imported here so ``chronologia.extract`` is the single public edge.
from chronologia.extract.nseries import (
    DurationMention, DurationResult, RecurrenceResult, TimeMention,
    extract_duration, extract_durations,
    extract_recurrence, extract_timespans)

__all__ = [
    "DateTimeEngine", "load_lang_spec", "ExplainTrace", "explain",
    "extract_timespan", "extract_candidates", "Candidate",
    "extract_duration", "extract_timespans", "extract_recurrence",
    "TimeMention", "DateSpanResult", "DurationResult",
    "DurationMention", "extract_durations",
    "RecurrenceResult", "Reason",
]
