# Italian (`it`)

<!-- agent-hint
covers: where each construction of the Italian locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/it/lang.json, chronologia/locale/it/spoken.json, chronologia/locale/it/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_it/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/it.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/it.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/it.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Italian (`it`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

The decision worth knowing before anything else is what `notte` means. In this locale it is the small hours of the day named (`[00:00, 06:00)`) so `domani notte` is tomorrow between midnight and six, not tomorrow evening. The vocabulary argues the point rather than asserting it: the `sera` already holds the hours from six in the evening to midnight. The `notte` has nowhere else to be, and re-cutting it to the English wrapping night would contradict the CLDR chart the band comes from.

The second is that Italian does not write the dotted date. `15.06.2020` returns nothing, and it does not fall back to reading 2020 either. A numeral visibly glued into a date-shaped run does not get to be read as a lone year just because the run was rejected. Italian writes the numeric date with slashes, and `15/06/2020` reads.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('domani notte', "it", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-28T00:00:00', '')

## What ships

**Weekdays and months** ship wide and abbreviated, cited to Unicode CLDR 47.

**The date line** is little-endian with a bare cardinal day: `3 ottobre 1990`, optionally with the article, optionally with `di` between day and month. `ordinal_dot` is off. A dot after a numeral is never an ordinal marker.

**Relative offsets** run both ways with `fra`/`tra` and `fa`. `lang.json` allows the marker on either side of the count, with optional indefinite articles and quantifiers in both positions. The vague quantifiers are `alcuni`, `alcune` and `qualche` for three, and `paio` and `coppia` for two.

**Units ship in singular and plural** with a separate `unit1_` file per unit. A count of one and a count of many take the right lexeme.

**The relative determiners** follow the noun, so the locale sets `marker_position: post` (`lunedì scorso`, `la prossima settimana`) and `rel_period` is overridden to accept a leading article.

**The clock** counts forward with `e` and back with `meno`: `le otto e un quarto`, `le otto e mezza`, `le nove meno un quarto`. Three quarters past the hour is `e tre quarti`, so `le nove e tre quarti` is 21:45: GDLI, s.v. `quarto` ("E un quarto; e tre quarti: nelle indicazioni dell'ora, quindici o quarantacinque minuti oltre le ore intere"), and Crusca consulenza 24272, quoting Zingarelli 2022 ("sono le nove e tre quarti, o le dieci meno un quarto"). With a digit, `alle 9 e 3 quarti` is the same time. `Verso le` and `sono le` open a time (`marker_hour_approx.voc`, `marker_hour_statement.voc`): `verso le nove e tre quarti`. Behind `ora` or `ore` the fraction counts the unit: `un'ora e tre quarti` is 1 hour 45 minutes. The fraction takes its own article. For that reason the grammar orders place an optional `article` slot between the direction word and the fraction. `mezzogiorno` and `mezzanotte` are points, and `di sera` and `di mattina` supply the meridiem. The half word `mezza`/`mezzo` doubles as the period noun `metà`, cited to Treccani's *Vocabolario della lingua italiana*, so `la prima metà del 2020` reads as the first half-year.

**Day parts** take their boundaries from the Unicode CLDR 47 day-period chart for `it`, transcribed in `chronologia/dayparts.py`: `notte` `[00:00, 06:00)`, `mattina` `[06:00, 12:00)`, `pomeriggio` `[12:00, 18:00)`, `sera` `[18:00, 24:00)`. The surfaces are cited to Treccani, which glosses `pomeriggio` as the part of the day between midday and sunset. Unlike Portuguese and Spanish, Italian reads the bare day-part word: `mattina` and `notte` resolve on their own. None of the four Italian day-part nouns doubles as a different temporal word, which is what forces the bare order off in those locales.

**Fuzzy month parts** are `inizio`, `metà` and `fine`, cutting the month into thirds.

**Quarters, ISO weeks, decades and eras.** `il primo trimestre 2020`, `settimana 12`, `gli anni 80` and `44 a.C.` resolve. An AD marker and a before-present marker resolve too. So do the Julian, Unix, Anno Mundi and Holocene era prefixes.

**The Roman calendar** is unusually complete here. Both the Latin classical forms and the Italian vernacular ones (`calende`, `none`, `idi`) ship, cited to the Italian Wikipedia article *Calendario romano*. The grammar carries the full `ante diem` and `pridie` counting orders, not just the bare anchor day. `le idi di marzo` resolves.

**Non-Gregorian calendars.** Italian carries month names for the Hebrew and Islamic civil calendars and for the French Republican calendar. It also carries the Japanese nengō era names. `15 ramadan 1440` resolves to its Gregorian day.

## Dates dictated as numbers

Dictation says a date as three plain numbers: day, month and year, in that order, with no word between them. `del cinque tre duemilaventisei` is 5 March 2026. The day can be `primo` or `uno`, and a `zero` can come before a one-digit day or month. The three numbers can also be digits. All three are required, and the year has four digits from 1000 to 2999.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> anchor = datetime(2026, 4, 21, 10, 0)
    >>> span, rest = extract_timespan("esame del cinque tre duemilaventisei", "it", anchor)
    >>> span.start_datetime.isoformat(), rest
    ('2026-03-05T00:00:00', 'esame del')

To get the characters that hold the date, call `extract_timespans`. Each mention has a `char_span`, and the three numbers fill it.

    >>> from chronologia import extract_timespans
    >>> text = "confronto tra il cinque tre duemilaventisei e il dieci nove duemilaventicinque"
    >>> [(m.span.start_datetime.date().isoformat(), text[slice(*m.char_span)]) for m in extract_timespans(text, "it", anchor)]
    [('2026-03-05', 'cinque tre duemilaventisei'), ('2025-09-10', 'dieci nove duemilaventicinque')]

The numbers read as a date only when they stand alone. A number or an identifier word such as `numero` before the day makes a longer run. After a date cue such as `del`, any word can follow the year except a number, a unit or a counted noun, so `cinque tre duemilaventisei limitato da artefatti` keeps its date but `cinque tre duemila euro` has none. Without a cue, only a break in the text, the end or a function word can follow the year (`marker_spoken_date_follow.voc`). The word `punto` can stand between the parts when it stands between both pairs: `del ventitré punto zero sei punto duemilaventisei` is 23 June 2026 (`marker_spoken_date_separator.voc`). One `punto` alone is no separator. A word that dictation says for punctuation (`punto`, `due punti`, `a capo`, `chiusaparentesi`) counts as a break, before or after the date (`marker_spoken_punctuation.voc`). The other lists are `marker_spoken_date_cue.voc`, `marker_spoken_date_refused_next.voc` and `marker_spoken_date_refused_after.voc`. A day that the month does not have, such as `trentuno due duemilaventi`, gives no reading.

numtag reads a tens word and a unit word as one number, so `venti tre` is 23. When such a number stands before a year, it reads as the tens for the day and the unit for the month: `del venti tre duemilaventi` is 20 March 2020. A number written in one word (`ventitré`) or in digits (`23`) is one number, and with a year it gives no date.

## Weaker provenance

The Roman anchors and the Hebrew, Islamic and French Republican month vocabularies rest on weaker or unrecorded sources. The Treccani citations behind the day parts are stronger. The Roman anchors cite a Wikipedia article. The non-Gregorian month names record no source at all, and ship one spelling per month with no transliteration convention named.

The weekday and month names cite Unicode CLDR 47.

## What refuses

**The dotted date.** `15.06.2020` returns nothing and does not yield a bare year.

**A bare duration.** `quindici giorni` returns nothing. A fortnight unit ships, but a quantity with no direction marker is still only a quantity.

## Open questions for a native speaker

1. Does `domani notte` really name tomorrow's small hours for an Italian speaker, or the night that begins tomorrow evening? The band table forces the first reading. Ordinary usage may not agree.
2. Which transliteration should the Hebrew and Islamic months follow, and are the shipped spellings the ones Italian writing uses?
3. Should the French Republican months carry their Italian forms rather than the ASCII French ones?
4. Are `calende`, `none` and `idi` the forms Italian historical writing uses? The Latin forms ship alongside them, so a text that keeps the Latin also reads.

## Regional variants

The tag `it-IT` gets the same results as `it`. chronologia implements no regional difference for Italian in Italy: `it-IT` loads the `it` locale data, the same numtag lexicon and the same first day of the week.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> anchor = datetime(2027, 6, 2, 12, 0)
    >>> extract_timespan("5 giugno 2027", "it", anchor)[0] == extract_timespan("5 giugno 2027", "it-IT", anchor)[0]
    True

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("it")
    True
    >>> span, rest = extract_timespan('domani notte', "it", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-28T00:00:00', '')
    >>> span, rest = extract_timespan('3 ottobre 1990', "it", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('1990-10-03T00:00:00', '')
    >>> span, rest = extract_timespan('lunedì scorso', "it", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-26T00:00:00', '')
    >>> span, rest = extract_timespan('la prossima settimana', "it", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-07-03T00:00:00', '')
    >>> anchor = datetime(2017, 6, 27, 13, 4)
    >>> extract_timespan('15.06.2020', "it", anchor) is None
    True
    >>> extract_timespan('quindici giorni', "it", anchor) is None
    True

## Saying dates and times as words

`chronologia.spoken` writes Italian from `chronologia/locale/it/spoken.json`. [Saying a date](../spoken.md) explains the calls.

Italian dates have no joiner between the day, the month and the year, and day 1 is `primo`. The article and the preposition belong to the text around the date. A whole hour has no noun, and the hour 1 is `una`. `it-SM` and `it-VA` read as `it-IT`. A phrase that names the next hour takes the period of that hour: `sei meno un quarto di sera` at 17:45. The `units` style has no Italian reading and raises `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time

print(spoken_date("it", day=12, month=3, year=2024, weekday=1))   # martedì dodici marzo duemilaventiquattro
print(spoken_date("it", day=31, month=3))                         # trentuno marzo
print(spoken_time("it", 21))                                      # ventuno
print(spoken_time("it", 1, 30))                                   # una e trenta
print(spoken_time("it", 12, 0, clock="12h", period=True))         # mezzogiorno
print(spoken_time("it", 14, 45, clock="12h", style="phrase"))     # tre meno un quarto
print(spoken_time("it", 14, 30, clock="12h", style="phrase", period=True))   # due e mezza del pomeriggio
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

**Clocks and parts of the day**

- A clock after `for`, `to` or `per` is not read, and a reschedule phrase reads the old time. Example (reader `extract_timespan`, lang `it`, anchor 2017-06-27 13:04): `imposta una sveglia per le 7` gives no reading. [#1008](https://github.com/TigreGotico/chronologia/issues/1008)

- A weekday range or list followed by a clock drops the clock or picks a past day. Example (reader `extract_timespan`, lang `it`, anchor 2017-06-27 13:04): `ricordami di chiamare mia madre tutte le sere dal lunedì al venerdì alle 18` gives 2017-07-03 00:00 to 2017-07-03 18:01 and `ricordami di chiamare mia madre tutte le sere` left over. [#1010](https://github.com/TigreGotico/chronologia/issues/1010)

- A clock form reads wrong or not at all. Example (reader `extract_timespan`, lang `it`, anchor 2117-09-03 13:30): `0000` gives 2117-09-04 00:00 to 2117-09-04 00:01. [#1032](https://github.com/TigreGotico/chronologia/issues/1032)

- A clock with a dot between hour and minute gives no time. Example (reader `extract_timespan`, lang `it`, anchor 2026-09-25 12:00): `alle 8.30` gives no reading. [#1047](https://github.com/TigreGotico/chronologia/issues/1047)

- A day-labelled range start next to a clock with a day part reads as an hour. Example (reader `extract_timespan`, lang `it`, anchor 2026-01-30 10:00): `tra il giorno 10 e le 8 di sera` gives 2026-01-30 22:00 to 2026-01-31 20:01. [#1229](https://github.com/TigreGotico/chronologia/issues/1229)

**Dates, ranges and weeks**

- A date built from two parts loses one of them. Example (reader `extract_timespan`, lang `it`, anchor 2026-10-17 12:00): `novembre dell'anno prossimo` gives 2026-11-01 00:00 to 2026-12-01 00:00 and `dell'anno prossimo` left over. [#1034](https://github.com/TigreGotico/chronologia/issues/1034)

- Text that is no date reads as a date, or the wrong reading wins. [#1035](https://github.com/TigreGotico/chronologia/issues/1035)

- A list of two days reads as a clock or as the wrong day. Example (reader `extract_timespan`, lang `it`, anchor 2026-11-22 09:00): `il 14 e 15 maggio` gives 2027-05-01 14:15 to 2027-05-01 14:16. [#1311](https://github.com/TigreGotico/chronologia/issues/1311)

- A sentence with two hours and one day loses the day or dates the wrong end. Example (reader `extract_timespan`, lang `it`, anchor 2026-11-22 09:00): `dalle 14:00 alle 16:00 il giorno 14` gives 2026-11-22 14:00 to 2026-11-22 16:01 and `giorno 14` left over. [#1962](https://github.com/TigreGotico/chronologia/issues/1962)

**Offsets, lengths and holidays**

- A count of hours or minutes before a holiday gives the day before at 00:00. Example (reader `extract_timespan`, lang `it`, anchor 2026-09-25 12:00): `ricordami un'ora prima di capodanno` gives 2026-12-31 00:00 to 2027-01-01 00:00 and `ricordami` left over. [#1087](https://github.com/TigreGotico/chronologia/issues/1087)

**Events, zones, business days and the API**

- A bare clock with a zone skips the 12-hour rule. Example (reader `extract_timespan`, lang `it`, anchor 2017-06-27 13:04): `prima delle 9:30 utc` gives 2017-06-27 13:04 to 2017-06-28 09:31. [#1254](https://github.com/TigreGotico/chronologia/issues/1254)

- A day of the month after "every" reads as every day. Example (reader `extract_recurrence`, lang `it-IT`, anchor 2026-11-22 09:00): `ogni giorno 15 alle 9` gives the rule `FREQ=DAILY;BYHOUR=9` and `15` left over. [#1310](https://github.com/TigreGotico/chronologia/issues/1310)

---
[← Irish](ga.md) · [Home](../index.md) · [Japanese →](ja.md)
