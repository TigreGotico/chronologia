# Read a repeating rule

<!-- agent-hint
covers: how to read a repeating phrase as an RFC 5545 rule and expand it to dates
source: chronologia/extract/nseries.py, chronologia/recurrence.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-recurrence.md
see: docs/use-cases.md, docs/extraction-recurrence.md
-->

You have a phrase such as "every other monday at 9", and you want a rule and its next dates.

```python
from datetime import datetime
from chronologia import AstroDate, extract_recurrence, occurrences

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

rule, remainder = extract_recurrence("every other monday at 9", "en", anchor)
print(rule.to_string())   # FREQ=WEEKLY;INTERVAL=2;BYDAY=MO;BYHOUR=9

for span in occurrences(rule, AstroDate(2027, 6, 7), count=3):
    print(span.start_datetime)
```

The loop prints:

```text
2027-06-07 09:00:00
2027-06-21 09:00:00
2027-07-05 09:00:00
```

`to_string` gives the RFC 5545 `RRULE` text. `occurrences` expands the rule from a start date. A movable feast ("every easter") gives a `HolidayRecurrence`. It has no `RRULE` text, and its `occurrences` method gives the dates.

[extraction-recurrence](extraction-recurrence.md) gives the full detail.

---
[← Read a length of time](task-durations.md) · [Home](index.md) · [Count working days in a jurisdiction →](task-holidays.md)
