# Benchmark floor tests

<!-- agent-hint
covers: the CI test that scores the chronologia-benchmark dataset from the Hugging Face Hub against per-bench floors, the dataset pin, and how to raise floors
source: test/benchmark/score.py, test/benchmark/test_hf_benchmark.py, test/benchmark/floors.json, tools/bench_floors.py
generated: no
verify: grep -q 'REVISION = "[0-9a-f]\{40\}"' test/benchmark/score.py && python tools/bench_floors.py --help | grep -q -- --write
see: docs/benchmarks.md, docs/transparency.md
-->

The test suite scores the [chronologia-benchmark](https://huggingface.co/datasets/TigreGotico/chronologia-benchmark) dataset and compares the counts with stored floors. A drop in a count makes the test fail.

## What the dataset is

The dataset has about 96,000 rows in 19 benches and 55 languages. Each row has a phrase, an anchor time and a gold reading. The gold is a date, a date and time, a day part, a month, a span, a duration, a recurrence rule or a UTC instant. Some golds also give the text that must stay after the date is removed.

A language model wrote the phrases. Thus the dataset is a regression set. It shows when the behaviour of the library changes. Do not use its counts as a held-out accuracy claim.

## What the test checks

The file `test/benchmark/floors.json` holds three counts for each bench and language: `correct`, `wrong` and `error`. The test fails when one of these conditions occurs:

- The correct count drops below its floor.
- The wrong count rises above its ceiling.

The `error` count is for information only. A row is an error when the reader raises, for example for a language that has no locale. Error rows do not make the test fail.

The test also prints each count that is different from the floor.

## Which benches run

The default suite runs three small benches (`corpus_tests`, `date_missing_langs` and `date_month_part`) as a smoke check. The other benches have the `benchmark` marker, and a separate CI job runs them:

```
pytest test/benchmark -m benchmark -n 2
```

Each bench is one test, so `pytest-xdist` can split the work.

## The pin

The constant `REVISION` in `test/benchmark/score.py` is the full 40-character commit sha of the dataset. Never use `main` or a branch name. The CI cache key is the same sha.

To move the pin:

1. Get the sha of the new dataset commit with `huggingface_hub.HfApi().dataset_info("TigreGotico/chronologia-benchmark").sha`.
2. Put the sha in `REVISION`.
3. Run `python tools/bench_floors.py --write` to measure the floors again.
4. Put the new pin and the new floors in the same pull request.

## How to raise the floors

After a change that makes more rows correct, run this command:

```
python tools/bench_floors.py --write
```

The command scores all benches, prints the change for each bench and language, and writes `test/benchmark/floors.json`. Use `--bench <name>` to score only one bench. Without `--write`, the command only prints the changes.

---
[← Benchmarks](benchmarks.md) · [Home](index.md) · [Transparency: how correctness is checked →](transparency.md)
