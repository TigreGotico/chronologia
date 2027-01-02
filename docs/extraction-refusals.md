# When the library returns nothing

<!-- agent-hint
covers: why extract_timespan returns None for some phrases, how to tell a refusal from a bug, impossible dates and look-alike words
source: chronologia/extract/impossible.py, chronologia/locale/
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-refusals.md
see: docs/extraction.md, docs/transparency.md, docs/languages/index.md
-->

This page answers: why did my phrase give `None`, and is that a bug?

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)
```

## When a language declines a phrase

A language code in the [support table](languages/index.md#support-table) does not promise that the language reads every construction of these guides. A locale ships a construction only where the surface form is **attested**. A dictionary, a language authority, a style guide or a native speaker's confirmation must say that this is how people say it. Where the sources conflict, or none of them names a form, the locale ships nothing.

The phrase then returns `None`. If part of the phrase is a construction that the locale knows, the call returns a narrower span. The unreadable words stay in the remainder. Either way that is a deliberate answer, not a hole someone forgot to fill.

The same reasoning governs the rest of the library: **a wrong span is worse than no span**. A caller cannot tell a guessed date from a computed date. Suppose a Macedonian locale invented a minutes-to-the-hour form because most of Europe has one. Then "five to nine" would come back as a confident 08:55 in a language that counts only forward from the hour.

The scheduler on the other end would act on it. Refusing costs the caller one phrase. Guessing costs them a wrong appointment they have no way to detect.

Refusals are not blanket. They are as narrow as the evidence, and the rest of the language keeps working around them. Macedonian reads clock times fine. It reads them the additive way its own style guides document:

```python
from chronologia import extract_timespan
from datetime import datetime

anchor = datetime(2017, 6, 27, 13, 4)

span, _ = extract_timespan("девет и педесет", "mk", anchor)   # "nine and fifty"
print(span.start_datetime)  # 2017-06-27 21:50:00

# a minutes-to form
print(extract_timespan("без пет девет", "mk", anchor))  # None
```

Serbian shows the other shape of a refusal: one *word* declines, while a synonym answers. *Nedelja* names both Sunday and the week. The sources disagree about which sense dominates in the genitive that "last" and "next" use. *Sedmica* is unambiguously the week. So it carries the reading and *nedelja* declines rather than pick a side:

```python
span, _ = extract_timespan("prošle sedmice", "sr", anchor)   # "last week"
print(span.start_datetime.date())   # 2017-06-19

print(extract_timespan("prošle nedelje", "sr", anchor))  # None
```

The same veto runs through the duration reader, for the same reason: a count before *nedelja* could only mean weeks, since nobody counts individual Sundays. But the week sense of that word is the unsourced one. Answering "two Sundays" would be worse than answering nothing:

```python
from chronologia import extract_duration

print(extract_duration("dve sedmice", "sr").duration.days)   # 14
print(extract_duration("dve nedelje", "sr"))                 # None
```

Georgian has the same collision in a sharper form. *კვირა* is both Sunday and the week. The two senses share one declension, and no source separates them. So Georgian ships no week duration unit at all. A count before the word vetoes the weekday reading rather than hand a caller who asked for a duration one specific day. Maltese has no sourced word for the day before yesterday, and CLDR carries no such field.

So that one named day is absent, while "the day after tomorrow" answers normally. Several locales ship no day-period bands, which means no "morning" or "evening" spans. The reference data defines no boundaries for them. Clock times for a cultural convention would be plausible fiction, and this library refuses to produce it.

### Telling a refusal from a bug

Both look identical from the caller's side: `None`, or a span with words left in the remainder. Three checks separate them.

**Does the phrase's construction exist in that locale at all**? Look in `chronologia/locale/<code>/` for the vocabulary the phrase needs. A minutes-to clock needs `clock_dir_to.voc`. A day-before-yesterday needs `named_day_-2.voc`.

If the file is not there, the omission is deliberate. The neighbouring files usually carry a header comment saying which source was consulted and what it failed to establish. Those headers are where the reason lives.

**Does the same phrase work in a language you know**? If English or Spanish reads the construction and yours does not, the gap is per-locale. It is either a deliberate refusal or a missing translation. The vocabulary files tell you which.

**Does `explain` show the construction firing and losing**? Suppose the machinery matched something and then discarded it (see [confidence, candidates and explain](extraction-confidence.md#seeing-why-a-parse-landed)). Then the vocabulary is present and the behaviour is a ranking question. That is a bug worth reporting, not a refusal.

What to do with each: a **deliberate refusal** is worth reporting only if you can bring the evidence it lacks. That evidence is a dictionary entry, a grammar, a style guide, or your own confirmation as a native speaker. That turns an unsourced form into a sourced one, and the locale can then ship it. A **missing translation** is a straightforward contribution, and [adding-a-language.md](adding-a-language.md) walks through it. A **wrong answer** is a span that comes back confidently wrong. It is the highest-value report of all, because the whole design exists to prevent this failure.

### Impossible dates and out-of-range ordinals

A phrase can be grammatically well-formed and still name no date that exists: "February 30", "the 32nd of January", "the 13th month of 2026", "the 0th week of May". These are refused: `extract_timespan` returns `None`. It never silently rounds, wraps or narrows them to something plausible.

**No overflow projection**. "The 13th month of 2026" is not read as January 2027, as clock arithmetic might carry a minute into the next hour. A year has twelve months and no thirteenth. The same holds for a week beyond the last ISO week of the year.

It holds for a weekend that does not occur a sixth time in a short month. It holds for a day of the month past the last day. Wherever a count would have to roll into a neighbouring period to mean anything, the parser stops instead of guessing which neighbour was intended.

**Partial binding is not an answer**. The harder failure is not the plainly invalid date. It is a construction that binds *part* of a phrase and drops the invalid part. "The 13th month of 2026" could, with a less careful parser, drop the impossible "13th month" and return all of 2026 instead. That is technically a valid span, but it is not what anyone asking about a specific month meant.

Chronologia treats a stranded ordinal or unit word next to a resolved date as proof that the parse is *incomplete*. It refuses the whole reading. It does not present the truncated remainder as the answer.

A number before "of" is such a sign: "the 32nd of february 2017" gives nothing. "One of the" before a date looks the same, so "one of the next few days at 9 am" gives nothing, and "one of the shops opens this weekend" gives nothing either. The exception is a date whose year the text writes: "in 2005, one of the schools closed" is 2005. The number must then count something. It counts when a plural "of the" follows it, or when it has no form of a day. A number has the form of a day when it is an ordinal, in digits up to 31, before a month, or behind a word for the day or an article ("el cinco de"). So "5 of septemer 2005" is refused, and "She left in 2005. She was one of six children" is 2005. A clock or a part of the day also needs its day: "one of the fridays in 2005 at 9 am" gives nothing. `extract_event` takes the length out of a text before it reads the date, and there the exception does not make an event of a refused text: "one of the last 3 days of june 2026" has none.

**The rationale is trust**. A caller that acts on a date span cannot tell two cases apart. One is "the library computed this on purpose". The other is "the library dropped a piece it could not place."

A human who says "February 30" has made an error or tests the boundary. They do not mean March 2, and a scheduler that quietly proceeds as if they did will act on a date nobody asked for. Returning `None` costs an unhandled case. Returning a plausible-looking wrong date costs a silent, undetectable one. Between an honest "this does not resolve" and a fabricated answer that happens to parse without complaint, the library always chooses the former.

**Telling an impossible date from a phrase that is no date**. By default both give `None`. A caller that must tell them apart passes `impossible="raise"` to `extract_timespan`, `extract_candidates`, `extract_event` or `extract_recurrence`. A call that would return `None` (or, for `extract_candidates`, an empty list) then raises `ImpossibleDateError`. This `ValueError` is exported from `chronologia`.

The call raises it when the parser understood a date and the calendar rejects it. A call that finds a reading returns it, as in the default mode. A phrase that is no date still returns `None`. The error carries `text` (the string passed in, not the part of it that named the date), `lang` and `reason`.

A phrase that names no year raises only when no year can hold it ("April 31", "the sixth Monday of May"). "The fifth Monday of May" does not raise, because some year has one. A number above 31 beside a month word ("32 aprile") is not reported: such a number is often no day.

```python
from chronologia import ImpossibleDateError, extract_timespan

print(extract_timespan("29 February 2017", "en"))                # None
try:
    extract_timespan("29 February 2017", "en", impossible="raise")
except ImpossibleDateError as err:
    reason = err.reason
print(reason)                                                    # February 2017 has no 29th
```

The value `"none"` is the default. Any other value than `"none"` or `"raise"` raises `ValueError`.

### Known limitations: homographs and confusables

A vocabulary maps a *surface form* to a temporal slot, and some surface forms are also ordinary words, names, or parts of an idiom. The matcher has no part-of-speech model and no world knowledge. So a token that *looks* temporal is bound as temporal even when a human clearly meant something else. Whether that binding is harmful is a **downstream (NLU/consumer)** decision, the phrase genuinely *contains* the word "March". Only the wider sentence says it is a verb.

Consumers that cannot tolerate a spurious span should gate on surrounding context or reject spans whose remainder implies a non-temporal reading. The parser fixes the behaviour only where a cheap, local guard exists and survives the full positive corpus. Such a guard is an adjacent-token requirement or the narrowing of an over-broad surface. Otherwise it is recorded, honestly, as an expected `xfail` in each language's `test_nl_confusables.py`.

The classes, from safest to most confusable:

- **Structurally safe, no false positive**. A unit word needs a count: "second" alone is not a date, and "in 3 seconds" is. A number word needs something to count. An era initial needs a year. A scale word ("million", "thousands") needs a magnitude. With the anchoring token absent there is nothing to bind and the parser returns `None`. These are asserted as hard `None` and are not a limitation.
- **Weekday homographs**. Bare weekday names resolve to the next such weekday by design. So a weekday word that is *also* a common noun or name collides: Russian *среда* is both "Wednesday" and "environment" (*окружающая среда*). Czech *ve středu* is both "on Wednesday" and "in the centre". Spanish and Portuguese *Domingo* is both "Sunday" and a personal name. Disambiguation is downstream. *Окружающая* preceding *среда* is an example of a context that a future cheap guard could key on.
- **Month homographs as common words**. English *may* (modal), *march* (verb), *august* (adjective). Czech *květen*/*srp*. Hungarian *hét* (also "week"/"seven"). Bound as the month.
- **Month and season homographs as names.** *April*, *June*, *August* as people or pets. Portuguese *abril*, Dutch *juni*, Basque *apirila*, Arabic *مارس* ("he practiced" / March) and *ربيع* (a name / spring) likewise. A **place name that carries a season word** is the same class: Hebrew *תל אביב* ("Tel Aviv") contains *אביב* ("spring"). Bound as the month or season -- an adjacent-token guard for one proper noun would not generalise, so disambiguation stays downstream.
- **Morning vs. tomorrow**. German *Morgen* ("morning") vs. *morgen* ("tomorrow"), West Frisian *moarn*, Spanish/Galician *mañana*/*mañá* carry both senses. Lowercased, the temporal-adverb reading wins.
- **Figurative and idiomatic time**. The parser binds these literally. They are season words in metaphor ("the autumn of life", "spring into action"). They are also a unit in a figure of speech ("a lost decade") or a time word inside a frozen idiom ("burn the midnight oil").
- **Bare ordinals as a day-of-month**. An ordinal with no month ("the 15th", "the first") is ambiguous: "the first time", "the third option", "the 100th customer", "he came in first" are ordinals, not dates. The parser resolves a bare ordinal to a day of the month **only behind a leading date preposition**: `on the Nth` or `by the Nth`. It does so only for the digit form ("on the 3rd", "by the 15th"). A spelled ordinal ("on the first try", "on the third floor") and a preposition-less ordinal ("the 15th") stay unbound. The semantics mirror the "the Nth of the month" of `month_day_ref`. It is the Nth of the current month of the anchor, day-wide. `prefer_future` rolls a day that has passed into next month. At Wednesday 2024-03-06, "on the 25th" → 2024-03-25 (still ahead) and "on the 3rd" → 2024-04-03 (passed, rolls forward). "by the Nth" carries the same prefer-future reckoning as "by monday". A day the current month cannot hold (an impossible date) simply does not bind.

---
[← Recurring phrases](extraction-recurrence.md) · [Home](index.md) · [Confidence, candidates and explain →](extraction-confidence.md)
