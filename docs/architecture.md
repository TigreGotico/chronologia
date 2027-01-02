# How the extraction pipeline works

<!-- agent-hint
covers: how one sentence travels through tokenizer, number fold, matcher, resolver and the constraint core, and which module does each step
source: chronologia/extract/
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/architecture.md
see: docs/extraction.md, docs/locale-data.md, docs/design.md
-->

This page answers: which module reads which part of a sentence, and in what order?

## How it actually works

Think of the module as an **assembly line**. A sentence enters at one end as a string. Each station does one small, testable thing and hands its output to the next. A `DateSpan` rolls off the other end.

No station reaches back. No station knows the language it is processing. The language is the parts bin that the stations pull from.

That is the whole design in one sentence: **language is data, capability is a resolver. The two never entangle**. A language adds `.voc` files and a `lang.json`. A capability adds a construction and a resolver method. Neither touches the other, because the stations in between are language-agnostic and the date math is capability-agnostic.

```mermaid
flowchart LR
    T[text] --> TZ[Tokenizer]
    TZ -->|Token…| NM[Normaliser]
    NM -->|Token…| FD[numfold hook]
    FD -->|Token…| MW[multiword merge]
    MW -->|Token…| MT[Matcher]
    MT -->|Match…| RS[Resolver]
    RS -->|Resolution…| CP[constraint core / range]
    CP --> S[DateSpan + remainder]
```

The core stations are `Tokenizer`, `TemporalNormaliser`, `ConstructionMatcher` and `Resolver`. They live in `chronologia/extract/`, and every language shares them. `DateTimeEngine` is the facade that wires them together for one language. `extract_timespan` is the public front door. It adds the ranges and the constraint core on top.

> **Note**, `DateTimeEngine` and the per-stage classes below are shown here to
> illustrate the pipeline. They are internal, not part of the public API (not in
> `chronologia.__all__`), and may change without notice. Build on
> `extract_timespan` and the other public entry points. Use `explain()` (below)
> for a stable introspection trace.

### The values that flow down the line

Every value handed between stations is a **frozen dataclass** (from `chronologia/extract/model.py`), immutable, hashable, unit-testable in isolation:

- **`Token`**: one lexical unit: `text` (the normalised form the matcher sees), `raw` (the original surface, kept so the remainder can be reconstructed), `index`, and for numbers `is_number` / `value`.
- **`SlotElement`** / **`SlotOrder`**, a compiled construction *order* such as `"MONTH DAY? YEAR?"`. Each element carries `name`, `optional` (the trailing `?`), and `is_slot` (an uppercase placeholder like `MONTH` vs. a lowercase literal connector like `of`).
- **`Match`**: one construction *claiming* a span of tokens: `construction` (its name), `span` (a half-open `(start, end)` token range), `slots` (the bound `name -> Token` map), and an optional `calendar` for non-Gregorian months.
- **`Resolution`**: a match's meaning: `value` (a `DateSpan`) plus `consumed` (the token indices it used). The `DateTimeResolution` tag is *derived* from the span's width, never stored separately.
- **`DateSpan`**: the end product, a half-open interval whose **width is the precision the writer gave** (see [getting started](getting-started.md)).

### Station by station

**1. Tokenizer** (`tokenizer.py`). Text → `tuple[Token]`. It lower-cases, splits on a small regex, and keeps ISO literals (`2017-06-30`) and clock literals (`15:30`) whole.

Digit runs become numeric tokens. Everything else is language-neutral. Three per-language switches (`split_contractions`, `ordinal_dot`, `dotted_date`) come from `lang.json`.

**2. Normaliser** (`normaliser.py`). `Token → Token`, closed-class morphology only: a lemma map (`tygodni → tydzien`). Numbers pass through untouched. Only `text` changes, `raw` is preserved.

**3. The number fold** (the `number_fold` object of `lang.json`). The tokenizer only sees *digit* numbers, but people write "the twenty fifth" and "the third week". This pass folds each spelled number into one digit token, so a `DAY`/`YEAR`/`ORD` slot binds the same whether the writer typed `5` or `five`.

numtag reads the numbers of most locales. The table in [languages/index.md](languages/index.md) says which. The list is `NUMTAG_LANGS` in `numlayer.py`. `pretokens` tags the input text once, and each token inside a number mention carries that mention beside its word.

The generic fold lives in `numlayer.py`. A locale whose `lang.json` has a `number_fold` object (bn, da, de, fy, id, kab, ms, mwr, nb, nl, nn and sv) reads it there, from the `.voc` files of the locale and the object (see [adding-a-language.md](adding-a-language.md)). The other locales name a fold module with `hook`:

- `numlayer_<code>.py` serves one language each. The codes are an, ast, ca, el, en, es, fa, fr, gl, it, mwl, oc, pt and ro. `numlayer_en.py` and `numlayer_pt.py` stand alone. The other Romance modules build on `numlayer_romance.py`.
- `numlayer_semitic.py` serves Arabic and Hebrew.
- `numlayer_turkic.py` serves Turkish and Azerbaijani.
- `numlayer_agglutinative.py` serves Estonian, Finnish, Hungarian and Basque.
- `numlayer_slavic.py` serves Belarusian, Bulgarian, Croatian, Czech, Macedonian, Polish, Russian, Slovak, Slovene and Ukrainian.

Examples of number words that the grammar reads as words:

- `half`, `quarter` and `media` in a clock (German `halb`, `viertel`).
- `moins` in "dix heures moins dix".
- `million` and `milhões` before a year word in deep time.
- `segunda` as Monday, and Italian `prima` as "before".
- Czech `půl` in "půl deváté".
- Russian `девяностые` as the 1990s.

A Slavic ordinal before a word that no date rule reads stays a word: "ve druhém patře" is the second floor. In Polish, Slovak and Ukrainian the feminine ordinal after "o" ("о", "об") is the hour: "o dziewiątej zadzwoń do mamy" is 21:00. Every other mention folds to its value.

In deep time the count before the scale word is the mention value in units of that word. "One million two hundred thousand years ago" counts 1200 thousands. "Dois milhões e meio de anos" counts 2.5 milhões. So the age is the value of numtag. The count is in units of the scale word. The span is one unit of the last digit said in that unit, so "66 million years ago" is one million years wide.

When another date word cuts a mention, numtag reads each side again on its own words.

Some regional tags read their own lexicons. The tag `pt-BR` uses the Brazilian lexicon of numtag, where "bilhão" is 10^9. The tag `pt` uses the European lexicon, where it is 10^12. The tags `fr-BE` and `fr-CH` read "septante" and "nonante" (and `fr-CH` "huitante") with the Belgian and Swiss lexicons. The tag `fr` reads the lexicon of France.

The remaining locales read through their own `numfold_*` modules, for example `numfold_slavic.py` for `sr` and `numfold_icelandic.py` for `is`.

**4. Multiword merge** (`chronologia.extract.pipeline.merge_multiword`, reached through `fold_tokens`). Vocabulary surfaces that contain spaces ("bronze age") get glued back into a single token, longest phrase first, so one slot can bind them.

You can watch the tokens that reach the matcher directly:

```python
from chronologia.extract import DateTimeEngine, load_lang_spec

engine = DateTimeEngine(load_lang_spec("en"))
toks = engine.tokenize("the third week of june")
print([t.text for t in toks])   # ['the', '3', 'week', 'of', 'june']
```

"third" was folded to `3`. The matcher never sees a spelled number.

**5. Matcher** (`matcher.py`). Tokens → non-overlapping `Match`es. Each compiled construction order is tried at every start position by a plain backtracking walk (`_walk`).

Optional slots try both present and skipped, and the longest consumption wins. Binding a slot is a single lookup into the language's typed vocab maps, `MONTH` checks `spec.months`, `DAY` checks "is a number 1-31", and so on. There are no per-language regexes to debug, only named slots. Then `_select` sorts every candidate by **longest span first, ties broken by precedence, then by position**, and greedily takes non-overlapping winners.

```python
from chronologia.extract import DateTimeEngine, load_lang_spec

engine = DateTimeEngine(load_lang_spec("en"))
matches = engine.matcher.match(engine.tokenize("june 5th 2027"))
for m in matches:
    print(m.construction, m.span, {k: v.text for k, v in m.slots.items()})
# calendar_date (0, 3) {'MONTH': 'june', 'DAY': '5', 'YEAR': '2027'}
```

**6. Resolver** (`resolver.py`). `Match` + `anchor` → `Resolution`. This is where *all* the date math lives, once, engine-side. Each construction has a `_resolve_<name>` method.

The sign of a "N units ago" offset is read from the direction that the marker declares. So a language cannot get ago/hence backwards because it never writes the sign. An impossible date never raises , `resolve` returns `None` and the construction simply did not fire. A caller can opt in to learn that a refusal was an impossible date: see "Impossible dates and out-of-range ordinals" below.

### One phrase, end to end

Take **"the meeting is on the fifth of june at half past nine"** with the anchor `2024-01-01`, and follow it down the line.

First, tokenizing (normalise → **fold** → merge). "fifth" folds to `5`, "nine" folds to `9`. "Half" and "past" stay as themselves (clock words):

```python
from datetime import datetime
from chronologia.extract import DateTimeEngine, load_lang_spec

engine = DateTimeEngine(load_lang_spec("en"))
sentence = "the meeting is on the fifth of june at half past nine"
toks = engine.tokenize(sentence)
print([(t.index, t.text) for t in toks])  # [(0, 'the'), (1, 'meeting'), (2, 'is'), (3, 'on'), (4, 'the'), (5, '5'), (6, 'of'), (7, 'june'), (8, 'at'), (9, 'half'), (10, 'past'), (11, '9')]
```

The matcher finds **two** non-overlapping constructions, a date and a clock, each claiming only the tokens it can bind:

```python
for m in engine.matcher.match(toks):
    print(m.construction, m.span, {k: v.text for k, v in m.slots.items()})
# calendar_date (3, 8) {'DAY': '5', 'MONTH': 'june'}
# clock_time    (9, 12) {'FRACTION': 'half', 'CLOCKDIR': 'past', 'HOUR': '9'}
```

`calendar_date` matches the whole span `(3, 8)`, "on the 5 of june", with the literal `on`, `the` and `of` connective tokens. It binds the slots `DAY` (token 5) and `MONTH` (token 7). It resolves to the day-wide span `2024-06-05`. `clock_time` binds `FRACTION CLOCKDIR HOUR` ("half past 9") and resolves to the minute-wide span `09:30`. The words `the meeting is` and `at` bind nothing (the leading `on the` is consumed inside the date's match span).

Next, the **constraint core** reads the two matches as facts of one event. The date allows one day, and the clock allows the times 09:30 and 21:30 of every day. The times that obey both are 5 June at 09:30 and at 21:30, and a named day keeps the hour as said. The result is June 5th at 09:30:

```python
from chronologia import extract_timespan

span, remainder = extract_timespan(sentence, "en", datetime(2024, 1, 1))
print(span.start_datetime, "->", span.end_datetime)  # 2024-06-05 09:30:00 -> 2024-06-05 09:31:00
# a minute wide, the clock's precision
print(span.width)  # 0:01:00
print(repr(remainder))  # 'the meeting is'
```

The result is the minute-wide span at half past nine on the fifth of June, and the remainder is every token no construction consumed: `the meeting is`. The connective words `on`, `the`, `of` and `at` belong to the date and clock matches, so they are not left over.

`explain` sees exactly these decisions, because it runs the same pre-match pipeline, fold and all. Its trace of this sentence shows both winners with their real bindings: "fifth" folded to `5`, so `calendar_date` binds `DAY`, and `clock_time` binds "half past 9":

```python
from chronologia import explain

trace = explain(sentence, "en", datetime(2024, 1, 1))
print(len(trace.winners), "winner(s)")   # 2 winner(s)
for w in trace.winners:
    print(w.match.construction, sorted(w.match.slots.keys()))
# calendar_date ['DAY', 'MONTH']
# clock_time ['CLOCKDIR', 'FRACTION', 'HOUR']
```

The trace mirrors the matcher blocks above token for token, and it shows why a candidate lost. The constraint core then joins the winners. [`left_out`](#a-time-that-the-reading-leaves-out) lists each time of the text that the core does not use, with the reason.

### Precedence: the verbatim order

Precedence is **not** the first tie-breaker. Span length is. Two candidates only reach the precedence comparison when they cover an **equally long** overlapping span. The order lives in `PRECEDENCE` in `compiler.py` (lower rank = higher priority). Here are the ranks that matter, with a note on the pairs that matter:

| rank | constructions |
|------|---------------|
| 0 | `era_date`, `named_period`, `deep_time`, `decade_bc` |
| 1 | `era_bc`, `era_ad`, `era_bp`, `scoped_bc`, `scoped_ad`, `regnal_date`, `roman_date`, `military_time`, `hebrew_new_year` |
| 2 | `scoped_ordinal`, `month_fuzzy`, `half_period`, `month_day_ref`, `decade_ref` |
| 3 | `season_ref` |
| 4 | `iso_date` |
| 5 | `reckoned_date` |
| 6 | `calendar_date`, `subdivision_time`, `year_ref` |
| 7 | `clock_time` |
| 8 | `weekday_ref`, `cycle_ref`, `daypart_ref`, `named_day_after`, `named_day_before`, `weekday_offset` |
| 9 | `relative_offset` |
| 10 | `named_day` |

Why the adjacent pairs are ordered the way they are:

- **`military_time` (1) over `scoped_ordinal` (2)**: "1500 hours" would otherwise read as an "N-th hour" scoped ordinal. Military time carries the more specific `hours` vocabulary and wins the same-span tie.
- **`regnal_date` / `roman_date` (1) over the scoped/calendar families**, they carry the most specific vocabulary (era names, `Kalends`). So a name that also looks like a generic date resolves as the special calendar.
- **`decade_ref` (2) over `year_ref` (6)**: "the 1990s" carries the plural marker a bare year lacks, so the same digits read as a decade, not a year.
- **`reckoned_date` (5) over `calendar_date` (6)**: a non-Gregorian month name is more specific than a Gregorian one covering the same tokens.
- **`year_ref` (6) just below `calendar_date`**: a bare year is the least specific calendar reference. Anything more specific that also covers the digits must win.

You can watch a real precedence decision, here `military_time` beats `year_ref` because it covers the longer span `(0, 2)` versus `(0, 1)`:

```python
from chronologia import explain

report = explain("1500 hours", "en", datetime(2024, 1, 1)).report().splitlines()
print(report[2].strip())  # MATCH military_time span=(0, 2) slots={'MILTIME': '1500'} -> 2024-01-01 15:00 – 15:01
print(report[3].strip())  # lost  year_ref span=(0, 1): overlaps military_time span=(0, 2) which is longer
```

**Why the grammar needs an era tail, a worked lesson**. Precedence only settles *equal-length* overlaps. It does **not** reach across differently-sized spans, and it cannot make a construction match tokens it has no order for. So a scoped period on the BC axis is not something the ranking can conjure: "3rd century BC" needs a *construction* whose order actually spans the scope word **and** the era word.

That is exactly what `scoped_bc` (and its AD twin `scoped_ad`) is, the order `article? ORD SCOPE_UNIT bc`. Because it covers one more token than the bare `scoped_ordinal` ("3rd century"), it wins on span length outright. Its resolver reads the period off the BC axis via the era registry:

```python
from chronologia import extract_timespan

span, remainder = extract_timespan("3rd century bc", "en", datetime(2024, 1, 1))
print(span.start.year, span.end.year, "|", repr(remainder))  # -299 -199 | ''
```

The 3rd century BC is the BC years 300..201, astronomically `[-299, -199)`, a century-wide span, `bc` consumed, nothing stranded in the remainder. An explicit `ad`/`ce` marker takes the same shape on the AD axis (`scoped_ad`), so "2nd century ad" resolves to `[100, 200)` with the marker consumed rather than left over. The lesson generalises: when a phrase joins two vocabularies the table alone cannot bridge them. You add the order that spans both. Ranking decides ties. It never substitutes for a missing rule.

### Above the grammar: ranges and the constraint core

The function `read` in `chronologia/extract/reading.py` tokenizes a text once and lists its readings. The range, the open range, the reading of the present instant and the "new year" reading come first. The point readings follow in scoring order. Both `extract_timespan` and `extract_candidates` select from that list. Three behaviours work **above** the token grammar, because they join *whole sub-parses* rather than bind tokens. The ranges live in `chronologia/extract/timespan.py`, and the constraint core in `chronologia/extract/constraints/`:

- **Ranges** (`_extract_range`). "from A to B" / "between A and B" a surface regex detects it, then **each endpoint is parsed independently** by a full recursive `extract_timespan`. The engine stitches the two spans: the left edge of A to the right edge of B. If B wraps past A, the engine rolls B forward a day or a week. This fires only when both sides parse on their own. That keeps "quarter to five" (a clock, not a range) from reading as "quarter" → "five". Suppose B rolled past A only because the future preference of A leaped it a whole year ahead (a range that straddles the anchor). Then the engine pulls A back one year instead. So both endpoints stay in one frame.
- **Open-ended ranges** (`_extract_open_range`). A leading `until` or `through` (open start) or `since` (open end) marker with a single parseable endpoint. The open edge is the anchor instant. The endpoint keeps its closed-range edge: `.end` for an *until* endpoint, `.start` for a *since* endpoint.
- **The constraint core** (the step you saw in the worked trace). It joins days, clocks and parts of the day that belong to one event.

These live above the grammar on purpose: a construction's job is to bind a contiguous run of tokens to one meaning. A range framing and a date-plus-time pairing each combine *two independent meanings*, which is not something a single token-span construction can express. Keeping them out of the matcher keeps every construction a local, testable token rule, and keeps the cross-construction logic in one readable place.

### The constraint core: facts, groups, solve, choose

"Friday evening at 8" holds three matches: a day, a part of the day and a clock. Each match says which times it allows, and the reading is the time that all of them allow.

```mermaid
flowchart LR
    R["matches with their resolutions"] --> F["facts: what each match allows"]
    F --> G["groups: which facts belong to one event"]
    G --> S["solve: every time that obeys all facts of the event"]
    S --> C["choose: the time that the rulings put first"]
    C --> O["one Resolution"]
```

1. **Facts** (`facts.py`). Each match becomes a fact of one kind: a set of days, the readings of a clock, or a part of the day with the hours that it allows. "Friday" allows each Friday. "8" allows 08:00 and 20:00. "Evening" allows the clock 8 as 20:00 only. "Tonight" gives two facts, a day and a part of the day.
2. **Groups** (`groups.py`). "Dinner friday at 8, call mum on sunday" names two events, and no fact of one may limit the other. The function `split_events` reads the words and the punctuation between two facts, in four passes: a weekday and the date behind it, the facts that touch, and twice the phrases of one clause. A code from `G1` to `G7` names the reason for each join and each boundary. The numbers are names and give no order.
3. **Solve** (`solve.py`). It intersects the facts of one event and gives every time that obeys them, past ones included. It is set arithmetic, with no words and no text. Facts that share no time have no solution: "15:00 in the morning" is no reading. A written date wins over a weekday that does not fit it.
4. **Choose** (`choose.py`). It sorts the solutions by [the rulings](rulings.md): a time that is ahead before one that has passed, the hour as said on a named day, the nearest day first. Every preference has its place in one sort key, so a ruling changes in one place.

A fact that the chosen event does not use stays in the remainder.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)      # a Tuesday
for text in ("friday evening at 8", "friday at 8", "dinner friday at 8, call mum on sunday"):
    span, remainder = extract_timespan(text, "en", anchor)
    print(span.start_datetime, "|", remainder)
# 2017-06-30 20:00:00 | 
# 2017-06-30 08:00:00 | 
# 2017-06-30 08:00:00 | dinner call mum on sunday
```

Five rules about one kind of word stand outside `groups.py`:

| Function | What it does |
|---|---|
| `_holidays_of_years` in `facts.py` | makes one date of a holiday and its year, before there are facts |
| `noon_as_part` in `clocks.py` | makes "noon" a part of the day beside a clock that is at most an hour away: German "Freitagmittag um 1" is 13:00 |
| `holds_clock` in `nights.py` | refuses an event where a clock from 21:00 stands beside a night that can be another night ([ruling 36](rulings.md)) |
| `_with_later_period` in `read.py` | gives a clock with no day the week or the month behind it: "i work at 7 am all next week" is that week, and not today |
| `_running_periods` in `read.py` | sets aside the present period where another word names the time: "this month at 8" is the next 8 o'clock |

The core holds no word of any language. The words that join or part two facts come from the `.voc` files of the locale, through `words.py`. [Adding a language](adding-a-language.md#clock-landmarks-and-dayparts) lists the files. So a fix for one sentence is one of three things: a fact that says the wrong times, a general rule of the groups, or a missing word in a `.voc` file.

### Who calls the core

`read.py` runs the four steps. It has three uses:

| Use | Called by | What it returns |
|---|---|---|
| `read_event` | `extract_timespan`, `explain` | the time of one event. `main_event` in `groups.py` says which one: in most texts the first event that names a day or a clock |
| `read_events` | `extract_timespans` | each event of the text with its time. An event whose facts contradict each other has no time, and each of its matches is a mention |
| `read_event` with `as_written` | the ends of a range, the hours of a repeat | the same, with each hour as it is written. The other end or the repeat sets the day, so "8" is 08:00 and does not move to the next 8 o'clock |

Two kinds of phrase do not come from the core. The range code of `timespan.py` finds the two ends of a range, reads each end with the core, and puts the ends together. The recurrence code of `nseries.py` finds the rule of a repeat ("every friday") and reads the times in it with the core.

### A time that the reading leaves out

A text can name a time that the reading does not use. `trace.left_out` lists each one with its match and the reason, and `report()` prints a line for it:

```python
from chronologia import explain

trace = explain("dentist at 3, tonight we party", "en", anchor)
for left in trace.left_out:
    print(" ".join(token.text for token in trace.tokens[slice(*left.match.span)]), "|", left.reason)
# tonight | in another clause
```

| Reason | When it applies |
|---|---|
| in another sentence | a sentence ends between the two times: "monday. we eat at 8" leaves out "at 8" |
| in another clause | a clause begins between them: "dentist at 3, tonight we party" leaves out "tonight" |
| another clock | the text has two clocks: "the meeting is on friday at 9 and the party on saturday at 8" leaves out "saturday" and "at 8" |
| on another day or at another hour | the two times share no moment: "friday saturday at 8" leaves out "saturday" and "at 8" |
| no rule joins it to the time | other words stand between the two times, and no rule reads them: "until friday we eat at 8" leaves out "at 8" |
| the written date is on another weekday | the weekday and the date disagree: "friday in a week, october 30" leaves out "friday" |
| does not agree with the day or the clock beside it | another time word disagrees: the same text leaves out "in a week" |
| the reading is a period, which has no one hour | a clock stands beside a period, such as a month, that names no one day: "at 8 next month" leaves out "at 8" |
| says nothing about the hour beside it | a word for a part of the day gives that hour no reading: "tonight at 17:00" leaves out "tonight" |
| a count or a length, and no hour | the number counts hours: Dutch "morgen een vergadering van 2 uur om 9 uur" leaves out "2 uur" |
| the number of another thing | the number belongs to a word that is no date or clock: Italian "tra il dieci e il tredici maggio" leaves out "il dieci e il tredici" |
| no year of the weekday beside it | a number that can be a year stands beside a weekday: "1500 on friday" leaves out "1500" |
| says how often, and the clock gives the time | a repeat stands beside a clock: French "à midi chaque jour cette semaine" leaves out the match "jour cette" |
| the end of a range that starts at the clock in front | a clock ends a range: French "réunion de midi à 14h demain" leaves out "à 14h" |

### Adding a capability vs. adding a language

The two extension paths never cross:

- **Add a language**: pure data, no Python. Create `chronologia/locale/<code>/`, translate the `.voc` surface forms, write a `lang.json` listing the constructions the language enables and its calendar conventions. The stations already know what to do with the vocab. This is the path detailed in *[How a language works, and how to add one](locale-data.md#how-a-language-works-and-how-to-add-one)* below.
- **Add a capability**: a *construction*. Give it an entry in `PRECEDENCE` (`compiler.py`). Let each language declare its `orders` and any slot vocabulary. Teach `_bind` (`matcher.py`) any slot names. Write one `_resolve_<name>` method (`resolver.py`) for the date math, and add its entry in `Resolver._HANDLERS`. The capability then works for *every* language that lists it, because the resolver is language-agnostic.

Concretely: teaching the engine a *word for June* is a one-line vocabulary edit. To understand *"the Nth quarter of YEAR"* you add a construction (order, slot and resolver). English, Polish and every other locale can use it as soon as they list it.

### Honest limits

The matcher is a clean, local token-span grammar, and that buys real limitations, stated plainly:

- **No crossing or discontiguous spans**. A construction binds one *contiguous* run of tokens. A meaning split across a gap ("the 3rd … of the months I mentioned") or interleaved with another construction cannot be expressed as a single `Match`. Two *adjacent* vocabularies may need to combine, such as a scope word and an era word in "3rd century BC". The fix is a construction whose order spans both. `scoped_bc` is such a construction. The contiguity limit only bites when the tokens are genuinely not adjacent.
- **No scattered sets**. "the first and third Mondays" names a *set* of days. The engine resolves single spans, not enumerated collections.
- **`extract_timespan` returns one reading.** `_select` takes the longest, highest-precedence, earliest candidate. A phrase with several plausible readings yields the first one, with no signal that another was possible. `extract_candidates` is the way to see the others. It returns up to `limit` (default 5) of the readings that the matcher considered, ranked, with the `confidence` and leftover text of each. It leaves out the readings that a veto drops. `explain` shows why a loser lost. A caller that must not guess calls `extract_candidates`, and picks by rank as described in "How sure is it?". The contract of `extract_timespan` stays one span or `None`.

## Internals: the token stream is the single currency

Everything downstream of the tokenizer speaks **tokens**, never re-joined strings. A token carries its normalised text, its original surface, and the half-open character extent `[char_start, char_end)` of where it came from in the input. That extent is the load-bearing detail. It lets any stage point back at the exact characters that a token was read from, with no further search of the string.

The pipeline runs in two halves, split so a range can reuse it:

- **`pretokens`**: tokenize then normalise. This is the *pre-fold* stream: spelled numbers are still separate words and, crucially, the `and` / `to` that frame a range are still their own tokens.
- **`fold_tokens`**: the folding tail: the spelled-number fold, the Roman-numeral fold, and the multiword-vocabulary merge. Folding a spelled number merges the words around it. So `between 3 and 5` would collapse the `and` away, which is exactly why range detection reads the *pre-fold* stream and folds each endpoint's slice on its own instead.

`extract_timespan` tokenizes **once** and threads that one stream through every stage:

1. range detection (`from A to B`, `between A and B`, `A - B`) scans the pre-fold stream for the first connector. It is a scan, never a recursion per connector. It resolves each endpoint from a *slice* of that stream, folded in isolation. No substring is re-tokenized, and a pathological connector chain cannot exhaust the stack.
2. open-range detection (`until friday`, `since 2019`) does the same with a leading or postposed marker.
3. the single-span core (`_resolve_core`) folds the whole stream, matches and resolves. It then runs the post-resolution passes: business days, anchored offsets, ordinal counts, "week of" widening and the constraint core. All of these transform match and resolution objects over that same stream, and they mark which token positions they consumed.

The engine then renders the **remainder** from the tokens that no construction claimed. `render_remainder` slices each run of consecutive unconsumed tokens out of the original text. Punctuation *inside* a run survives. It also collapses whitespace. It is the single source of every leftover string the public edges return, `extract_timespan`, `extract_candidates`, `extract_duration`, `extract_recurrence` all route through it. Because the remainder is sliced from recorded extents rather than re-joined from token surfaces, there is no raw-string range regex left to re-scan the input. No offset ever has to be recovered by searching.

---
[← Dates and times for a screen](written.md) · [Home](index.md) · [Locale data files →](locale-data.md)
