# Reading dates written by humans

<!-- agent-hint
covers: what extract_timespan returns, which languages it reads, what raises and how the pages on extraction fit together
source: chronologia/extract/, chronologia/locale/
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction.md
see: docs/index.md, docs/extraction-dates.md, docs/architecture.md
-->

This page answers: how do I turn a phrase into a span, and where is each kind of phrase explained?

`extract_timespan` finds the date in a sentence and gives the stretch of time that it names:

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

result = extract_timespan("Lunch with Ana next friday at noon.", "en", anchor)
print(result.span.start_datetime)   # 2027-06-11 12:00:00
print(result.span.end_datetime)     # 2027-06-11 12:01:00
print(result.remainder)             # Lunch with Ana
print(result.span.basis)            # exact
```

The `anchor` is the moment that counts as the present. The span starts at the first instant of the reading and ends at the first instant after it. A clock time without seconds is a one-minute span.

A phrase can use the month names of another calendar:

```python
from chronologia import extract_timespan
from datetime import datetime

anchor = datetime(2024, 1, 1)   # what "now" means for relative phrases

span, remainder = extract_timespan("the 15th of Ramadan 1446", "en", anchor)
print(span.start_datetime.date())   # 2025-03-15
print(remainder)                    # the
```

The 15th of the Islamic month Ramadan in the Hijri year 1446 is the 15th of March 2025, computed, not looked up. The Islamic month name is read straight from the English vocabulary. You do not have to tell the library which calendar the phrase is in.

## What comes back

`extract_timespan(text, lang, anchor)` returns either `None` (nothing matched) or a `DateSpanResult`, a named 2-tuple of `(span, remainder)`. You can unpack it (`span, remainder = extract_timespan(...)`), index it (`result[0]`), or read the named fields (`result.span`, `result.remainder`), all three access the same two values:

- **`span`** is a [`DateSpan`](getting-started.md), a half-open interval, *not* a single instant. A phrase names a stretch of time, and the span's **width** is that stretch. "June 2027" is a month wide. "3 pm" is a minute wide. This is the whole reason the function exists: it never invents a precision the speaker did not give.
- **`remainder`** is the leftover text the parse did not consume, the words around the date. So a caller can see what was and was not a date.

Check for `None` before you unpack a text that you do not control:

```python
result = extract_timespan("no date here", "en", anchor)
if result is not None:
    span, remainder = result
```

A program that needs one instant for a part of the day uses `moment`, which gives the middle of "tomorrow morning". [Time-of-day dayparts](extraction-clocks.md#time-of-day-dayparts-this-morning-yesterday-morning-tonight) shows it.

## Supported languages

Pass the ISO code of a language as the `lang` argument. Each code corresponds to a vocabulary bundle under `chronologia/locale/<code>/`. Asking for a code with no bundle raises `NotImplementedError` naming the missing locale. [languages/index.md](languages/index.md) lists every locale with the features that it reads and the page of its sources.

English carries the widest grammar. Coverage of the more specialised constructions (regnal years, classical Roman date formulas, deep-time eras) varies by language and is noted where it applies.

## Where each kind of phrase is explained

| Phrase | Page |
|---|---|
| "the 15th of Ramadan 1446", "third quarter", "3 days before christmas" | [Dates, periods and offsets](extraction-dates.md) |
| "easter", "eid", "mother's day" | [Holidays by name](extraction-holidays.md) |
| "at 8", "yesterday morning", "3pm UTC" | [Clocks, parts of the day and time zones](extraction-clocks.md) |
| "from june 5th to june 12th", "until friday", "since 2010" | [Ranges and open-ended ranges](extraction-ranges.md) |
| "an hour and a half" | [Lengths of time](extraction-durations.md) |
| a sentence with more than one date | [Every date in a text](extraction-mentions.md) |
| "in 5 business days", without the holidays of one country | [Business days](extraction-dates.md#business-days-in-5-business-days-the-next-working-day) |
| "every other week", "daily for two weeks" | [Recurring phrases](extraction-recurrence.md) |
| a phrase that gives `None` | [When the library returns nothing](extraction-refusals.md) and [Troubleshooting](troubleshooting.md) |
| how sure the reading is, the other readings | [Confidence, candidates and explain](extraction-confidence.md) |
| saying a date back as words | [Speaking dates, times and years](spoken.md) |
| how the engine works inside | [How the extraction pipeline works](architecture.md) and [Locale data files](locale-data.md) |

## What goes in, and what raises

Every extractor, `extract_timespan`, `extract_timespans`, `extract_duration`, `extract_recurrence`, `extract_candidates`, `extract_event`, takes text as a `str`. Handing one anything else is a mistake in the calling program. It raises a `TypeError` naming the contract rather than letting an internal error surface further down. Text the library cannot read is a different matter. The empty string, a whitespace run and a sentence with no date in it all return the empty result of the extractor. That result is `None` for the extractors that return a single value, and an empty list for the ones that return several.

```python
from chronologia import extract_timespan

assert extract_timespan("", "en") is None
assert extract_timespan("the quick brown fox", "en") is None

try:
    extract_timespan(None, "en")
except TypeError as err:
    print(err)
# extract_timespan() reads text: expected str, got NoneType; unreadable text returns the empty result rather than raising
```

```python
from chronologia import extract_timespan
from datetime import datetime

june, _ = extract_timespan("june 2027", "en", datetime(2024, 1, 1))
print(june.width, "|", june.resolution.name)   # 30 days, 0:00:00 | MONTH

three_pm, _ = extract_timespan("3 pm", "en", datetime(2024, 1, 1))
print(three_pm.width)                           # 0:01:00
```

## Language tags

The extractors, the writers of `chronologia.spoken`, `dayparts.lookup` and `CivilHoliday.display_name` accept any spelling of a BCP-47 language tag. Case and separator do not matter: `en-US`, `en_us` and `EN-us` name the same language. Script, variant and extension subtags are accepted and ignored. The package linguatag reads the tag, so legacy and alternate codes resolve to the locale that serves them: `iw` reads as `he`, `tl` as `fil`, `in` as `id`, `cmn` as `zh` and `no` as `nb`.

The region subtag stays in force. `en-GB` reads the numeric date `03/04/2026` as 3 April, `en-US` reads it as 4 March, and `pt-BR` and `pt-PT` count the short and the long scale. When the language of a tag has no locale, the first subtag that the caller wrote is used: `ar-arz` reads as `ar`, and `zh-yue-HK` as `zh-hk`. A locale of a macrolanguage serves only its default member, so `rwr` reads as `mwr` and `dhd` has no locale. A text that is not well formed after the region keeps the region: `en-GB-SoniaNeural` reads as `en-GB`. A tag whose language has no locale raises `NotImplementedError` in the extractors and `UnsupportedForm` in the writers. A tag is resolved once and cached.

---
[← Who is this for?](audiences.md) · [Home](index.md) · [Dates, periods and offsets →](extraction-dates.md)
