# French (`fr`)

<!-- agent-hint
covers: where each construction of the French locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/fr/lang.json, chronologia/locale/fr/spoken.json, chronologia/locale/fr/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_fr/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/fr.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/fr.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/fr.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the French (`fr`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

One fact decides the most in this locale. French writes its numeric date with slashes and not with dots. `15/06/2020` reads. `15.06.2020` returns nothing at all. The dotted form is the official civil surface of German, Russian, Polish, Czech, Finnish, Turkish and Dutch. The parser reads it in those locales. But it is not French and is not treated as French.

Refusing the run is only half the rule. A numeral inside a date-shaped run is not read as a lone year because the run was rejected. `15.06.2020` answers nothing. It does not answer 2020 with the day and the month quietly gone. A year-first run is different: `2020.06.15` reads, because a four-digit lead is year-first in every language.

The clock is the other thing to know early. French counts toward the coming hour for the quarter to, `neuf heures moins le quart` being 08:45, which is what the subtractive clock order in `lang.json` reads. It counts forward with `et` for the quarter past and the half: `huit heures et quart`, `huit heures et demie`.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('neuf heures moins le quart', "fr", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T08:45:00', '')

## What ships

**Weekdays and months** ship wide and abbreviated. The vocabulary cites Unicode CLDR 47 for them.

**The date line** is little-endian and takes the day as a bare cardinal: `3 octobre 1990`, not an ordinal. `lang.json` sets `ordinal_dot` off. A dot after a numeral is never an ordinal marker in French, which is the same decision that keeps the dotted date out. The slashed numeric form reads, and so does the ISO-shaped year-first form on any separator.

**Relative offsets** run both ways with `dans` and `il y a`. `lang.json` allows the marker before or after the count. An optional article and an optional quantifier can stand in either position. The quantifiers include `quelques` and `plusieurs` for a vague three and `un`/`une` for one.

**Eight and fifteen days.** Spelled out, `dans huit jours` is seven days after the anchor and `dans quinze jours` fourteen, because French counts these days inclusively in everyday use ([ruling 18a](../rulings.md)). The Académie française gives "Huit jours, dans l'usage courant, une semaine entière en comptant le premier jour et le dernier" s.v. *huit*, and "Quinze jours, dans l'usage courant, deux semaines complètes" s.v. *quinze*. Lengths and recurrences read the same: `tous les quinze jours` repeats every fourteen days. A count in digits is literal, as the Code de procédure civile counts a délai (articles 641 and 642): `dans 15 jours` is fifteen days. So is a count after `délai`, a count before a word for the kind of day (`francs`, `pleins`, `entiers`, `complets`, `calendaires`, `ouvrés`, `de travail`), and a count added to a larger unit (`dans deux mois et quinze jours`, `deux mois quinze jours`).

**The week idiom.** `jeudi en huit` and `demain en quinze` name the same day one or two weeks on. The day named counts as day one, so `en huit` adds seven days and `en quinze` fourteen. TLFi gives "En huit. Le même jour de la semaine suivante" and the Académie française "au huitième jour à partir du jour où l'on parle ou qui sert de référence", both s.v. *huit*, with the same entries s.v. *quinze*. `d'aujourd'hui en huit` is the anchor's day a week on. The day words are `aujourd'hui` and `demain`, the two the Académie lists.

A weekday reads only when it falls on or after the anchor's weekday in the week. Before it, the sources name two different days. Larousse (s.v. *huit*, its expressions) glosses "Lundi, mardi en huit, lundi, mardi de la semaine prochaine", while a week counted from the coming Monday, as the Académie and Wiktionnaire count, lands one week later. `vendredi en huit` said on a Tuesday is the Friday of next week.

**The relative determiners** follow the noun in French. For that reason the locale sets `marker_position: post`, as in `la semaine prochaine` and `lundi dernier`. The locale overrides `rel_period` to accept a leading article, so the definite article on the noun does not block the read.

**The clock** carries `heures` as the hour word, `et` and `moins` as the two directions, `quart` and `demi`/`demie` as the fractions, `du matin`, `du soir`, `a. m.` and `p. m.` as the meridiem phrases, and `midi` and `minuit` as points. The vocabulary cites the half word to TLFi and Larousse under *moitié*. The same file supplies the period sense ("l'une des deux parties égales"). `la première moitié de 2020` reads as the first half-year.

**Day parts** take their boundaries from the Unicode CLDR 47 day-period chart for `fr`, transcribed in `chronologia/dayparts.py`. The vocabulary cites the Trésor de la langue française informatisé at CNRTL for the surfaces. There are four bands and they are not the English four. The `nuit` is the small hours `[00:00, 04:00)`: it is the beginning of the day named, not an English-shaped night that starts the previous evening.

The `matin` then opens at 04:00, two hours before the English morning. The `après-midi` runs `[12:00, 18:00)`, and the `soir` runs `[18:00, 24:00)` with no band between it and the nuit. The hyphenated `après-midi` is canonicalised through the tokenizer, which splits the hyphen into two tokens that the loader re-glues. An ASCII-folded twin ships for the same reason the pm meridiem keeps one.

**Ranges** are `du … au …` and `entre … et …`. `depuis` opens one that runs up to the anchor, and `jusqu'à` closes one that starts there.

**The present instant.** `maintenant` and `tout de suite`, said alone, read as the anchor instant, a span of no width. TLFi gives "À l'instant, au moment où l'on dit «maintenant»" s.v. *maintenant* and "Aussitôt, sans délai" s.v. *suite*. Inside a longer phrase the words are no reading of their own.

**Quarters, ISO weeks, decades and eras.** `le premier trimestre 2020` and `T1 2020` both resolve, as do `semaine 12`, `les années 80`, `les années quatre-vingt`, `44 av. J.-C.` and `1990 ap. J.-C.`. A before-present marker and the Julian, Unix, Anno Mundi and Holocene era prefixes all ship.

**Fuzzy month parts** are `début`, `mi-` and `fin`, which cut the month into thirds: `début juin`, `mi-juin`, `fin juin`.

**The Roman calendar anchors** ship in the Latin classical forms and in the French vernacular ones (`calendes`, `nones` and `ides`). The vocabulary cites the French Wikipedia article *Calendrier romain*. `les ides de mars` resolves.

**Non-Gregorian calendars.** French carries month names for the Hebrew and Islamic civil calendars and for the French Republican calendar. It also carries the Japanese nengō era names. `15 ramadan 1440` resolves to its Gregorian day, and so does `15 nisan 5785`.

**Habitual recurrence** is `les lundis`, and the vocabulary explains the choice. The plural definite article on a weekday noun reads habitually. The singular `le lundi` is ambiguous between "next Monday" and "on Mondays", so the locale excludes it and only the unambiguous plural fires. The cited authorities are Larousse and Grevisse. This is a recurrence rather than a span, so it is the recurrence edge that answers it and the span edge returns nothing.

## Weaker provenance

The Hebrew and Islamic month vocabularies ship one spelling per month and record no source for the French transliteration chosen. Hebrew Tishrei ships as `tishrei` and `tishri`. The common French spelling `tichri` is absent. Nothing in the repository says which transliteration convention was followed.

The French Republican month names ship in ASCII only (`vendemiaire`, not `vendémiaire`) while the Gregorian months and the day parts carry their accents. No source is recorded for the Republican set.

The weekday and month names cite Unicode CLDR 47.

## What refuses

**The dotted date.** `15.06.2020`, `06.15.2020`, `15.6.2020` and `le 15.06.2020` all return nothing, and none of them yields a bare year either.

**A weekday before the anchor's in the week, with `en huit`.** Said on a Tuesday, `lundi en huit` returns nothing, and so does `lundi en huit à 10h`. A clock beside the idiom has no day to land on.

**The week idiom it cannot read whole.** `jeudi prochain en huit` and `le lundi suivant en huit` return nothing, as do `vendredi en huit ou en quinze` and `vendredi en huit, ou en quinze`, which name two days. The idiom is written with the spelled numeral: `jeudi en 8` returns nothing, and so does an idiom across a sentence break. A word after the numeral that may be the noun it counts makes the phrase refuse: `le match de jeudi en huit manches` returns nothing. Prepositions, articles, day parts and clocks after the idiom keep it (`marker_week_idiom_follow.voc`). `depuis vendredi en huit` opens no span from the past: the idiom names a day after the anchor, so it reads that day and leaves `depuis` over, as `depuis demain` does.

**A part of the day named by a range of days.** `la nuit de samedi à dimanche`, `la nuit du 28 au 29 novembre` and `le soir du 3 au 5 mai` return nothing, and so do `la soirée`, `la matinée` and `l'après-midi` of a range of days. The night from one day into the next is no band of one day: the `nuit` band is the small hours of the day named, and TLFi gives the night as running from dusk to dawn, with a fixed clock band only in law ("de 21 heures à 6 heures"). The evenings of several days are several bands. The words that head such a range are listed in `marker_daypart_across_days.voc`. A number after `à` beside a weekday is a clock, not a day: `le soir de samedi à 9` reads Saturday at nine in the evening.

**A bare duration.** `quinze jours` returns nothing. A quantity without a direction marker is still only a quantity. A fortnight unit does ship, but it needs a marker to become a span.

## Open questions for a native speaker

1. Which transliteration convention should the Hebrew months follow, and should `tichri` and the other common French spellings ship alongside the ones already there?
2. Should the French Republican months carry their accents, and which spellings are standard in French historical writing?
3. Does `nuit` name the small hours of the day for a French reader? Or does `cette nuit`, said in the evening, name the night that is beginning?
4. Does `le lundi` deserve a reading at all, given that it is genuinely ambiguous, and if so which of the two readings should win?
5. Should a Republican-calendar year (`an II`) be readable, and in what surface?

## Regional variants

The tag `fr-FR` gets the same results as `fr`: the same locale data, the lexicon of France in numtag and the long scale. chronologia implements no other difference for `fr-FR`.

The tags `fr-BE` and `fr-CH` read numbers with the Belgian and Swiss lexicons of numtag. The tags `fr` and `fr-FR` also read `septante`, `huitante` and `nonante`, so every French tag gives the same date for these words.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> anchor = datetime(2027, 6, 2, 12, 0)
    >>> extract_timespan("dans septante jours", "fr-FR", anchor)[0].start_datetime.date().isoformat()
    '2027-08-11'
    >>> extract_timespan("dans septante jours", "fr-BE", anchor)[0].start_datetime.date().isoformat()
    '2027-08-11'

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("fr")
    True
    >>> span, rest = extract_timespan('neuf heures moins le quart', "fr", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T08:45:00', '')
    >>> span, rest = extract_timespan('huit heures et quart', "fr", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T08:15:00', '')
    >>> span, rest = extract_timespan('huit heures et demie', "fr", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T08:30:00', '')
    >>> span, rest = extract_timespan('3 octobre 1990', "fr", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('1990-10-03T00:00:00', '')
    >>> anchor = datetime(2017, 6, 27, 13, 4)
    >>> extract_timespan('15.06.2020', "fr", anchor) is None
    True
    >>> extract_timespan('06.15.2020', "fr", anchor) is None
    True
    >>> extract_timespan('15.6.2020', "fr", anchor) is None
    True
    >>> extract_timespan('le 15.06.2020', "fr", anchor) is None
    True
    >>> extract_timespan('quinze jours', "fr", anchor) is None
    True
    >>> extract_timespan('la nuit de samedi à dimanche', "fr", anchor) is None
    True
    >>> extract_timespan('la nuit du 28 au 29 novembre', "fr", anchor) is None
    True
    >>> extract_timespan('le soir du 3 au 5 mai', "fr", anchor) is None
    True
    >>> extract_timespan('lundi en huit', "fr", anchor) is None
    True
    >>> extract_timespan('lundi en huit à 10h', "fr", anchor) is None
    True
    >>> extract_timespan('jeudi prochain en huit', "fr", anchor) is None
    True
    >>> extract_timespan('le lundi suivant en huit', "fr", anchor) is None
    True
    >>> extract_timespan('vendredi en huit ou en quinze', "fr", anchor) is None
    True
    >>> extract_timespan('vendredi en huit, ou en quinze', "fr", anchor) is None
    True
    >>> extract_timespan('jeudi en 8', "fr", anchor) is None
    True
    >>> extract_timespan('le match de jeudi en huit manches', "fr", anchor) is None
    True
    >>> span, rest = extract_timespan('vendredi en huit', "fr", anchor)
    >>> span.start_datetime.date().isoformat(), rest
    ('2017-07-07', '')

## Saying dates and times as words

`chronologia.spoken` writes French from `chronologia/locale/fr/spoken.json`. [Saying a date](../spoken.md) explains the calls.

French dates have no joiner between the day, the month and the year, and day 1 is `premier`. The article (`le`) belongs to the text around the date. The hour takes the feminine and its noun, `une heure` and `deux heures`, and the minutes take the feminine too, `une heure une`. The words `midi` and `minuit` name the hours 12 and 0, also with minutes, and no day period follows them. A year keeps `cent` and `quatre-vingt` without an `s`, as in `l’an mille neuf cent`. The phrase style says `moins` for the minutes 35, 40, 45, 50 and 55, `et demi` after `midi` and `minuit`, and reads the hour and the minutes for every other minute (`huit heures sept`, `huit heures trente et une`). `fr-BE` and `fr-CH` read `septante` and `nonante`, and `fr-CH` reads `huitante`. `fr-LU` reads as `fr-FR`, with `soixante-dix`. `fr-TN` and `fr-DZ` read as `fr`. The `units` style has no French reading and raises `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("fr", day=1, month=5, year=2026))                    # premier mai deux mille vingt-six
print(spoken_date("fr", day=9, month=9, year=2023, weekday=5))         # samedi neuf septembre deux mille vingt-trois
print(spoken_year("fr", 1980))                                         # mille neuf cent quatre-vingt
print(spoken_year("fr-CH", 1980))                                      # mille neuf cent huitante
print(spoken_time("fr", 21, 31))                                       # vingt et une heures trente et une
print(spoken_time("fr", 12, 5))                                        # midi cinq
print(spoken_time("fr", 8, 30, clock="12h", style="phrase"))           # huit heures et demie
print(spoken_time("fr", 12, 30, clock="12h", style="phrase"))          # midi et demi
print(spoken_time("fr", 8, 35, clock="12h", style="phrase"))           # neuf heures moins vingt-cinq
print(spoken_time("fr", 14, 45, clock="12h", style="phrase", period=True))   # trois heures moins le quart de l'après-midi
print(spoken_time("fr", 14, 30, clock="12h", period=True))             # deux heures trente de l'après-midi
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

**Clocks and parts of the day**

- An event with a noun before an evening clock reads a length of nine and a half hours. Example (reader `extract_event`, lang `fr`, anchor 2026-01-30 10:00): `dîner neuf heures et demie le soir demain` gives start 2026-01-31 18:00, length 570 min, summary `dîner`. [#1026](https://github.com/TigreGotico/chronologia/issues/1026)

- A clock with a dot between hour and minute gives no time. Example (reader `extract_timespan`, lang `fr`, anchor 2026-09-25 12:00): `à 8.15` gives no reading. [#1047](https://github.com/TigreGotico/chronologia/issues/1047)

- A clock in `heures` reads as a length. Example (reader `extract_duration`, lang `fr`, anchor 2017-06-27 13:04): `mets une alarme pour 7 heures demain matin` gives a length of 420 min and `mets une alarme demain matin` left over. [#1063](https://github.com/TigreGotico/chronologia/issues/1063)

- A count of hours of travel after `à` reads as a clock and loses the length. Example (reader `extract_timespan`, lang `fr`, anchor 2017-06-27 13:04): `à 8 heures de route` gives 2017-06-27 20:00 to 2017-06-27 20:01 and `de route` left over. [#1379](https://github.com/TigreGotico/chronologia/issues/1379)

- A length before a part of the day reads as a clock. [#1298](https://github.com/TigreGotico/chronologia/issues/1298)

**Dates, ranges and weeks**

- A unit word with no number counts as one. Example (reader `extract_timespan`, lang `fr`, anchor 2017-06-27 13:04): `il reste combien de jours avant le 15 mai` gives 2018-05-14 00:00 to 2018-05-15 00:00 and `il reste combien` left over. [#1004](https://github.com/TigreGotico/chronologia/issues/1004)

- Text that is no date reads as a date, or the wrong reading wins. Example (reader `extract_timespan`, lang `fr`, anchor 2117-09-03 13:30): `elle a 2h de route` gives 2117-09-04 02:00 to 2117-09-04 02:01 and `elle de route` left over. [#1035](https://github.com/TigreGotico/chronologia/issues/1035)

- The last weekday of next month reads as the last weekday of this month. Example (reader `extract_event`, lang `fr`, anchor 2026-10-17 09:00): `le dernier vendredi du mois prochain` gives start 2026-10-30 00:00, length none, summary `prochain`. [#1295](https://github.com/TigreGotico/chronologia/issues/1295)

- A list of two days reads as a clock or as the wrong day. Example (reader `extract_timespan`, lang `fr`, anchor 2026-11-22 09:00): `le 14 et 15 mai` gives 2027-05-01 15:14 to 2027-05-01 15:15. [#1311](https://github.com/TigreGotico/chronologia/issues/1311)

- A sentence with two hours and one day loses the day or dates the wrong end. Example (reader `extract_timespan`, lang `fr`, anchor 2026-11-22 09:00): `de 14:00 à 16:00 le 14` gives 2026-11-22 14:00 to 2026-11-22 16:01 and `14` left over. [#1962](https://github.com/TigreGotico/chronologia/issues/1962)

**Offsets, lengths and holidays**

- A count of hours or minutes before a holiday gives the day before at 00:00. Example (reader `extract_timespan`, lang `fr`, anchor 2026-09-25 12:00): `un quart d'heure avant noël` gives 2026-12-24 00:00 to 2026-12-25 00:00 and `un quart` left over. [#1087](https://github.com/TigreGotico/chronologia/issues/1087)

- `before christmas` ends after Christmas Day, not when it starts. Example (reader `extract_timespan`, lang `fr`, anchor 2026-09-25 12:00): `avant noël` gives 2026-09-25 12:00 to 2026-12-26 00:00. [#1097](https://github.com/TigreGotico/chronologia/issues/1097)

**Recurrence**

- A repeat count is not read. Example (reader `extract_recurrence`, lang `fr`, anchor 2026-11-22 09:00): `toutes les lundis 10 fois` gives the rule `FREQ=WEEKLY;BYDAY=MO` and `10 fois` left over. [#1322](https://github.com/TigreGotico/chronologia/issues/1322)

**Events, zones, business days and the API**

- A phrase with `moins le quart` leaves those words in the event summary. [#1028](https://github.com/TigreGotico/chronologia/issues/1028)

- The event summary keeps the article and the day word before a day number. Example (reader `extract_event`, lang `fr`, anchor 2025-06-18 10:30): `réunion le jour 5 décembre` gives start 2025-12-05 00:00, length none, summary `réunion le jour`. [#1218](https://github.com/TigreGotico/chronologia/issues/1218)

- The candidate list and the single-span reader read a clock with a length differently. [#1350](https://github.com/TigreGotico/chronologia/issues/1350)

- Input typed in decomposed (NFD) form reads differently from the composed (NFC) form. Example (reader `extract_timespan`, lang `fr`, anchor 2017-06-27 06:04): `le 5 février 2027` gives 2027-01-01 00:00 to 2028-01-01 00:00 and `le 5 février` left over. [#1353](https://github.com/TigreGotico/chronologia/issues/1353)

---
[← Finnish](fi.md) · [Home](../index.md) · [Galician →](gl.md)
