# Read one date from a sentence

<!-- agent-hint
covers: how to read the first date in a sentence and the text around it
source: chronologia/extract/timespan.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-read-one-date.md
see: docs/use-cases.md, docs/extraction.md
-->

You have a sentence that holds one date, and you want the date and the words that are left.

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

The result is a `DateSpanResult`. It unpacks as `(span, remainder)`. The span starts at the first instant of the reading and ends at the first instant after it. A clock time without seconds is a one-minute span. When the sentence holds no date, the result is `None`.

A program that needs one instant for a part of the day uses `moment`, which gives the middle of "tomorrow morning". [Time-of-day dayparts](extraction-clocks.md#time-of-day-dayparts-this-morning-yesterday-morning-tonight) shows it.

[extraction](extraction.md) gives the full detail.

---
[← Tasks](use-cases.md) · [Home](index.md) · [Read every date in a text →](task-read-every-date.md)
