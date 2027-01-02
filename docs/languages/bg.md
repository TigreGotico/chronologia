# Bulgarian (`bg`)

<!-- agent-hint
covers: where each construction of the Bulgarian locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/bg/lang.json, chronologia/locale/bg/spoken.json, chronologia/locale/bg/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_bg/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/bg.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/bg.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/bg.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Bulgarian (`bg`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

Bulgarian is the analytic outlier of the Slavic locales here: no case system survives on the noun. "Last week" and "next week" are carried entirely by adjective agreement and Bulgarian's postposed definite article (членуване) rather than by a declension the way Slovenian or Latvian would do it. An example is миналата седмица, "last-the week", with the article fused onto the adjective, not the noun. That is the first thing to know about the locale. The second is that its spoken clock names the half hour in the opposite direction from Slovenian and Estonian. It counts forward off the hour that has passed, not toward the one coming.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('28 на май', "bg", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2018-05-28T00:00:00', '')

## What ships

**The date line** is little-endian, `DAY MONTH YEAR?`, matching the CLDR 47 `ca-gregorian` chart for `bg` at every level, full `EEEE, d MMMM y 'г'.`, long `d MMMM y 'г'.`, medium and short `d.MM.y 'г'.`/`d.MM.yy 'г'.`. `lang.json` adds an "of"-linked order (`28 на май`, "the 28th of May") and a during-led order (`през май 2030`) alongside the plain one. The linking `на` binds a bare day number, not an ordinal-dotted one: `28-и на май` strands `28-и на` in the remainder and returns the whole of May.

**Weekdays and months** ship bare, in the nominative, and the vocabulary cites Unicode CLDR 47 for them.

**Day parts** are transcribed from the Unicode CLDR 47 day-period rules for `bg`, each ship as the deictic adverb a native phrase actually uses rather than the dictionary citation form: `сутрин`/`сутринта` (morning, Wiktionary `сутрин`), `следобед` (afternoon, Wiktionary `следобед`), `вечер`/`вечерта` (evening, Wiktionary `вечер`), `нощем` (night, Wiktionary `нощем`). `през нощта` (CLDR 47) is read only directly beside a clock: `в 2 през нощта` is 02:00 and `в 11 през нощта` is 23:00, but `след 2 часа през нощта` is two hours from the anchor. Beside 6, 7 and 8 the phrase stays unread ([ruling 40](../rulings.md)). The same nouns double as clock meridiem cues on an explicit hour (`сутринта` for AM, `вечерта` and `следобед` for PM) confirmed by the project's own test corpus (`test_nl_r168_clock_hour_word.py`), which checks `в 9 часа следобед` against independent arithmetic and gets 21:00.

**Relative offsets** are `преди` (ago) and `след` (in/after), with `през` governing a calendar period ("during/in") (cited at its Wiktionary entry for the senses "through, via" and "during, in the course of") kept distinct from `в`, the same locative preposition `marker_at.voc`/`marker_of.voc` already attest for "at"/"of" and which doubles as `през`'s synonym in this sense (`в 2030` = "in 2030").

**Determiners.** `последен` ("last" as an ordinal-last determiner, "the last Monday of May") ships in its full agreement-plus-article paradigm (последният/последния/последната/последното/последните) cited to the Institute for Bulgarian Language (БАН), *Официален правописен речник на българския език*, членуване. `миналия(т)`/`миналата`/`миналото`/`миналите` ("last/previous") and `следващ(ият)`/`следваща(та)`/`следващо(то)`/ `следващи(те)` ("next") ship the same way, from the same source. Both match the CLDR 47 `bg` `dateFields.json` relative-type values directly: relative-type-1 (year) is `следващата година`, relative-type--1 is `миналата година`. `предходен`/`предходна`/`предходно`/`предходни`, with the same article forms, ships as the calendar-register synonym CLDR uses for the week field (`dateFields.json` gives `предходната седмица` for relative-type--1) cited to the Institute's own *Речник на българския език* entry for `предходен`, sense 2, whose own citations carry предходната, предходния, предходното and предходните.

**"This"** (`този`/`тази`/`това`/`тези`, with the colloquial `тоя`/`тая`/`туй`/`тия` variants) is cited to the Institute's *Официален правописен речник*, показателни местоимения, Bulgarian's demonstrative is itself definite and takes no additional article.

**Landmarks** are `полунощ` (midnight) and `обед`/`пладне` (noon, two live synonyms).

**Quarters, ISO weeks, decades and centuries** resolve: `тримесечие`/ `квартал` (quarter, two registers, the native compound and the loanword), `седмица` (ISO week), `десетилетие` (decade), `век` (century). No recorded source ties `тримесечие`/`квартал` together as synonyms rather than as a register split with a separate boundary. See Weaker provenance.

**Named days** span five positions around the anchor: `завчера`/`онзи ден` (the day before yesterday, two live surfaces), `вчера` (yesterday), `утре` (tomorrow), `вдругиден` (the day after tomorrow).

**The clock's hour noun** inflects for count the way a Bulgarian numeral noun ordinarily does (bare `час` after "one" (`в 1 час`), the count form `часа` after any other cardinal (`в 9 часа`)) confirmed directly by the project's test corpus (`test_nl_r168_clock_hour_word.py`), which asserts both forms are consumed into the clock construction rather than stranded in the remainder.

**The clock's additive half hour.** Bulgarian counts the half hour forward off the hour that has already passed rather than toward the one coming: `осем и половина` is 8:30, not 7:30, the opposite direction from the Slovenian, Croatian and Czech siblings, which all name the hour ahead. Two independent guides gloss the construction with worked numeric examples, Wikibooks' *Bulgarian/Time* giving «Единайсет и половина» for 11:30 and Preply's telling-the-time guide giving «Пет и половина» for 5:30, both under the heading "half past". Both examples parse, the Wikibooks one because the locale also reads Bulgarian's contracted teens and tens: «единайсет» is the everyday spelling of eleven, and the long «единадесет» its formal twin.

The contracted series from eleven to nineteen, together with twenty, thirty and sixty, reads through numtag. The locale reads the clock through `clock_fraction_30.voc` (`половина`) and `clock_dir_past.voc` (`и`), wired into two `clock_time` orders: `at HOUR CLOCKDIR FRACTION article? MERIDIEM? ZONE?` and the same shape without the leading `at`. `и` is also the conjunction of a compound numeral (`двадесет и едно`), and numtag reads `осем и половина` as one fraction. The fold keeps `половина` and `и` as words for the clock.

**Numerals** are read by numtag (`numlayer_slavic.py`). No locale ships numeral `.voc` files. numtag reads the compound `двадесет и три`, and `осем и половина` as one fraction mention: the fold keeps `половина` as the clock word and reads `осем` again on its own. numtag reads the contracted ordinals `единайсети` and `двайсети` but not the long `единадесети` and `двадесети`. The fold reads each long form through its contracted twin.

## Weaker provenance

**The seasons carry no recorded source.** The weekday and month names cite Unicode CLDR 47.

**`тримесечие` and `квартал`** ship as unqualified synonyms for "quarter" with no citation distinguishing register or checking that both are current. One is the native compound, the other a loanword from international business usage. Nothing on file confirms they are interchangeable in ordinary date phrases rather than one being the calendar-quarter word and the other a fiscal-quarter word.

**`половин`/`половина`** ship for `half_period` ("first/second half of the year") cited to the Institute for Bulgarian Language's online dictionary, sense "one of the two equal parts of a whole". The two surfaces do different jobs: `половина` is the clock's fraction word, and `половин` is the quantifier of `половин година`. Both stay words, and `първата половин година` is the first half of the year.

## What refuses

**Minutes to or past the hour by count** (`девет без пет`, "five to nine") does not resolve. The phrase is refused outright rather than partly read. No minute-count clock construction is sourced for Bulgarian and none ships. The half hour is the only fractional clock surface the locale carries.

## Open questions for a native speaker

1. The half-hour clock rests on two informal learner guides rather than a reference grammar. Does a corpus-backed dictionary or grammar confirm `... и половина` as ordinary written usage, and does `без` ("девет без пет") deserve the same treatment for minute counts?
2. What is the actual source for the weekday and month names? Both look uncontroversial, but nothing on file confirms the exact citation form used (e.g. whether `май` alone or a longer form is the dictionary headword).
3. Are `тримесечие` and `квартал` genuinely interchangeable for "quarter" in date phrases, or does one carry a fiscal connotation the other lacks?
4. Is `завчера` or `онзи ден` the more current everyday form for "the day before yesterday", or do they belong to different registers?

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("bg")
    True
    >>> span, rest = extract_timespan('28 на май', "bg", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2018-05-28T00:00:00', '')
    >>> span, rest = extract_timespan('през май 2030', "bg", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2030-05-01T00:00:00', '')
    >>> span, rest = extract_timespan('в 9 часа следобед', "bg", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T21:00:00', '')
    >>> span, rest = extract_timespan('в 2030', "bg", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2030-01-01T00:00:00', '')

## Saying dates and times as words

`chronologia.spoken` writes Bulgarian from `chronologia/locale/bg/spoken.json`. [Saying a date](../spoken.md) explains the calls.

A Bulgarian date reads the day as a masculine ordinal with no article and the year as a feminine ordinal with `година` (`първи януари`). `spoken_year` alone gives the ordinal with no noun. The digits style reads the masculine hour, `и` and the feminine minutes, and a whole hour takes `часа`. The phrase style reads `и четвърт` at 15 and `и половина` at 30, and the half names the current hour. From 35, the minutes that are a multiple of 5 name the next hour with `без`. The other minutes read as the digits style. The writer has no units style.

```python
from chronologia.spoken import spoken_date, spoken_time

print(spoken_date("bg", day=1, month=1))                                     # първи януари
print(spoken_date("bg", day=21, month=4, year=2026))                         # двайсет и първи април две хиляди двайсет и шеста година
print(spoken_time("bg", 7, 13))                                              # седем и тринайсет
print(spoken_time("bg", 17, 0))                                              # седемнайсет часа
print(spoken_time("bg", 8, 15, clock="12h", style="phrase"))                 # осем и четвърт
print(spoken_time("bg", 5, 30, clock="12h", style="phrase"))                 # пет и половина
print(spoken_time("bg", 7, 55, clock="12h", style="phrase"))                 # осем без пет
print(spoken_time("bg", 14, 0, clock="12h", period=True))                    # два часа следобед
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

- A part of the day after a clock or a weekday stays in the remainder. Example (reader `extract_timespan`, lang `bg`, anchor 2017-06-28 13:04): `следващата сряда по обед` gives 2017-07-05 00:00 to 2017-07-06 00:00 and `по обед` left over. [#1200](https://github.com/TigreGotico/chronologia/issues/1200)

- The preposition and the year noun stay in the remainder. Example (reader `extract_timespan`, lang `bg`, anchor 2017-06-27 13:04): `2024 година` gives 2024-01-01 00:00 to 2025-01-01 00:00 and `година` left over. [#1190](https://github.com/TigreGotico/chronologia/issues/1190)

---
[← Bengali](bn.md) · [Home](../index.md) · [Catalan →](ca.md)
