# Durations, several mentions and character offsets

<!-- agent-hint
covers: how extract_duration reads a length of time, how extract_durations finds each length, how extract_timespans finds every date in a sentence and how char_span locates a mention
source: chronologia/extract/nseries.py, chronologia/extract/pipeline.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-durations.md
see: docs/extraction.md, docs/extraction-recurrence.md
-->

This page answers: how long is the time a phrase names, and how many dates does a sentence hold?

```python
from datetime import datetime, timedelta
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon; the examples below reuse it
```

```python
from chronologia import extract_timespan
```

`extract_duration` answers "how long?" and `extract_timespans` answers "how many?". Both run on the same shared pipeline as `extract_timespan`: the language tokeniser, the number fold (numtag, or the `numfold_*` module of the language) and the typed vocabulary maps. So every language is still data only. For "how often?" see [recurring phrases](extraction-recurrence.md).

## How long? `extract_duration`

A **duration** is a *length* of time, not a place on the calendar: "half an hour" is thirty minutes wherever you start counting. `extract_duration` returns a plain [`datetime.timedelta`](https://docs.python.org/3/library/datetime.html#timedelta) and the leftover text, never a calendar span.

```python
from chronologia import extract_duration
from datetime import timedelta

length, remainder = extract_duration("an hour and a half", "en")
assert length == timedelta(hours=1, minutes=30)
assert remainder == ""

# it sums every count it finds, and reads fractions
assert extract_duration("2 days 4 hours", "en")[0] == timedelta(days=2, hours=4)
assert extract_duration("quarter of an hour", "en")[0] == timedelta(minutes=15)
assert extract_duration("three quarters of an hour", "en")[0] == timedelta(minutes=45)

# spelled and digit numbers read alike (the number fold reads them first)
assert extract_duration("ninety minutes", "en")[0] == timedelta(minutes=90)

# leftover words come back untouched, for a caller to keep parsing
assert extract_duration("wait 10 minutes", "en") == (timedelta(minutes=10), "wait")
```

The return is a `DurationResult`, a named 2-tuple. Unpack it as `duration, remainder`, index it (`[0]`/`[1]`), or read `result.duration` / `result.remainder`. All three reach the same two values.

The **fixed-width** units, minute, hour, day, week, fortnight, have one length. A calendar unit has none of its own (a month is 28-31 days, a year 365 or 366). Months, years, decades, centuries and millennia are calendar units. So it is counted on the calendar from `anchor`. The months come first, and a day that the target month lacks becomes its last day. Then the fixed-width units are added. With no `anchor`, a phrase naming a calendar unit yields no duration:

```python
from chronologia import extract_duration
from datetime import datetime, timedelta

assert extract_duration("2 months", "en") is None
end_of_january = datetime(2026, 1, 31)
# to 30 April, as 31 April does not exist
assert extract_duration("3 months", "en", anchor=end_of_january)[0] == timedelta(days=89)
# to 30 April, then 2 more days
assert extract_duration("3 months and 2 days", "en", anchor=end_of_january)[0] == timedelta(days=91)
# "second" is also the ordinal: before another word it is the adjective, so
# the idiom yields no spurious 1-second length ...
assert extract_duration("a second chance", "en") is None
# ... while a counted second is the unit
assert extract_duration("a second", "en").duration.total_seconds() == 1
assert extract_duration("one second", "en").duration.total_seconds() == 1
```

It works the same in every language with locale data. Only the unit and fraction words change:

```python
from chronologia import extract_duration
from datetime import timedelta

assert extract_duration("media hora", "es")[0] == timedelta(minutes=30)
assert extract_duration("uma hora e meia", "pt")[0] == timedelta(hours=1, minutes=30)
assert extract_duration("eine viertel stunde", "de")[0] == timedelta(minutes=15)
assert extract_duration("deux heures et demie", "fr")[0] == timedelta(hours=2, minutes=30)
```

A whole number and a fraction before a unit are one count, with the fraction in digits ("1 1/2") or as one character ("1½"). A month, a day word or a clock word before the whole number keeps it, and the fraction is then a length of its own:

```python
from chronologia import extract_duration
from datetime import timedelta

assert extract_duration("1 1/2 hours", "en")[0] == timedelta(minutes=90)
assert extract_duration("2¾ Stunden", "de")[0] == timedelta(hours=2, minutes=45)
assert extract_duration("march 24 1/2 day off", "en") == (timedelta(hours=12), "march 24 off")
```

A week with a definite article is 7 days: `the forecast for the week`, French `toute la semaine`. It is no length when "of" stands before it or when the text names the week, because it is then a week of the calendar: `what day of the week`, Italian `della settimana`, Spanish `la semana que viene`. German `der Woche` is "of the week" and also "the week", so it stays 7 days. A word that is "of" and also "in" is no "of" here: Danish `i den uge` and Swedish `i den veckan` stay 7 days.

```python
from chronologia import extract_duration
from datetime import timedelta

assert extract_duration("the forecast for the week", "en")[0] == timedelta(days=7)
assert extract_duration("what day of the week is it", "en") is None
assert extract_duration("la semana que viene", "es") is None
```

A count of hours that a clock reading covers, with its preposition in front, is a clock and no length. Dutch `om 8 uur`, French `à 8 heures` and Portuguese `às 8 horas` give `None`. A preposition that does not mark a clock keeps the length: Dutch `voor 8 uur` and `over 8 uur` and Spanish `a 8 horas` are eight hours.

A part of the day right behind the hour word also makes the count a clock, where the clock reading covers the count: Dutch `voor 8 uur in de ochtend`, French `huit heures du matin`, Portuguese `oito horas da manhã` and Russian `восемь часов утра` give `None`. The words between them decide. French `deux heures le matin`, Portuguese `duas horas de manhã` and Russian `два часа утром` are two hours. A language with one word for both senses keeps the length: Czech `tři hodiny ráno` is three hours. A unit with only a definite article counts one, and beside such a clock it is no length: French `six heures du matin tous les jours` gives `None`.

```python
from chronologia import extract_duration
from datetime import timedelta

assert extract_duration("om 8 uur", "nl") is None
assert extract_duration("à 8 heures", "fr") is None
assert extract_duration("voor 8 uur in de ochtend", "nl") is None
assert extract_duration("huit heures du matin", "fr") is None
assert extract_duration("deux heures le matin", "fr")[0] == timedelta(hours=2)
assert extract_duration("два часа утром", "ru")[0] == timedelta(hours=2)
assert extract_duration("over 8 uur", "nl")[0] == timedelta(hours=8)
assert extract_duration("a 8 horas", "es")[0] == timedelta(hours=8)
```

## Where each length stands

`result.spans` gives the half-open character extents of the words that are not in the remainder. A caller can put a marker in their place.

```python
from chronologia import extract_duration

text = "boil it 5 minutes 5 times"
result = extract_duration(text, "en")
assert [text[a:b] for a, b in result.spans] == ["5 minutes"]
```

`extract_durations` (plural) gives one `DurationMention` for each length, with its `duration`, `text`, `char_span` and `token_span`. A compound with units from large to small is one length. A preposition before the length is not in the mention.

```python
from chronologia import extract_durations

mentions = extract_durations("boil for 5 minutes then rest 10 minutes", "en")
assert [m.text for m in mentions] == ["5 minutes", "10 minutes"]
assert [m.duration.total_seconds() for m in mentions] == [300, 600]

whole = extract_durations("set a timer for two hours and thirty minutes", "en")
assert [m.char_span for m in whole] == [(16, 44)]
```

## Phrases that name no length

Each of these gives `None`:

- a rate: "two days a year", "drei Tage pro Monat". See below.
- a day word: "the day after tomorrow".
- a count with a minus sign: "-1 uur".
- a century or millennium as an ordinal: "siglo 21", "XXI століття", "19 века".
- one article and a century or millennium with other words and no length marker: "a century egg". "for a century", "a century ago", "half a century" and "a century" alone are lengths.

```python
from chronologia import extract_duration

for text in ["two days a year",
             "the day after tomorrow"]:
    assert extract_duration(text, "en") is None
```

Where the comma is the decimal mark, a point before a unit word is also read as a decimal mark, as in "1.5 horas". Three digits after the point are a group of thousands. Two digits before an hour word are a clock time, so "1.25 horas" gives no length.

## Rates

A rate is not a length, but the other lengths of the sentence are. "exercise three times per week for 30 minutes" is 30 minutes. "20 minutes a week, then 3 hours" is 3 hours.

Only a word that always states a rate makes one: en "per" and "a", de "pro" and "je", es, gl and pt "por", fr "par", ca, nb, nl and sv "per", da "pr". A word that also means "on the" does not. "zwei Stunden am Tag" and "2 horas al día" are 2 hours.

```python
from datetime import timedelta
from chronologia import extract_duration

result = extract_duration("meditate for 10 minutes twice per day", "en")
assert result.duration == timedelta(minutes=10)
result = extract_duration("zwei Stunden am Tag", "de")
assert result.duration == timedelta(hours=2)
```

## Centuries and millennia

Above one, a count of centuries reads only with a form that is a plural and no singular: "19 siglos", "5 веков". Another form is also how an ordinal is written, so "2 века", "2 yüzyıl" and "4 century" name no length. A plural that closes a list or a range ("19 и 20 веков", "18-19 веков") names no length. A Roman numeral or an ordinal is never a count. A number with a slash is no count ("19/20 веков"). A fraction that is not a whole number reads with any form: "a century and a half", "anderhalve eeuw".

## How many dates? `extract_timespans`

One sentence can carry more than one date. Where `extract_timespan` collapses to the first, `extract_timespans` (plural) returns **all** non-overlapping mentions in reading order. Each is a `TimeMention` that carries its resolved `span`, the surface `text` it was read from, and its half-open `token_span` extent. A clock time right after a date composes onto that day, exactly as the single edge composes them. A range of clocks and the day beside it are one mention too: "from 8 to 10 tomorrow and from 2 to 4 on friday" gives two.

```python
from chronologia import extract_timespans
from datetime import datetime

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday
mentions = extract_timespans("meet friday at 3 or monday at noon", "en", anchor)

assert [m.text for m in mentions] == ["friday at 3", "monday at noon"]
assert mentions[0].span.start.hour == 3     # friday 2017-06-30 03:00
assert mentions[1].span.start.hour == 12    # monday 2017-07-03 12:00
assert mentions[0].token_span == (1, 4)

# a sentence with nothing temporal yields an empty list, never an error
assert extract_timespans("nothing temporal here", "en", anchor) == []
```

## Character offsets: locating each mention in the utterance

`extract_timespans`, the multi-mention edge, tags each `TimeMention` with a `char_span`. This is a half-open `(start, end)` **character** range into the *original* utterance. It comes from the offsets that the tokenizer recorded. The library never searches the string again to find it. So slicing the utterance with it recovers the exact substring the mention was read from, even after spelled-number folding rewrote the tokens:

```python
from chronologia.extract.nseries import extract_timespans

utterance = "let's meet on 2026-07-05 at 3pm"
mention = extract_timespans(utterance, "en", anchor)[0]
cs, ce = mention.char_span
assert utterance[cs:ce] == "2026-07-05 at 3pm"
```

---
[← Ranges and open-ended ranges](extraction-ranges.md) · [Home](index.md) · [Recurring phrases →](extraction-recurrence.md)
