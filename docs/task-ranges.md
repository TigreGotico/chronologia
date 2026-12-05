# Read a range

<!-- agent-hint
covers: how to read a from-to range and an open-ended until phrase as one span
source: chronologia/extract/ranges.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-ranges.md
see: docs/use-cases.md, docs/extraction-ranges.md
-->

You have a phrase with two ends, or one end and the present, and you want one span.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

span, _ = extract_timespan("from 3 to 7 july", "en", anchor)
print(span.start_datetime.date(), span.end_datetime.date())   # 2027-07-03 2027-07-08

span, _ = extract_timespan("until friday", "en", anchor)
print(span.start_datetime, span.end_datetime)                 # 2027-06-07 09:00:00 2027-06-12 00:00:00
```

The end of the span is exclusive: "from 3 to 7 july" ends at the start of 8 July. "Until friday" starts at the anchor and includes all of Friday.

[extraction-ranges](extraction-ranges.md) gives the full detail.

---
[← Read every date in a text](task-read-every-date.md) · [Home](index.md) · [Read a length of time →](task-durations.md)
