# Dates, periods and offsets

<!-- agent-hint
covers: how extract_timespan reads calendar dates, periods, historical references, business days and offsets from a reference date
source: chronologia/extract/resolver.py, chronologia/extract/anchored.py, chronologia/extract/business.py, chronologia/roman.py, chronologia/eras.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-dates.md
see: docs/extraction.md, docs/rulings.md, docs/calendars.md
-->

This page answers: how does a phrase that names a day, a week, a month, a century or an offset from another date become a span?

```python
from datetime import datetime, timedelta
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon; the examples below reuse it
```

## The anchor

Relative phrases ("in three days", "next winter", "last tuesday") only mean something relative to a moment. That moment is the `anchor`. Pass the moment that your caller treats as the present. It defaults to the wall clock.

```python
from chronologia import extract_timespan
from datetime import datetime

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday

soon, _ = extract_timespan("in three days", "en", anchor)
print(soon.start_datetime)   # 2017-06-30 13:04:00

winter, _ = extract_timespan("next winter", "en", anchor)
print(winter.start_datetime.date())   # 2017-12-01
```

![Said on 15 July 2017: "last summer" is June to August 2016, "last winter" is December 2016 to February 2017, "this summer" is June to August 2017, "next winter" is December 2017 to February 2018, and "next summer" is June to August 2018.](img/seasons.png)

The orange line is the anchor, the moment at which the phrase is said. `img/plot_time.py` makes this figure from the spans that the library returns.

A season is read against the season the anchor falls in, not against the calendar year. Someone who says "last summer" in July means the summer that has finished, never the one they are standing in. "Next summer" is the one after that. The December-starting winter runs into the new year, so in January the winter in progress is the one that began the previous December:

```python
from chronologia import extract_timespan
from datetime import datetime

july = datetime(2017, 7, 15)
assert extract_timespan("last summer", "en", july).span.start.year == 2016
assert extract_timespan("this summer", "en", july).span.start.year == 2017
assert extract_timespan("next summer", "en", july).span.start.year == 2018

january = datetime(2018, 1, 15)
assert extract_timespan("last winter", "en", january).span.start.year == 2016
assert extract_timespan("this winter", "en", january).span.start.year == 2017
assert extract_timespan("next winter", "en", january).span.start.year == 2018
```

## Deep time and other reckonings

Because the extractor resolves against the full reckoning core, it reaches places `datetime` cannot. "66 million years ago" is a real span. Its edges are `AstroDate`, and `start_datetime` is `None` when a year falls outside the range of `datetime`:

```python
from chronologia import extract_timespan
from datetime import datetime

span, _ = extract_timespan("66 million years ago", "en", datetime(2017, 6, 27))
print(span.start.year, span.resolution.name)   # -65998050 EPOCH_GEOLOGICAL
print(span.start_datetime)                      # None
```

## Historical references

People date the past in ways that `datetime` cannot hold. Examples are a century in Roman numerals, a year "from the founding of Rome" and an Olympiad. Others are the archon that names a Greek year, and a Roman calendar formula. The extractor reads them all and returns a real span, often a span whose edges fall centuries or millennia BC. So `start_datetime` is `None` and the `AstroDate` endpoints carry the value.

Everything in this section resolves through the reckoning core (`chronologia.roman`, `chronologia.eras`, `chronologia.regnal`, `chronologia.archons`). The extractor only recognises the surface. The arithmetic lives in one audited place.

### Roman-numeral centuries (século XII, XIIe siècle, the XII century)

Writing a century in Roman numerals is the *ordinary* written form across the Romance languages, and common in English:

```python
from chronologia import extract_timespan
from datetime import datetime
anchor = datetime(2017, 6, 27)

print(extract_timespan("the XII century", "en", anchor)[0].start.year)   # 1100
print(extract_timespan("século XII",      "pt", anchor)[0].start.year)   # 1100
print(extract_timespan("siglo XII",       "es", anchor)[0].start.year)   # 1100
print(extract_timespan("secolo XII",      "it", anchor)[0].start.year)   # 1100
print(extract_timespan("XIIe siècle",     "fr", anchor)[0].start.year)   # 1100
```

The Portuguese/Spanish/Italian form puts the numeral *after* the unit (`século XII`). French puts an ordinal-suffixed numeral *before* it (`XIIe siècle`: the `e` is the ordinal marker, and `Ier` is the first). Both read to the same span. An explicit year in Roman numerals works too, beside a year word: `anno MMXX` and `year MMXX` both land on 2020.

**Why a bare `V` or `mix` never becomes a number**. A Roman numeral is also an everyday word or letter. Examples are `mix`, `dix` ("ten" in French), `vi` ("I saw" in Portuguese) and a bare `V` or `C`. Binding those to a value would be a disaster, so a Roman-numeral surface resolves **only** when two conditions hold together:

1. its original spelling is **upper-case** and a well-formed numeral (`chronologia.roman.roman_to_int`, which rejects `IIII`, `VV`, `IC`, …). And
2. it sits **beside a gating context**, a century/millennium unit on either side, a year marker just before, or a Roman calendar anchor just after.

So `mix it up`, `dix ans`, `vi o filme`, `V for Vendetta` and a lone `MMXX` all resolve to nothing. Only `century XII` / `XII century` / `anno MMXX` bind.

### Ab urbe condita, Olympiads, and Attic archonships (English)

```python
# ab urbe condita, the Varronian epoch (AUC 1 = 753 BC, AUC 753 = 1 BC)
print(extract_timespan("753 ab urbe condita", "en", anchor)[0].start.year)   # 0
print(extract_timespan("AUC 753", "en", anchor)[0].start.year)   # 0

# Olympiads, a 4-year span from the 776 BC first Olympiad, opening at midsummer.
# Olympiad 1 = 776 to 772 BC; Olympiad N opens in Gregorian year 4N−779.
print(extract_timespan("the third olympiad", "en", anchor)[0].start)   # -000767-07-01T00:00:00
# an inner "Nth year of" narrows to one year of the tetrad:
# Olympiad 87.2 = 431 BC, the outbreak of the Peloponnesian War
print(extract_timespan("the 2nd year of the 87th olympiad", "en", anchor)[0].start)   # -000430-07-01T00:00:00

# Attic eponymous archonships, the archon-year ran midsummer to midsummer
# 403/402 BC
print(extract_timespan("in the archonship of eucleides", "en", anchor)[0].start)   # -000402-07-01T00:00:00
```

Only **securely-dated, unambiguously-named** archons are wired (Solon, Themistocles, Eucleides, Pythodorus, …), from a small primary-cited table (`chronologia/calendar_data/attic_archons.tab`). A name that was never an eponymous archon, *Pericles*, who held the generalship, not the archonship, is simply absent. So `in the archonship of pericles` resolves to nothing rather than to a guess.

### Regnal years over a succession of reigns

The `regnal_date` construction reads "the Nth year of a reign". The registry (`chronologia.regnal.REGNAL_SEQUENCES`) holds three attested kinds:

| sequence key(s) | coverage | surfaced in English vocab |
|---|---|---|
| `nengo` | modern Japanese era names, Meiji → Reiwa | yes, all five |
| `consuls` | Roman consular *pairs* (eponymous years) | no (registry only) |
| `egyptian_high` / `egyptian_middle` / `egyptian_low` | New-Kingdom pharaohs in the three standard chronology variants | yes, the **low** (conventional) variant |

Rulers whose names carry a Roman-numeral ordinal (*Ramesses II*, *Thutmose III*) have that ordinal as part of the **name**, matched literally:

```python
# Ramesses II (low chronology) acceded 1279 BC; regnal year 5 = 1275 BC
print(extract_timespan("the fifth year of ramesses ii", "en", anchor)[0].start.year)   # -1274
print(extract_timespan("the third year of reiwa", "en", anchor)[0].start.year)   # 2021
```

Rulers that the registry does **not** contain (Nero, Augustus, Elizabeth II, Louis XIV) do not resolve. The extractor wires only what the data attests, and the coverage table above is the whole of it.

### The `classical` group flag, opt-in raw-Latin formulas

Most historical surfaces above are *unambiguous*. Nobody writes "the XII century" by accident, so they are **on by default**. The raw-Latin *ante-diem count* formula is different: `ante diem III kalendas apriles` ("the 3rd day before the Kalends of April" = 30 March) is genuine classical Latin. But its bare, inflected surface is exotic enough that it should not fire unless asked for. It lives in the **`classical` construction group**, declared in `lang.json` (`"group": "classical"` on the construction) and gated OFF unless the caller opts in:

```python
text = "ante diem III kalendas apriles"

# off by default
print(extract_timespan(text, "en", anchor))   # None
print(extract_timespan(text, "en", anchor, enable=("classical",))[0].start_datetime.date())   # 2017-03-30
```

**The doctrine**. A construction carrying a `"group": <name>` tag in `lang.json` is off unless `<name>` appears in the `enable=(...)` tuple passed to `extract_timespan`. A construction with no group tag is always on. Use this rule of thumb to decide *which* group holds a surface. **Default-on surfaces are the ones that a modern writer produces without ambiguity**.

Examples are Roman-numeral centuries, AUC, Olympiads, archonships and the everyday "ides of march". The `classical` group holds the raw, inflected Latin formulas that a classicist opts into. The flag threads through exactly like `jurisdiction`, one keyword argument, no change to the returned `(span, remainder)` shape.

### Kalends, Nones, Ides -- in the reader's own language

"The ides of march" is the default-on surface for the Roman within-month anchors, and it does not stop at English or Latin. The extractor reads Kalends, Nones and Ides as **vernacular phrases**. Each uses the words of its language. The languages are es, pt, ca, gl, it, fr, ast, ro, de and nl. Occitan (`oc`) ships no Occitan words for them. It reads the Latin forms `kalends`/`kalendis`, `nones`/`nonis` and `ides`/`idibus`, and the English `calends`:

```python
anchor = datetime(2017, 6, 27, 13, 4)

print(extract_timespan("the ides of march", "en", anchor)[0].start_datetime.date())   # 2017-03-15
print(extract_timespan("os idos de março",  "pt", anchor)[0].start_datetime.date())   # 2017-03-15
print(extract_timespan("los idus de marzo", "es", anchor)[0].start_datetime.date())   # 2017-03-15
print(extract_timespan("le idi di marzo",   "it", anchor)[0].start_datetime.date())   # 2017-03-15
print(extract_timespan("die Iden des März", "de", anchor)[0].start_datetime.date())   # 2017-03-15
```

Every surface is attested, not invented. Each `roman_anchor_kalends.voc`, `roman_anchor_nones.voc` and `roman_anchor_ides.voc` file (`chronologia/locale/<lang>/`) has a header that cites the Wikipedia "Roman calendar" article of that language as the source of the word it wires. The `en` and `oc` files have no header. For example, `pt/roman_anchor_ides.voc` cites `pt.wikipedia.org/wiki/Calendário_romano`. `nl` cites the dedicated `Nonen (kalender)` and `Iden (kalender)` articles.

**The distinctive part is composition, not the vocabulary**. To the anchored-arithmetic engine, these anchors are one more named reference point. The same engine resolves "3 days before christmas" (see below). So **any** offset composes with **any** anchor in **any** of the twelve languages, for free. The offset logic needs nothing month-specific or language-specific:

```python
print(extract_timespan("a week before the ides of march", "en", anchor)[0].start_datetime.date())
# 2017-03-08

print(extract_timespan("3 dias antes das calendas de abril", "pt", anchor)[0].start_datetime.date())
# 2017-03-29

print(extract_timespan("une semaine avant les ides de mars", "fr", anchor)[0].start_datetime.date())
# 2017-03-08

print(extract_timespan("de Nonen van juli", "nl", anchor)[0].start_datetime.date())
# 2017-07-07
```

**The honest detail: Ides and Nones move**. They are not always "the 15th" and "the 7th". The Roman calendar puts the Ides on the 15th only in March, May, July and October.

Every other month it falls on the 13th. The Nones is always the 8th day before the Ides (inclusive Roman counting). So it lands on the 7th in those four months and on the 5th elsewhere. The phrase `los idus de abril` resolves to April 13th, not the 15th. April is not one of the four long months:

```python
print(extract_timespan("los idus de abril", "es", anchor)[0].start_datetime.date())   # 2017-04-13
print(extract_timespan("los idus de marzo", "es", anchor)[0].start_datetime.date())   # 2017-03-15
```

The library computes this per month (`chronologia.roman._ides_day` / `_nones_day`) rather than hard-coding a single day-of-month. So the composition above is correct for every month, not just the famous March case.

**Inclusive counting belongs to the Latin idiom, not to the "N days before" offset. The surface you write picks the convention**. Classical Latin counted *inclusively*, with the anchor day itself as day 1. That convention fires **only** when you write the raw Latin ante-diem formula (opt in with `enable=("classical",)`, see above).

The phrase `ante diem III kalendas apriles` is the *3rd* day, counted inclusively from the Kalends of April. It lands on March 30th. The phrase `pridie kalendas apriles` ("the day before the Kalends") lands on March 31st. The vernacular "N days before/after `<anchor>`" phrasing is different.

In every language it is **plain, non-inclusive arithmetic**, like "3 days before christmas". It is *not* the Roman count: "3 days before the kalends of april" and "the third day before the kalends of april" both land on March 29th. That is one day earlier than the "3rd day" of the Latin idiom:

```python
# Roman inclusive count
print(extract_timespan("ante diem III kalendas apriles", "en", anchor,
                        enable=("classical",))[0].start_datetime.date())
# 2017-03-30

# Roman inclusive count
print(extract_timespan("pridie kalendas apriles", "en", anchor,
                        enable=("classical",))[0].start_datetime.date())
# 2017-03-31

# plain, non-inclusive offset
print(extract_timespan("3 days before the kalends of april", "en", anchor)[0].start_datetime.date())
# 2017-03-29

# plain, non-inclusive offset -- same value as above
print(extract_timespan("the third day before the kalends of april", "en", anchor)[0].start_datetime.date())
# 2017-03-29
```

## The week of a date, and decades before Christ

Two phrasings widen a date to the period that a speaker meant. **"the week of <date>"** resolves the date inside it. It returns the whole seven-day week that contains the date, aligned to the `week_start` of the locale (Monday for the languages that carry the marker). The marker itself ("the week of", Portuguese "a semana de", German "die woche vom", French "la semaine du", ...) is a per-language fact. The widening is generic, so it wraps *any* date the engine already resolves:

```python
from chronologia import extract_timespan
from datetime import datetime

anchor = datetime(2017, 6, 27)
span, remainder = extract_timespan("the week of july 20 2026", "en", anchor)
print(span.start_datetime.date(), span.end_datetime.date())  # 2026-07-20 2026-07-27
print(span.width.days)                                        # 7

# same widening, driven only by each locale's own marker vocabulary
pt, _ = extract_timespan("a semana de 20 de julho de 2026", "pt", anchor)
de, _ = extract_timespan("die woche vom 20. juli 2026", "de", anchor)
print(pt.start_datetime.date(), de.start_datetime.date())     # 2026-07-20 2026-07-20
```

**BC decades** name a decade by its base year the way "the 1990s" does, but on the BC axis. "the 300s bc" is the BC-labelled years 309..300 BC. The edges run through the same `before_christ` era registry the century form (`the 3rd century bc`) uses, so the two tile consistently. A decade-BC span is ten years wide:

```python
from chronologia import extract_timespan
from datetime import datetime

anchor = datetime(2017, 6, 27)
span, _ = extract_timespan("the 300s bc", "en", anchor)
print(span.start.year, span.end.year)   # -308 -298
# ten years, two leap days
print(span.width.days)  # 3652
```

## Business days ("in 5 business days", "the next working day")

A **business day** (or working day) is a calendar day that is neither a weekend day nor a public holiday. Two phrasings resolve to one:

- **counting from the anchor**: "in N business days", "N working days". "the next working day" (which is N=1). Each returns the N-th business day *strictly after* the anchor date, as a day-wide span.
- **counting from a reference**: "3 working days after christmas" and "two business days before new year" count the same way. They count from a date that the engine already resolved: any holiday or calendar date. They reuse the same composition as the rest of the anchored arithmetic.

The weekend is the locale's own two-day rest period (the `weekend_start` convention, Saturday+Sunday by default, Friday+Saturday where a locale declares it), never hard-coded. The surfaces are a per-locale fact (`marker_business.voc`: `business`/`working`, `dia útil`, `día hábil`/`laborable`, `Werktag`/`Arbeitstag`, `jour ouvrable`/`ouvré`). The counting is generic.

**The holiday calendar needs a jurisdiction**. Which weekdays are public holidays is not knowable without one, so `extract_timespan` takes an optional `jurisdiction` (an ISO country code). With it, the count skips the public holidays of that jurisdiction. The rules are those of [`holidays_for`](civil-holidays.md), which lists the holidays that the count skips. **Without** it, the count is *holiday-blind* and weekend-aware. But every weekday is treated as a business day. This is an honest, documented default, not an oversight.

```python
from chronologia import extract_timespan
from datetime import datetime

# a Wednesday; Christmas (Fri 25 Dec) and New Year (Fri 1 Jan) fall just ahead
anchor = datetime(2026, 12, 23)

# with a jurisdiction, Christmas Day and the weekend are skipped
span, _ = extract_timespan("in 2 business days", "en", anchor, jurisdiction="PT")
# Thu 24 counts, Fri 25 is Natal
print(span.start_datetime.date())  # 2026-12-28

# holiday-blind default: Christmas Day counts as an ordinary weekday
span, _ = extract_timespan("in 2 business days", "en", anchor)
print(span.start_datetime.date())   # 2026-12-25

# 10 June is a public holiday in Portugal
span, _ = extract_timespan("in 2 business days", "en", datetime(2027, 6, 9), jurisdiction="PT")
print(span.start_datetime.date())   # 2027-06-14

# "the next working day" == N=1
span, _ = extract_timespan("the next working day", "en", anchor, jurisdiction="PT")
print(span.start_datetime.date())   # 2026-12-24

# composition on a resolved reference, counted from Christmas, not from the anchor
span, _ = extract_timespan("3 working days after christmas", "en", anchor,
                           jurisdiction="PT")
# Mon 28, Tue 29, Wed 30
print(span.start_datetime.date())  # 2026-12-30

# each locale in its own spoken form (día hábil, Werktag, jour ouvré, dia útil)
for lang, phrase in [("pt", "em 2 dias úteis"), ("es", "en 2 días hábiles"),
                     ("de", "in 2 Werktagen"), ("fr", "dans 2 jours ouvrés")]:
    s, _ = extract_timespan(phrase, lang, anchor, jurisdiction=lang.upper())
    print(lang, s.start_datetime.date())
# pt 2026-12-28
# es 2026-12-28
# de 2026-12-28
# fr 2026-12-28
```

On `ouvrable` vs `ouvré` (and similar fine distinctions elsewhere): French law separates *jours ouvrables* (all days bar the weekly rest day and holidays) from *jours ouvrés* (days actually worked). Chronologia does not model that payroll-grade split. Both resolve to the same Monday-to-Friday-minus-holidays business day, the everyday sense a speaker means by "working day".

## Anchored arithmetic, offsets from a reference date

Some phrases do not name a date outright. They name one *relative to another date the sentence already contains*. "Two weeks after Easter" is Easter's date, shifted forward two weeks. "The Monday after Christmas" is the first Monday strictly after Christmas Day.

The reference can be **anything that the engine already resolves**: a holiday, a calendar date or a weekday reference. Anchored arithmetic works by *composition*. The engine resolves the reference first, then applies the offset to its span. Nothing is re-parsed.

Two shapes are read. A **signed unit offset** ("2 weeks after …", "3 days before …") shifts the reference by that many units and keeps the width of the unit. A week-wide span stays week-wide. A **weekday roll** ("the Monday after …", "the Friday before …") lands on the named weekday strictly after, or strictly before, the reference, a day-wide span.

A reference wider than one day has a first and a last day. "before" counts back from its first day. "after" counts on from its last day when the offset unit is shorter than the reference: "two weeks after next summer" is two weeks after 31 August, the last day of meteorological summer (June, July and August). A unit as long as the reference or longer counts unit by unit from its first day:

"2 years after 1990" is 1992, and "a month after march" is April. A unit shorter than a day counts from the end of the reference, so "12 hours after next summer" is 1 September at 12:00. A business-day count after a reference starts on its last day: "3 business days after june 2027" is 5 July.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27)          # a Tuesday

# Easter 2018 is Sunday 1 April; two weeks after is 15 April (week-wide).
span, _ = extract_timespan("two weeks after easter", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2018, 4, 15)

# Christmas 2017 is Monday 25 Dec; three days before is 22 Dec.
span, _ = extract_timespan("3 days before christmas", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 12, 22)

# The Monday *after* Christmas (which is itself a Monday) is 1 Jan 2018.
span, _ = extract_timespan("the monday after christmas", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2018, 1, 1)

# The reference need not be a holiday, the same composition folds onto a
# weekday reference, and works in every locale that names the markers.
span, _ = extract_timespan("le vendredi avant pâques", "fr", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2018, 3, 30)
span, _ = extract_timespan("3 dias antes do natal", "pt", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 12, 22)

# days are shorter than a month: count from its last day, 30 June 2018
span, _ = extract_timespan("three days after june 2018", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2018, 7, 3)
# years are as long as 1990: count year by year
span, _ = extract_timespan("2 years after 1990", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (1992, 1, 1)
```

A bare marker with no offset in front of it is **not** anchored arithmetic: "after easter" is still just Easter, unchanged. The pass only fires when a resolvable reference carries an offset pre-amble.

## A weekday with its time and a period

A weekday with its time can stand on either side of a period. A week names the week of that weekday: "friday evening next week" is the Friday of next week, from 18:00 to 21:00, "friday at 8 last week" is the Friday of last week at 08:00, and "week 26 friday evening" is the Friday of week 26. A month, a season, a year, a weekend or a holiday does not name one such day, or names another day. So the period is the reading, and the weekday stays in the remainder: "friday evening in october" and "in october on friday evening" are October. "remind me friday evening next month" is July, with "remind me friday evening" left, and the span starts on 1 July at 00:00.

Some periods leave the weekday its reading, the next such day:

- The month, the year or the weekend of the present day: "friday evening this month", "this weekend friday evening". A season is the reading: "friday evening this summer" is the summer, from 1 June.
- A period behind the weekday with one more word behind it, because that word can take the period: "friday evening next month we move", "friday evening winter market". A month by its name is the exception. A period in front of the weekday is the reading, whatever follows: "next month friday evening we move" is next month.
- A period that is over, in front of the weekday and behind a noun with "of", "from" or "for": "send the invoices of last month on friday at 9 am" is the coming Friday, because the month belongs to the invoices. A week leaves the weekday only with "of": "the footage from last week on friday at 9" is the Friday of last week. "the meeting of next month on friday at 9" is next month, and "the photos of last summer on friday at 9" is that summer.
- A year with no word in front of it, because the number can be a clock: "friday evening 1930".

A word that excludes the weekday excludes the period behind it too: "not friday evening next month" has no reading.

`extract_timespans` does not join them: it lists this Friday and the period as two mentions, and 1 October for the month ([#2523](https://github.com/TigreGotico/chronologia/issues/2523)). The week behind a range of two weekdays holds both of them, as [ranges](extraction-ranges.md) shows.

When two days each have a part, the first day keeps its own: "yesterday evening and this morning" is yesterday from 18:00 to 21:00. "tomorrow morning and evening" is both parts of one day, so it reads as the whole day.

## A weekday with the number of its day

"Friday the 13th" names no month. The reading is the nearest date that is both: a Friday, and the 13th of a month.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2026, 3, 4, 10)   # a Wednesday
print(extract_timespan("friday the 13th at 6:30 pm", "en", anchor).span.start_datetime)   # 2026-03-13 18:30:00
print(extract_timespan("last friday the 13th", "en", anchor).span.start_datetime)   # 2026-02-13 00:00:00
# 13 March 2026 is a Friday, so this Tuesday is in October
print(extract_timespan("tuesday the 13th", "en", anchor).span.start_datetime)   # 2026-10-13 00:00:00
```

That date can be more than a year away. A person who says "tuesday the 13th" in March 2026 has possibly mixed up the weekday. The library does not guess which of the two words is wrong.

Looking back, the reading is the last date that is both. "Since friday the 13th" said in May 2026 starts on 13 March, because 13 April is a Monday. "Last tuesday the 13th" said in March 2026 is 13 January. This date can be more than a year back too: "since tuesday the 31st" said in March 2026 starts on 31 December 2024.

The number needs a sign of a day: an ordinal mark ("13th", German "13.", Dutch "13e") or the word for one (Spanish "viernes día 13", Russian "пятница 13 числа"). In Spanish, Portuguese and Catalan a full stop at the end of the text is such a sign too: "el lunes 7." reads the day, and "el lunes 7" does not.

The number is the day when nothing, punctuation, a clock or one more day stands behind it: "friday the 13th at 6", "friday the 13th and monday the 16th". A second ordinal must be a day by the same rule: "friday the 13th, 14th and 15th" is a list of days, and "monday 1st, 2nd and 3rd period" is not. In all other text the weekday reads alone and the number stays in the remainder: "friday the 2nd team plays", "monday 1st and 2nd period". A bare number ("friday 13") and a word ("friday the thirteenth") are no such sign. A month behind the number makes a date of its own, as in "friday the 13th, november".

## Ordinal counting from the anchor

A weekday can also be *counted* from the anchor. The Portuguese "3 sextas a partir de agora" is the third Friday strictly after the anchor, and the English "2 mondays ago" is the second Monday strictly before it. "The weekend after next" skips the next weekend and takes the one following. These do not lean on a reference date. They count occurrences from the anchor, so they resolve straight from the words.

```python
anchor = datetime(2017, 6, 27)          # Tuesday

# Fridays after the anchor: 30 Jun, 7 Jul, 14 Jul, the third is 14 Jul.
span, _ = extract_timespan("3 sextas a partir de agora", "pt", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 7, 14)

span, _ = extract_timespan("2 mondays ago", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 6, 19)

# "the weekend after next": this weekend is 1 Jul, next is 8 Jul, so the one
# after next is 15 Jul, a two-day span, read in every locale's own words.
span, _ = extract_timespan("the weekend after next", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 7, 15)
span, _ = extract_timespan("el fin de semana después del próximo", "es", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2017, 7, 15)
```

Counting a weekday forward from the anchor is idiomatic in Portuguese, Spanish and French, each in its own words: "3 sextas a partir de agora", "3 viernes a partir de ahora", "3 vendredis à partir de maintenant". English and German have no such trailing form, so they carry only "the weekend after next" here.

## Quarters and ISO weeks

A calendar **quarter** is three months. All of these resolve to the three-month span. They are `Q3 2026`, "the third quarter of 2026" and a bare "the third quarter" (in the year of the anchor). They also include the relative "next quarter", "this quarter" and "last quarter":

```python
from chronologia import extract_timespan
from datetime import datetime, timedelta

anchor = datetime(2026, 3, 15)      # a Sunday, in Q1

span, _ = extract_timespan("Q3 2026", "en", anchor)
assert (span.start.year, span.start.month) == (2026, 7)
assert (span.end.year, span.end.month) == (2026, 10)

span, _ = extract_timespan("the third quarter", "en", anchor)   # anchor year
assert span.start.year == 2026 and span.start.month == 7

span, _ = extract_timespan("next quarter", "en", anchor)        # Q1 -> Q2
assert span.start.month == 4

# a quarter outside 1..4 is no quarter; "a quarter of an hour" stays a duration
assert extract_timespan("Q5 2026", "en", anchor) is None
```

An **ISO-8601 week** is named "week 32" (the anchor's ISO year) or "week 32 of 2026". ISO weeks are **Monday-based by the standard**: week 1 is the week containing the year's first Thursday. This is *independent* of the locale's civil `week_start` convention, which only governs "this / next week". The span is the seven days `[Monday, next Monday)`:

```python
span, _ = extract_timespan("week 32 of 2026", "en", anchor)
assert (span.start.year, span.start.month, span.start.day) == (2026, 8, 3)  # a Monday
assert (span.end - span.start) == timedelta(days=7)

# a number naming no ISO week in the year does not fire
assert extract_timespan("week 60", "en", anchor) is None
```

## Fuzzy sub-spans: early, mid, late

"mid-July", "early next week", "the beginning of the month", "late 90s" name a *part* of a calendar period. The convention is **thirds**, the same at every scale. `early`, `mid` and `late` are the first, middle and last arithmetic third of the parent period. "Beginning" and "start" are synonyms for early, "middle" for mid and "end" for late. The basis stays exact and the width is honest: a 31-day month thirds into ~10-day slices, a 7-day week into 2-day-8-hour slices. So a third boundary can fall mid-day, and that exact instant is what you get back.

```python
span, _ = extract_timespan("the beginning of the month", "en", anchor)
assert span.start.day == 1 and span.end.day == 11      # first third of March (31 days)

span, _ = extract_timespan("mid-july", "en", anchor)
assert span.start.day == 11 and span.end.day == 21     # middle third of July
```

The parent is the calendar container that the phrase names. It is the current week, month or year of the anchor. It can also be the one that a relative marker shifts to ("early next week"). A part of a named month is read as [ruling 1](rulings.md) reads it: a part that holds the anchor or is still ahead is this year's, and a part that has ended is next year's. So "early january" said in November is the coming January, "late november" said on 26 November is this one, and "early november" said that day is next November's. `early bird` is not a date. It does not fire.

## A day label without a month, and the abbreviation "mar"

In Spanish and Galician, "el día 14" and "no día 14" name the next 14th. The reader takes the phrase at the end of its clause, or before a phrase that the locale lists in `clause_day_follower.voc` or, with a number after it, in `clause_day_lead.voc`. A colon before the number, a symbol after it, or a word of `clause_day_blocker.voc` before the phrase refuses it. So "el día 3 cafés", "el día 5 %" and "todo el día 3" are no dates. A clock before the phrase takes the day: "a las 5 el día 14" is 05:00 on the 14th, and "de 14:00 a 16:00 el día 14" has [both ends on the 14th](extraction-ranges.md).

In French, Spanish, Italian, Catalan and Romanian the number may stand with no word for "day" when a clock is beside it: "le 24 à 23h", "el 24 a las 23", "il 24 alle 23", "pe data de 24 la ora 23". The words before the number are in `marker_day_article.voc`. The day is the next one with that number, and a month that has no such day is skipped. With no clock the phrase is no date ("le 24"), and a bare number is no clock ("le 8 à 9"). A bare hour counts only at the end of its clause or before a word of `clause_clock_follow.voc`, so "le di el 5 a las 3 chicas" is no date. A month behind the clock takes the day from it: "le 24 à 9h du mois prochain" is not the 24th of this month.

The sentence must not name another time or leave the day out:

- Beside a week, a month or a year that is not the current one, and beside a month with its name, the number is no day. "Le mois prochain le 24 à 20h" is the whole of July, said in June. "Ce mois-ci le 24" and "tous les mois le 24" keep the day.
- Beside a feast, on either side, the number only repeats the day: "noël le 25 à 20h" and "le 25 à 20h pour noël" are 25 December. So "le 24 à 9h acheter les cadeaux de noël" is not read as the 24th of this month.
- Directly behind a named day or a count of days, the number repeats the day too: "demain soir le 2 à 20h" is tomorrow.
- A weekday in front must agree with the number. "Lundi le 22 à 23h" is Monday 22 June, and "lundi le 24 à 23h", where the 24th is a Wednesday, is the whole Monday.
- A word of `marker_exclusion.voc` or `clause_day_excluder.voc` directly before the day leaves it out: "cada dia menys el 24 a les 9", "no el 24 a las 9".
- An ordinal is the first of the month only as a digit. "Le 1er à 9h" is the 1st, and "le premier à 9h" can be the first train.

A cardinal, a month abbreviation and a year make a date: "3 mar 2019" is 3 March 2019, not a Tuesday of 2019. An article before the unit "day" is not an ordinal, so "un día de marzo" names no day. Beside a day word, the phrases of `clause_first_try.voc` ("hoy a la primera") mean "at the first try" and are no clock.

---
[← Reading dates written by humans](extraction.md) · [Home](index.md) · [Holidays by name →](extraction-holidays.md)
