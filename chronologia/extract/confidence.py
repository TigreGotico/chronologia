"""How sure a reading is: a number in ``(0, 1]``, and no probability.

``confidence = coverage * spec^0.40 * homograph^0.30 * fold^0.15 * basis^0.15
* doubt * reasons * anchoring * stranded * branch prior``

Each factor is 1.0 where nothing speaks against the reading, so one bad factor
pulls the whole score down, and a higher factor never lowers it.

* coverage: the part that the reading takes of the words that any reading wants
  (:func:`temporal_extent`).  Other words of the sentence do not count.
* spec: how special the construction is, from its rank in ``PRECEDENCE``.
* homograph: a short weekday that is also a common word ("mar", "so", "zo").
* fold: digits, before a number word, before a name of several words.
* basis: how exact the calendar of the date is.
* doubt: a bare hour that can count the next noun ("at 5 people").
* reasons: a second meaning of the words (:data:`REASON_CONFIDENCE`).
* anchoring, stranded: :func:`anchoring_factor` and :func:`stranded_factor`.
* branch prior: how often the construction is right on the date benchmarks
  (``chronologia/data/branch_priors.json``).

The four exponents add up to 1 and are a choice, fitted to no data: a construction
that is too general costs more than a word with two meanings, and that costs more
than the spelling or the calendar.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import (Callable, Iterable, Iterator, List, Mapping, Optional,
                    Sequence)

from chronologia.astrodate import (BASIS_EXACT, BASIS_PREDICTED,
                                    BASIS_RECONSTRUCTED, BASIS_TABULATED)
from chronologia.extract.compiler import PRECEDENCE
from chronologia.extract.model import (LangSpec, Match, Reason, Resolution,
                                       Token)

# The last rank that counts, and the factor that it gives.
_RANK_CEIL = 12
_SPEC_FLOOR = 0.6

_BASIS_FACTOR = {
    BASIS_EXACT: 1.0,
    BASIS_TABULATED: 0.9,
    BASIS_RECONSTRUCTED: 0.8,
    BASIS_PREDICTED: 0.7,
}

_FOLD_SPELLED = 0.9
_FOLD_MULTIWORD = 0.85

_HOMOGRAPH_PENALTY = 0.6

# Low enough for the date of "tomorrow at 5 people" to win over its clock.
_DOUBT_FACTOR = 0.5

# A reading with several reasons takes the lowest factor.
REASON_CONFIDENCE = {
    Reason.LOCATION_NAME: 0.3,
    Reason.HOLIDAY_NAME: 0.4,
    Reason.PROPER_NAME: 0.3,
    Reason.ARTICLE: 0.3,
    Reason.HOMOGRAPH: 0.4,
    Reason.HABITUAL: 0.4,
    Reason.CONCESSIVE: 0.3,
    Reason.SCENE_FRAME: 0.3,
    Reason.COUNTED_NOUN: 0.4,
}

# It puts a lone month or season under the 0.75 that a marked one reaches.
_UNANCHORED_FACTOR = 0.75
# The connectors that stand beside a time.  "of" also joins two nouns: "la
# surface de Mars".
_ANCHOR_CONNECTORS = ("at", "on", "in", "during", "from", "since", "until",
                      "before", "after", "between", "to", "every",
                      "holiday_cue", "month_marker", "rel_preposed",
                      "thisdeixis", "alarm_at")
_STRANDED_FACTOR = 0.6
_STRANDED_WINDOW = 5

with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "data",
                       "branch_priors.json"), encoding="utf-8") as _fh:
    _PRIORS = json.load(_fh)
_BRANCH_PRIOR = {c: row["factor"]
                 for c, row in _PRIORS["constructions"].items()}
# The cut-offs of the three settings, fitted on the same split as the priors.
SETTINGS = {k: _PRIORS["settings"][k] for k in ("low", "medium", "high")}

_W_SPEC = 0.40
_W_HOMOGRAPH = 0.30
_W_FOLD = 0.15
_W_BASIS = 0.15


def specificity_factor(construction: str) -> float:
    """1.0 for the most special constructions, ``_SPEC_FLOOR`` for the least."""
    rank = min(PRECEDENCE.get(construction, 99), _RANK_CEIL)
    return 1.0 - (1.0 - _SPEC_FLOOR) * (rank / _RANK_CEIL)


def branch_prior(construction: str) -> float:
    """The measured accuracy of ``construction``, scaled so the most accurate
    construction gives 1.0.  A construction with no fit rows gives 1.0."""
    return _BRANCH_PRIOR.get(construction, 1.0)


def homograph_surfaces(spec: LangSpec) -> frozenset:
    """The short weekdays, which the loader keeps out of ``weekday_full``."""
    return frozenset(spec.weekdays) - frozenset(spec.weekday_full)


def anchoring_factor(match: Match, tokens: Sequence[Token],
                     spec: LangSpec) -> float:
    """``_UNANCHORED_FACTOR`` for a month, a season or a clock landmark alone in a
    text, with no marker of a time beside it: "o verão estava quente", "la surface
    de Mars", da "en lækker middag".

    Articles do not count as words.  The marker stands in the match, before it or
    behind it (hi "जुलाई में"), and a word that is also "of" (hi "की") is none.  A
    weekday, a day word and a day part need no marker: "lundi je pars"."""
    start, end = match.span
    if not tokens or end - start == len(tokens):
        return 1.0
    articles = (spec.connectors.get("article", frozenset())
                | spec.connectors.get("article_singular", frozenset()))
    words = [t.text for t in tokens[start:end] if t.text not in articles]
    if len(words) != 1:
        return 1.0
    word = words[0]
    if not (word in spec.months or word in spec.seasons
            or word in spec.clock_landmarks):
        return 1.0
    markers = {w for k in _ANCHOR_CONNECTORS
               for w in spec.connectors.get(k, ())}
    markers -= spec.connectors.get("of", frozenset())
    if any(t.text in markers for t in tokens[max(start - 1, 0):end + 1]):
        return 1.0
    return _UNANCHORED_FACTOR


def stranded_factor(match: Match, tokens: Sequence[Token],
                    spec: LangSpec) -> float:
    """``_STRANDED_FACTOR`` when the phrase goes on behind the match to a unit that
    the reading leaves: fr "cet après-midi de une heure à cinq heures".

    Numbers, connectors and markers go on with the phrase; a break or another word
    ends it ("christmas at home that year").  The hour word behind a clock ("à 19
    heures") is its own."""
    end = match.span[1]
    if (match.construction.startswith("clock_") and 0 < end < len(tokens)
            and tokens[end - 1].is_number):
        clock_units = (spec.connectors.get("oclock", frozenset())
                       | spec.connectors.get("hours", frozenset()))
        if tokens[end].text in clock_units:
            return 1.0
    for tok in tokens[end:end + _STRANDED_WINDOW]:
        if tok.break_before:
            break
        if tok.text in spec.units:
            return _STRANDED_FACTOR
        if not (tok.is_number or tok.text in spec.rel_markers
                or any(tok.text in v for v in spec.connectors.values())):
            break
    return 1.0


def _homograph_factor(slots: Mapping[str, Token], risky: frozenset) -> float:
    if any(tok.text in risky for tok in slots.values()):
        return _HOMOGRAPH_PENALTY
    return 1.0


def _fold_factor(tokens: Iterable[Token]) -> float:
    factor = 1.0
    for tok in tokens:
        if " " in tok.text:
            factor = min(factor, _FOLD_MULTIWORD)
        elif tok.is_number and tok.raw and not any(
                c.isdigit() for c in tok.raw):
            factor = min(factor, _FOLD_SPELLED)
    return factor


def temporal_extent(matches: Sequence[Match]) -> List[int]:
    """For each match the width of its region: the run of words that the matches
    take with no gap.  "at 3pm" in "tomorrow at 3pm" has a region of three words,
    and "tomorrow" in a long sentence one of its own."""
    regions: List[List[int]] = []
    for start, end in sorted(m.span for m in matches):
        if regions and start <= regions[-1][1]:
            regions[-1][1] = max(regions[-1][1], end)
        else:
            regions.append([start, end])
    return [next(end - start for start, end in regions
                 if start <= match.span[0] < end) for match in matches]


def confidence(match: Match, resolution: Resolution, extent: int,
               spec: LangSpec, tokens: Sequence[Token] = ()) -> float:
    """The score of a reading; the module docstring has the formula.  ``extent`` is
    its width from :func:`temporal_extent`, and ``tokens`` the text that it
    indexes."""
    total = extent or 1
    coverage = min(max(match.length / total, 1e-6), 1.0)
    spec_f = specificity_factor(match.construction)
    homo_f = _homograph_factor(match.slots, homograph_surfaces(spec))
    fold_f = _fold_factor(match.slots.values())
    basis_f = _BASIS_FACTOR.get(resolution.value.basis, _BASIS_FACTOR[BASIS_PREDICTED])
    quality = (spec_f ** _W_SPEC * homo_f ** _W_HOMOGRAPH
               * fold_f ** _W_FOLD * basis_f ** _W_BASIS)
    doubt = _DOUBT_FACTOR if match.doubt else 1.0
    doubt *= min((REASON_CONFIDENCE[r] for r in match.reasons), default=1.0)
    shape = (anchoring_factor(match, tokens, spec)
             * stranded_factor(match, tokens, spec))
    return round(coverage * quality * doubt * shape
                 * branch_prior(match.construction), 4)


@dataclass(frozen=True)
class ScoredCandidate:
    """A match with its resolution and its confidence.

    The score ranks the candidates.  The parse itself takes the longest match
    (``ConstructionMatcher._select``), also where no date comes of it."""

    match: Match
    resolution: Resolution
    confidence: float


def score_candidates(matches: Iterable[Match],
                     resolve: Callable[[Match], Optional[Resolution]],
                     spec: LangSpec,
                     tokens: Sequence[Token] = ()) -> Iterator[ScoredCandidate]:
    """The matches that resolve, with their scores.  ``resolve`` holds the
    anchor."""
    matches = list(matches)
    for match, extent in zip(matches, temporal_extent(matches)):
        resolution = resolve(match)
        if resolution is not None:
            yield ScoredCandidate(
                match, resolution,
                confidence(match, resolution, extent, spec, tokens))
