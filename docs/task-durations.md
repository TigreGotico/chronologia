# Read a length of time

<!-- agent-hint
covers: how to read a length of time as a timedelta
source: chronologia/extract/nseries.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-durations.md
see: docs/use-cases.md, docs/extraction-durations.md
-->

You have a phrase that gives a length of time, not a date, and you want a `timedelta`.

```python
from chronologia import extract_duration

duration, remainder = extract_duration("the meeting lasts two hours and a half", "en")
print(duration)    # 2:30:00
print(remainder)   # the meeting lasts
```

The result is a `DurationResult`. It unpacks as `(duration, remainder)`. A duration needs no anchor.

[extraction-durations](extraction-durations.md) gives the full detail.

---
[← Read a range](task-ranges.md) · [Home](index.md) · [Read a repeating rule →](task-recurrence.md)
