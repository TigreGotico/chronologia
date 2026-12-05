# Rank the possible readings

<!-- agent-hint
covers: how to get every reading of a phrase, ranked by confidence
source: chronologia/extract/timespan.py, chronologia/extract/confidence.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-candidates.md
see: docs/use-cases.md, docs/extraction-confidence.md
-->

A phrase has more than one reading, and you want to see each reading and its score.

```python
from datetime import datetime
from chronologia import extract_candidates

anchor = datetime(2027, 6, 7, 9, 0)  # a Monday

candidates = extract_candidates("next tuesday at 5", "en", anchor)
print(len(candidates))   # 4

for candidate in candidates:
    print(candidate.span.start_datetime, round(candidate.confidence, 2))
```

The loop prints:

```text
2027-06-08 05:00:00 0.74
2027-06-08 00:00:00 0.37
2027-06-07 17:00:00 0.24
2027-06-08 00:00:00 0.18
```

The list starts with the reading that `extract_timespan` gives. The confidence is a deterministic score in `(0, 1]`, not a probability. Use it to rank the readings of one phrase, not to compare two phrases.

[extraction-confidence](extraction-confidence.md) gives the full detail.

---
[← Count working days in a jurisdiction](task-holidays.md) · [Home](index.md) · [Refuse a weak reading →](task-refuse.md)
