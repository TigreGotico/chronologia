# Danish (`da`)

<!-- agent-hint
covers: where each construction of the Danish locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/da/lang.json, chronologia/locale/da/spoken.json, chronologia/locale/da/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_da/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/da.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/da.md 'fem over halv ti@09:35' 'kun op til et halvt døgn@18:49' morgen@05:00 'til@12:00' && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/da.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Danish (`da`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

Danish names the **coming** hour on the half. `halv to` is 01:30, not 02:30, and `halv tolv` is 11:30. The Danish Wikipedia article *Klokken* states the rule as a subtraction (`"Halv ...[indsæt timetal]" (en halv time fratrukket)`) alongside the two quarter forms, `"Kvart i ..."` a quarter subtracted and `"Kvart over ..."` a quarter added. `bare_half_to` in `lang.json` is what turns the half on. The quarters take their direction from the preposition beside them, `over` counting up and `i` counting down.

The same article records the fact that governs everything awkward about this locale: everyday Danish reckons the clock in two twelve-hour cycles, `"Et" til "tolv", underforstået 'timer' (2 cykler på en dag)`, and normally speaks it `kun op til et halvt døgn`: its worked example turns 18:49 into `kvart i syv`. "The hour before one" below gives the rule for `halv et` and `kvart i et`.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('halv to', "da", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T01:30:00', '')

## What ships

**Weekdays and months** ship wide and abbreviated. The vocabulary cites Unicode CLDR 47 for most of them.

**The named days** come from Unicode CLDR 47, `cldr-dates-full/main/da/dateFields.json`, whose five day relative-type entries are `i forgårs`, `i går`, `i dag`, `i morgen` and `i overmorgen`. Each ships beside a solid-spelled twin (`iforgårs`, `igår`, `idag`, `imorgen`, `iovermorgen`) and the bare `går`, `forgårs` and `overmorgen` ship as well. Those extra forms are not in the cited file.

The bare `morgen` is not a named day. en.wiktionary gives Danish `morgen` only as the noun "morning" and `i morgen` as the adverb "tomorrow". A bare `morgen` is the morning band, and `på mandag morgen` is Monday from 05:00 to 10:00.

**The date line** is little-endian with a dotted ordinal day: `den 3. oktober 1990` resolves, so does the bare `3. oktober 1990`. `ordinal_dot` is on and Danish writes the dotted civil date. `15.06.2020` reads, as does the ISO `2020-06-15`.

**The dotted timetable clock.** `14.30` reads the same as the colon form `14:30`. The `dotted_clock` tokenizer mode, which Finnish and Danish declare, reads it. The dotted date stays whole (`3.6.2020` is 3 June 2020), and plain decimals such as `1.000` and `2.5` fall through to the number rule. The at-marker binds in front of both forms: `kl. 14.30` and `klokken 14:30` read 14:30 with an empty remainder.

**Relative offsets** are `om` forward and `siden` backward, with `for` licensed as a leading before-marker, so both `for tre dage siden` and `tre dage siden` resolve. Units ship in singular and plural with a separate `unit1_` file each. The spelled count reads as a length: `om en halv time` is 30 minutes ahead and `om en og en halv time` is 90.

**Lengths with a name of their own.** `om et kvarter` is 15 minutes ahead and `om et døgn` is 24 hours ahead. Den Danske Ordbog glosses `kvarter` as "tidsperiode på en fjerdedel af en time, dvs. 15 minutter" and `døgn` as "dvs. 24 timer". Both entries were read in the Wayback Machine copies of 2025. The definite `kvarteret` is left out, because it is also the town district.

**The clock** counts forward with `over` and back with `i`, takes `klokken` or `kl.` as its at-marker, and reads `midnat` and `middag` as the landmark points. The o'clock marker binds only in front of a *bare* hour: `klokken otte` reads 08:00 cleanly, but in `klokken halv to` and `klokken kvart over tre` the time is right and the word `klokken` is left in the remainder, because the locale declares no order that puts the at-marker in front of a fraction.

**`middag` is the evening meal as well as 12:00.** Alone in a sentence it names the meal, and the text has no date: `Hun lavede en lækker middag` gives nothing. A day word, a weekday or a month before it keeps 12:00 (`i morgen middag`, `mandag middag`), and so do the prepositions `ved`, `omkring` and `ad` (`ved middag`, `hen ad middag`). A day part before the preposition names another part of the day, and the word is the meal: `i aften ved middag` is the evening. The word as the whole input is 12:00. After `til` the word keeps 12:00 (`fra morgen til middag`), so `invitere til middag` reads as 12:00.

A minute count stacked on a half (`fem over halv ti`, ordinary Danish for 09:35) resolves to 09:30 with `fem over` in the remainder. That is a wrong time, not a refusal, and it is the sharpest edge in the locale after the two below.

**`om mandagen` is every Monday.** Den Danske Ordbog gives `om mandagen` two senses: "hver mandag" (every Monday), and one certain Monday in a story. So `extract_recurrence` reads the definite weekday after `om` only when the text also has a clock time, or when the phrase is the whole text. `om mandagen kl 7` gives a weekly rule. `om mandagen, da de kom hjem` gives no rule. The indefinite form gives no rule either, because `fortæl om mandag` means "tell about Monday". The seven forms are in `habitual_weekday_<n>.voc`.

**A spoken hour binds to a following `om <daypart>` phrase as its meridiem.** `klokken otte om aftenen` is 20:00, `kvart over tre om eftermiddagen` 15:15, `klokken ni om formiddagen` 09:00. The definite surfaces `morgenen` and `formiddagen` hold the hour in the AM half and `eftermiddagen` and `aftenen` push it into the PM half, a flat twelve-hour move on the spoken 1-11 hour. `natten` is separate. It is a band that crosses midnight. `klokken tre om natten` is 03:00, `klokken elleve om natten` is 23:00 and `klokken tolv om natten` is midnight, with the AM ceiling following the CLDR `nat` band. The hours six to ten beside `om natten` name no time (`night_pm_floor` 11): a native speaker reports that `klokken seks om natten` is not said, because six is `om morgenen` or `om aftenen`, and that ten is `om aftenen`. Eleven `om natten` is heard, if rarely.

Three things about that binding are worth knowing before relying on it.

The at-marker is optional. Without `klokken`, a spoken hour in front of `om <daypart>` binds the same way: `tre om eftermiddagen` is 15:00, `otte om aftenen` is 20:00 and `ni om formiddagen` is 09:00, each with an empty remainder.

The hour word `to` is unusable there even with the at-marker. `klokken to om eftermiddagen` returns the afternoon band with `klokken om` stranded, and `klokken to om natten` the night band. The Danish numeral `to` is a homograph of the English default range connector `to`, which the range splitter consults in every locale. The split runs before the clock is read. The collision is independent of the day-part binding and shows up wherever a Danish `to` sits between two independently resolvable pieces.

The full hour twelve reads wrong on the morning side. `klokken tolv om formiddagen` is midnight rather than noon. Twelve is rewritten to zero on the AM side. A fraction or a minute count before twelve follows the part of the day: `halv tolv om formiddagen` is 11:30, `kvart i tolv om morgenen` 11:45 and `kvart i tolv om aftenen` 23:45. None of these leave a remainder.

**Day parts** take their band boundaries from the Unicode CLDR 47 day-period chart, whose Danish rows read `nat` from 00:00, `morgen` from 05:00, `formiddag` from 10:00, `eftermiddag` from 12:00 and `aften` from 18:00. All five ship as vocabulary in both the bare and the definite form (`nat`/`natten`, `morgen`/`morgenen`, `formiddag`/`formiddagen`, `eftermiddag`/`eftermiddagen`, `aften`/`aftenen`). The `formiddag` is the late morning English cannot name in one word.

The `morgen` band is transcribed in `chronologia/dayparts.py`. `klokken ni om morgenen` is 09:00.

**An indefinite day part names no date.** The article `en` before a day part, with at most one word between, makes the phrase indefinite: `en kold morgen i februar` and `en aften i maj` return nothing. A spoken hour after `klokken` is not an article: `klokken et om natten` is 01:00.

**`en timer` is the device.** The word `timer` is the plural of `time` (hour) and also the loan noun for a timer. So `sæt en timer` is no length of one hour. The function `extract_duration` gives `None` for it. The file `marker_article_noun.voc` lists `timer` with the Wiktionary entry `timer` as its source. The phrase `lav en timer på ti minutter` is a length of ten minutes, with `lav en timer på` left over.

**Ranges** are `fra … til …` and `mellem … og …`, with `siden` opening one that runs to the anchor and `indtil`/`til` closing one that starts there.

**Quarters, ISO weeks and eras.** `første kvartal 2020`, `uge 12`, `44 f.Kr.` and `1990 e.Kr.` resolve, along with a before-present marker and the full deep-time period vocabulary.

**Fuzzy month parts** are `begyndelsen af`, `midten af` and `slutningen af`.

**Spoken decades** read the definite plural of the tens word, which Den Danske Ordbog glosses as the decade (`firserne`, the years 1980-1989): `tyverne` through `halvfemserne` resolve to the 1920s through the 1990s, also inside a sentence (`han blev født i halvfjerdserne`, with `han blev født i` in the remainder). The early, mid and late thirds take the period-part words: `begyndelsen af firserne` is 1980-1983, `midten af tresserne` 1963-1967 and `i de sene firserne` 1987-1990. The bare cardinals `firs` and `halvfems` stay numbers.

**Digit decades** take the ending `erne` as their plural marker, the way Retskrivningsordbogen writes them with an apostrophe (`1980'erne`, `80'erne`): both resolve to 1980-1990, and `slutningen af 90'erne` to 1997-2000. Without the ending `1980` stays the single year.

**The ordinal-last determiner** is `sidste`, so `sidste mandag i maj` resolves. The vocabulary file cites Den Danske Ordbog.

**`halvanden`**, the ordinary Danish word for 1.5 (Den Danske Ordbog, from Old Norse *halfr annarr*), is declared as the `1.5` quantifier. numtag reads it as the fraction 1.5, not as a bare `0.5`. `halvanden time siden` resolves to 1.5 hours ago rather than half an hour ago.

## The hour before one

A bare toward-hour phrase for one o'clock names the half hour before one, 00:30 or 12:30. It resolves to whichever of the two comes next after the anchor (ruling 17 in [the rulings](../rulings.md)): `halv et` is 00:30 at 13:04 and 12:30 at 06:05. `toward_hour_12h` only renames hour 0 as 12 on that path. It changes no bare reading. With a day-part word the hour binds: `halv et om eftermiddagen` is 12:30 and `kvart i et om eftermiddagen` is 12:45. `test/nl_corpus_da/test_da_clock.py` pins `halv et` at 12:30 and `kvart i et` at 12:45 through the same next-reading rule.

## Weaker provenance

The named days carry a precise CLDR locator. But the solid spellings and the bare `går`/`forgårs`/`overmorgen` that ship beside them do not appear in that file and rest on nothing recorded.

Den Danske Ordbog is the source named in the day-part and `sidste` vocabulary headers. `ordnet.dk` cannot be read by an automated client, so those citations are unchecked. The Danish Wiktionary entries agree with them: `formiddag` is glossed "Tidspunkt før middag, om morgenen", `eftermiddag` "Tidspunkt ca. mellem kl. 12 og 18", `middag` the point around twelve when the sun stands highest, and `sidste` "Modsat første". The day-part *boundaries* do not depend on the dictionary at all. They are the CLDR chart.

The clock words, the range markers, the seasons and the holiday vocabulary record no source. Most weekday and month names cite Unicode CLDR 47.

## What refuses

**A bare duration.** `to uger` returns nothing. A quantity with no direction marker is still only a quantity.

**The deictic day-part adverbs.** `i morges` returns nothing. `i morgen tidlig` is tomorrow's morning band. The framed band words do resolve, leaving the framing `i` or `om` in the remainder: `i eftermiddag`, `i aften`, `i nat` and `om eftermiddagen` all return their band.

## Regional variants

The tag `da-DK` gets the same results as `da`. chronologia implements no regional difference for Danish in Denmark: `da-DK` loads the `da` locale data, the same numtag lexicon and the same first day of the week.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> anchor = datetime(2027, 6, 2, 12, 0)
    >>> extract_timespan("5. juni 2027", "da", anchor)[0] == extract_timespan("5. juni 2027", "da-DK", anchor)[0]
    True

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("da")
    True
    >>> span, rest = extract_timespan('halv to', "da", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T01:30:00', '')
    >>> span, rest = extract_timespan('halv tolv', "da", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T11:30:00', '')
    >>> span, rest = extract_timespan('halv et', "da", datetime(2017, 6, 27, 12, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T12:30:00', '')
    >>> span, rest = extract_timespan('kvart i et', "da", datetime(2017, 6, 27, 12, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T12:45:00', '')
    >>> anchor = datetime(2017, 6, 27, 13, 4)
    >>> span, rest = extract_timespan("80'erne", "da", anchor)
    >>> span.start.year, span.end.year, rest
    (1980, 1990, '')
    >>> extract_timespan('en kold morgen i februar', "da", anchor) is None
    True
    >>> extract_timespan('en aften i maj', "da", anchor) is None
    True
    >>> span, rest = extract_timespan('firserne', "da", anchor)
    >>> span.start.year, span.end.year, rest
    (1980, 1990, '')
    >>> extract_timespan('to uger', "da", anchor) is None
    True
    >>> extract_timespan('i morges', "da", anchor) is None
    True

## Saying dates and times as words

`chronologia.spoken` writes Danish from `chronologia/locale/da/spoken.json`. [Saying a date](../spoken.md) explains the calls.

Danish dates have no joiner, and the day is an ordinal for every day: `første maj`, `enogtyvende maj`. The article `den` belongs to the text around the date, except after the weekday of a standalone date (`onsdag den fjerde marts`). The year 1100 to 1999 reads as hundreds with `og` before the rest (`nitten hundrede og fjorten`), and every other year is one cardinal (`to tusind og seksogtyve`). The 1 of a year is the neuter `et` (`to tusind og et`). The phrase style names the next hour after `halv`, `kvart i` and `fem i halv`. It says `fem over`, `kvart over`, `tyve over`, `fem i halv`, `halv`, `fem over halv`, `tyve i`, `kvart i` and `fem i` for the minutes 5, 15, 20, 25, 30, 35, 40, 45 and 55. Every other minute reads the hour and the minutes (`otte tolv`, `otte nul fire`). The hour 1 is `et`. The word `klokken` belongs to the text around the time. The day periods are `om natten`, `om morgenen`, `om formiddagen` (from 9:30), `om eftermiddagen` and `om aftenen` (from 18:00), and 12:00 with a period is `middag`. The `units` style has no Danish reading and raises `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("da", day=1, month=5, year=2026))                          # første maj to tusind og seksogtyve
print(spoken_date("da", day=21, month=3, year=2026, weekday=5))              # lørdag enogtyvende marts to tusind og seksogtyve
print(spoken_date("da", day=4, month=3, weekday=2, standalone=True))         # onsdag den fjerde marts
print(spoken_year("da", 1914))                                               # nitten hundrede og fjorten
print(spoken_time("da", 14, 30))                                             # fjorten tredive
print(spoken_time("da", 13, 30, clock="12h", style="phrase"))                # halv to
print(spoken_time("da", 8, 25, clock="12h", style="phrase"))                 # fem i halv ni
print(spoken_time("da", 8, 35, clock="12h", style="phrase"))                 # fem over halv ni
print(spoken_time("da", 9, 45, clock="12h", style="phrase"))                 # kvart i ti
print(spoken_time("da", 8, 12, clock="12h", style="phrase"))                 # otte tolv
print(spoken_time("da", 17, 45, clock="12h", style="phrase", period=True))   # kvart i seks om eftermiddagen
print(spoken_time("da", 12, 0, clock="12h", period=True))                    # middag
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

- A weekday in a month loses the weekday. With a part of the day the result is the first day of the month, here a Friday. Example (reader `extract_timespan`, lang `da`, anchor 2026-12-09 10:00): `lørdag morgen i januar` gives 2027-01-01 05:00 to 2027-01-01 10:00. [#1960](https://github.com/TigreGotico/chronologia/issues/1960)

- A part of the day with no day word answers the band that has already passed. Example (reader `extract_timespan`, lang `da`, anchor 2017-06-27 13:04): `Hvad tid på morgenen gryr dagen ovre i London?` gives 2017-06-27 05:00 to 2017-06-27 10:00 and `Hvad tid gryr dagen ovre i London` left over. [#997](https://github.com/TigreGotico/chronologia/issues/997)

- A clock preposition phrase is not read. Example (reader `extract_timespan`, lang `da`, anchor 2017-06-27 13:04): `flyt aftalen i morgen til klokken femten` gives 2017-06-28 00:00 to 2017-06-28 15:01 and `flyt aftalen` left over. [#1015](https://github.com/TigreGotico/chronologia/issues/1015)

- A clock form reads wrong or not at all. Example (reader `extract_timespan`, lang `da`, anchor 2117-09-03 13:30): `20` gives no reading. [#1032](https://github.com/TigreGotico/chronologia/issues/1032)

- A word for next or last beside a season, month or week stays in the remainder. Example (reader `extract_timespan`, lang `da`, anchor 2017-06-27 13:04): `til foråret` gives 2017-03-01 00:00 to 2017-06-01 00:00 and `til` left over. [#993](https://github.com/TigreGotico/chronologia/issues/993)

- A spelled-out year after a date stays in the remainder. Example (reader `extract_timespan`, lang `da`, anchor 2017-06-27 13:04): `fredag, den femtende marts, to tusind og fire og tyve` gives 2018-03-15 00:00 to 2018-03-16 00:00 and `to tusind og fire og tyve` left over. [#994](https://github.com/TigreGotico/chronologia/issues/994)

- `century` and `millennium` give no length. Example (reader `extract_duration`, lang `da`, anchor 2017-06-27 13:04): `1 årtusinde` gives no length. [#1203](https://github.com/TigreGotico/chronologia/issues/1203)

- A compound number loses a part. Example (reader `extract_duration`, lang `da`, anchor 2017-06-27 13:04): `ni og fyrre sekunder` gives a length of 0.666667 min and `ni og` left over. [#1210](https://github.com/TigreGotico/chronologia/issues/1210)

- The candidate list and the single-span reader disagree on one phrase. [#995](https://github.com/TigreGotico/chronologia/issues/995)

---
[← Czech](cs.md) · [Home](../index.md) · [Dutch →](nl.md)
