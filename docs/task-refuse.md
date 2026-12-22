# Refuse a weak reading

<!-- agent-hint
covers: how to see why a reading is weak with .reasons and how to drop it with refuse=
source: chronologia/extract/model.py, chronologia/extract/timespan.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-refuse.md
see: docs/use-cases.md, docs/extraction-confidence.md
-->

A date in the text can also be a place name or a holiday name, and you want to know this or drop the reading.

```python
from datetime import datetime
from chronologia import Reason, extract_timespan

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

text = "Moro na avenida 25 de abril."
result = extract_timespan(text, "pt", anchor)
print(result.span.start_datetime.date(), sorted(r.value for r in result.reasons))   # 2028-04-25 ['location_name']

print(extract_timespan(text, "pt", anchor, refuse={Reason.LOCATION_NAME}))   # None
```

`reasons` is a frozenset of `Reason`. It is empty for a sure reading. `refuse=frozenset(Reason)` drops every weak reading. `extract_timespans` and `extract_candidates` also take `refuse`.

[extraction-confidence](extraction-confidence.md) gives the full detail.

---
[← Rank the possible readings](task-candidates.md) · [Home](index.md) · [Find out why a date is refused →](task-impossible-dates.md)
