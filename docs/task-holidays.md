# Count working days in a jurisdiction

<!-- agent-hint
covers: how a jurisdiction makes business-day phrases skip public holidays, and how to list the holidays of a year
source: chronologia/civil_holidays/registry.py, chronologia/extract/timespan.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-holidays.md
see: docs/use-cases.md, docs/civil-holidays.md
-->

You want "in 2 business days" to skip the public holidays of one country, and you want to see those holidays.

```python
from datetime import datetime
from chronologia import extract_timespan, holidays_for, is_civil_holiday

anchor = datetime(2027, 6, 9, 9, 0)  # a Wednesday

span, _ = extract_timespan("in 2 business days", "en", anchor, jurisdiction="PT")
print(span.start_datetime.date())   # 2027-06-14

span, _ = extract_timespan("in 2 business days", "en", anchor)
print(span.start_datetime.date())   # 2027-06-11

print(is_civil_holiday(datetime(2027, 6, 10), "PT"))   # True
print(len(holidays_for("PT", 2027)))                   # 18
```

10 June is a public holiday in Portugal, so the count with `jurisdiction="PT"` skips it and the weekend. Without a jurisdiction, the count skips only the weekend. Each `CivilHoliday` that `holidays_for` returns has a `name`, a `span` and a `basis`.

[civil-holidays](civil-holidays.md) gives the full detail.

---
[← Read a repeating rule](task-recurrence.md) · [Home](index.md) · [Rank the possible readings →](task-candidates.md)
