# Troubleshooting: why did I get None or a wrong date

<!-- agent-hint
covers: how to find the reason that extract_timespan returned None, a leftover remainder or an unexpected date, using explain, extract_candidates and impossible=raise, and why a lone hour falls in the afternoon or a zone abbreviation gives no zone
source: chronologia/extract/explain.py, chronologia/extract/impossible.py, chronologia/extract/confidence.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/troubleshooting.md
see: docs/extraction-refusals.md, docs/extraction-confidence.md, docs/rulings.md, docs/transparency.md
-->

This page answers: why did my sentence give `None`, or a date that I did not expect?

Work through the checks in order. Each one uses a function that the library exports. The first check that explains the result is the answer.

All examples use one anchor, a Tuesday afternoon:

```python
from datetime import datetime
from chronologia import extract_timespan, extract_candidates, explain, ImpossibleDateError

anchor = datetime(2017, 6, 27, 13, 4)
```

## 1. Read the remainder

`extract_timespan` returns the leftover words with the span. A phrase that you expected to read fully, but that leaves words behind, shows what the engine did not understand.

```python
result = extract_timespan("meet me on thursday", "en", anchor)
print(result.span.start_datetime.date())   # 2017-06-29
print(repr(result.remainder))              # 'meet me'
```

## 2. Check for a date that cannot exist

`None` can mean that the phrase names a date that the calendar rejects. Pass `impossible="raise"` to learn the reason:

```python
print(extract_timespan("the 30th of february", "en", anchor))   # None
try:
    extract_timespan("the 30th of february", "en", anchor, impossible="raise")
except ImpossibleDateError as err:
    print(err.reason)   # February has no 30th
```

## 3. Check whether the phrase has a date in it

A sentence with no temporal word gives `None`, and so does a lone number with no marker:

```python
print(extract_timespan("without a date here", "en", anchor))   # None
print(extract_timespan("the 20", "en", anchor))                # None
```

`extract_candidates` lists the readings that the matcher saw. For a lone numeral the list is empty. See [rulings](rulings.md) for why a bare number is not a date.

## 4. Check the future preference

A date with no year takes the next occurrence. Said on 27 June 2017, "the 5th of june" has passed, so it names June 2018. This is the most common cause of a date that looks wrong.

```python
span = extract_timespan("the 5th of june", "en", anchor).span
print(span.start_datetime.date())   # 2018-06-05
```

Give the year in the phrase, or change the anchor, to name another occurrence. [Rulings](rulings.md) lists how each ambiguous phrase resolves.

## 5. See which reading won and which lost

`explain` shows the tokens, the winning construction and each loser with the reason it lost:

```python
trace = explain("the meeting on the 5th of june", "en", anchor)
print(trace.report().splitlines()[2])   # MATCH calendar_date span=(2, 7) slots={'DAY': '5', 'MONTH': 'june'} -> 2018-06-05
print(len(trace.winners))               # 1
```

A trace with no `MATCH` line means that no construction of the language matched. The locale may refuse the construction on purpose.

```python
print(len(explain("no date in this", "en", anchor).winners))   # 0
```

A time of the text can match and still stay in the remainder, because it belongs to another event. `left_out` gives the reason ([the full list](architecture.md#a-time-that-the-reading-leaves-out)):

```python
trace = explain("monday. we eat at 8", "en", anchor)
print([left.reason for left in trace.left_out])   # ['in another sentence']
```

## 6. Rank the other readings

`extract_candidates` lists the ranked readings with a confidence and the leftover text of each. The first one is what `extract_timespan` usually returns.

```python
for c in extract_candidates("june 2027", "en", anchor):
    print(c.construction, round(c.confidence, 3), repr(c.remainder), c.char_span)
# calendar_date 0.684 '' (0, 9)
# year_ref 0.457 'june' (5, 9)
```

A low confidence on the first reading means that the engine had a weaker choice than usual. The score is a rank, not a probability. See [confidence](extraction-confidence.md).

## 7. Check that the language ships the construction

The same phrase can work in one language and return `None` in another. A locale ships a construction only where a source attests it. Serbian reads "prošle sedmice" (last week), and it refuses "prošle nedelje" on purpose:

```python
print(extract_timespan("prošle nedelje", "sr", anchor))   # None
```

Look in `chronologia/locale/<code>/` for the word list that the phrase needs. The header of a neighbouring file says which source the locale used. [When the library returns nothing](extraction-refusals.md) explains how to tell a refusal from a bug, and [locale data files](locale-data.md) shows how to add a word.

## 8. Check the language code

An unknown code raises `NotImplementedError` that names the locale. A wrong text type raises `TypeError`. See [reading dates written by humans](extraction.md).

## 9. Check why a time falls in the afternoon

An hour from 1 to 12 with no am/pm word and no part of the day names two clock times, one in each half of the day. The engine takes the one that comes next after the anchor. This is the lone-hour rule. See ruling 17 in [rulings](rulings.md).

```python
print(extract_timespan("at 8", "en", datetime(2017, 6, 27, 15, 0)).span.start_datetime)   # 2017-06-27 20:00:00
print(extract_timespan("at 8", "en", datetime(2017, 6, 27, 3, 0)).span.start_datetime)    # 2017-06-27 08:00:00
```

The same words give 20:00 at 15:00 and 08:00 at 03:00. A word that names the day or the part of the day keeps the spoken hour:

```python
print(extract_timespan("tomorrow at 8", "en", anchor).span.start_datetime)            # 2017-06-28 08:00:00
print(extract_timespan("at 8 in the morning", "en", anchor).span.start_datetime)      # 2017-06-28 08:00:00
```

A lone twelve has two readings, noon and midnight. At 13:04 the next one is midnight, so "at 12" names the start of the next day. A locale can read a lone twelve as noon. German does: "um 12 Uhr" is noon, and a night word still gives midnight.

```python
print(extract_timespan("at 12", "en", anchor).span.start_datetime)                    # 2017-06-28 00:00:00
print(extract_timespan("um 12 Uhr", "de", anchor).span.start_datetime)                # 2017-06-28 12:00:00
print(extract_timespan("um zwölf Uhr nachts", "de", anchor).span.start_datetime)      # 2017-06-28 00:00:00
```

To name the hour without doubt, add the part of the day ("at 8 in the evening") or write the 24-hour clock ("at 20:00"). [Locale data files](locale-data.md#the-conventions-in-langjson) names the `lone_twelve_noon` setting.

## 10. Check a zone abbreviation

A clock time with a zone abbreviation that the locale lists reads as an aware time with a fixed offset. The abbreviation names one offset all year, so "EST" is UTC-5 in June too, although New York uses UTC-4 then. For a zone that follows daylight saving time, use a city and the word "time" ("3pm New York time"), or pass a zone to the resolver as [timezones](timezones.md) shows.

```python
est = extract_timespan("at 3pm EST", "en", anchor).span
print(est.start_datetime.isoformat())   # 2017-06-27T15:00:00-05:00
```

An abbreviation that names more than one zone is not in the list. "IST" can mean India, Israel or Ireland, so the engine does not choose. The time stays naive, and the abbreviation stays in the remainder:

```python
ist = extract_timespan("at 3pm IST", "en", anchor)
print(ist.span.start_datetime.tzinfo)   # None
print(ist.remainder)                    # IST
```

The listed abbreviations are in two places. The international codes (`CET`, `EST`, `PST`, `JST`, `UTC` and others) are in `chronologia/data/zone_codes.tab` and apply in every language, but only when the text writes the code in capitals beside lower-case words and the code follows the clock time ("à 18h EST"). A word that equals a code ("il est 18 heures") is not read as a zone. The names of one language are in the `clock_zone_<minutes>.voc` files of its locale, one file for each offset in minutes. For example, `clock_zone_-300.voc` of English holds `est` and `cdt`.

## When you think it is a bug

A span that is confidently wrong is a bug. Report it with the phrase, the language, the anchor, the result and the result that you expected. The report is most useful when it names a source for the expected result.

---
[← Confidence, candidates and explain](extraction-confidence.md) · [Home](index.md) · [Speaking dates, times and years →](spoken.md)
