"""Score the chronologia-benchmark dataset against per-(bench, lang) floors.

The dataset is LLM-written text. It is a regression set, never a held-out
accuracy claim: a floor failure shows that behaviour changed, and the counts
say nothing about accuracy on real user text.

A test fails when the correct count of a language drops below its floor, or
its wrong count rises above its ceiling. Error rows (a reader that raises, a
language with no locale) are counted apart and do not fail. After a gain, run
`python tools/bench_floors.py --write` to raise the floors.
"""
import json
from collections import defaultdict
from functools import lru_cache

import pytest

import score

FLOORS = json.loads(score.FLOORS.read_text(encoding="utf-8"))
SMOKE = {"corpus_tests", "date_missing_langs", "date_month_part"}


@lru_cache(maxsize=1)
def rows_by_bench():
    by = defaultdict(list)
    for r in score.load_rows():
        by[r["bench"]].append(r)
    return by


def bench_param(bench):
    return pytest.param(bench, id=bench, marks=() if bench in SMOKE else pytest.mark.benchmark)


@pytest.mark.parametrize("bench", [bench_param(b) for b in sorted(FLOORS)])
def test_bench_floor(bench):
    counts = score.score(rows_by_bench()[bench])
    floors = FLOORS[bench]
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
