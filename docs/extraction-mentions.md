# Every date in a text

<!-- agent-hint
covers: how extract_timespans returns every date of a text, with the words and the character offsets of each
source: chronologia/extract/nseries.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-mentions.md
see: docs/extraction.md, docs/extraction-confidence.md
-->

This page answers: how do I read every date in a text, and where does each one stand?

```python
from datetime import datetime
from chronologia import extract_timespans

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

text = "The office closes on 24 december and opens again on 2 january."
mentions = extract_timespans(text, "en", anchor)
print(len(mentions))   # 2

for mention in mentions:
    print(mention.text, mention.span.start_datetime.date(), mention.char_span)
```

The loop prints:

```text
24 december 2027-12-24 (21, 32)
2 january 2028-01-02 (52, 61)
```

Each item is a `TimeMention`. `confidence` is the score of its reading ([Confidence](extraction-confidence.md)).

## Several dates in one sentence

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
[← Lengths of time](extraction-durations.md) · [Home](index.md) · [Recurring phrases →](extraction-recurrence.md)
