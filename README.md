# chronologia

<!-- agent-hint
covers: what chronologia does, how to install it, a first extraction and where each topic is documented
source: pyproject.toml, chronologia/__init__.py:__all__, chronologia/__main__.py, chronologia/extract/numlayer.py:NUMTAG_LANGS
generated: no
verify: diff <(sed -n '/^\x60\x60\x60python/,/^\x60\x60\x60$/p' README.md | sed '/^\x60\x60\x60/d;/^main(/d' | .venv/bin/python -) <(sed -n 's/^print(.*)  *# //p' README.md)
see: docs/index.md, docs/getting-started.md, AGENTS.md, CONTRIBUTING.md
-->

**chronologia is a Python library that reads dates as people write them and computes across every calendar, from the dinosaurs to next Tuesday**. It turns a phrase into the exact stretch of time it names. Examples are "the 15th of Ramadan 1446", "next winter" and "66 million years ago". It works offline, it never guesses, and it says so when history does not know the answer.

Try it: [chronologia demo Space](https://huggingface.co/spaces/TigreGotico/chronologia), which runs in the browser.

## Install

```bash
pip install chronologia
```

You need Python 3.11 or newer. The calendar code uses only the standard library. The reading of phrases needs two small helpers that `pip` installs with the package. **numtag** reads the numbers of 42 of the 65 languages. The table in [docs/languages/index.md](docs/languages/index.md) lists them and names the reader of each other language. **ovos-spec-tools** loads the vocabulary of each language. The `test` extra adds the test and benchmark tools.

## Quick start

One call turns a phrase into a span of time:

```python
from chronologia import extract_timespan
from datetime import datetime

span, _ = extract_timespan("the 15th of Ramadan 1446", "en",
                           datetime(2024, 1, 1))
print(span.start_datetime.date(), span.end_datetime.date(), span.basis)  # 2025-03-15 2025-03-16 exact
```

A phrase names a stretch of time, not an instant. The third argument is the anchor: the moment that counts as the present for relative phrases. `extract_timespan` returns `None` when the text holds no date.

## Documentation

| Topic | Guide |
|---|---|
| All guides in reading order | [docs/index.md](docs/index.md) |
| First steps and recipes | [docs/getting-started.md](docs/getting-started.md) |
| Spans, refusals, the topic of each guide, correctness | [docs/overview.md](docs/overview.md) |
| Reading human dates | [docs/extraction.md](docs/extraction.md) |
| Calendars | [docs/calendars.md](docs/calendars.md) |
| Command line | [docs/command-line.md](docs/command-line.md) |
| How deep each language goes | [docs/language-coverage.md](docs/language-coverage.md) |
| Sources and number readers of each language | [docs/languages/index.md](docs/languages/index.md) |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md) |

## License

Apache-2.0 © TigreGotico
