# Recurring phrases

<!-- agent-hint
covers: how extract_recurrence turns phrases such as every friday or daily for two weeks into RFC 5545 rules
source: chronologia/recurrence.py, chronologia/extract/nseries.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-recurrence.md
see: docs/recurrence.md, docs/extraction.md
-->

This page answers: how does a phrase that repeats become a rule, and which phrases give no rule?

## How often? `extract_recurrence`

A recurring phrase ("every friday", "the first monday of every month") maps onto the RFC 5545 [`Recurrence`](recurrence.md) of the library. This is the *same* rule object that you expand into concrete dates with `occurrences`. `extract_recurrence` returns that rule and the leftover text.

```python
from chronologia import extract_recurrence, occurrences
from chronologia.astrodate import AstroDate

rule, remainder = extract_recurrence("every other week", "en")
assert rule.to_string() == "FREQ=WEEKLY;INTERVAL=2"
assert remainder == ""

# "first monday of every month" is an ordinal-weekday monthly rule ...
rule, _ = extract_recurrence("first monday of every month", "en")
assert rule.to_string() == "FREQ=MONTHLY;BYDAY=1MO"
# ... and it is a real Recurrence, so you can expand it into dates
first_three = list(occurrences(rule, AstroDate(2025, 1, 1), count=3))
assert [d.start.day for d in first_three] == [6, 3, 3]   # Jan/Feb/Mar 2025

# a one-off reference is not a recurrence
assert extract_recurrence("next friday", "en") is None
```

The return is a `RecurrenceResult`, a named 2-tuple. Unpack it as `recurrence, remainder`, index it (`[0]`/`[1]`), or read `result.recurrence` / `result.remainder`.

**Every working day** is a weekly rule for Monday to Friday. The words come from `marker_weekday.voc`, and an entry can have more than one word:

```python
workweek = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
for lang, phrase in [("en", "every weekday"), ("en", "every working day"),
                     ("es", "todos los días laborables"), ("it", "ogni giorno feriale"),
                     ("pt", "todos os dias úteis"), ("ca", "cada dia feiner"),
                     ("gl", "cada día laborable"), ("fr", "tous les jours de semaine")]:
    assert extract_recurrence(phrase, lang)[0].to_string() == workweek

# a count of a multi-word working-day noun gives no rule; the one-word class
# noun keeps its interval reading
assert extract_recurrence("cada 3 días laborables", "es") is None
assert extract_recurrence("every other weekday", "en")[0].to_string() == (
    "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR")
```

The dictionaries define a working day as a day of work that is not a holiday. Monday to Friday is the business day of this library ([ruling 39](rulings.md)), and the rule does not skip public holidays. A count or an ordinal before the multi-word noun gives no rule. For a count of two you can build the rule yourself: `FREQ=DAILY;INTERVAL=2;BYDAY=MO,TU,WE,TH,FR` ([ruling 41](rulings.md)). "Every 2 weekdays" is a different rule: all five days of every second week. A rule after "and" still reads, and the count stays in the remainder: "every 2 working days and every monday" is every Monday.

A working day can also include Saturday, and this reader never counts it. French labour law counts it as a `jour ouvrable`. Italian `feriale` has both uses: the opening days of an office are Monday to Friday, and a parking sign for `giorni feriali` includes Saturday ([LeGes 2019/3](https://leges.weblaw.ch/it/legesissues/2019/3/l-aggettivo--sabatal_9eeef47eaa.html)). To include it, say "every monday to saturday".

**Working days and the other days** are every day. "Every working day and weekend" gives a daily rule. "And holidays" (`marker_weekday_rest.voc`) and "or not" (`marker_weekday_or_not.voc`) also give a daily rule in es, it, pt, fr, ca and gl, and not in other languages. "And not", "and weekends off" and "and every second weekend" leave days out, so the rule stays Monday to Friday. A word such as "closed" or "excluded" after "and holidays" does not stop the daily rule, and stays in the remainder ([#1999](https://github.com/TigreGotico/chronologia/issues/1999)):

```python
assert extract_recurrence("todos los días laborables y festivos", "es")[0].to_string() == "FREQ=DAILY"
assert extract_recurrence("every weekday and weekend", "en")[0].to_string() == "FREQ=DAILY"
assert extract_recurrence("todos los días laborables y no festivos", "es")[0].to_string() == workweek
```

**Date-anchored recurrence** reuses the single-span engine to read the date part. So "every 10th of may" and "every year on may 10" both fold into a `BYMONTH`/`BYMONTHDAY` yearly rule. "the 10th of every month" into a monthly one, no extra date grammar, only composition:

```python
from chronologia import extract_recurrence

assert extract_recurrence("every 10th of may", "en")[0].to_string() == (
    "FREQ=YEARLY;BYMONTH=5;BYMONTHDAY=10")
assert extract_recurrence("the 10th of every month", "en")[0].to_string() == (
    "FREQ=MONTHLY;BYMONTHDAY=10")
```

**A clock pin** ("at 9", "at 9:30", "at noon") folds onto the rule as `BYHOUR` (and `BYMINUTE`), the one civil time-of-day a recurring rule *does* carry:

```python
assert extract_recurrence("daily at 9", "en")[0].to_string() == (
    "FREQ=DAILY;BYHOUR=9")
assert extract_recurrence("every wednesday at 9:30", "en")[0].to_string() == (
    "FREQ=WEEKLY;BYDAY=WE;BYHOUR=9;BYMINUTE=30")
```

**A trailing bound** folds onto the rule: an `until` marker plus a date sets `UNTIL` ("every friday until june"). A `for` marker plus a fixed-width duration sets `COUNT`. `COUNT` is the number of occurrences that the duration spans at the frequency of the rule: "daily for two weeks" → `COUNT=14` and "every monday for 6 weeks" → `COUNT=6`. An interval steps through the duration from its first day: "every 2 days for 10 days" is days 0, 2, 4, 6 and 8, so `COUNT=5`. A rule with weekdays counts each of them: "every weekday for 2 weeks" → `COUNT=10` and "every monday and friday for 2 weeks" → `COUNT=4`. Put the clock before the length ("every weekday at 7 for 2 weeks"). The bound takes the words that follow it, so a clock or a title after it is lost ([#2001](https://github.com/TigreGotico/chronologia/issues/2001)).

A calendar length ("daily for a month") counts from `anchor`, the `datetime` that you pass as `extract_recurrence(text, lang, anchor)`. So does a length that is no whole number of weeks, in a rule with weekdays: "every weekday for 10 days" is 6 to 8 dates, by the day it starts on. Without an `anchor`, such a length stays in the remainder. A length of less than a week always stays in the remainder of a rule with weekdays, because "a workshop every monday for 2 days" gives the length of the workshop. A length with more than 100,000 dates stays there too. When the text names another start day ("every day starting march 1 for a month"), that count would be wrong. So the bound stays in the remainder and the rule has no `COUNT`. Both markers may be **multi-word** and **postposed**, the marker following the date/duration rather than leading it, because languages express these bounds either way:

```python
# multi-word leading for-marker (Romanian "timp de", Russian "в течение")
assert extract_recurrence("fiecare vineri timp de 6 săptămâni", "ro")[0].to_string() == (
    "FREQ=WEEKLY;COUNT=6;BYDAY=FR")
# postposed for-marker (Estonian "<duration> jooksul")
assert extract_recurrence("iga esmaspäev 6 nädala jooksul", "et")[0].to_string() == (
    "FREQ=WEEKLY;COUNT=6;BYDAY=MO")
```

An **explicit occurrence count**, a trailing "`<N>` times" on an otherwise complete rule, sets `COUNT` directly, the RFC 5545 total:

```python
assert extract_recurrence("every day 3 times", "en")[0].to_string() == "FREQ=DAILY;COUNT=3"
assert extract_recurrence("daily 5 times", "en")[0].to_string() == "FREQ=DAILY;COUNT=5"
assert extract_recurrence("every monday 4 times", "en")[0].to_string() == (
    "FREQ=WEEKLY;COUNT=4;BYDAY=MO")
```

A *rate*, "`<N>` times a `<period>`", "twice a week", is different: it names occurrences *per period*, which RFC 5545 has no part for. So it returns `None` rather than a fabricated rule. "0 times" is degenerate (no occurrences) and is likewise declined, left in the remainder rather than emitted as `COUNT=0`:

```python
assert extract_recurrence("3 times a day", "en") is None
assert extract_recurrence("twice a week", "en") is None
```

**An interval that is not whole** gives no rule. RFC 5545 defines `INTERVAL` as a positive integer, and "every 2 days" is not what "every two and a half days" says. A number of times that is not whole ("every day 2.5 times") stays in the remainder, and the rule has no `COUNT`. For days and weeks, `extract_duration` still reads the length:

```python
from datetime import timedelta
from chronologia import extract_duration, extract_recurrence

text = "every two and a half days"
assert extract_recurrence(text, "en") is None
assert extract_duration(text, "en").duration == timedelta(days=2, hours=12)
```

**"every quarter"** is a calendar quarter, three months, so it reads as the same `MONTHLY;INTERVAL=3` rule as the lone `quarterly` adverb. "Every other quarter" is every sixth month:

```python
assert extract_recurrence("every quarter", "en")[0].to_string() == "FREQ=MONTHLY;INTERVAL=3"
assert extract_recurrence("quarterly", "en")[0].to_string() == "FREQ=MONTHLY;INTERVAL=3"
assert extract_recurrence("every other quarter", "en")[0].to_string() == (
    "FREQ=MONTHLY;INTERVAL=6")
```

**Holidays** recur too. A *fixed*-date holiday becomes a real yearly rule. A *movable* feast (Easter, the Islamic `eid` feasts…) has no RFC 5545 rule. So it becomes a [`HolidayRecurrence`](recurrence.md), an object that still expands to real dates but refuses to serialize to a rule string:

```python
from chronologia.recurrence import HolidayRecurrence

assert extract_recurrence("every christmas", "en")[0].to_string() == (
    "FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=25")

movable, _ = extract_recurrence("every easter", "en")
assert movable == HolidayRecurrence("easter")
```

Like the others it is data-driven across languages. The weekday names, the `every` marker and the unit words come from the locale:

```python
from chronologia import extract_recurrence

assert extract_recurrence("cada viernes", "es")[0].to_string() == "FREQ=WEEKLY;BYDAY=FR"
assert extract_recurrence("jeden wochentag", "de")[0].to_string() == (
    "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR")
assert extract_recurrence("toutes les deux semaines", "fr")[0].to_string() == (
    "FREQ=WEEKLY;INTERVAL=2")
```

## Bounded recurrence: UNTIL and COUNT

[`extract_recurrence`](recurrence.md) folds a trailing bound onto the rule. An `until` / `till` marker plus a date sets `UNTIL`. A `for` marker plus a fixed-width duration sets `COUNT`. `COUNT` is the number of occurrences that the duration spans at the frequency of the rule. 14 days of a daily rule is 14 hits, 6 weeks of "every monday" is 6, and 6 weeks of "every weekday" is 30:

```python
from datetime import datetime
from chronologia import extract_recurrence

rec, _ = extract_recurrence("daily for two weeks", "en")
assert rec.to_string() == "FREQ=DAILY;COUNT=14"

rec, _ = extract_recurrence("every monday for 6 weeks", "en")
assert rec.to_string() == "FREQ=WEEKLY;COUNT=6;BYDAY=MO"

rec, _ = extract_recurrence("every friday until june", "en", datetime(2026, 1, 1))
assert rec.until is not None       # UNTIL the resolved June date
```

---
[← Durations, several mentions and character offsets](extraction-durations.md) · [Home](index.md) · [When the library returns nothing →](extraction-refusals.md)
