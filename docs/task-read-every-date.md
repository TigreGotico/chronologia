# Read every date in a text

<!-- agent-hint
covers: how to read all dates in a text with their character offsets and confidence
source: chronologia/extract/nseries.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-read-every-date.md
see: docs/use-cases.md, docs/extraction-durations.md
-->

You have a text with more than one date, and you want each date and the place where it occurs.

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

Each item is a `TimeMention`. `char_span` is a half-open `(start, end)` offset into the original text, so `text[start:end]` gives the words of the mention. `confidence` is the score of the reading.

[extraction-durations](extraction-durations.md) gives the full detail.

---
[← Read one date from a sentence](task-read-one-date.md) · [Home](index.md) · [Read a range →](task-ranges.md)
