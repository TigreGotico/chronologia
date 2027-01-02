# Public names

<!-- agent-hint
covers: every name that the chronologia package exports, by topic, with one sentence on each
source: chronologia/__init__.py:_EXPORTS, tools/public_names.py
generated: the tables, by tools/public_names.py write
verify: .venv/bin/python tools/public_names.py check
see: docs/getting-started.md, docs/design.md
-->

This page answers: what can I import from `chronologia`?

Import each name below from the package itself:

```python
from chronologia import AstroDate, extract_timespan, holidays_for
```

The writers are in two modules of their own: `chronologia.spoken` says a date, a time or a length as words ([Saying a date](spoken.md)), and `chronologia.written` writes one for a screen ([Dates and times for a screen](written.md)).

`tools/public_names.py` writes these tables from the code. A name that is not here is not public, and it can change without notice.

<!-- names:start -->
<!-- names:end -->

---
[← Command line](command-line.md) · [Home](index.md) · [Design: the developer's tour →](design.md)
