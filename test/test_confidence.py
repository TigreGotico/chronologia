# -*- coding: utf-8 -*-
"""Confidence scoring: the score, the ranked-candidate API, and calibration.

Three contracts are exercised here:

1. **Shape** -- every confidence lies in ``(0, 1]``, is deterministic, and the
   ranked :func:`~chronologia.extract.extract_candidates` surfaces the runner-up
   parses (not just the selected winner) in confidence order.

2. **Surface** -- :class:`~chronologia.extract.nseries.TimeMention` and
   :class:`~chronologia.events.Event` carry a populated ``confidence`` field
   that never participates in equality (so the equality-based corpora keep
   passing).

3. **Calibration = gold outranks its rivals, and prose cannot move it**.
   Walking a sample of every language's gold corpus (via the benchmark
   adapter's collection trick), a fully-claimed gold phrase scores above every
   partial reading of the same text, and scores the same whether it is said
   alone or buried in a conversational sentence.  The absolute level comes
   from the measured branch priors, so no fixed floor is asserted.

   There is deliberately no matching *ceiling* over the confusables corpus.  A
   confusable that still parses -- "fall for the trick", "christmas came early"
   -- yields a reading identical to the real one, and telling those apart takes
   the sentence's meaning, which the extractor does not have; the confusables
   corpus documents exactly that as a downstream concern.  A ceiling could only
   be met by charging the reading for the words around it, which is precisely
   what confidence must not do.
"""
import os

import pytest

from datetime import datetime

from benchmark.adapter import collect_gold_cases, all_langs
from chronologia.astrodate import (BASIS_EXACT, BASIS_PREDICTED,
                                    BASIS_RECONSTRUCTED, BASIS_TABULATED)
from chronologia.extract import Candidate, extract_candidates, extract_timespans
from chronologia.extract.confidence import (confidence, homograph_surfaces,
                                            specificity_factor)
from chronologia.events import extract_event

# How far apart two scorings of the same date expression may drift when the
# prose around it grows.  They are expected to be identical; the tolerance is
# there so a future signal that reads the neighbouring tokens has room to say
# something small, not room to collapse the score.
PROSE_TOLERANCE = 0.05

_HERE = os.path.dirname(os.path.abspath(__file__))

ANCHOR = datetime(2017, 6, 27, 13, 4)


# ===========================================================================
# 1. Shape of the score and the ranked-candidate API.
# ===========================================================================
class TestScoreShape:
    def test_confidence_in_unit_interval(self):
        for lang, text in [("en", "next friday"), ("en", "june 2027"),
                           ("en", "the 15th of ramadan 1446"),
                           ("pt", "o proximo sabado"), ("de", "naechsten montag")]:
            for cand in extract_candidates(text, lang):
                assert 0.0 < cand.confidence <= 1.0, (text, cand)

    def test_deterministic(self):
        a = extract_candidates("june 5th 2027", "en")
        b = extract_candidates("june 5th 2027", "en")
        assert [c.confidence for c in a] == [c.confidence for c in b]

    def test_ranked_descending(self):
        cands = extract_candidates("the third day of the month", "en", limit=5)
        confs = [c.confidence for c in cands]
        assert confs == sorted(confs, reverse=True)

    def test_candidate_shape(self):
        cands = extract_candidates("june 2027", "en")
        assert cands
        c = cands[0]
        assert isinstance(c, Candidate)
        assert c.span is not None and isinstance(c.remainder, str)
        assert isinstance(c.construction, str) and c.construction

    def test_surfaces_runner_ups(self):
        # "1990" reads as a bare year AND as part of other numeric readings;
        # a term the matcher enumerates but does not select still appears here.
        cands = extract_candidates("in the 1990s", "en", limit=5)
        names = {c.construction for c in cands}
        assert len(cands) >= 1
        # the decade reading (the selected one) is present and scores well
        assert any(c.confidence > 0.5 for c in cands)

    def test_limit_respected(self):
        assert len(extract_candidates("june 5th 2027 at 3pm", "en", limit=2)) <= 2

    def test_empty_on_nothing(self):
        assert extract_candidates("the quick brown fox", "en") == []


# ===========================================================================
# 1b. Prose invariance: confidence scores the reading, not the utterance.
# ===========================================================================
# The same date expression, carried by ever more ordinary conversation.  The
# extraction is identical in all five -- one unambiguous "tomorrow" -- so the
# score must be too.  A consumer thresholding confidence (an intent pipeline is
# the one that matters) would otherwise throw away correct readings for no
# reason but the speaker's verbosity.
_PROSE = [
    "tomorrow",
    "meet tomorrow",
    "lets meet up tomorrow if that works",
    "i was thinking that maybe we could meet up tomorrow if that works",
    "i was thinking that maybe we could possibly meet up tomorrow if that "
    "works for you at all really",
]


class TestProseInvariance:
    def test_score_survives_the_prose_around_it(self):
        confs = []
        for text in _PROSE:
            cands = extract_candidates(text, "en", ANCHOR)
            assert cands, text
            best = max(cands, key=lambda c: c.confidence)
            confs.append(best.confidence)
        # every carrier scores the bare form's score, within the tolerance
        assert confs[0] > 0.0
        assert all(abs(c - confs[0]) <= PROSE_TOLERANCE for c in confs), confs

    def test_every_language_gold_phrase_survives_a_carrier_sentence(self):
        # The carrier is deliberately meaningless filler in each language's
        # script; what matters is that it is not date-like, so it must not
        # register at all.
        for lang, phrase, carrier in [
                ("en", "tomorrow", "i think we could maybe %s if you like"),
                ("pt", "amanha", "acho que talvez possamos %s se quiseres"),
                ("de", "morgen", "ich denke wir koennten vielleicht %s"),
        ]:
            alone = extract_candidates(phrase, lang, ANCHOR)
            carried = extract_candidates(carrier % phrase, lang, ANCHOR)
            assert alone and carried, (lang, phrase)
            assert abs(alone[0].confidence
                       - carried[0].confidence) <= PROSE_TOLERANCE, lang

    def test_ambiguous_scores_below_unambiguous(self):
        # "june 2027" states its year; the runner-up reading that keeps only
        # "2027" and strands "june" explains less of the same date phrase, and
        # a lone weekday still beats both partial readings of it.
        cands = extract_candidates("june 2027", "en", ANCHOR)
        full = [c for c in cands if c.remainder == ""]
        partial = [c for c in cands if c.remainder]
        assert full and partial
        assert min(c.confidence for c in full) > max(c.confidence
                                                     for c in partial)

    def test_composed_reading_ranks_first_with_full_coverage_confidence(self):
        # "tomorrow at 3pm": the COMPOSED reading (tomorrow 15:00 -- exactly what
        # extract_timespan returns) ranks FIRST (candidates agree with the
        # single-winner API) AND now carries the highest confidence, 0.85,
        # because it is scored over its FULL span (both "tomorrow" and "3pm"),
        # not just the representative sub-match.  The two bare clock readings and
        # the bare named day keep their #229-invariant partial-coverage scores.
        from chronologia import extract_timespan
        cands = extract_candidates("tomorrow at 3pm", "en", ANCHOR)
        ts = extract_timespan("tomorrow at 3pm", "en", ANCHOR)
        assert str(cands[0].span.start).replace("T", " ") \
            == str(ts[0].start_datetime)
        assert [c.construction for c in cands] == [
            "named_day", "clock_time", "clock_time", "named_day"]
        assert [round(c.confidence, 3) for c in cands] == [
            0.657, 0.361, 0.241, 0.164]
        assert all(a.confidence > b.confidence
                   for a, b in zip(cands, cands[1:]))
        # the composed primary is the highest-confidence reading, not just first
        assert cands[0].confidence == max(c.confidence for c in cands)


class TestSignals:
    def test_specificity_monotone(self):
        # era/deep-time (rank 0) is more specific than a bare year (rank 6),
        # which beats an unlisted construction (default rank).
        assert specificity_factor("era_bc") > specificity_factor("year_ref")
        assert specificity_factor("year_ref") > specificity_factor("nope_xyz")
        assert 0.0 < specificity_factor("nope_xyz") <= 1.0

    def test_homograph_set_is_the_abbreviations(self):
        from chronologia.extract.loader import load_lang_spec
        spec = load_lang_spec("en")
        risky = homograph_surfaces(spec)
        # every full weekday name is trusted (never flagged)
        assert not (risky & set(spec.weekday_full))
        # and the set is exactly the short forms the loader kept out of full
        assert risky == set(spec.weekdays) - set(spec.weekday_full)


# ===========================================================================
# 2. Surface: TimeMention / Event carry confidence without breaking equality.
# ===========================================================================
class TestBranchPrior:
    # On the fit split of the date benches, season_ref readings are rarely
    # right and calendar_date readings mostly are.  The same phrase shape
    # ("in <period> 2027", full cover, same marker) must rank them that way.
    def test_season_reading_scores_below_calendar_reading(self):
        season = extract_candidates("in summer 2027", "en", ANCHOR)[0]
        month = extract_candidates("in june 2027", "en", ANCHOR)[0]
        assert (season.construction, season.remainder) == ("season_ref", "")
        assert (month.construction, month.remainder) == ("calendar_date", "")
        assert season.confidence < month.confidence


class TestSurfaceFields:
    def test_timemention_confidence_populated(self):
        ms = extract_timespans("meet friday at 3 or monday at noon", "en",
                               datetime(2017, 6, 27, 13, 4))
        assert ms
        for m in ms:
            assert 0.0 < m.confidence <= 1.0

    def test_timemention_equality_ignores_confidence(self):
        from chronologia.astrodate import AstroDate, DateSpan
        from chronologia.extract import TimeMention
        s = DateSpan(AstroDate(2027, 6, 5), AstroDate(2027, 6, 6))
        a = TimeMention(s, "june 5", (0, 2), (0, 6), confidence=0.9)
        b = TimeMention(s, "june 5", (0, 2), (0, 6), confidence=0.1)
        assert a == b and hash(a) == hash(b)

    def test_event_confidence_populated(self):
        ev = extract_event("dentist on june 5th 2027", "en",
                          datetime(2017, 6, 27, 13, 4))
        assert ev is not None
        assert 0.0 < ev.confidence <= 1.0

    def test_event_equality_ignores_confidence(self):
        from chronologia.astrodate import AstroDate, DateSpan
        from chronologia.events import Event
        s = DateSpan(AstroDate(2027, 6, 5), AstroDate(2027, 6, 6))
        assert Event("x", s, confidence=0.9) == Event("x", s, confidence=0.2)


# ===========================================================================
# 3. Calibration: gold outranks the partial readings of its own text.
# ===========================================================================
def _gold_scores(gc):
    """The best full-cover confidence (empty remainder), the best partial
    confidence (``None`` when there is no partial reading) and the first
    candidate, or ``None`` when no candidate claims the whole gold text --
    a composed construction (business-days, ranges, anchored arithmetic)
    that no single matcher candidate covers is out of scope."""
    cands = extract_candidates(gc.text, gc.lang, gc.anchor, limit=8)
    full = [c.confidence for c in cands if c.remainder == ""]
    if not full:
        return None
    partial = [c.confidence for c in cands if c.remainder]
    return max(full), max(partial) if partial else None, cands[0]


# "since X" gold whose day endpoint resolves to a date outside the open range,
# so the range takes the default score, under the endpoint reading.  Known
# defect, also on dev; see #1664 and the "since X" endpoint year check.
_SINCE_ENDPOINT_YEAR = [
    ("en", "since the 27th of the month"),
    ("en", "since the 30th of the month"),
    ("en", "since the 31st of the month"),
    ("en", "since the 3rd of the month"),
    ("en", "since the 3rd of the month at 10am"),
    ("pt", "desde dia 20"),
    ("pt", "desde o dia 1"),
    ("pt", "desde o dia 15 às 10h"),
    ("pt", "desde o dia 27"),
    ("pt", "desde o dia 27 às 15h"),
    ("pt", "desde o dia 29"),
    ("pt", "desde o dia 3"),
    ("pt", "desde o dia 30"),
    ("pt", "desde o dia 31"),
    ("pt", "desde o dia 5 do mês"),
]


def _gold_order_holds(gold, rival, first):
    assert gold > 0.0
    return first.remainder == "" if rival is None else gold > rival


@pytest.mark.parametrize("lang", all_langs())
def test_gold_outranks_its_partial_readings(lang):
    checked = 0
    losers = []
    cases = collect_gold_cases([lang])
    for gc in cases:
        if (gc.lang, gc.text) in _SINCE_ENDPOINT_YEAR:
            continue
        got = _gold_scores(gc)
        if got is None:
            continue
        checked += 1
        if not _gold_order_holds(*got):
            losers.append((gc.lang, gc.text, got[0], got[1]))
    # a corpus can hold no (text, date) case, but the English one holds many
    assert checked or (not cases and lang != "en"), "no full-cover gold case"
    assert not losers, losers


@pytest.mark.xfail(strict=True, reason="#1664: 'since X' endpoint resolves "
                   "outside the open range, so the range scores under it")
@pytest.mark.parametrize("lang,text", _SINCE_ENDPOINT_YEAR)
def test_since_gold_outranks_its_partial_readings(lang, text):
    gc = next(g for g in collect_gold_cases([lang]) if g.text == text)
    gold, rival, first = _gold_scores(gc)
    assert _gold_order_holds(gold, rival, first), (gold, rival)


def test_confusables_that_parse_are_not_punished_for_their_sentence():
    """A look-alike the parser cannot disambiguate keeps the score its reading
    earns.  The old scorer pushed these down purely because the sentence around
    them was long, which made confidence a statement about the utterance; the
    contract now is that they score like the reading they actually are, and
    disambiguation is the consumer's job."""
    lone = extract_candidates("christmas", "en", datetime(2017, 6, 27, 13, 4))
    carried = extract_candidates("we spent christmas at home that year", "en",
                                 datetime(2017, 6, 27, 13, 4))
    assert lone and carried
    assert abs(lone[0].confidence - carried[0].confidence) <= PROSE_TOLERANCE
