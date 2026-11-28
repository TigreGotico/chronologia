"""Score the chronologia-benchmark dataset against per-(bench, lang) floors.

The dataset is LLM-written text. It is a regression set, never a held-out
accuracy claim: a floor failure shows that behaviour changed, and the counts
say nothing about accuracy on real user text.

A test fails when the correct count of a language drops below its floor, or
its wrong count rises above its ceiling. Error rows (a reader that raises) are
counted apart and do not fail. Rows with locale_missing (a language with no
locale) are reported and never floored.

Without the dataset (no network, no cache) the tests skip.
CHRONOLOGIA_BENCH_STRICT=1 makes them fail instead. After a gain, run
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
SMOKE = {"corpus_tests", "date_missing_langs", "date_month_part"}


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
        if os.environ.get("CHRONOLOGIA_BENCH_STRICT") == "1":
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
    deltas, failures = [], []
    for lang in sorted(set(floors) | set(counts)):
        c, f = counts.get(lang, {}), floors.get(lang, {"correct": 0, "wrong": 0})
        got_c, got_w = c.get("correct", 0), c.get("wrong", 0)
        if (got_c, got_w) != (f["correct"], f["wrong"]):
            deltas.append(f"{lang}: correct {f['correct']}->{got_c}, wrong {f['wrong']}->{got_w}")
        if got_c < f["correct"] or got_w > f["wrong"]:
            failures.append(lang)
    print("\n".join(deltas))
    assert not failures, (f"{bench}: floor broken for {failures}\n" + "\n".join(deltas)
                          + "\nIf the change is right, run: python tools/bench_floors.py --write")
