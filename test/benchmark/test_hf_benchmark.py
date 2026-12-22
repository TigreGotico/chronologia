"""Score the chronologia-benchmark dataset against per-(bench, lang) floors.

The dataset is LLM-written text. It is a regression set, never a held-out
accuracy claim: a floor failure shows that behaviour changed, and the counts
say nothing about accuracy on real user text.

A bench test fails when the correct count of a language drops below its
floor, or wrong, error or false_date rises above its ceiling. floors.json
records every outcome count, and the test compares only these four. A new none
on a date-gold row shows as a fall of correct or a rise of error.
false_date counts the no-date rows (gold none) where the reader gave a date. The
file also holds a per-language false_date ceiling, the sum over the benches,
and a test checks that the two agree.
Rows with locale_missing (a language with no locale) are reported and never
floored.

Without the dataset (no network, no cache) the tests skip.
CHRONOLOGIA_BENCH_STRICT=1 makes them fail instead, and also fails a bench or
a language of floors.json that has no rows. After a gain, run
`python tools/bench_floors.py --write` to raise the floors.
"""
import json
import os
from collections import defaultdict
from functools import lru_cache

import pytest
from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError

import score

FLOORS = json.loads(score.FLOORS.read_text(encoding="utf-8"))
NO_DATE = FLOORS.pop(score.NO_DATE)
SMOKE = {"corpus_tests", "date_missing_langs", "date_month_part"}
STRICT = os.environ.get("CHRONOLOGIA_BENCH_STRICT") == "1"


@lru_cache(maxsize=1)
def _rows_by_bench():
    by = defaultdict(list)
    for r in score.load_rows():
        by[r["bench"]].append(r)
    return by


def rows_by_bench():
    try:
        return _rows_by_bench()
    except (LocalEntryNotFoundError, HfHubHTTPError, OSError) as e:
        reason = f"chronologia-benchmark@{score.REVISION[:8]} is not available: {type(e).__name__}: {e}"
        if STRICT:
            pytest.fail(reason)
        pytest.skip(reason + " (set CHRONOLOGIA_BENCH_STRICT=1 to fail)")


def bench_param(bench):
    return pytest.param(bench, id=bench, marks=() if bench in SMOKE else pytest.mark.benchmark)


@pytest.mark.parametrize("bench", [bench_param(b) for b in sorted(FLOORS)])
def test_bench_floor(bench):
    rows = rows_by_bench()[bench]
    counts = score.score([r for r in rows if not r["locale_missing"]])
    missing = score.score([r for r in rows if r["locale_missing"]])
    if missing:
        print("locale_missing, not floored: " + ", ".join(f"{lang} {dict(c)}" for lang, c in sorted(missing.items())))
    floors = {lang: f for lang, f in FLOORS[bench].items() if not f.get("locale_missing")}
    empty = sorted(set(floors) - set(counts))
    if STRICT:
        assert not empty, f"{bench}: no rows for {empty}"
    kinds = score.OUTCOMES + (score.FALSE_DATE,)
    zero = dict.fromkeys(kinds, 0)
    deltas, failures = [], []
    for lang in sorted(set(floors) | set(counts)):
        c, f = counts.get(lang, {}), floors.get(lang, zero)
        moved = [f"{o} {f[o]}->{c.get(o, 0)}" for o in kinds if c.get(o, 0) != f[o]]
        if moved:
            deltas.append(f"{lang}: " + ", ".join(moved))
        if c.get("correct", 0) < f["correct"] or any(c.get(o, 0) > f[o] for o in score.CEILINGS):
            failures.append(lang)
    print("\n".join(deltas))
    assert not failures, (f"{bench}: floor broken for {failures}\n" + "\n".join(deltas)
                          + "\nIf the change is right, run: python tools/bench_floors.py --write")


def test_no_date_ceiling_is_the_bench_sum():
    total = defaultdict(int)
    for by_lang in FLOORS.values():
        for lang, f in by_lang.items():
            total[lang] += 0 if f.get("locale_missing") else f[score.FALSE_DATE]
    assert dict(total) == NO_DATE


TWO_DATES = {"mentions": [{"date": "2017-06-27", "daypart": "afternoon"}, {"date": "2017-06-28"}]}


@pytest.mark.parametrize("got,expected", [
    (["2017-06-27T17:00", "2017-06-28T00:00"], True),
    (["2017-06-28T00:00", "2017-06-27T17:00"], False),
    (["2017-06-27T17:00"], False),
    (["2017-06-27T17:00", "2017-06-28T00:00", "2017-06-29T00:00"], False),
    (["2017-06-27T17:00", "2017-06-29T00:00"], False),
], ids=["every-date", "swapped", "one-missing", "one-extra", "one-wrong"])
def test_mentions_gold_needs_every_date(got, expected):
    assert score.correct(TWO_DATES, got, "pt-PT") is expected
