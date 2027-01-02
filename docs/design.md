# Design: the developer's tour

<!-- agent-hint
covers: the day number that joins all calendars, the value types and what the library refuses to do
source: chronologia/astrodate.py, chronologia/__init__.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/design.md
see: docs/getting-started.md, docs/extraction.md
-->

This page answers: how is chronologia built, and what does it refuse to do?

This is the one page written for someone who wants to build *on* the library rather than just use it. It explains how the pieces fit, why the boundaries are drawn where they are, and, most importantly, what the library will never do and why. Even here, the rule is plain words first, precision second.

## The one architectural idea: everything meets at the JDN

Each day has one number, the **Julian Day Number** (JDN). [Getting started](getting-started.md#the-one-big-idea-give-every-day-a-number) explains it. Every calendar, timeline, era and regnal sequence converts only its own labels to a day number and back. Nothing converts directly to anything else.

```mermaid
flowchart LR
    H["Hebrew<br/>5786-07-01"] <--> N(("day number<br/>2460942"))
    N <--> G["Gregorian<br/>2025-09-23"]
    N <--> J["Julian<br/>2025-09-10"]
    N <--> C["Coptic<br/>1742-01-13"]
```

`to_jdn` leads to the day number, and `from_jdn` leads back. For the Gregorian calendar, the two functions are `gregorian_to_jdn` and `jdn_to_gregorian`. This code makes the values of the diagram:

```python
from chronologia import CALENDARS, jdn_to_gregorian

day = CALENDARS["hebrew"].to_jdn(5786, 7, 1)
print(day)                                   # 2460942
print(jdn_to_gregorian(day))                 # (2025, 9, 23)
print(CALENDARS["julian"].from_jdn(day))     # (2025, 9, 10)
print(CALENDARS["coptic"].from_jdn(day))     # (1742, 1, 13)
```

This has three results. Conversions **compose** for free (Hebrew → JDN → Chinese needs no Hebrew↔Chinese code). Duration math is **always safe**, because it happens on the integer line where there are no gaps or reforms. And each calendar is **independently testable** against its own cited source, since it only has to get its own JDN round-trip right.

### Under the hood: the JDN plumbing

The guides speak entirely in objects: `Calendar.date(...)` returns an `AstroDate`, `Calendar.from_astro(...)` returns a `CalendarDate`, and the same `date`/`from_astro` pair sits on `Timeline`. Those objects are a thin layer over two integer functions that every calendar has: a raw `to_jdn(year, month, day) -> int` and its inverse `from_jdn(jdn) -> (year, month, day)`. The free functions `gregorian_to_jdn` and `jdn_to_gregorian` serve the reference calendar. `Calendar.date` and `Calendar.from_astro` are exactly this composition:

```python
from chronologia import CALENDARS, AstroDate, gregorian_to_jdn, jdn_to_gregorian

cal = CALENDARS["hebrew"]

# What Calendar.date does internally: label -> JDN -> Gregorian instant.
jdn = cal.to_jdn(5786, 7, 1)
assert AstroDate(*jdn_to_gregorian(jdn)) == cal.date(5786, 7, 1)

# What Calendar.from_astro does internally: Gregorian instant -> JDN -> label.
y, m, d = cal.from_jdn(gregorian_to_jdn(2025, 9, 23))
assert (y, m, d) == (5786, 7, 1)
```

The integer layer stays public and documented. It is the composition point for everything, and duration math lives there, but application code should use the objects. This is the one place the guides show the JDN threading directly. Everywhere else, objects go in and objects come out.

## The type system

Four value types carry all temporal information. All are frozen (immutable) and compare by value.

### AstroDate, an unbounded point

`AstroDate` is a `datetime` whose year can be any integer. It cannot subclass `datetime` (the year bounds are exactly what it escapes). So it duck-types the whole `datetime` public API instead, `weekday`, `isoformat`, `replace`, `timedelta` arithmetic, and comparisons that interoperate with real `date` and `datetime` values. It uses **astronomical year numbering** (1 BC is year 0) and is proleptic Gregorian for its own field math. It carries *no* uncertainty tag: a point is a point. Width lives in the next type.

### DateSpan, a half-open stretch, and the error bar

`DateSpan` is a half-open interval `[start, end)` of two `AstroDate` values, and it is the primitive result of the whole system. The **width is the uncertainty**: [Getting started](getting-started.md#datespan-a-stretch-of-time) shows why. Points, imprecise references, durations, seasons and eras all use this one type. The library *computes* `DateTimeResolution` from the width and never stores it separately, so the two cannot disagree.

### basis, a small lattice of trust

[Getting started](getting-started.md#basis-where-an-answer-came-from) explains the four values. They are ordered by increasing doubt:

```
exact  <  tabulated  <  { reconstructed , predicted }
```

The last two are *peers*: one looks at the past, one at the future, and neither is more certain than the other. Combining bases takes the least certain of the inputs:

```python
from chronologia import combine_basis

print(combine_basis("reconstructed", "predicted"))  # reconstructed
```

`exact` is the identity element, so `combine_basis("exact", x)` is just `x`. When the two differing peers meet, the result is a stable canonical representative (`reconstructed`), documented, not meaningful.

### WideDuration, a width that overflows timedelta

`timedelta` caps at about ±2.74 million years, but a geological span is tens of millions. So `DateSpan.width` returns a plain `timedelta` whenever the interval fits, byte-identical to `end - start`, and a `WideDuration` only when it would otherwise overflow:

```python
from datetime import timedelta
from chronologia import lookup

width = lookup("jurassic").span.width
print(type(width).__name__, width.years)  # WideDuration 58500000
print(width > timedelta(days=999))  # True
```

`WideDuration` is orderable and equality-comparable against both other `WideDuration` values and ordinary `timedelta`, so a geological width and a human-scale width compare cleanly.

## The scope boundary: exact, tabulated, or out

The registry draws a deliberate three-way line, and understanding it explains almost every "why isn't X included?" question.

- **Arithmetic → shipped as `exact`**. A calendar can reduce to a deterministic rule, such as the Hebrew molad or the Coptic leap cycle. Then the library computes it exactly in any century, forward or backward.
- **Observational-but-published → shipped as `tabulated`, bounded**. Some calendars need observation to find their month starts (crescent sighting, new moon plus solar term, an equinox). If an authority *publishes* an official table for such a calendar, the library ships that table. It is exact inside its range and raises a `CalendarRangeError` outside it, often naming a `fallback` rule-based calendar to degrade to.

```python
from chronologia import CALENDARS, CalendarRangeError

try:
    # before the table starts
    CALENDARS["umm_al_qura"].date(1200, 1, 1)
except CalendarRangeError as error:
    print(error.fallback)
    # islamic_civil
```

- **Neither rule nor citable table → left out, on purpose**. The library excludes the Burmese and Javanese lunisolar calendars. No single canonical source pins both their rule and dates to test it with. So shipping them would mean inventing the gap. Inventing is worse than omitting.

The guiding rule for every entry: an algorithm or table is transcribed from a downloaded, cited canonical source, never from another conversion library. Where sources disagree, both versions ship under different keys (the arithmetic `bahai` and the equinox `badi_2015`). Where sources are silent, the library says so.

## The timeline model

Calendars are pure proleptic bijections. They never jump. Civil *label mappings* jump, because popes and parliaments decreed it. A `Timeline` keeps these separate. It is an ordered list of `TimelineSegment`s, which say what calendar was in force over each stretch of JDN.

It also holds a tuple of one-time `Discontinuity` events. Each has a `DiscontinuityKind`: `SKIP`, `REPEAT`, `INSERT` or `RELABEL` (see [timelines.md](timelines.md)). A non-existent label returns a typed `NeverExisted` rather than raising, and the default timeline (`proleptic(key)`) has zero discontinuities, so opting in is explicit. The boundary rule mirrors the scope boundary above: predictable from the calendar's own law → it belongs to the calendar. It took a human decree → it belongs to a timeline.

## The data-file format: facts only

Every shipped table is a plain text file with a `#`-comment header carrying its provenance and metadata, then whitespace- or tab-separated data rows. The header is machine-read for a handful of `# name: value` keys and human-read for everything else. A calendar table looks like this:

```
# tabulated-calendar v1
# key: umm_al_qura
# basis: tabulated
# fallback: islamic_civil
# month_count: 12
# source: official KACST Umm al-Qura table as published by R. H. van Gent …
# retrieved: 2026-07-21
# coverage: AH 1356-01 .. AH 1500-12 (last row 1501 1 is the terminal sentinel)
# columns: year month leap jdn_start
1356 1 0 2428607
1356 2 0 2428636
1356 3 0 2428665
```

The design principle is that the data file holds **only transcribed facts and their citation**, no logic, no interpolation. The last row of a calendar table is a *terminal sentinel*, the start of the month after the last real one. It gives the final month's length without extrapolation. The leap-second and geological-chart files follow the same shape: a cited header, then rows.

## The representability story: what can never be supported

This is the most important design decision in the library, and it is a decision about *honesty*. Three kinds of date are structurally unsupportable, and the library refuses to fake any of them.

1. **The computed sky**. A calendar whose future months depend on an astronomical computation that the library does not carry (the Chinese calendar before 1901 and after 2099) stops at its table. It does not drift. There is a documented opt-in, `register_event_provider`, for an application that *has* an ephemeris, but the core ships none.

2. **The observed sky**. A month that begins only when a human *sees* the new crescent cannot be known in advance. For a future religious Islamic month the answer is a two-day span labelled `predicted`, never a fake exact date. The library includes the published Saudi civil table because it *is* published, as a table, as far as it goes.

3. **Human decisions that were never rules**. Before Julius Caesar, Roman priests inserted days for political reasons. No software can recover a decision that was never a rule. Such reconstructions are supported *as* reconstructions, wearing their basis openly, never as computed fact.

The same discipline governs the reading side, where it is felt most often. A locale ships a construction only where a source attests the surface form. Where sources conflict or none names a form, the phrase returns `None` rather than the reading that looks most European. Georgian ships no week duration unit because one word carries both "week" and "Sunday" and no source separates them.

Macedonian has no minutes-to-the-hour clock because its style guides count only forward. A wrong span is worse than no span. A wrong span that leaves a stranded fragment behind is still a wrong answer, see [when a language declines a phrase](extraction-refusals.md#when-a-language-declines-a-phrase).

One sentence covers all of it. The whole library upholds this invariant: **a span's width and basis always tell the truth about what is knowable.**

The day number, the value types and the scope boundaries exist to keep that promise.

## Reference: the registries

| registry | holds | keyed by |
|---|---|---|
| `CALENDARS` | arithmetic and tabulated calendars | short calendar name |
| `ERAS` | year-numbering conventions | era name |
| `REGNAL_SEQUENCES` | successions of reigns | sequence name |
| `DAY_CYCLES` | the week and its cousins | cycle name |
| `DAY_SUBDIVISIONS` | alternative divisions of the day | subdivision name |
| `YEAR_CYCLES` | cycles of years, as the sexagenary cycle | cycle name |
| `UNEQUAL_HOUR_SYSTEMS` | systems that divide daylight and night into twelve hours each | system name |
| `CLOCK_CONVENTIONS` | clocks counted from sunset or sunrise | convention name |
| `TIMELINES` | jurisdictions' calendar reforms | jurisdiction key |
| `PERIODS` | named periods, as the geological eras (see [deep-time.md](deep-time.md)) | period name |
| `COSMIC_PERIODS` | named periods of the early universe | period name |
| `COSMOLOGIES` | parameter sets for cosmic time | model name |
| `AXES` | day axes, as the Earth day and the Mars sol | axis name |
| `MISSION_ERAS` | spacecraft mission clocks | mission name |
| `CONVENTIONS` and `ASR_METHODS` | prayer-time angle conventions and afternoon-prayer shadow methods | method name |

Every entry converts through the day number, and every shipped number traces to a cited source. [Public names](reference.md) lists everything else that the package exports. To list every dict that the package exports, registries included, run `python -c "import chronologia as c; print(sorted(n for n in dir(c) if n.isupper() and not n.startswith('_') and isinstance(getattr(c, n), dict)))"`.

---
[← Public names](reference.md) · [Home](index.md) · [Benchmarking chronologia against other date parsers →](benchmarks.md)
