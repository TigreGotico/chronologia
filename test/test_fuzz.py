"""Crash-freeness fuzz suite.

The public extraction edges (:func:`~chronologia.extract.extract_timespan`,
:func:`~chronologia.extract.nseries.extract_duration`,
:func:`~chronologia.extract.nseries.extract_recurrence`,
:func:`~chronologia.extract.nseries.extract_timespans`) must never raise on
*any* string input -- untrusted natural-language text is exactly the input
this library exists to eat, so a crash on garbage input is always a bug,
never an acceptable "user error". Each function's contract is: return
``None``/``[]`` (no match) or a valid result -- never propagate an
exception.

Every property here is seeded/deterministic (Hypothesis runs with
``derandomize=True``; the plain-Python generators use a fixed
``random.Random`` seed) so this suite is reproducible in CI with no
wall-clock dependency, and stays within a roughly 30s budget across all 40
locale languages.

Any crash found during authoring was either fixed (if a trivial input
guard) or is recorded below as a minimized ``xfail`` with its repro -- see
the "known crashes" section at the bottom of this file.
"""
from __future__ import annotations

import os
import random
import string
from datetime import datetime, timedelta

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from chronologia.extract import extract_timespan
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.nseries import (extract_duration, extract_recurrence,
                                         extract_timespans)
from chronologia.spoken import UnsupportedForm, spoken_time

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOCALE_DIR = os.path.join(_REPO_ROOT, "chronologia", "locale")
_TEST_DIR = os.path.dirname(os.path.abspath(__file__))

#: every language chronologia ships locale data for -- discovered, never
#: hardcoded, so a new locale package is covered automatically.
LANGS = sorted(
    d for d in os.listdir(_LOCALE_DIR)
    if os.path.exists(os.path.join(_LOCALE_DIR, d, "lang.json")))

FUNCS = (
    ("extract_timespan", extract_timespan),
    ("extract_duration", lambda t, l, anchor: extract_duration(t, l)),
    ("extract_recurrence", extract_recurrence),
    ("extract_timespans", extract_timespans),
)

_FAST = settings(
    max_examples=3, derandomize=True, deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large,
                          HealthCheck.function_scoped_fixture],
)


def _assert_never_raises(text, lang, anchor=None):
    for name, fn in FUNCS:
        try:
            fn(text, lang, anchor)
        except Exception as exc:  # pragma: no cover - failure path
            pytest.fail(
                f"{name}({text!r}, lang={lang!r}) raised "
                f"{type(exc).__name__}: {exc}")


# --------------------------------------------------------------------------
# 1. Random unicode strings, per language.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("lang", LANGS)
@given(text=st.text(min_size=0, max_size=200))
@_FAST
def test_random_unicode_never_crashes(lang, text):
    _assert_never_raises(text, lang)


# --------------------------------------------------------------------------
# 2. Mixed-script garbage (Latin + CJK + Arabic + emoji + combining marks).
# --------------------------------------------------------------------------

_MIXED_SCRIPT_ALPHABET = st.sampled_from(
    "abcXYZ0123456789 \t\n"
    "中文测试"       # CJK
    "العربية"  # Arabic
    "\U0001F600\U0001F4C5\U0001F553"  # emoji incl. calendar/clock
    "́̈"                    # combining acute/diaeresis
    "​‎‮"              # zero-width / bidi control
)


@pytest.mark.parametrize("lang", LANGS)
@given(text=st.text(alphabet=_MIXED_SCRIPT_ALPHABET, min_size=0, max_size=100))
@_FAST
def test_mixed_script_garbage_never_crashes(lang, text):
    _assert_never_raises(text, lang)


# --------------------------------------------------------------------------
# 3. Real corpus sentences: random truncations and concatenations.
# --------------------------------------------------------------------------

def _corpus_sentences():
    """A pool of real natural-language sentences pulled from every corpus.

    Reuses the benchmark adapter's own gold-case collector so this stays in
    sync with the corpora without re-implementing pytest collection here.
    """
    import sys
    sys.path.insert(0, _REPO_ROOT)
    from benchmark.adapter import collect_gold_cases

    return [c.text for c in collect_gold_cases()]


_CORPUS_SENTENCES = _corpus_sentences()
_RNG = random.Random(1234)


def _truncations_and_concats(n):
    """``n`` deterministic truncations/concatenations of real sentences."""
    out = []
    if not _CORPUS_SENTENCES:
        return out
    for _ in range(n):
        a = _RNG.choice(_CORPUS_SENTENCES)
        if _RNG.random() < 0.5:
            # truncate at a random character boundary (may split mid-word,
            # mid-token, or even mid multi-byte grapheme cluster).
            cut = _RNG.randint(0, len(a))
            out.append(a[:cut] if _RNG.random() < 0.5 else a[cut:])
        else:
            b = _RNG.choice(_CORPUS_SENTENCES)
            sep = _RNG.choice([" ", "", "; ", "\n", " and "])
            out.append(a + sep + b)
    return out


@pytest.mark.parametrize("lang", LANGS)
def test_corpus_truncations_and_concats_never_crash(lang):
    for text in _truncations_and_concats(6):
        _assert_never_raises(text, lang)


# --------------------------------------------------------------------------
# 3b. Clock ranges from the vocabulary of each locale.
#
# A bound of a range can take a word from the other bound, and the day can
# stand before or after the range, so the parts are mixed freely.
# --------------------------------------------------------------------------

_ANCHOR = datetime(2017, 6, 27, 13, 4)


def _spoken_hour(lang, hour):
    try:
        return spoken_time(lang, hour, 0, clock="12h", style="phrase")
    except (UnsupportedForm, ValueError):
        return str(hour)


def range_sentences(lang, n, seed=2065):
    """``n`` clock ranges made of the words of ``lang``, the same ones for the
    same ``seed``."""
    rng = random.Random(f"{seed} {lang}")
    spec = load_lang_spec(lang)

    def words(*names):
        return sorted({w for name in names
                       for w in spec.connectors.get(name, ())}) or [""]

    def maybe(chance, make):
        return make() if rng.random() < chance else ""

    leads, joints = words("from"), words("to", "until", "to_clock")
    of, at = words("of", "article"), words("at", "article")
    parts = sorted({*spec.meridiems, *spec.dayparts,
                    *spec.daypart_today_words}) or [""]
    hour_words = ["h", *words("oclock", "hours")]
    months, holidays = sorted(spec.months), sorted(spec.holidays)
    named, weekdays = sorted(spec.named_days), sorted(spec.weekdays)
    landmarks = sorted(spec.clock_landmarks)
    spoken = [_spoken_hour(lang, hour) for hour in range(1, 13)]

    def day():
        return rng.choice([
            rng.choice(named or weekdays), rng.choice(weekdays or named),
            f"{rng.randint(1, 28)} {rng.choice(months)}",
            rng.choice(holidays or months)])

    def clock():
        hour = rng.randint(1, 24)
        return rng.choice([
            str(hour % 12 + 1), str(hour % 12 + 1),
            f"{hour % 12 + 1}{maybe(0.5, lambda: ' ')}"
            f"{rng.choice(hour_words)}",
            f"{hour}:{rng.choice(['00', '30'])}", f"{hour}h",
            rng.choice(spoken), rng.choice(landmarks or spoken)])

    def part():
        return f"{maybe(0.5, lambda: rng.choice(of))} {rng.choice(parts)}"

    def clock_range():
        lead, joint = (words("between"), words("and")) \
            if rng.random() < 0.3 else (leads, joints)
        return " ".join([
            maybe(0.6, day), rng.choice(lead),
            maybe(0.2, lambda: rng.choice(at)), clock(), maybe(0.2, part),
            rng.choice(joint),
            maybe(0.2, lambda: rng.choice(at)), clock(), maybe(0.6, part),
            maybe(0.2, day)])

    out = []
    for _ in range(n):
        text = clock_range()
        if rng.random() < 0.3:
            text += rng.choice([", ", " ", f" {rng.choice(words('and'))} "]) \
                + clock_range()
        out.append(" ".join(text.split()))
    return out


@pytest.mark.parametrize("lang", LANGS)
def test_clock_ranges_never_crash(lang):
    for text in range_sentences(lang, 60):
        _assert_never_raises(text, lang, _ANCHOR)


# --------------------------------------------------------------------------
# 4. Huge inputs (10k chars).
# --------------------------------------------------------------------------

#: tokenizing+resolving a 10k-char string costs ~0.2-1.2s per call in this
#: engine (real, measured cost -- not a hang: every shape below completes
#: well under a couple of seconds on every one of the 40 languages). Running
#: all three shapes through all four extract_* functions on all 40
#: languages would alone burn well over a minute, blowing the ~30s budget
#: for no extra crash-finding power beyond a couple of languages -- a
#: single repeated character (no token boundaries at all) is checked on
#: every language with the cheapest function; the fuller sweep (a repeated
#: real phrase, a 10k CJK run, all four functions) runs on a small but
#: script-diverse subset.
_HUGE_SWEEP_LANGS = [l for l in ("en", "de", "ar", "he", "tr") if l in LANGS]


@pytest.mark.parametrize("lang", LANGS)
def test_huge_repeated_char_never_crashes(lang):
    try:
        extract_timespan("x" * 10_000, lang)
    except Exception as exc:  # pragma: no cover - failure path
        pytest.fail(
            f"extract_timespan('x'*10000, lang={lang!r}) raised "
            f"{type(exc).__name__}: {exc}")


@pytest.mark.parametrize("lang", _HUGE_SWEEP_LANGS)
def test_huge_input_full_sweep_never_crashes(lang):
    huge_repeat = ("in three weeks from tomorrow at 5pm on june the 3rd, "
                  "1998 next monday ")
    huge = (huge_repeat * (10_000 // len(huge_repeat) + 1))[:10_000]
    assert len(huge) == 10_000
    _assert_never_raises(huge, lang)
    _assert_never_raises("中" * 10_000, lang)


# --------------------------------------------------------------------------
# 5. Null-ish / degenerate edge cases.
# --------------------------------------------------------------------------

_NULLISH = (
    "", " ", "\t", "\n", "\r\n", "   \n\t  ",
    "\x00", "\x00\x00\x00", "﻿", "​",
    ".", ",", "...", "???", "!!!",
    "0", "-1", "999999999999999999999999999999",
    string.punctuation,
)


@pytest.mark.parametrize("lang", LANGS)
def test_nullish_edge_cases_never_crash(lang):
    for text in _NULLISH:
        _assert_never_raises(text, lang)


# --------------------------------------------------------------------------
# 6. extract_timespans: non-overlapping, in-order mentions.
# --------------------------------------------------------------------------

def _mentions_are_ordered_and_non_overlapping(mentions):
    # token_span is set on every mention; char_span is None for a mention
    # whose tokens the engine rewrote, so the character check runs only when
    # both mentions carry one, never comparing characters with tokens
    prev = None
    for m in mentions:
        for span in (m.token_span, m.char_span):
            if span is not None:
                assert span[0] <= span[1], f"inverted extent {span!r} in {m!r}"
        if prev is not None:
            assert m.token_span[0] >= prev.token_span[1], (
                f"mention {m!r} starts before {prev!r} ends (tokens)")
            if m.char_span is not None and prev.char_span is not None:
                assert m.char_span[0] >= prev.char_span[1], (
                    f"mention {m!r} starts before {prev!r} ends (characters)")
        prev = m


@pytest.mark.parametrize("text", [
    "15 de xunetu 1900 esta terça às 10h",
    "tredje sundag i februar 2021 and il y a 1 mois",
])
def test_a_rewritten_mention_keeps_the_order(text):
    mentions = extract_timespans(text, "fr")
    assert len(mentions) >= 2
    _mentions_are_ordered_and_non_overlapping(mentions)


def test_a_folded_year_word_keeps_its_characters():
    _mentions_are_ordered_and_non_overlapping(extract_timespans("작년3월", "ko"))


@pytest.mark.parametrize("lang", LANGS)
def test_extract_timespans_never_overlap_and_stay_ordered(lang):
    texts = _truncations_and_concats(4) + [
        "meet friday at 3 or monday at noon",
        "in three weeks and also next tuesday",
    ]
    for text in texts:
        try:
            mentions = extract_timespans(text, lang)
        except Exception as exc:  # pragma: no cover - failure path
            pytest.fail(
                f"extract_timespans({text!r}, lang={lang!r}) raised "
                f"{type(exc).__name__}: {exc}")
        assert isinstance(mentions, list)
        _mentions_are_ordered_and_non_overlapping(mentions)


# --------------------------------------------------------------------------
# Regression: non-decimal Unicode digits (minimized repro).
#
# Found by ``test_random_unicode_never_crashes`` during authoring of this
# suite: ``extract_timespan("¹", lang)`` (a bare superscript "1", U+00B9)
# raises no ``ValueError`` for the "da"/"nb"/"nn" locales: ``isdigit()`` is
# true for such characters but ``int()`` rejects them.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["da", "nb", "nn"])
def test_known_crash_superscript_digit_nb_da_nn(lang):
    assert extract_timespan("¹", lang) is None


# --------------------------------------------------------------------------
# Regression: duration count overflows the C types timedelta is built from.
#
# ``extract_duration("99999999999999999999 days", lang="en")`` used to raise
# an uncaught ``OverflowError`` ("Python int too large to convert to C
# int") because the summed second count no longer fits the C long
# ``timedelta`` stores internally, even though the parsed number itself
# fits a Python float just fine. A digit run of a few hundred characters
# ("1" * 400) overflows earlier still, in the plain ``float()`` conversion
# of the parsed count ("int too large to convert to float"), independent of
# whether a duration unit even follows it.  Neither is a real-world length,
# so both are unrepresentable input and must come back as ``None`` -- the
# same honest "no match" every other extractor gives for text it cannot
# express -- never a raised exception.  Language-independent: the shared
# numeral-folding path is what overflows, not any per-locale grammar.
# --------------------------------------------------------------------------

def test_duration_overflow_returns_none_not_raise():
    assert extract_duration("99999999999999999999 days", lang="en") is None
    assert extract_duration("1" * 400, lang="en") is None
    assert extract_duration("1" * 400 + " days", lang="en") is None


def test_duration_large_but_representable_still_works():
    result = extract_duration("1000000 days", lang="en")
    assert result is not None
    assert result.duration == timedelta(days=1_000_000)


def test_duration_at_the_timedelta_max_boundary():
    # timedelta.max is the largest length timedelta(seconds=...) can hold;
    # one day past it must fail to construct and come back as None instead
    # of propagating the OverflowError.
    at_max = extract_duration(f"{timedelta.max.days} days", lang="en")
    assert at_max is not None
    assert at_max.duration == timedelta(days=timedelta.max.days)

    past_max = extract_duration(f"{timedelta.max.days + 1} days", lang="en")
    assert past_max is None
