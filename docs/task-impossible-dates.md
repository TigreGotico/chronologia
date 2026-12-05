# Find out why a date is refused

<!-- agent-hint
covers: how an impossible date gives None by default and an ImpossibleDateError with impossible=raise
source: chronologia/extract/timespan.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-impossible-dates.md
see: docs/use-cases.md, docs/extraction-refusals.md
-->

A phrase names a date that does not exist, and you want the reason, not only `None`.

```python
from datetime import datetime
from chronologia import ImpossibleDateError, extract_timespan

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

print(extract_timespan("the 30th of february", "en", anchor))   # None

try:
    extract_timespan("the 30th of february", "en", anchor, impossible="raise")
except ImpossibleDateError as err:
    print(err.reason)   # February has no 30th
```

The library never moves an impossible date to a near date. `ImpossibleDateError` is a `ValueError`. `extract_candidates` and `extract_recurrence` also take `impossible`.

[extraction-refusals](extraction-refusals.md) gives the full detail.

---
[← Refuse a weak reading](task-refuse.md) · [Home](index.md) · [Write a date as words →](task-spoken.md)
