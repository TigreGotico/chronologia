# Confidence, candidates and explain

<!-- agent-hint
covers: how to see why a phrase parsed as it did, how the confidence score is built and how to list the ranked readings
source: chronologia/extract/confidence.py, chronologia/extract/explain.py, chronologia/data/branch_priors.json
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-confidence.md
see: docs/extraction.md, docs/transparency.md, docs/rulings.md
-->

This page answers: how sure is the library of a reading, and which other readings did it see?

```python
from datetime import datetime, timedelta
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon; the examples below reuse it
```

## Seeing why a parse landed

`explain` opens a debug window over the same pipeline: the tokens, every construction that matched, and which one won. It takes a compiled language spec rather than a language code.

```python
from chronologia import explain
from chronologia.extract import load_lang_spec
from datetime import datetime

trace = explain("the 3rd week of june 1969", load_lang_spec("en"),
                datetime(2017, 6, 27))
print(len(trace.tokens), "tokens,", len(trace.winners), "winning construction")  # 6 tokens, 1 winning construction
```

`trace.report()` returns the whole trace as readable text. Use it when a phrase parses to something you did not expect. The function `explain` runs the **identical** pre-match pipeline as `extract_timespan`, with the same spelled-number fold and multiword merge. So its trace of a phrase reflects the real parse token-for-token, written-out numbers and all.

## How sure is it? Confidence and ranked candidates

Every parse also carries a **confidence**, a number in `(0, 1]` saying how much the engine trusts that this reading is the one you meant. It is computed from signals the parse already produced and would otherwise throw away, and it is **deterministic**: the same text always scores the same. There is no machine learning anywhere in it.

`extract_candidates` returns the ranked list of up to `limit` readings (default
5) the matcher considered, not just the winner `extract_timespan` hands back, but the runner-ups too. Each with its confidence and the leftover text. A veto (an excluded reference, an impossible date) drops a reading from the list:

```python
from chronologia.extract import extract_candidates
from datetime import datetime

for c in extract_candidates("june 2027", "en", datetime(2017, 6, 27)):
    print(c.construction, round(c.confidence, 3), repr(c.remainder))
# calendar_date ''      -> the whole phrase read as a month+year, ranked first
# year_ref      'june'  -> a weaker reading: just "2027", "june" stranded, ranked lower
```

The score answers "how sure are we of this reading", not "how much of the sentence did it explain". A phrase read the same way scores the same however much ordinary conversation surrounds it:

```python
scores = [extract_candidates(text, "en")[0].confidence
          for text in ("tomorrow", "meet me tomorrow if that works for you at all")]
assert scores[0] == scores[1]
```

The two phrases score the same.

`extract_timespans` (multi-mention) and `extract_event` also surface the score: each `TimeMention` and each `Event` carries a `.confidence`. Each mention is scored on its own reading rather than on its share of the carrier sentence.

### Alternative readings of an ambiguous phrase

A phrase can name a time in more than one way. `extract_candidates` lists the readings, ranked, and `extract_timespan` returns the first one. A bare "before X" with no count, such as "before christmas", is an exception. `extract_timespan` builds it after the core match. `extract_candidates` does not run that step. So the list holds only the holiday. The ranges with "until", "since" and "from" come from both functions alike. When `extract_timespan` declines a phrase (a bare "after X", or a decline case of rulings 20 and 22), it returns `None` while `extract_candidates` still lists readings.

Rulings 31 and 34 give readings that the engine does not return.

Ruling 31 ranks the readings of pt "às 9 uma hora antes do natal". The phrase has a stated clock (9), an offset (one hour before Christmas) and a twelve-hour choice for the 9. Ruling 31 orders three readings: the stated clock on the day the offset lands on (24 December 21:00), the offset instant (24 December 23:00), and the other twelve-hour reading of the clock. The engine does not return that order. Said at 2026-11-18 10:00, `extract_candidates` lists 24 December 09:00 first, then 25 December (the holiday), then 21:00 on 18 November (the anchor day). The 21:00 and 23:00 readings of 24 December are not in the list.

Ruling 34 rules that a lone numeral (da "20", nl "2", en "20") is a candidate, not a reading. The function `extract_candidates` lists the hour, the day of the month and the year that it could be, ranked low. The engine returns nothing for these numerals. `extract_timespan` returns `None` and `extract_candidates` returns an empty list.

### Where a reading sits in the text

Each candidate carries `char_span`, a pair `(start, end)`. It counts characters in the string you passed, before any normalisation, and it is half-open: `text[start:end]` is the phrase that candidate consumed. The candidates are ranked, and each one has its own span.

```python
text = "call me tomorrow at 3 pm please"
top = extract_candidates(text, "en", datetime(2017, 6, 27, 13, 4))[0]
print(top.char_span)
# (8, 24)
start, end = top.char_span
print(repr(text[start:end]))
# 'tomorrow at 3 pm'
print(repr(top.remainder))
# 'call me please'
```

The span runs from the first character the candidate consumed to the last one. When the consumed words are not next to each other, the words between them are inside the span and also in `remainder`. A range includes its lead word and its connector ("from june 5th to june 12th" is `(0, 26)`). A word that the engine leaves unconsumed stays out of the span at either end. The value `char_span` is `None` only when no consumed word has a position in the text.

`extract_timespan` returns `(span, remainder)` and no position. Its answer can differ from `extract_candidates(...)[0]`. A length after a clock extends the answer, so the span in `char_span` of the first candidate covers less than the answer does:

```python
text = "Besprechung um 15:15 für 45 Minuten"
span, remainder = extract_timespan(text, "de", datetime(2017, 6, 27, 13, 4))
print(span.start_datetime, span.end_datetime, repr(remainder))
# 2017-06-27 15:15:00 2017-06-27 16:00:00 'Besprechung'
top = extract_candidates(text, "de", datetime(2017, 6, 27, 13, 4))[0]
print(top.construction, top.span.end_datetime, top.char_span)
# clock_time 2017-06-27 15:16:00 (15, 20)
```

Here the answer runs to 16:00 and covers "um 15:15 für 45 Minuten". The first candidate is the clock alone, `text[15:20]`, which is "15:15". Take the position from the candidate whose `span` is the one you use.

### What the score is made of

It is a **weighted product** of factors, each a multiplier in `(0, 1]` where `1.0` means "no objection":

```
confidence = coverage · (specificity^0.40 · homograph^0.30 · fold^0.15 · basis^0.15)
                      · doubt · anchoring · stranded
```

* **coverage**: the share of the *date-bearing region* the reading claimed. The region is the contiguous run of tokens some reading wanted. It stops at the first word nothing temporal was found in, so the prose around a date is never counted against it. Coverage enters *linearly*, because it is the strongest signal. Take two readings of "tomorrow at 3pm". The reading that explains three of the four tokens gets about twice the trust of the reading that explains two.
* **specificity**: read straight off the construction precedence table (`chronologia/extract/compiler.py`): an era, regnal or deep-time reading carries the most specific vocabulary and scores highest. A bare year is the least specific and scores lowest.
* **homograph**: a penalty when the reading leans on a language's short weekday-abbreviation surface (the forms like "mar", "so", "zo" that also read as ordinary words). That set is the locale's own data, the abbreviations the loader keeps out of the full weekday names, not a hand-listed lexicon.
* **fold**: a plain digit ("5") is trusted over a spelled-out number the engine folded ("five") over a multiword surface it glued back together ("bronze age"). Each rung down is a small penalty.
* **basis**: the resolved span's own provenance: `exact` > `tabulated` > `reconstructed` > `predicted` (see [deep time](deep-time.md)).
* **branch prior**: the measured accuracy of the construction on the fit split of the date benches (rows with `int(id, 16) % 5 == 0`), scaled so that the most accurate construction gives `1.0`. The open_range construction is held at `1.0`. The table and its source are in `chronologia/data/branch_priors.json`. A construction with no fit rows gives `1.0`. A range candidate takes the prior of its range construction.

* **doubt**: a bare hour followed by a counted noun ("at 5 people") scores `0.5`.
* **anchoring**: a month, season or clock-landmark word that stands alone, with no temporal marker in the span or next to it, scores `0.75`. Alone, these words are common nouns as often as dates: "o verão estava quente", "la surface de Mars", da "en lækker middag". The markers are the locale's own connectors for times (`at`, `on`, `in`, `during`, `from`, `until` and the like). A word that is also an "of" word (`de`, hi `की`) links nouns, so it is not a marker. Articles do not count as words ("o verão" is one word). A weekday, a holiday, a day word or a daypart is not judged, because speakers use it as an adverb with no preposition ("lundi je pars"). A word that is the whole input keeps the date sense.
* **stranded**: a time unit word that follows the span in the same phrase, and that the reading does not read, scores `0.6`. An hour word right after a clock reading that ends on a number is the unit of that clock, so it is not stranded (fr "à 19 heures" read as "à 19"). The phrase continues over numbers, connectors, articles and relative markers for at most five words, and stops at a clause break or at any other word. In fr "cet après-midi de une heure à cinq heures", the daypart reading leaves "heure" unread.

The four quality factors combine as a weighted geometric mean. So a single weak signal drags the whole score down the way a weak link should, and every input has a clear unit-interval reading. The last three factors are facts about the shape of the reading. They multiply the product outside the mean, so the exponents and their order stay the same. Each value is a declared prior, not a value fitted to a benchmark: a lone period word keeps three quarters of its score, which puts it under a marked reading of the same kind; a stranded unit costs more, because the reading misses part of its own phrase. The factors do not change the top reading. They can change the order of the other candidates, because the engine sorts the candidates that are not primary by confidence. A consumer that takes the first candidate that meets its own test can get a different candidate.

### What confidence is **not**

It is **not a probability**. It does not estimate "the chance this parse is correct" and the numbers do not sum to one across candidates. It is a *relative trust score* built to **rank** readings. Nothing more. Do not threshold it as if 0.7 meant "70 % likely right".

`chronologia.extract.confidence.SETTINGS` gives three cut-offs, fitted on the same split as the branch priors: `low` keeps every reading, `medium` is the lowest score at which the kept fit rows reach a precision of 0.80, and `high` the lowest at which they reach 0.90. The values and their source are in `chronologia/data/branch_priors.json`.

A consumer picks a reading by rank: the first candidate, or the first one that meets the consumer's own test. The cases where a reading should not be acted on are the documented decline cases, not a fixed score. There are three such cases. The first is a bare number with no clock marker (ruling 34 rules it a candidate, not a reading, so the engine returns neither).

The second is a counted noun after a clock preposition (ruling 22). The third is a clock that the part of the day contradicts (ruling 20). In each case the engine declines or ranks the reading low by a rule in [rulings.md](rulings.md). The consumer reads the rule instead of a number.

It is also **not a judgement about the sentence**. The parser cannot tell a look-alike from a real date, for example "christmas came early" or "fall for the trick". It reads the look-alike as confidently as the real thing, because the reading is the same. Telling the two apart needs the sentence's meaning, which belongs to the consumer (see [look-alike words](extraction-refusals.md#known-limitations-homographs-and-confusables)).

The engine holds itself to two tested rules (`test/test_confidence.py`). Take a sample of the gold corpus of every language. A fully claimed gold phrase scores above each partial reading of the same text. A phrase scores the same alone and in a long sentence.

## Reasons and confidence

Some dates are also something else. "Avenida 25 de abril" is a street, and "25 de abril" is a date. The library reads the date and says why the reading is weak. A date right after a place noun has `Reason.LOCATION_NAME`. A reading that is sure has no reasons.

`Reason` is a string enumeration. Each value is the lower-case member name. `ARTICLE` and `HOMOGRAPH` have the same values as `numtag.Reason`. `REASON_CONFIDENCE` maps each member to its factor.

| Member | Definition | Example | Factor |
| :--- | :--- | :--- | ---: |
| `LOCATION_NAME` | The words are also a place name. | "avenida 25 de abril" | 0.3 |
| `HOLIDAY_NAME` | The words are also the name of a holiday or of a thing named for one. | "the christmas spirit" | 0.4 |
| `PROPER_NAME` | The words are also a person's name or another proper name. | "don Domingo" | 0.3 |
| `ARTICLE` | A number or an ordinal is also the indefinite article. | "one day of winter" | 0.3 |
| `HOMOGRAPH` | A date word has a more frequent other sense. | "o mar" | 0.4 |
| `HABITUAL` | The words state a custom, not a point in time. | "ogni inverno" | 0.4 |
| `CONCESSIVE` | A focus particle makes the date the unlikely case. | "même en plein été" | 0.3 |
| `SCENE_FRAME` | An indefinite frame sets a scene. | "numa manhã de inverno" | 0.3 |
| `COUNTED_NOUN` | The number counts the next noun. | "a las 5 personas" | 0.4 |

These rules set a reason:

- `LOCATION_NAME`: a day and a month right after a word of `marker_place_noun.voc` ("avenida 25 de abril"), also when that date is a holiday.
- `PROPER_NAME`: a one-word weekday or month with a capital, right after a title of `marker_name_title.voc` ("don Domingo"), or after a possessive of `marker_name_possessive.voc` and a noun of `marker_name_relation.voc` ("mi primo Julio"). In a language with `marker_name_date_head.voc` (es, fr), a one-word month with a capital inside a sentence takes the reason too ("Parce, Julio me dijo", "la surface de Mars"). A date connector before the word keeps a plain date ("en Julio", "depuis Mars", "au mois de Mars").
- `HABITUAL`: a bare holiday name after a time preposition, in a clause with a word of `marker_habitual_adverb.voc` ("o bacalhau nunca falta na consoada").
- `HABITUAL`: pt "até hoje" directly after a verb of `marker_persistive_state.voc` ("a tradição continua até hoje"). The words may mean "still goes on" or "goes on until today" ("a promoção continua até hoje"). A clock word, a part of the day or a number after "hoje", or another day word in the text, keeps a plain date. "até hoje" directly after a first-person verb of memory of `clause_persistive_memory.voc` ("lembro até hoje") means "to this day" and gives no date. "até hoje" at the start of its clause gives no date when, after at most one subject word, a verb of `clause_persistive_verb.voc` follows ("e até hoje eu concordo", "até hoje acredito em ti"), and no later word of the clause is a word of `clause_persistive_block.voc` ("que", a modal) or an infinitive ("até hoje concordo que devem pagar" keeps the date). With no such cue, a fronted "até hoje" is a limit and keeps the date ("até hoje podem votar").
- `HABITUAL`: "today" and a particle of `marker_today_persistive.voc` in a clause that ends in a simple present with an ending of `marker_present_ending.voc` (mwr "आज ई वां री बातां करै"). The mwr -ै present is also a subjunctive and a future, so the words may mean "still" or "today". A last word of `marker_habitual_aux.voc` or `marker_present_copula.voc` (है, लागै, हुवै) is an auxiliary or a copula, not a simple present, and gets no reason. A postposition or a locative of `marker_postposition.voc` (सागै, कनै, घरै), a pronoun of `marker_genitive_pronoun.voc` (म्हारै), or a word after a genitive also gets no reason. A day word of `marker_other_day.voc` (काल) in the text keeps a plain date. छै is not in the copula list, because the mwr sources give है as the present of the copula.
- `HABITUAL`: hi a bare part of the day (the match has no other slot) that starts later than the anchor time, in a clause whose last word is a perfective of `marker_past_event.voc`, `marker_tense_past.voc` or `marker_tense_perfective.voc` ("शाम तक सबकी आँखें थक गईं"). A past event cannot lie in a part of the day that has not started, so the words narrate. A part of the day that has started at the anchor time ("रात" at 23:00), and a day word, weekday, month or number in the text, keep a plain reading. A night band that wraps past midnight counts as started from its start time to its end time.

No rule sets the other members. For the readings they name, `extract_timespan` returns `None`.

The reasons are on the result of `extract_timespan` (`.reasons`), on each candidate of `extract_candidates` and on each mention of `extract_timespans`. They are no part of equality, and a result still unpacks as `(span, remainder)`. Each candidate with reasons that one match of `extract_candidates` reads takes the factor of the reason, so it has a lower confidence. The result of `extract_timespan` has no confidence. A reading with several reasons takes the lowest factor. The factor multiplies the score, as the other factors do. A range, an open range and a composed reading (a day with a clock) carry the reasons of each reading they are built from.

```python
from datetime import datetime
from chronologia import Reason, extract_candidates, extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)
street = extract_timespan("Moro na avenida 25 de abril.", "pt", anchor)
print(street.span.start_datetime, sorted(r.value for r in street.reasons))  # 2018-04-25 00:00:00 ['location_name']
plain = extract_timespan("O hospital abre a 25 de abril.", "pt", anchor)
print(plain.span.start_datetime, sorted(plain.reasons))  # 2018-04-25 00:00:00 []
top = extract_candidates("Moro na avenida 25 de abril.", "pt", anchor)[0]
print(top.confidence, sorted(r.value for r in top.reasons))  # 0.2536 ['location_name']
cousin = extract_timespan("Mi primo Julio vino.", "es", anchor)
print(cousin.span.start_datetime, sorted(r.value for r in cousin.reasons))  # 2017-07-01 00:00:00 ['proper_name']
custom = extract_timespan("O bacalhau nunca falta na consoada.", "pt", anchor)
print(custom.span.start_datetime, sorted(r.value for r in custom.reasons))  # 2017-12-24 00:00:00 ['habitual']
```

A reading with reasons yields to a reading with no reasons from other words of the text. `extract_timespan` returns the plain reading when its words and the words of the weak reading do not overlap. A range keeps its reasons, because each endpoint shares words with the range. When the list of `extract_candidates` holds the reading that `extract_timespan` returns, that candidate is first. The weak reading that gave way is second. The other candidates follow in confidence order.

```python
cousin = extract_timespan("Mi primo Julio llega el 3 de agosto.", "es", anchor)
print(cousin.span.start_datetime, sorted(cousin.reasons))  # 2017-08-03 00:00:00 []
```

The caller decides what to do with a weak reading. The keyword `refuse` takes a set of reasons. A reading with one of them is dropped, and so are the other parts of the words that gave it the reason ("avenida 25 de abril de 1974" gives no month and no year). The default refuses nothing. `extract_timespan`, `extract_timespans` and `extract_candidates` take `refuse`. `refuse=frozenset(Reason)` drops every weak reading. A range with a refused endpoint is no range: the other endpoint is read alone, and the words of the refused endpoint stay in the remainder. When both endpoints are refused, the result is `None`. `explain` and `extract_duration` take no `refuse`: a duration has no reasons.

```python
print(extract_timespan("Moro na avenida 25 de abril.", "pt", anchor, refuse={Reason.LOCATION_NAME}))  # None
print(extract_candidates("Moro na avenida 25 de abril.", "pt", anchor, refuse=frozenset(Reason)))  # []
```

The place nouns are in `marker_place_noun.voc` of each locale. A word of `marker_place_link.voc` may stand between the noun and the date (French "rue du 4 septembre"). A comma, a colon or any other word between the noun and the date leaves the date plain: "la rue, le 4 septembre" and "o hospital abre a 25 de abril" have no reasons.

---
[← When the library returns nothing](extraction-refusals.md) · [Home](index.md) · [Troubleshooting: why did I get None or a wrong date →](troubleshooting.md)
