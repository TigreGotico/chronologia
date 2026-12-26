# Holidays by name

<!-- agent-hint
covers: how extract_timespan reads a holiday name such as christmas, easter or eid, and what happens outside the years of a rule
source: chronologia/extract/loader.py, chronologia/civil_holidays, chronologia/holiday_data
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-holidays.md
see: docs/extraction.md, docs/civil-holidays.md
-->

This page answers: how does a holiday name in a phrase become a span, and when does the library refuse?

## Holidays by name

A **construction** is one named shape the extractor knows how to read (a calendar date, a relative offset, a season …). Each has its own resolver that turns a match into a span. `holiday_ref` is the construction that reads a holiday spoken by *name*: "christmas", "when is easter", "next christmas". It returns the day-wide span of the holiday. Movable feasts (Easter and its whole cycle) are computed through the same computus the rest of the library uses. So "easter" is a real date in any year, not a lookup table that runs out.

The names that a language recognises are **facts**. The loader harvests them from the name tables of the holidays engine (official native names, display translations) and a small curated table of spoken aliases. Nobody lists them by hand here. A locale binds the globally well-known set in *its own language*, and nothing more. The set holds Christmas, New Year, Epiphany, Easter and its cycle, Assumption, All Saints and Carnival. The reference covers what people in that language say, not the full rule catalogue of every jurisdiction.

A bare **"new year"** in English is recognised as New Year's Day (1 January), consistently across `extract_timespan`, `extract_candidates`, and phrase composition ("new year party"). The **definite-article** form, "*the* new year", is deliberately *not* the holiday. It is the ambiguous "coming year" period, and does not resolve to 1 January.

```python
from chronologia import extract_timespan
from datetime import datetime

# a fixed anchor so the examples are reproducible: a Tuesday in June 2017
today = datetime(2017, 6, 27)

# a bare name -> the next occurrence on or after today.  Christmas is still
# ahead this year, so it is this year's 25 December (a whole-day span).
span, _ = extract_timespan("christmas", "en", today)
print(span.start, span.width)  # 2017-12-25T00:00:00 1 day, 0:00:00

# Easter has already passed in 2017 (16 April), so a bare "easter" rolls to
# next year's, resolved through the computus engine, not a table.
span, _ = extract_timespan("when is easter", "en", today)
print(span.start.year, span.start.month, span.start.day)   # 2018 4 1

# "next" is strictly future; "last" is the most recent past occurrence.
print(extract_timespan("next christmas", "en", today)[0].start)  # 2017-12-25T00:00:00
print(extract_timespan("last easter", "en", today)[0].start)  # 2017-04-16T00:00:00

# an explicit year pins that year's occurrence, no roll.
print(extract_timespan("easter 2020", "en", today)[0].start)  # 2020-04-12T00:00:00

# the same meaning in other languages, each in its own spoken form.
print(extract_timespan("natal", "pt", today)[0].start)  # 2017-12-25T00:00:00
print(extract_timespan("quand est pâques", "fr", today)[0].start)  # 2018-04-01T00:00:00
print(extract_timespan("weihnachten", "de", today)[0].start)  # 2017-12-25T00:00:00
```

`explain` traces the binding: it shows which well-known holiday key the surface resolved to and the jurisdiction and official name the surface was harvested from. So you can always see *why* a word bound a holiday.

```python
from chronologia import explain
from chronologia.extract import load_lang_spec
from datetime import datetime

trace = explain("next christmas", load_lang_spec("en"), datetime(2017, 6, 27))
won = trace.winners[0]
print(won.match.construction)          # holiday_ref
print(won.match.calendar)              # christmas <PT:Natal>
```

In Portuguese, French and Romanian, an adjective after the name dates the holiday: "o Natal passado", "Noël dernier", "Crăciun trecut". The name must open its phrase. In French and Romanian the adjective must end the clause. So "postais de Natal passados" names no past Christmas.

### Beyond the Western core, world holidays

The well-known set is **not** only the Christian/Western calendar. It also binds the major movable feasts of other traditions, each resolved through a date mechanism the library already models, never re-derived, never invented:

* **Islamic** (Eid al-Fitr, Eid al-Adha, Islamic New Year, Ashura, Mawlid): a fixed date in the tabulated **Umm al-Qura** calendar. Basis `tabulated`.
* **Jewish** (Rosh Hashanah, Yom Kippur, Passover, Hanukkah): a fixed date in the arithmetic **Hebrew** calendar. Basis `exact`. The asserted day is the first *full* civil day (a feast begins the preceding sunset).
* **East-Asian** (Chinese/Lunar New Year, Mid-Autumn Festival): a fixed date in the tabulated **Chinese** lunisolar calendar. Basis `tabulated`.
* **Nowruz** (Persian New Year): 1 Farvardin in the arithmetic **Solar Hijri** calendar (the March-equinox new year). Basis `exact`.
* **Orthodox Easter and its cycle**: the Julian computus rendered on the civil calendar (`julian_gregorian_date`), the same engine as the Western one.
* **Orthodox Christmas** and its eve. Which calendar a country keeps it on is a civil fact, and three cases are modelled distinctly:
  * **Still on the Julian calendar** (ru "рождество христово", and Serbia / Georgia): the Nativity fixed at Julian December 25 (and 24), resolved through the registered `julian` calendar. So the offset the calendar already carries lands it on Gregorian Jan 7 (Jan 6 for the eve) for 1900-2099, never a hard-coded constant.
  * **Revised-Julian / New-Calendar**: Gregorian Dec 25 (the plain `christmas` key): Greece (el), Romania (ro) and Bulgaria (bg "коледа", Revised Julian since 1968). These are deliberately *not* aliased to the Julian one.
  * **Moved by law within the modern era**: Ukraine (uk "різдво"): its civil Christmas was Julian (civil Jan 7) through 2022 and Gregorian Dec 25 from 2023 (OCU calendar switch). This is a *year-gated* holiday. "різдво 2020" resolves to Jan 7 and "різдво 2024" to Dec 25. Each is the date in force for the queried year, not one date that the reform moved backward or forward.
* **Decree-tabulated feasts** (Diwali, Vesak): no closed-form calendar is modelled here, so, honestly, they carry explicit published per-year dates (a *decree table*). Outside the listed years the reference simply does not resolve, rather than fabricating a date.

The calendar-table feasts inherit the published range of their calendar, so they are **silent outside it**. A year whose occurrence falls beyond the table yields no span at all, and never a wrong guess.

**Decree horizons and prediction**. A decree table is authoritative only across the span of years it lists, its *horizon*. Silence past the horizon is a trap: asking a 2024-2027 table for 2028 returns nothing, indistinguishable from "no such holiday". Some decree holidays follow a computable calendar: the big Islamic feasts on Umm al-Qura and the Chinese lunisolar cluster.

The row of such a holiday carries a `predict` annotation. It names the well-known rule that bridges past the horizon. So 2028 resolves through the calendar with **basis `predicted`** instead of vanishing.

The annotations are correct by construction. A row gets a key only where the computed date of that key equals the tabulated date of the row for *every* listed year. So a jurisdiction whose gazetted observance diverges from the calendar is left honestly un-predicted. Genuinely gazette-only holidays (调休-adjacent shifts, one-offs) have no computable mapping and stay silent. But the gap is *reported*, not hidden: `coverage(jurisdiction, year)` returns `full` / `predicted` / `partial` / `none` so a caller can detect the horizon instead of trusting the silence, and every resolved `CivilHoliday` carries its `basis`.

**Subtractive `exclude` rules**. The engine is otherwise additive, but a subdivision may observe *fewer* holidays than its nation (US-ND and US-UM do not observe Columbus Day. Delaware and Florida do not observe Washington's Birthday). An `exclude` rule, scoped to a subdivision, removes a named inherited holiday. So the subdivision's set is the national set minus what it genuinely drops, verified against the reference database.

```python
# each holiday in a language that actually names it.
print(extract_timespan("when is eid", "en", today)[0].start)  # 2018-06-15T00:00:00
print(extract_timespan("chinese new year", "en", today)[0].start)  # 2018-02-16T00:00:00
print(extract_timespan("diwali 2026", "en", today)[0].start)  # 2026-11-08T00:00:00
print(extract_timespan("hanukkah", "en", today)[0].start)  # 2017-12-13T00:00:00

# native scripts resolve the same way (Arabic / Hebrew locales).
print(extract_timespan("عيد الفطر", "ar", today)[0].start)  # 2018-06-15T00:00:00
print(extract_timespan("חנוכה", "he", today)[0].start)  # 2017-12-13T00:00:00
```

### Jurisdiction-bound names, one word, many countries

A few holiday *names* pick out a date only once a country is assumed, because the same word means a different rule in different places. Mother's Day is the 2nd Sunday of May in the US, Germany and Italy. It is the 1st Sunday of May in Portugal and Spain. It is the last Sunday of May in France.

Father's Day is the 3rd Sunday of June in the US and France. It is 19 March (St Joseph) in Portugal, Spain and Italy. These live in a second tier (`JURISDICTION_KNOWN`) keyed by `(name, language)`, so each locale resolves the name through *its own* jurisdiction default:

```python
# US: 2nd Sun May
print(extract_timespan("mother's day", "en", today)[0].start)  # 2018-05-13T00:00:00
# PT: 1st Sun May
print(extract_timespan("dia da mãe", "pt", today)[0].start)  # 2018-05-06T00:00:00
# FR: last Sun May
print(extract_timespan("fête des mères", "fr", today)[0].start)  # 2018-05-27T00:00:00
```

Names with no single implied country are deliberately **left unresolved**: "independence day" in English could mean any of dozens of nations. So the library binds it to none of them. A jurisdiction word is needed to disambiguate it, and guessing would give a wrong answer. Thanksgiving binds the **US** rule (4th Thursday of November) for English. Canada's Thanksgiving (2nd Monday of October) is a genuinely different rule and is not silently resolved to the US date.

One deliberate overlap exists. Some words are *both* a holiday and a calendar month: Ramadan is the Hijri month *and* the fast. Followed by a year, such a word resolves to the **calendar** reading. For example, `ramadan 1446` is the Hijri month of year 1446 AH, not "the holiday in year 1446". The calendar family wins that equal-length tie on purpose.

---
[← Dates, periods and offsets](extraction-dates.md) · [Home](index.md) · [Clocks, parts of the day and time zones →](extraction-clocks.md)
