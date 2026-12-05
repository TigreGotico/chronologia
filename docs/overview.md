# Overview

<!-- agent-hint
covers: spans and their basis, what the library refuses to compute, the topic of each guide, citations, how correctness is checked, related projects, license
source: chronologia/__init__.py:__all__, LICENSE
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/overview.md
see: README.md, docs/index.md, docs/getting-started.md, docs/transparency.md
-->

This page answers: what are the main ideas of chronologia, and which guide covers each topic?

This page gives the main ideas of chronologia on one page. [getting-started.md](getting-started.md) teaches them step by step.

The public names are in `chronologia.__all__`. The library is in alpha. Signatures can change before a 1.0 release, so pin a version if you need stability.

`extract_timespan` returns `None` when the text holds no date. Guard before you unpack text you do not control:

```python
from datetime import datetime
from chronologia import extract_timespan

result = extract_timespan("no date here", "en", datetime(2024, 1, 1))
if result is not None:
    span, _ = result
```

## Spans, not instants

When someone says "June 2027", they mean the whole month, not one instant at midnight on the 1st. Every answer is a **span** with a start and an end. A day is a day wide and a month is a month wide. "The Jurassic" is fifty-eight and a half million years wide, and it starts about 201.6 million years ago:

```python
from chronologia import lookup

jurassic = lookup("jurassic")
print(jurassic.span.start.year)   # -201598050
print(jurassic.span.end.year)     # -143098050
```

Every span also carries a one-word label for its **basis**. The basis says how the library knows the span:

- `"exact"`: computed from an exact rule.
- `"tabulated"`: looked up in a published table. The Jurassic above is `tabulated`, because it comes from the official geological chart with its uncertainties.
- `"reconstructed"`: pieced together by historians.
- `"predicted"`: a guess about a future that nobody has decided yet.

One idea powers the rest. Every day that has ever existed gets a plain number, its **Julian Day Number**. Any of the eighteen built-in calendars can talk to any other by meeting at that number.

A word such as "morning" is also a span, and it depends on culture, not on the sun. English splits afternoon from evening at 18:00. Spanish runs one *tarde* through to 20:00:

```python
from datetime import date
from chronologia import daypart_span

tuesday = date(2027, 6, 8)
print(daypart_span(tuesday, "afternoon").end.isoformat())            # 2027-06-08T18:00:00
print(daypart_span(tuesday, "tarde", region="es").end.isoformat())  # 2027-06-08T20:00:00
```

## What it refuses to do

Some dates cannot be computed by anyone. The library does not pretend otherwise. A span's width and basis always tell the truth about what is knowable.

- **Moon-sighting months**. The religious Islamic month begins when witnesses *see* the new crescent. A future sighting has not happened. The answer is a two-day span labelled `predicted`. The *civil* calendar of Saudi Arabia is an official published table, so the library includes it as a table, as far as the table goes.
- **The Chinese calendar beyond its tables**. The Hong Kong Observatory tables make it exact from 1901 to 2099. Beyond that the true calendar needs astronomy, so the library stops.
- **Calendars that nobody controlled**. Before Julius Caesar, Roman priests added days for political reasons. No software can recover decisions that were never rules. The library supports the reconstructions of historians as reconstructions, with their uncertainty in view.
- **Dates that do not exist**. "29 February 2017" returns `None`, not 1 March. Pass `impossible="raise"` to get an `ImpossibleDateError` that names the reason.

## What each guide covers

| Topic | What you get | Guide |
|---|---|---|
| Who is this for? | Worked programs for archivists, historians, archaeologists, faith communities, astronomers, engineers and voice assistants. | [audiences](audiences.md) |
| Reading human dates | `extract_timespan` turns a phrase into a span. Also durations, recurrences, candidates with character offsets, and how the vocabulary of a language works. | [extraction](extraction.md) |
| Speaking dates | `chronologia.spoken` writes a date, a clock time and a year as words. The page lists the languages with writer data. | [spoken](spoken.md) |
| Troubleshooting | Why a phrase gave `None` or an unexpected date, with a check for each cause. | [troubleshooting](troubleshooting.md) |
| Calendars | Eighteen calendars beside the Gregorian: Julian, Revised Julian, Hebrew, Islamic, Solar Hijri, Chinese (1901 to 2099), Coptic, Ethiopian, Armenian, Berber, ancient Egyptian, Maya Long Count, French Republican, Bahá'í and ISO week. The Islamic calendar has an arithmetic form and the Saudi Umm al-Qura table. | [calendars](calendars.md) |
| Calendar reforms | Thirteen timelines: Rome, Britain, Sweden, Russia, Greece, Japan, and the days that Samoa, the Philippines and Alaska deleted or lived twice. Ask for a deleted day and you get a typed `NeverExisted`. | [timelines](timelines.md) |
| Deep time | The geological chart (170 entries) and ten regional archaeological ages. A British Late Bronze Age is not a Mesopotamian one. Radiocarbon ages calibrate through the published curve. | [deep-time](deep-time.md) |
| Eras and rulers | BC/CE, Anno Mundi, Byzantine and Hijri years, Holocene, Unix time, Julian Day and Before Present. Regnal years: nengō, Roman consuls and three Egyptian chronologies. Roman Kalends, Nones and Ides in twelve locales. | [eras-and-rulers](eras-and-rulers.md) |
| Recurrence | RFC 5545 RRULE: "every third Tuesday", Labor Day, Friday the 13th. A rule that names a date no year has raises an error. | [recurrence](recurrence.md) |
| Events | A spoken sentence into a calendar entry, and iCalendar files in both directions. | [events](events.md) |
| Civil holidays | Holidays for more than 250 jurisdictions as computed rules with observed-shift policies. Some of them carry subdivisions, and Portugal goes down to municipal depth (about 300 concelhos). | [civil-holidays](civil-holidays.md) |
| Sun, moon and seasons | Sunrise, sunset, twilights, unequal hours and prayer times. Moon phases, solstices and equinoxes. Local mean time, leap seconds and the French Revolution's 10-hour clock. | [sun-moon-and-seasons](sun-moon-and-seasons.md) |
| Timezones | Any `zoneinfo` zone as a timeline, with fall-back and spring-forward handled as typed answers. | [timezones](timezones.md) |
| Beyond Earth | Mars Sol Date, Coordinated Mars Time and the Darian calendar. Cosmology: a Big Bang epoch as a span, the Hubble tension and Sagan's Cosmic Calendar. | [mars-and-beyond](mars-and-beyond.md) |
| Comparison | A differential benchmark against `dateparser` and `dateutil` on the hand-derived corpora of the repository. | [benchmarks](benchmarks.md) |

The [`examples/`](../examples/) directory holds eight self-checking scripts. Run one with `python examples/01_extract_basics.py`.

Every algorithm and every number in the data files comes from a cited published source. The citations sit in the module docstrings and the data-file headers. Where sources disagree, both versions ship under different names. Where sources are silent, the library says so.

## How correctness is checked

AI wrote and orchestrated chronologia, and a human maintainer directs and reviews it. No single maintainer speaks all the languages, so the method has to carry the correctness. Every algorithm comes from a named source. Every gold test value comes from hand arithmetic or an independent source, never from the code under test.

Where no citable source exists, the library refuses and documents the gap. Each language has a corpus of real phrases with hand-derived spans. A parity test checks every language against English span for span. [docs/transparency.md](transparency.md) lists the checks.

## Related projects

- **[ovos-date-parser](https://github.com/OpenVoiceOS/ovos-date-parser)** is the voice-facing layer. It builds on chronologia and adds what an assistant needs: saying a date aloud and session handling.
- **[numtag](https://github.com/TigreGotico/numtag)** finds every number in a text. It returns typed mentions with their spans and exact values. chronologia reads the numbers of most languages through it.
- **[ovos-spec-tools](https://github.com/OpenVoiceOS/ovos-spec-tools)** implements the OVOS formal specifications (template expander, locale loader, dialog renderer, language matcher, linter). chronologia loads its vocabulary files through it.

## License

Apache-2.0 © TigreGotico

---
[← Who is this for?](audiences.md) · [Home](index.md) · [Getting started →](getting-started.md)
