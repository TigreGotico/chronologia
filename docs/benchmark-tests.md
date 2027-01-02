# Benchmark floor tests

<!-- agent-hint
covers: the CI test that scores the chronologia-benchmark dataset from the Hugging Face Hub against per-bench floors, the dataset pin, how to raise floors and the share of rows read correctly by language
source: docs/img/plot_outcomes.py, test/benchmark/score.py, test/benchmark/test_hf_benchmark.py, test/benchmark/floors.json, tools/bench_floors.py
generated: no
verify: grep -q 'REVISION = "[0-9a-f]\{40\}"' test/benchmark/score.py && python tools/bench_floors.py --help | grep -q -- --write
see: docs/benchmarks.md, docs/transparency.md
-->

This page answers: how does CI score the benchmark dataset, and how do I raise the lowest allowed counts?

The test suite scores the [chronologia-benchmark](https://huggingface.co/datasets/TigreGotico/chronologia-benchmark) dataset and compares the counts with stored limits. A **floor** is the lowest allowed number of correct rows for one language, and a **ceiling** is the highest allowed number of wrong ones. A count past its limit makes the test fail.

## What the dataset is

At the revision that `test/benchmark/score.py` pins (`REVISION`), the dataset has 96,424 rows in 20 benches and 55 languages, with one parquet file for each language in `data/`. Each row has an `id` and a `kind` (`date`, `span`, `duration`, `rrule` or `mentions`). Each row has a phrase, an anchor time and an expected reading, which the dataset calls the *gold*. The expected reading is a date, a date and time, a day part, a month, a span, a duration, a recurrence rule, a UTC instant or the list of every date in the sentence (`mentions`). Some rows also give the text that must stay after the date is removed.

A language model wrote the phrases. Thus the dataset is a regression set. It shows when the behaviour of the library changes. Do not use its counts as a held-out accuracy claim.

## What the test checks

The file `test/benchmark/floors.json` holds the outcome counts for each bench and language. The outcomes `correct`, `wrong`, `none`, `eaten`, `leftover`, `edge` and `error` split the rows of a bench between them. A row is `none` when the row expects a reading and the reader gives nothing. A row is `eaten`, `leftover` or `edge` when the date is right and the remainder text differs from the expected one. A row is an error when the reader raises. The count `false_date` is the number of no-date rows where the reader gave a date. It is a part of `wrong`. The test fails when one of these conditions occurs:

- The correct count drops below its floor.
- The wrong, error or false_date count rises above its ceiling.

The other outcomes are for information only, because a fix can turn a wrong row into a `none` row. The file also holds a `no_date_false_dates` entry for each language. It is the sum of the `false_date` ceilings of the benches.

Some rows have `locale_missing` set to true. These rows are in a language that has no chronologia locale. The test prints their counts and never compares them with a floor. In `floors.json`, their entries have `"locale_missing": true`.

The test also prints each count that is different from the floor.

## Reading outcomes by language

The figure adds the rows of the date benches for each language that has a [language leader](language-coverage.md). It leaves out the corpus tests and the benches that do not read one date for each row. Because a language model wrote the rows, the shares show how much of the regression set the library reads. They are not a held-out accuracy.

![Share of benchmark rows read correctly by language. pt-PT is highest at 95.1 percent, de 94.1, fr 94.0, pt-BR 93.5, it 93.2. mwr is lowest at 56.6 percent, kab 76.4.](img/outcomes.png)

`img/plot_outcomes.py` makes this figure from `test/benchmark/floors.json`. The rest of each bar is every other outcome: wrong, none, and the three remainder outcomes.

The second figure shows the `no_date_false_dates` count of the same languages: the number of no-date rows where the reader gave a date. The count is a ceiling in the test, so a lower bar is better. The figure gives counts, not shares, because `floors.json` does not hold the number of no-date rows of each locale.

![False dates on no-date rows by language. pt-BR is highest at 8, hi 6, es-CO and kab 5, da 4. de is lowest at 0, fr and bn 1, mwr 4.](img/false_dates.png)

`img/plot_outcomes.py` makes this figure from the same file.

## Which benches run

The default suite runs three small benches (`corpus_tests`, `date_missing_langs` and `date_month_part`) as a smoke check. The other 17 benches have the `benchmark` marker. The test suite deselects them unless the `-m` expression names `benchmark`, so `pytest -m "not slow"` also skips them. A separate CI job runs the 17 benches:

```
pytest test/benchmark -m benchmark -n 2
```

Each bench is one test, so `pytest-xdist` can split the work.

## Without the network

The test downloads the dataset from the Hugging Face Hub, or reads it from the local cache. When the dataset is not available, for example with `HF_HUB_OFFLINE=1` and an empty cache, the tests skip and give the reason. Set `CHRONOLOGIA_BENCH_STRICT=1` to make them fail instead. The CI benchmark job sets this variable.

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
[← Benchmarking chronologia against other date parsers](benchmarks.md) · [Home](index.md) · [Transparency: how correctness is checked →](transparency.md)
