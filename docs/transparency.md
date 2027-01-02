# Transparency: how correctness is checked

<!-- agent-hint
covers: the checks that decide whether answers are right, the change gate and the sources of the expected holiday dates
source: scripts/gate.py, test/probes/readings, test/test_holiday_golds.py, test/holiday_golds/_tier_floor.json, test/test_language_parity.py, test/test_docs_examples.py
generated: no
verify: diff <(sed -n 's/^- \*\*\([a-z-]*\)\*\*:.*/\1/p' docs/transparency.md) <(.venv/bin/python -c "import re;print(*re.search(r'_TIERS = \((.*?)\)',open('test/test_holiday_golds.py').read())[1].replace('\"','').replace(' ','').split(','),sep='\n')") && .venv/bin/python -c 'exec("import os,re\nt=open(\"docs/transparency.md\").read()\nm=re.search(r\"MIN_CASES = (\\d+)\",open(\"test/test_language_parity.py\").read())[1]\nassert \"at least \"+m+\" cases\" in t\nfor q in set(re.findall(r\"\\x60((?:test|chronologia)/[^\\x60<>*]+)\\x60\",t)): assert os.path.exists(q.rstrip(\"/\")),q\n")'
see: docs/civil-holidays.md, docs/benchmarks.md
-->

This page answers: which checks decide that the answers are right?

The library is written by AI and directed and reviewed by a human maintainer. This page lists the checks that decide whether its answers are right, so a reader can judge the work without trusting either party. No single maintainer speaks all the languages, so the method has to carry the correctness.

## The method

**Cite or refuse**. Every algorithm is transcribed from a named source, and every holiday rule cites a law, a gazette or an official listing. The citations of an algorithm stand in the docstring of its module, and those of a data file in the header of the file. Every **expected value** of a test is derived by hand or taken from an independent source, never from the code under test. Where no citable source exists, such as the contested leap pattern of the Javanese calendar, the feature is refused and the reason is documented.

**Natural-language test-driven development**. Each language has a corpus package `test/nl_corpus_<code>/` of real phrases with hand-derived expected spans. `test/test_language_parity.py` requires at least 100 cases per corpus. It also requires a semantic-parity block that asserts the same spans as the English corpus.

**Structural checks**. A test walks the data and fails on a gap. Every holiday rule needs an expected date. Every example in `README.md` and `docs/` runs in `test/test_docs_examples.py`, which compares each printed value with the page.

## Where the expected holiday dates come from

Each holiday rule is checked against a stored expected date in `test/holiday_golds/<cc>.tab`, one file per jurisdiction (the code calls it a *gold*). `test/test_holiday_golds.py` compares every expected date with the library. A second test reads the same files and requires at least one expected date per rule.

Each expected date names the kind of source that it has, because not every passing test proves the same thing.

- **primary**: the expected date is restated from a cited primary source, such as a statute, a gazette or an official listing. A wrong engine result fails against the source. This is the strongest kind.
- **computed**: an independent in-test calculation produces the expected date. Examples are Easter plus a documented offset, an nth-weekday calculation, or a standalone Julian-day or Hijri conversion. It proves the engine agrees with a second, separately written calculation.
- **witnessed**: the expected date is the output of the independent `holidays` package from vacanza, captured once and frozen with the package version. It proves agreement with an outside witness, not correctness against the statute. If a date or subdivision in a `.tab` file is mistranscribed, the engine output diverges from the frozen value and the test fails.
- **self-evident**: the expected date is the rule's own argument. Examples are the month and day of a fixed row or a listed gazette date of a decree row. It shows that the rule has a test. It does not prove the date is correct.

The suite prints the counts per jurisdiction and kind. `test/holiday_golds/_tier_floor.json` holds the lowest allowed count of each kind, and a test fails when a count falls below it.

## The change gate

`scripts/gate.py` shows what a change does to sentences that it does not target.

```bash
python scripts/gate.py                    # readings, then marks
python scripts/gate.py readings           # the recorded sentences only
python scripts/gate.py readings --lang de # the recorded sentences of one locale
python scripts/gate.py readings --write   # record the current readings
python scripts/gate.py marks              # the test files with an xfail mark
python scripts/gate.py --tree ../other    # the code and tests of another checkout
```

The folder `test/probes/readings/` has one TSV file for each locale. Each row has a sentence, the `start`, `end` and `remainder` that `extract_timespan` gives at the anchor 2017-06-27 13:04, and a note. A `start` of `none` means that there is no reading. These files are a record of behaviour, not expected values. The note `wrong` marks a wrong reading. The note `wrong?` or an issue number marks a reading that is possibly wrong. A row without a note is not verified as correct. The option `--write` clears a `wrong` or `wrong?` note only when the reading of the row changes.

Some sentences were written for these files. Other sentences come from the test corpora of this repository and from the [chronologia-benchmark](https://huggingface.co/datasets/TigreGotico/chronologia-benchmark) dataset (Apache-2.0).

The part `readings` prints each row that reads differently, in a group for each language, and exits with 1. A row that raises an error always fails, and `--write` does not change it. `test/test_probe_readings.py` runs this part in the test suite. The part `marks` runs each test file that has an xfail mark. It fails on a test failure and on a strict xfail test that passes. The option `--tree` reads the other checkout with the sentence files of this one.

## Cross-checks against other implementations

The calendars were compared with an independent open-source implementation, and extraction was compared with `dateparser` and `dateutil` in the [benchmark](benchmarks.md). Easter dates are checked against published tables, prayer times against published timetables, and Mars dates against worked examples from NASA.

---
[← Benchmark floor tests](benchmark-tests.md) · [Home](index.md) · [Language provenance pages →](languages/index.md)
