# Kabyle (`kab`) and the Amazigh calendar

<!-- agent-hint
covers: where each construction of the Kabyle locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/kab/lang.json, chronologia/locale/kab/spoken.json, chronologia/locale/kab/*.voc, chronologia/extract/numlayer.py:NUMTAG_LANGS, test/nl_corpus_kab/, test/test_xfail_open_issues_*.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/kab.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/kab.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/kab.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Kabyle (`kab`) locale comes from, which ones rest on weaker evidence and which ones it refuses. Numbers are read by numtag (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`).

The Kabyle locale and the Amazigh calendar are two separate things that share one set of month names, and keeping them separate is the point of this page. `chronologia/locale/kab` reads ordinary civil dates in Kabyle, using the Berber month names as the names of the **Gregorian** months. That is correct, because that is what Kabyle daily speech does. The `berber` calendar in `chronologia/calendars.py` is a different object: the Julian calendar under a shifted era, reachable through the calendar API rather than through the locale.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('duǧembeṛ 2020', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2020-12-01T00:00:00', '')

## The calendar

The Amazigh calendar in modern use is structurally the Julian calendar (same twelve months, same `year % 4 == 0` leap rule, same 1 January new year) with the months given Berber names and the year counted from a different era. The +950 era offset, which makes the agricultural year 2976 equal to 2026, was fixed in 1968 by the Académie Berbère, who chose it to commemorate the accession of Shoshenq I, the Berber pharaoh of Egypt's twenty-second dynasty, conventionally dated 950 BC. It is a documented twentieth-century symbolic choice, not an ancient reckoning: no earlier era count for this calendar is attested. The implementation says so where a reader will find it.

Because the offset is a pure additive year shift onto the existing Julian arithmetic, 1 Yennayer falls on 1 January Julian every year, which is 14 January Gregorian across the 1900-2099 window. The gold check the implementation states is 1 Yennayer 2976 = Julian 2026-01-01 = Gregorian 2026-01-14.

**The year-end leap day is not encoded.** Popular description often says the intercalary day is appended at the end of the year, after Dujembeṛ, rather than sitting inside February as the Julian layout puts it. That claim traces to a single source with no corroborating primary reference, and moving the leap day within the year changes neither which years are leap nor the total day count. It cannot be checked against any dated event. The plain Julian placement is what ships, and the alternative is recorded as an open question rather than as arithmetic.

**The civil Yennayer holidays are deliberately not calendar output.** Algeria's Yennayer public holiday is a fixed civil date, 12 January Gregorian, set by presidential decree in December 2017 and first observed in 2018. That is two days *earlier* than the 14 January that the Julian-era arithmetic produces for the same era year.

Morocco's holiday became a paid national holiday by the May 2023 royal decree, effective from 2024, at a fixed 13 January. Neither is derived from, or reconcilable with, the arithmetic. Both live in the civil-holidays layer, `holiday_data/dz.tab` and `holiday_data/ma.tab`, and never in the calendar function. The popular folk justification for Algeria's 12 January, thirteen days of drift back from 1 January, is arithmetically inconsistent, since thirteen days after 1 January is the fourteenth. It is not encoded in any form.

## The locale

**Month names** follow the glibc `kab_DZ` locale definition: yennayer, fuṛar, meɣres, yebrir, mayyu, yunyu, yulyu, ɣuct, ctembeṛ, tubeṛ, wambeṛ, dujembeṛ. They ship twice. Once as the Gregorian month names Kabyle civil dates use, and once in the `month_berber_*` slots the calendar system reads.

CLDR disagrees with glibc on the last two months, giving `nunembeṛ` and `duǧembeṛ` where glibc has `wambeṛ` and `dujembeṛ`. Months one through ten agree. The glibc spellings are what ship, for consistency across the repository. The CLDR forms are not added as alternates without a native reader's judgement on which are current.

**`Awussu` as an alternate for August** is not shipped. It appears in one calendar reference as "Ghust ou Awussu" and nowhere else consulted, and a single mention is not corroboration.

**No Tifinagh month names ship.** No attestation for them was found, and a transliteration is not an attestation.

**Counted days** take the direction word before or after the count, and a native speaker's [review](https://github.com/TigreGotico/chronologia/pull/1577#issuecomment-7648716622) decides which words do so. "seld sin wussan" and the spoken "mbeɛd sin wussan" are two days from the anchor. "sin wussan ɣer deffir" is two days ago. The review gives these words with days only, so "seld sin wayyuren" (months) gives no reading. "seld" also means "after" a mentioned event in a story. The reader has no such event, so it counts from the anchor.

The same review refuses two forms, and the locale does not read them: "deffir sin wussan" as a future offset, and "seld uzekka". The day after tomorrow is "seld azekka", "seldazekka" or the spoken "sellazekka". "sin wussan deffir-s" is two days after an event that the phrase does not date, so it gives no reading.

**The noun after the minutes of a clock** is "ddqayeq" or "dqayeq" (minutes). It can belong to a clock when three things come before it: an hour, a joining word and a number of minutes. "n" before the noun is optional. The clock can not be later than 24:00: "ɣef 24 ɣir 10 n ddqayeq" is 23:50, and "24 u 10 n ddqayeq" is no clock.

Punctuation between the hour and the noun ends the clock, so "ɣef lxemsa, u ɛecra n ddqayeq" gives no time. `extract_event` reads "timlilit yennayer 12, ɣir 10 n dqayeq" as a meeting of 10 minutes on 12 January, and `extract_timespan` gives no reading for it.

The joining word decides. Each result in the table is from `extract_timespan`, for a text that is read on 2017-06-27 at 13:04. The last minute is part of a clock or a range, so the function returns 18:01 as the end of "17:10 to 18:00".

| Joining word | The phrase is a clock | Example |
| :--- | :--- | :--- |
| "u" (past), "ɣir" (to) | yes, but see the merged numbers below | "ɣef lxemsa u xemsa n ddqayeq": 17:05 |
| "d" (past, also "and" between two counts, in `marker_count_and.voc`) | when "ɣef" (at) is directly before the hour | "ɣef 5 d 10 n ddqayeq": 17:10 |
| "d" | when the hour has the article (see the list below) | "ttnac d mraw n ddqayeq": 00:10 on the next day |
| "d" | when a part of the day is directly after the noun | "5 d 10 n ddqayeq n tmeddit": 17:10 |
| "d" | in a range with "ar", "alamma d" or "armi" (to, until) | "seg 5 d 10 n ddqayeq ar 6 n tmeddit": 17:10 to 18:00 |
| "d", in all other places | no | "semmus d mraw n ddqayeq" (fifteen minutes): no date |

**Hours with the article** name a clock hour, and the plain word is also a count: "lxemsa" is five o'clock and "xemsa" is five. The list is lweḥda, ssaɛtin, ṛṛebɛa, lxemsa, ssetta, ssebɛa, ttmanya, ttesɛa, lɛecṛa, leḥdac and ttnac, for one, two and four to twelve o'clock. `marker_clock_hour.voc` also has other spellings of them, but not each spelling that writers use. "ttlata" is three o'clock and Tuesday, and the locale reads it only as Tuesday ([#2032](https://github.com/TigreGotico/chronologia/issues/2032)).

"ɣef lxemsa" (at five), with no minutes and no part of the day, is not read as a clock.

With a plain hour and "d", put "ɣef" before the hour: "azekka 5 d 10 n ddqayeq" gives no time, and "azekka ɣef 5 d 10 n ddqayeq" is 05:10 on the next day. `extract_recurrence` needs the same: "yal ass 5 d 10 n ddqayeq" is a rule for each day with no time, and "yal ass ɣef 5 d 10 n ddqayeq" is each day at 05:10.

When `extract_timespan` gives no time for such a phrase, `extract_event` can take the minutes as a length and give a wrong event. For "azekka 5 d 10 n ddqayeq" and "azekka 24 u 10 n ddqayeq" the event is from 00:00 to 00:10 on the next day.

The locale does not know each spelling of an hour ([#2032](https://github.com/TigreGotico/chronologia/issues/2032)). "ttmenya" is such a spelling of "ttmanya" (eight). "azekka ɣef ttmenya u ɛecra n ddqayeq n ṣṣbeḥ" gives no reading and no length. Without "n ṣṣbeḥ", the ten minutes are a length, and the event is from 00:00 to 00:10. With "n ṣṣbeḥ" and "d" or "ɣir", the word before the hour (or before "tizi n") decides. After "ɣef" or a range word ("seg", "si", "ar", "armi", "alarmi", "alamma d"), there is no length. Without such a word, the ten minutes are a length: the event of "azekka ttmenya ɣir ɛecra n ddqayeq n ṣṣbeḥ" is from 00:00 to 00:10.

**Merged numbers.** Some hours and minutes also make one number, and then there is no clock. "tlata u ɛecrin" is 23, so "tlata u ɛecrin n ddqayeq" is not 3:20. "mraw d semmus" is 15, so "ɣef mraw d semmus n ddqayeq" is not 10:05. This occurs with most plain numbers from one to nine before "u" or "d" and twenty, thirty, forty or fifty. It also occurs with "mraw d" (ten and) before most Berber numbers from one to nine, such as "yiwen" or "semmus". Digits and an hour with the article do not merge: "3 u 20 n ddqayeq" is 15:20 and "lxemsa u ɛecrin n ddqayeq" is 17:20.

An hour above twelve with "n tmeddit" is not read as a clock: "ɣef 20 n tmeddit" and "ɣef 20 u 10 n ddqayeq n tmeddit" give no reading. Without "n tmeddit" the second phrase is 20:10. A clock with a colon is read: "ɣef 17:10 n tmeddit" is 17:10.

**In a range**, "d" is the word of a clock, also with a plain hour, unless the two numbers merge: "seg lxemsa ar tmanya d ɛecra n ddqayeq" is 05:00 to 08:10 on 2017-06-28. So a count with "d" in the same sentence as "ar" reads as a clock too. "Mazal semmus d mraw n ddqayeq ar 6" (fifteen minutes are left until six) gives 17:10. A count before "seg" is outside the range: "semmus d mraw n ddqayeq seg 5 ar 6" (fifteen minutes from 5 to 6) is 05:00 to 06:00.

Put the part of the day after both clocks: "seg lxemsa n tmeddit ar tmanya d ɛecra n ddqayeq n tmeddit" is 17:00 to 20:10. When only the first clock has it, the result depends on the joining word of the second clock. With "tmanya u ɛecra" the range also ends at 20:10, but with "tmanya d ɛecra" it ends at 08:10 on the next day.

In a range, the noun can also belong only to the number directly before it. "seg 5 ar 6 n ddqayeq" is from 5 to 6 minutes, so `extract_timespan` gives no reading.

The noun can occur again in a length before or after the range. "Mazal ɛecra n ddqayeq. azekka 5 ar 10 n tmeddit" is 17:00 to 22:00 on 2017-06-28. "seg lxemsa ar ssetta u ɛecra n ddqayeq. Mazal ɛecra n ddqayeq." is 05:00 to 06:10 on the same day. `extract_event` takes "Mazal ɛecra n ddqayeq" as the length of the event. Its event starts at 05:00 and ends at 05:10.

Text after the range can spoil the result of `extract_timespan`. These are examples with the sentence "Mazal ɛecra n ddqayeq." (ten minutes are left) after the range:

- "seg lxemsa ar ssetta" gives no reading.
- "seg lxemsa n tmeddit ar ssetta" starts at 17:00 on the day before and ends at the anchor. "azekka seg lxemsa n tmeddit ar ssetta" gives no reading. "seg lxemsa n tmeddit ar ssetta n tmeddit" is 17:00 to 18:00.
- "seg lxemsa ar ssetta u ɛecra n ddqayeq n tmeddit" starts at 05:00. "seg lxemsa n tmeddit ar ssetta u ɛecra n ddqayeq n tmeddit" starts at 17:00.
- "azekka 5 ar 10 n tmeddit" starts at 00:00. "azekka seg 5 ar 10 n tmeddit" starts at 17:00.

To prevent these results, give the program one sentence at a time, start the range with "seg", and put the part of the day after both clocks.

Put "seg" (from) before the first clock: "azekka seg lxemsa ar ssetta u ɛecra n ddqayeq" is 05:00 to 06:10 on 2017-06-28. Without "seg", "azekka lxemsa ar ssetta u ɛecra n ddqayeq" starts at 00:00, and "lxemsa ar ssetta u ɛecra n ddqayeq" is only the second clock, 18:10. When the second hour is smaller than the first one, write the part of the day after both clocks. "seg ttesɛa n ṣṣbeḥ ar lxemsa u ɛecra n ddqayeq n tmeddit" is 09:00 to 17:10, and without the parts of the day the reading is wrong.

A single clock with no part of the day and no day word is the next one after the anchor. A range with no part of the day can take the morning hours of the next day: "seg lxemsa ar ssetta u ɛecra n ddqayeq" starts on 2017-06-28 at 05:00.

`extract_duration` reads no length from a clock with this noun that `extract_timespan` reads. With no hour before them, the minutes are a length: "D ɛecra n ddqayeq" (it is ten minutes). It does not read "semmus d mraw" as fifteen: "semmus d mraw n dqayeq" gives 10 minutes.

The clock with "u" and "n ddqayeq" has sources: [kab.wikipedia](https://kab.wikipedia.org/w/index.php?oldid=116328) ("ɣef lxemsa u xemsin n ddqayeq", 5:50) and [Tatoeba 8239869](https://tatoeba.org/en/sentences/show/8239869) ("ɣef lεacra u sebεa n ddqayeq", 10:07). The hour has the article in both. [Tatoeba 11866128](https://tatoeba.org/en/sentences/show/11866128) has "semmus d mraw n ddqayeq" for fifteen minutes. Five forms of the clock are inferred:

- a plain hour or digits before "u" and the minutes
- the noun after "ɣir"
- "d", the minutes and "ddqayeq", such as "ɣef 5 d 10 n ddqayeq". [Tatoeba 13663812](https://tatoeba.org/en/sentences/show/13663812) has "ɣef tnac d mraw n tesdatin" (at ten past twelve), with "tesdatin", another word for the minutes. `extract_timespan` finds that clock and leaves "n tesdatin" unread
- the noun without "n", which Dallet's *Dictionnaire kabyle-français* (1982, p. 150) and [Tatoeba 7217026](https://tatoeba.org/en/sentences/show/7217026) have in a length ("xemsa ddqayeq")
- the spelling "dqayeq", which [Tatoeba 12007743](https://tatoeba.org/en/sentences/show/12007743) has in a length

**Half, quarter and the day before yesterday.** A native speaker gives `send iḍelli` (the day before yesterday), `lexrif` (autumn), `ixef n useggas amaynut` (New Year's Day), `lɛid ameqran` (Eid al-Adha), `ddqayeq` (minutes), `nnefṣ n ssaɛa` (half an hour) and `ṛbeɛ n ssaɛa` (a quarter of an hour) in [#1948](https://github.com/TigreGotico/chronologia/pull/1948). Dallet, *Dictionnaire kabyle-français* (1982), has the other forms. Page 552 gives "ttlata u nnefṣ, trois heures et demi" for the clock and "d argaz u nnefṣ" (a man and a half) for a noun, so `u` joins a half or a quarter to an hour. Page 176 gives "sell-iḍelli / seld-iḍelli, avant-hier". No source has the annexed form "send yiḍelli", so that phrase reads only its second word.

**The working week** starts on Monday with a weekend beginning on Friday, which is what `weekend_start` encodes.

## What this page cannot tell you

Most Kabyle vocabulary files carry no source comment. The month files for January to October cite Unicode CLDR 47. Several clock-word files, three of the four day parts, the hour unit and the weekend noun record a check by a native Kabyle speaker. The weekday names and the other markers are not individually sourced. This page does not claim provenance for them that the files do not carry.

## Open questions for a native speaker

1. Are `wambeṛ` and `dujembeṛ` or `nunembeṛ` and `duǧembeṛ` the living forms, and should both pairs be accepted?
2. Is the leap day placed at the end of the year in practice, or inside February?
3. Is `Awussu` a current alternate for August?
4. Which of the Kabyle temporal words the locale ships are standard, and which are regional?

## Regional variants

The locale has one tag, `kab`. chronologia implements no regional variant of Kabyle.

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia import CALENDARS
    >>> from chronologia.extract.numlayer import reads
    >>> reads("kab")
    True
    >>> span, rest = extract_timespan('duǧembeṛ 2020', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2020-12-01T00:00:00', '')
    >>> span, rest = extract_timespan('wambeṛ 2020', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2020-11-01T00:00:00', '')
    >>> span, rest = extract_timespan('yennayer 2020', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2020-01-01T00:00:00', '')
    >>> span, rest = extract_timespan('seld sin wussan', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-29T00:05:00', '')
    >>> span, rest = extract_timespan('sin wussan ɣer deffir', "kab", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-25T00:05:00', '')
    >>> extract_timespan('seld uzekka', "kab", datetime(2017, 6, 27, 0, 5)) is None
    True
    >>> str(CALENDARS["berber"].date(2976, 1, 1))
    '2026-01-14T00:00:00'

## Saying dates and times as words

`chronologia.spoken` writes Kabyle from `chronologia/locale/kab/spoken.json`. [Saying a date](../spoken.md) explains the calls.

Kabyle dates have no joiner, and the day is a cardinal (`tnac nunembeṛ`). The weekdays are the everyday names of Dallet, and the months are the CLDR names in lowercase. The copula `d` and the preposition `ɣef` before a time belong to the text around it. The hours are Arabic-borrowed nouns (`lweḥda`, `ssaɛtin`, `lɛecṛa`). The phrase style says `u ṛbeɛ` and `d wezgen`. The quarter to names the next hour (`ttmanya ɣir ṛṛbeɛ` is 7:45), and the minutes 40, 50 and 55 read `ɣir` with the minutes left. Every other minute reads the hour, `u` and the count. The day periods are `n tṣebḥit` and `n tmeddit`, and 12:00 and 00:00 with a period read `ttnac n uzal` and `ttnac n yiḍ`. The forms that wait for a native answer are not written. The writer has no units style.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("kab", day=12, month=11, year=2026, weekday=3))             # lexmis tnac nunembeṛ alfin u setta u ɛecrin
print(spoken_year("kab", 2026))                                               # alfin u setta u ɛecrin
print(spoken_time("kab", 10, 15, clock="12h", style="phrase"))                # lɛecṛa u ṛbeɛ
print(spoken_time("kab", 1, 30, clock="12h", style="phrase"))                 # lweḥda d wezgen
print(spoken_time("kab", 7, 45, clock="12h", style="phrase"))                 # ttmanya ɣir ṛṛbeɛ
print(spoken_time("kab", 9, 55, clock="12h", style="phrase"))                 # lɛecṛa ɣir xemsa
print(spoken_time("kab", 9, 40, clock="12h", style="phrase"))                 # lɛecṛa ɣir ɛecrin
print(spoken_time("kab", 8, 7, clock="12h", style="phrase"))                  # ttmanya u sebɛa n ddqayeq
print(spoken_time("kab", 10, 0, clock="12h", style="phrase", period=True))    # lɛecṛa n tṣebḥit
print(spoken_time("kab", 12, 0, clock="12h", period=True))                    # ttnac n uzal
```

## Known limits

Each line is an open issue with a strict `xfail` test for this language. The lines are grouped by topic. An example names the reader that produced it, the language and the anchor date, and shows what that reader gives on the test's own phrase.

- An hour with no numeral before the minutes is dropped. Example (reader `extract_duration`, lang `kab`, anchor 2017-06-27 13:04): `ssaɛa u xemsa n ddqayeq` gives a length of 5 min and `ssaɛa u` left over. [#2040](https://github.com/TigreGotico/chronologia/issues/2040)

- A weekday range followed by a clock gives a span that ends on the first day. Example (reader `extract_timespan`, lang `kab`, anchor 2017-06-27 13:04): `seg letnayen ar lǧemɛa ɣef tesɛa n ṣṣbeḥ, smektay-iyi ad ẓreɣ imaylen-iw` gives 2017-07-03 00:00 to 2017-07-03 09:01 and `smektay-iyi ad ẓreɣ imaylen-iw` left over. [#1010](https://github.com/TigreGotico/chronologia/issues/1010)

- A day word or a counted offset gives no reading. Example (reader `extract_timespan`, lang `kab`, anchor 2017-06-27 13:04): `3 wussan aya` gives no reading. [#992](https://github.com/TigreGotico/chronologia/issues/992)

- The last weekday of a month gives the whole month, or the weekday alone. Example (reader `extract_timespan`, lang `kab`, anchor 2017-06-27 13:04): `letnayen aneggaru n meɣres` gives 2018-03-01 00:00 to 2018-04-01 00:00 and `n` left over. [#1005](https://github.com/TigreGotico/chronologia/issues/1005)

- Some number words give no length. Example (reader `extract_duration`, lang `kab`, anchor 2017-06-27 13:04): `tlatin tasint` gives no length. [#1211](https://github.com/TigreGotico/chronologia/issues/1211)

- The spelled number twelve reads only the tens. Example (reader `extract_duration`, lang `kab`, anchor 2017-06-27 13:04): `sin mraw n tesdidin` gives a length of 10 min and `sin` left over. [#1239](https://github.com/TigreGotico/chronologia/issues/1239)

---
[← Japanese](ja.md) · [Home](../index.md) · [Korean →](ko.md)
