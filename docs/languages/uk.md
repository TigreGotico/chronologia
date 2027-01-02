# Ukrainian (`uk`)

<!-- agent-hint
covers: where each construction of the Ukrainian locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/uk/lang.json, chronologia/locale/uk/spoken.json, chronologia/locale/uk/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_uk/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/uk.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/uk.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/uk.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Ukrainian (`uk`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

Ukrainian temporal phrases lean on the same case system Russian does. The locale ships the same kind of answer: full paradigms rather than citation forms, because the ordinary spoken register never uses the nominative for a relative time. `цього тижня` ("this week") is genitive, `минулого місяця` ("last month") is genitive, `у наступному році` ("next year") is locative (none of those is the dictionary headword) so `this`, `last` and `next` all ship as complete adjectival or pronominal paradigms rather than single words, each citing the *Український правопис* (2019) declension tables for the paradigm type it follows.

The clock is a smaller story here than in Russian. Ukrainian names the half hour toward the coming hour, and the locale reads it: `пів на другу` is 13:30 and `чверть на третю` is 14:15.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('пів на другу', "uk", datetime(2017, 6, 27, 12, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T13:30:00', '')

## What ships

**Weekdays and months** ship wide, and the months also ship a prepositional-case form used after `в`/`у` (`у січні`) reflecting that Ukrainian months decline. Neither carries a recorded source in the vocabulary comments.

**The date line** is little-endian, and the dotted civil form (`15.06.2020`) reads, matching the CLDR short pattern for `uk` (`dd.MM.yy`) and the long/full patterns (`d MMMM y 'р'.`), both day-first.

**The unit nouns** ship full first-declension paradigms for `день`, `тиждень`, `місяць`, `рік`, `година` and `хвилина`, each citing *Український правопис* (2019) for its declension. `рік` is separately noted as suppletive in the locative singular (`у році`) and regular elsewhere.

**The determiners** `минулий`/`попередній` ("last/previous"), `наступний` ("next"), `останній` ("last" as an ordinal-last determiner, behind `останній понеділок травня`) and `цей` ("this") each ship their full paradigm, citing the 2019 orthography's adjective and pronoun declension tables. The vocabulary comment for `минулий` explains why the full paradigm is needed rather than the bare nominative: the ordinary phrase is the adverbial genitive `минулого тижня` or the locative `у минулому році`. The nominative `минулий тиждень` is the marked register. The comment for `цей` records a deliberate omission: the dative `цьому` is listed. But the homograph `тому` is not, because `тому` is also the ago-marker (`два дні тому`) and folding it into the demonstrative paradigm would read a past offset as a present one.

**Relative offsets** are `через` for the future and `тому` for the past, in either order relative to the count.

**Eras.** `н. е.` / `н.е.` (from `нашої ери`, "of our era") and `до н. е.` / `до н.е.` (`до нашої ери`, "before our era") are both cited to the *Український правопис*, §62, as general graphic abbreviations, spaced and unspaced forms both listed since both are current typed variants.

**Ranges** use `між … і/та …` for a coordinated pair. The vocabulary records a close reading of `по` as a range terminator: with the accusative, `по` makes the named day inclusive, cited to the *Словник української мови* (11-volume SUM), volume 6, s.v. `по`, sense 13 ("used with a preposition з, occasionally від, and a noun or ordinal numeral denoting a day, date or year … to indicate the end of an action or state") with the dictionary's own examples `З березня по вересень 1917 року` and the 1966 party congress that met "з 29 березня по 8 квітня", inclusive of 8 April. `з 5 по 12 червня` therefore reads through 12 June inclusive, mirroring the same argument the `ru` locale makes for Russian `по`.

**The hour after `на`** or `близько` reads when a part of the day follows it: `на 6 ранку`, `на шосту ранку`, `близько шостої вечора`. The ordinal is the feminine one that agrees with `година`. `на 3 ночі` is three nights and gives no clock. A zone in words is not read, so an hour after `на` or `близько` gives no clock when the text holds `за`, `по` or a word for time anywhere: `на 8 ранку за київським часом`, `на 6 вечора за Лондоном`. A bare hour after `на` is a clock when an alarm noun and its day stand before it: `будильник на завтра на 6` is 06:00.

**Quarters, ISO weeks, decades and seasons.** `квартал`, `тиждень`, `десятиліття` and the seasons (`осінь`, `весна`, `літо`, `зима`, each with its adverbial locative form, `восени`, `навесні`, `влітку`, `взимку`) all resolve. `century` ships two synonyms, `століття` and `вік`.

**Fuzzy period parts** are `початок`/`початку` (early), `середина`/`середині` (mid), `кінець`/`кінця` (late).

**Day parts** take their boundaries from the Unicode CLDR 47 day-period chart for `uk`: `ніч` `[00:00, 04:00)`, `ранок` `[04:00, 12:00)`, `день` `[12:00, 18:00)`, `вечір` `[18:00, 24:00)`. As in Russian, the surfaces shipped are the deictic adverbs rather than the nouns (`вранці`/`зранку` (morning), `вдень` (afternoon/daytime), `ввечері`/`увечері` (evening), `вночі` (night)) because that is the form `сьогодні вранці`, `вчора вночі` actually use. Each cites its Ukrainian Wiktionary adverb entry.

**"Yesterday"** ships both `вчора` and `учора`. The vocabulary comment notes Wiktionary heads the entry at `учора` and lists `вчора` as an alternative spelling (the ordinary у-/в- alternation) and that `учора` is also what CLDR `dateFields` gives for `uk`, day relative-type `-1`. That match was confirmed directly: CLDR's `day` field for `uk` gives a value at every offset (`позавчора` (-2), `учора` (-1), `сьогодні` (0), `завтра` (1), `післязавтра` (2)) matching the shipped `named_day` vocabulary at every offset, not only `-1`.

## Weaker provenance

Most weekday and month names cite Unicode CLDR 47. The seasons' base forms carry no recorded source (only their adverbial locatives are cross-checked against Wiktionary).

Ukrainian has an attested spoken half-hour idiom. `пів` ("half") is documented on Wiktionary as meaning "half to/till" (thirty minutes before the *next* whole hour, explicitly contrasted there with English "half past") with the worked example "half past one" glossed as literally "at half onto two". An independent explanation (goroh.pp.ua, a Ukrainian dictionary and usage site, corroborated by a Ukrainian-language lesson site) gives the same construction with a numeric anchor: `пів на другу` names 13:30 (or 1:30), half of the way toward the *second* hour. The same toward-the-coming-hour direction Russian `половина девятого` uses for 8:30, not the "count past the current hour" direction. The locale reads `пів на другу` as 13:30 and `чверть на третю` as 14:15.

## What refuses

**A bare `тому` collision.** Because `тому` is deliberately excluded from the `цей` demonstrative paradigm (see What ships), a construction that needed the dative of "this" spelled `тому` cannot use it. The marker is reserved for the ago-offset.

## Open questions for a native speaker

1. Does `пів на <ORD>` generalise the way Russian's subtractive `без N` does, or is the coming-hour construction limited to the fixed half-hour point?
2. Is `по`'s inclusive reading, argued at length in the vocabulary for ranges, equally solid for every date type the `to`/`until` markers cover, or only for the day-of-month case the SUM examples give?
3. Are `вранці` and `зранку` fully interchangeable as the morning-band surface, or does one carry a register or regional preference the other does not?

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("uk")
    True
    >>> span, rest = extract_timespan('пів на другу', "uk", datetime(2017, 6, 27, 12, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T13:30:00', '')
    >>> span, rest = extract_timespan('чверть на третю', "uk", datetime(2017, 6, 27, 12, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T14:15:00', '')
    >>> span, rest = extract_timespan('цього тижня', "uk", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-26T00:00:00', '')
    >>> span, rest = extract_timespan('минулого місяця', "uk", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-05-01T00:00:00', '')

## Saying dates and times as words

`chronologia.spoken` writes Ukrainian from `chronologia/locale/uk/spoken.json`. [Saying a date](../spoken.md) explains the calls.

A Ukrainian date reads the day as the neuter ordinal and the month in the genitive (`друге лютого`). The year in a date is the genitive ordinal followed by `року` (`дві тисячі двадцять шостого року`). `spoken_year` gives the same form, and `case="locative"` gives `дві тисячі двадцять шостому році`. numtag spells no case for Ukrainian, so the data gives the endings of the last word of the year, and the day has no case: a `case` for a day raises `UnsupportedForm`. The digits style reads the hour as the feminine ordinal and the minutes as cardinals (`сьома сорок пʼять`). A whole hour takes `година`, and the minutes 1 to 9 take `година` and the noun of the minutes (`сьома година пʼять хвилин`). The hour 0 on the 24-hour clock, the phrase style and the units style raise `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("uk", day=2, month=2, year=2026))   # друге лютого дві тисячі двадцять шостого року
print(spoken_date("uk", day=8, month=3))              # восьме березня
print(spoken_year("uk", 2026, case="locative"))       # дві тисячі двадцять шостому році
print(spoken_time("uk", 7, 45))                       # сьома сорок пʼять
print(spoken_time("uk", 7, 30, clock="12h", period=True))   # сьома тридцять ранку
print(spoken_time("uk", 12, 0, clock="12h", period=True))   # дванадцята година дня
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

- An hour after a preposition like `на` is not read as a clock. Example (reader `extract_timespan`, lang `uk`, anchor 2017-06-27 13:04): `на сьому` gives no reading. [#987](https://github.com/TigreGotico/chronologia/issues/987)

- `last night` does not read as the night band of today. [#1038](https://github.com/TigreGotico/chronologia/issues/1038)

- A half-hour or quarter clock followed by another word loses its clock. [#1221](https://github.com/TigreGotico/chronologia/issues/1221)

- A preposition or the year noun stays in the remainder. Example (reader `extract_timespan`, lang `uk`, anchor 2017-06-27 13:04): `2024 року` gives 2024-01-01 00:00 to 2025-01-01 00:00 and `року` left over. [#988](https://github.com/TigreGotico/chronologia/issues/988)

- A year spoken as an ordinal reads no date. Example (reader `extract_timespan`, lang `uk`, anchor 2017-06-27 13:04): `у дві тисячі другому році` gives no reading. [#1336](https://github.com/TigreGotico/chronologia/issues/1336)

---
[← Turkish](tr.md) · [Home](../index.md) · [Vietnamese →](vi.md)
