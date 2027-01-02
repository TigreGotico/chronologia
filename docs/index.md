# chronologia documentation

<!-- agent-hint
covers: every documentation page, grouped by what the reader wants to do, with the question that each answers
source: docs/, examples/
generated: no
verify: diff <(cd docs && ls *.md languages/index.md | grep -v '^index.md$' | sort) <(grep -o '^| \[[^]]*\]([^)]*\.md)' docs/index.md | sed 's/.*](\(.*\))/\1/' | sort)
see: README.md, docs/getting-started.md, docs/languages/index.md
-->

**chronologia reads a date the way a person wrote it ("the 15th of Ramadan 1446", "next winter", "66 million years ago") and computes across every calendar that people have used.** It works offline, it does not guess, and it says what it cannot know.

![Share of test dates read exactly right, per language: chronologia is higher than ovos-date-parser in every measured language.](img/odp_vs_chronologia.png)

[`tools/plot_benchmarks.py`](../tools/plot_benchmarks.py) makes this figure from `benchmarks/odp_vs_chronologia.json`. [Benchmarks](benchmarks.md#against-ovos-date-parser) gives the table and the method. The rows are a regression set, not a held-out set.

## Quick start

Install the library, then turn a phrase into a span:

```bash
uv pip install --prerelease=allow chronologia
```

```python
from datetime import datetime
from chronologia import extract_timespan

span, remainder = extract_timespan("next winter", "en", datetime(2017, 6, 27, 13, 4))
print(span.start_datetime.date(), span.end_datetime.date(), span.basis)   # 2017-12-01 2018-03-01 exact
```

The result is a **span**: a stretch of time with a start and an end, not an instant. Every span carries a one-word **basis** that says how far to trust it: `exact`, `tabulated`, `reconstructed` or `predicted`. [Getting started](getting-started.md) explains both.

## The ten pages that most readers need

| Page | What it answers |
|---|---|
| [Getting started](getting-started.md) | How do I install the library, and what are a span, a basis and a day number? |
| [Reading dates written by humans](extraction.md) | How do I read the date in a sentence, and what comes back? |
| [Dates, periods and offsets](extraction-dates.md) | How are days, weeks, quarters, centuries, business days and "3 days before christmas" read? |
| [Clocks, parts of the day and time zones](extraction-clocks.md) | What do "at 8", "tomorrow morning" and "3pm UTC" mean? |
| [Ranges](extraction-ranges.md) | How do "from A to B", "until friday" and "since 2010" become one span? |
| [Lengths of time](extraction-durations.md) | How do I read "two hours and a half" as a `timedelta`? |
| [Recurring phrases](extraction-recurrence.md) | How do I read "every other monday at 9" and get its dates? |
| [Holidays of a country](civil-holidays.md) | Which days are holidays in a country, a region or a municipality? |
| [Saying a date](spoken.md) | How do I turn a date, a time or a length into the words that a person says? |
| [Troubleshooting](troubleshooting.md) | Why did I get `None`, or a date that I did not expect? |

## All the other pages, by what you want to do

The link at the foot of each page goes to the next one, so the guides also read as a book.

**Read text**

| Page | What it answers |
|---|---|
| [Every date in a text](extraction-mentions.md) | How do I read each date of a text, and where does each one stand? |
| [Holidays by name](extraction-holidays.md) | Which holiday names are read, and how do movable feasts resolve? |
| [Events and iCalendar](events.md) | How do I turn a sentence into a calendar entry with a title and a time? |
| [When the library returns nothing](extraction-refusals.md) | Why does a phrase give `None`, and is that a bug? |
| [Confidence, candidates and explain](extraction-confidence.md) | How sure is a reading, which other readings are there, and how do I refuse a weak one? |
| [Rulings](rulings.md) | Which occurrence, hour or period does a phrase with two readings name? |

**Write a date**

| Page | What it answers |
|---|---|
| [Saying a date inside a sentence](spoken-in-a-sentence.md) | Which article, preposition or case does the sentence need? |
| [Dates and times for a screen](written.md) | How do I write a date, a time or a length in digits, in the format of a locale? |
| [EDTF](edtf.md) | How do archives write a date that they are not sure about, and how do I read it? |

**Compute with dates**

| Page | What it answers |
|---|---|
| [Recurrence rules](recurrence.md) | How do I write, read and expand a rule that repeats? |
| [Calendars](calendars.md) | How do I convert between calendars, and how far can I trust each one? |
| [Eras and rulers](eras-and-rulers.md) | How did people number years: eras, emperors, consuls and the Roman day count? |
| [Timelines](timelines.md) | Which days did a calendar reform remove, repeat or add? |
| [Timezones](timezones.md) | What happens when the clocks change? |
| [Sun, moon and seasons](sun-moon-and-seasons.md) | When are sunrise, a full moon, an equinox and the prayer times? |
| [Deep time](deep-time.md) | How are geological and archaeological periods and carbon dates handled? |
| [Mars and beyond](mars-and-beyond.md) | What time is it on Mars, and how old is the universe? |

**Choose a language, or add one**

| Page | What it answers |
|---|---|
| [Languages](languages/index.md) | Which languages are supported, for which features, and from which sources? It links one page for each language. |
| [Language coverage](language-coverage.md) | How well tested is each language, and what do the early ones omit? |
| [Adding a language](adding-a-language.md) | How do I teach the library another language? No programming is necessary. |
| [The writer data](spoken-data.md) | What does each key of a `spoken.json` file do? |
| [Locale data files](locale-data.md) | What does each data file of a language do? |

**Judge the library, or build on it**

| Page | What it answers |
|---|---|
| [Who is this for?](audiences.md) | What does a working program look like for an archivist, a historian, an astronomer or a voice assistant? |
| [Design](design.md) | How is the library built, and what does it refuse to compute? |
| [How the extraction pipeline works](architecture.md) | Which steps turn a sentence into a span? |
| [Public names](reference.md) | What can I import from `chronologia`, by topic? |
| [Command line](command-line.md) | How do I use the library from a shell? |
| [Benchmarks](benchmarks.md) | How does it compare with other date parsers? |
| [Benchmark tests](benchmark-tests.md) | How does CI stop a drop in the benchmark counts? |
| [Transparency](transparency.md) | Which checks decide that the answers are right? |

## Runnable examples

The [`examples/`](../examples/) directory is a hands-on companion to these guides, eight self-contained scripts, each printing readable output you can follow line by line. Run any of them with `python examples/<name>.py`:

| Script | Teaches |
|---|---|
| `01_extract_basics.py` | Turning a phrase into a span. Anchor and remainder. |
| `02_languages.py` | The same query across eight languages, including right-to-left Arabic and Hebrew. |
| `03_holidays.py` | Holiday queries by jurisdiction, subdivision and category. |
| `04_recurrence_and_events.py` | Recurring rules and exporting an event to iCalendar. |
| `05_durations_and_mentions.py` | Bare durations, and locating every date in a sentence by character offset. |
| `06_calendars_deep_time.py` | Non-Gregorian calendars, dates BC, and deep time. |
| `07_business_days.py` | Composing a working-day policy from the library's holiday facts. |
| `08_confidence.py` | Ranked candidate readings for an ambiguous phrase. |

## Related projects

- **[ovos-date-parser](https://github.com/OpenVoiceOS/ovos-date-parser)** is an older OVOS library with one function for each task. Its alpha releases call chronologia. In an OVOS skill, call chronologia directly: it reads dates, [says them](spoken.md) and [writes them for a screen](written.md).
- **[numtag](https://github.com/TigreGotico/numtag)** finds every number in a text. It returns typed mentions with their spans and exact values. chronologia reads the numbers of most languages through it.
- **[ovos-spec-tools](https://github.com/OpenVoiceOS/ovos-spec-tools)** implements the formal specifications of OVOS: templates, a locale loader, dialogs, language matching and a linter. chronologia loads its vocabulary files through it.
