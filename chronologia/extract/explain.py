"""``explain(text, lang, anchor)`` -- the pipeline's debug window.

Replays tokenizer -> normaliser -> matcher -> resolver and reports, in
one immutable trace: the tokens seen, every candidate construction, which
matches were selected (with their resolved value), and *why* each losing
candidate lost -- longer rival span or higher-precedence rival on an
overlapping span.  This is the antidote to "engine regexes become
undebuggable": constructions are named slots, and the trace shows the
contest.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple

from chronologia.langtag import resolve_tag
from chronologia.extract.compiler import ConstructionCompiler
from chronologia.extract.constraints.read import read_event
from chronologia.extract.constraints.values import LeftOut
from chronologia.extract.matcher import MatchCandidate, ConstructionMatcher
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.pipeline import prematch_tokens, require_text
from chronologia.extract.resolver import Resolver

# module-level compiler so repeated explain() calls reuse the cache
_COMPILER = ConstructionCompiler()


@dataclass(frozen=True)
class LostMatch:
    match: Match
    reason: str


@dataclass(frozen=True)
class WonMatch:
    match: Match
    resolution: Optional[Resolution]


@dataclass(frozen=True)
class ExplainTrace:
    text: str
    tokens: Tuple[Token, ...]
    winners: Tuple[WonMatch, ...]
    losers: Tuple[LostMatch, ...]
    #: the winners that the time of the text does not use, each with its reason
    left_out: Tuple[LeftOut, ...] = ()

    def report(self) -> str:
        lines = [f"text: {self.text!r}",
                 "tokens: " + " ".join(t.text for t in self.tokens)]
        for w in self.winners:
            binding = {k: v.text for k, v in w.match.slots.items()}
            if w.match.calendar:
                binding["calendar"] = w.match.calendar
            val = w.resolution.value if w.resolution else "unresolved"
            why = "".join(f" reason={r.value}"
                          for r in sorted(w.match.reasons))
            lines.append(f"  MATCH {w.match.construction} "
                         f"span={w.match.span} slots={binding}{why} -> {val}")
        for lost in self.losers:
            lines.append(f"  lost  {lost.match.construction} "
                         f"span={lost.match.span}: {lost.reason}")
        for left in self.left_out:
            lines.append(f"  left out  {left.match.construction} "
                         f"span={left.match.span}: {left.reason}")
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.report()


_VETOED = "vetoed: its context makes it the wrong reading"


def _reason(cand: MatchCandidate, winners) -> str:
    span = range(*cand.match.span)
    for w in winners:
        if any(i in range(*w.match.span) for i in span):
            if w.match.length > cand.match.length:
                return (f"overlaps {w.match.construction} span={w.match.span} "
                        f"which is longer")
            return (f"overlaps {w.match.construction} span={w.match.span} "
                    f"of higher precedence")
    return "not selected"


def explain(text: str, lang: str, anchor: datetime) -> ExplainTrace:
    """Trace of the parse that ``extract_timespan`` makes of ``text``.

    ``lang`` is a language tag; one without locale data raises
    :class:`NotImplementedError`.  ``text`` must be a ``str``; anything else
    raises :class:`TypeError`.  An ``anchor`` with a time zone counts as its
    wall clock.
    """
    # imported here because timespan imports this module
    from chronologia.extract.timespan import _timespan_engine
    require_text(text, "explain")
    return trace(text, _timespan_engine(resolve_tag(lang)).spec, anchor)


def trace(text: str, spec: LangSpec, anchor: datetime) -> ExplainTrace:
    """The trace of ``text`` in the language of a loaded ``spec``."""
    anchor = anchor.replace(tzinfo=None)
    compiled = _COMPILER.compile(spec)
    # the identical pre-match pipeline extract_timespan runs (normalise +
    # language hook + multiword merge), so the trace reflects the real parse
    tokens = prematch_tokens(text, spec)
    matcher = ConstructionMatcher(compiled)
    # imported here because timespan imports this module
    from chronologia.extract.timespan import _with_reasons
    from chronologia.extract.vetoes import _candidate_veto
    candidates = [MatchCandidate(_with_reasons(tokens, c.match, spec),
                                 c.precedence)
                  for c in matcher._candidates(tokens)]
    # the same pre-selection veto extract_timespan applies, so a reading its
    # context rules out (a bare Scandinavian "jul" as the month) never wins
    # the trace while it loses the real parse.
    vetoed = {id(c) for c in candidates
              if _candidate_veto(tokens, c.match, spec)}
    selected = matcher._select([c for c in candidates
                                if id(c) not in vetoed])
    resolver = Resolver(spec)
    winners = tuple(WonMatch(c.match, _safe_resolve(resolver, c.match, anchor))
                    for c in selected)
    chosen = {id(c) for c in selected}
    losers = tuple(LostMatch(c.match, _VETOED if id(c) in vetoed
                             else _reason(c, selected))
                   for c in candidates if id(c) not in chosen)
    resolved = [(won.match, won.resolution) for won in winners if won.resolution]
    reading = read_event(resolved, spec, tokens, anchor, text)
    return ExplainTrace(text, tokens, winners, losers, reading.left_out if reading else ())


def _safe_resolve(resolver, match, anchor):
    try:
        return resolver.resolve(match, anchor)
    except NotImplementedError:
        return None
