# Write a date as words

<!-- agent-hint
covers: how to write a date and a clock time as words with chronologia.spoken, alone or inside a sentence
source: chronologia/spoken.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/task-spoken.md
see: docs/use-cases.md, docs/spoken.md
-->

You have a date or a clock time, and you want the words that a person says aloud.

```python
from chronologia.spoken import spoken_date, spoken_time

print(spoken_date("pt-PT", day=5, month=6, year=2027))   # cinco de junho de dois mil e vinte e sete
print(spoken_time("pt-PT", 13, 30))                      # treze e trinta

print(spoken_date("de-DE", day=4, month=3, year=2026, weekday=2, standalone=True))   # Mittwoch, vierter März zweitausendsechsundzwanzig
print(spoken_time("es", 7, 5, clock="12h", style="phrase", standalone=True))         # las siete y cinco
```

By default, the words leave out what the sentence around them gives, such as the article of the hour in Spanish. Pass `standalone=True` when the words fill a slot with no word before them, as in `Son {time}`. Pass `at=True` to `spoken_time` when the words say when something happens: `às nove horas`, `um neun Uhr`. `spoken_date` takes `at=True` too, and `spoken_date_time` joins a date and a time: `na sexta-feira às nove da manhã`. A language with no writer data raises `UnsupportedForm`.

[spoken](spoken.md) gives the full detail.

---
[← Find out why a date is refused](task-impossible-dates.md) · [Home](index.md) · [Who is this for? →](audiences.md)
