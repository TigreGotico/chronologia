# Vietnamese (`vi`)

<!-- agent-hint
covers: where each construction of the Vietnamese locale comes from, what it refuses and which questions a native speaker would settle
source: chronologia/locale/vi/lang.json, chronologia/locale/vi/*.voc, chronologia/extract/numlayer_vi.py, test/nl_corpus_vi/
generated: no
verify: .venv/bin/python -m doctest docs/languages/vi.md && .venv/bin/python -c 'exec("import ast,re,sys\nfrom datetime import datetime\nfrom chronologia import extract_timespan\np=sys.argv[1];sk=set(sys.argv[2:]);c=re.search(r\"/(\\w+)\\.md$\",p)[1];t=open(p).read()\npr=re.sub(r\"\\s+\",\" \",re.split(r\"-{2}>\",t,maxsplit=1)[1].split(\"\\n## Checked examples\\n\")[0]);A=datetime(2017,6,27,13,4);bad=0;cl=set();R=set();W=[]\ndef mask(m):\n    W.append(m[1].replace(\"\\x01\",\" \")); return \"\\u27e6%d\\u27e7\"%(len(W)-1)\npm=re.sub(r\"`([^`]*)`\",lambda m:mask(re.match(r\"`([^`]*)`\",m[0].replace(\". \",\".\\x01\"))),pr)\nG=r\"((?:\\u27e6\\d+\\u27e7(?:,| and| or|, and)? ?)+)\"\ndef phr(g): return [W[int(i)] for i in re.findall(r\"\\u27e6(\\d+)\\u27e7\",g) if re.search(r\"[^\\W_]\",W[int(i)])]\nfor s in re.split(r\"(?<=[.!?])\\s+\",pm):\n    for m in re.finditer(G+r\"[^\\u27e6\\d]{0,60}?(?<![\\d:\\u2013-])(\\d\\d):(\\d\\d)(?![\\d\\u2013-]|:\\d)\",s):\n        if s[m.end():m.end()+1] in \"\\u2013-\": continue\n        for ph in phr(m[1]):\n            if ph[0]==\"-\" or \"\\u2026\" in ph or \"<\" in ph or ph+\"@\"+m[2]+\":\"+m[3] in sk: continue\n            r=extract_timespan(ph,c,A)\n            if not(r and r[0].start.minute==int(m[3]) and r[0].start.hour%12==int(m[2])%12): bad=1;print(\"clock\",ph,m[2]+\":\"+m[3])\n    if re.search(r\"returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve\",s): R|=set(phr(s))\n    for m in re.finditer(G+r\"\\s*(?:both |each |all |also |still )?(?:returns? nothing|returns? \\u27e6\\d+\\u27e7|refus(?:es|e|ed)\\b|(?:is|are) refused|(?:does|do) not resolve|fails? to resolve)\",s):\n        if \"None\" in m[0] or \"nothing\" in m[0] or \"refus\" in m[0] or \"resolve\" in m[0]: cl|=set(phr(m[1]))\nfor x in cl:\n    if extract_timespan(x,c,A) is not None: bad=1;print(\"refusal not None\",x)\nex={ast.literal_eval(x) for x in re.findall(r\"^\\s*>>> extract_timespan\\((.+?), \\\"\\w+\\\", anchor\\) is None\\n\\s+True$\",t,re.M)}\nif cl-ex: bad=1;print(\"no doctest\",cl-ex)\nif ex-R: bad=1;print(\"doctest without a refusal sentence\",ex-R)\nif sk: print(\"skipped:\",sorted(sk))\nsys.exit(bad)\n")' docs/languages/vi.md && .venv/bin/python -c 'exec("import re,sys\nfrom datetime import datetime\nimport chronologia as C\ndef mins(d):\n    return (\"%.6f\" % (d.total_seconds() / 60)).rstrip(\"0\").rstrip(\".\")\ndef rem(r):\n    return \" and \\x60%s\\x60 left over\" % r if r else \"\"\ndef out(rd, tx, lg, an):\n    f = getattr(C, rd)\n    r = f(tx, lg, anchor=an) if rd == \"extract_duration\" else f(tx, lg, an)\n    if rd == \"extract_timespan\":\n        if r is None: return \"no reading\"\n        return \"%s to %s%s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), r.span.end.datetime().strftime(\"%Y-%m-%d %H:%M\"), rem(r.remainder))\n    if rd == \"extract_duration\":\n        if r is None: return \"no length\"\n        return \"a length of %s min%s\" % (mins(r.duration), rem(r.remainder))\n    if rd == \"extract_event\":\n        if r is None: return \"no event\"\n        return \"start %s, length %s, %s\" % (r.span.start.datetime().strftime(\"%Y-%m-%d %H:%M\"), \"none\" if r.duration is None else mins(r.duration) + \" min\", \"summary \\x60%s\\x60\" % r.summary if r.summary else \"no summary\")\n    if r is None: return \"no rule\"\n    return \"the rule \\x60%s\\x60%s\" % (r.recurrence.to_string(), rem(r.remainder))\n\np=sys.argv[1]\nt=open(p).read()\nm=re.search(r\"\\n## Known limits\\n(.*?)(?=\\n---\\n|\\Z)\",t,re.S)\nbad=0\nn=0\ntot=0\nfor ln in (m[1].split(\"\\n\") if m else []):\n    if \"Example (\" not in ln: continue\n    tot+=1\n    g=re.search(r\"Example \\(reader \\x60(\\w+)\\x60, lang \\x60([\\w-]+)\\x60, anchor (\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d)\\): \\x60([^\\x60]+)\\x60 gives (.+?)\\. \\[#\\d+\\]\",ln)\n    if not g:\n        bad=1\n        print(\"example line does not parse:\",ln[:80])\n        continue\n    n+=1\n    o=out(g[1],g[4],g[2],datetime.strptime(g[3],\"%Y-%m-%d %H:%M\"))\n    if o!=g[5]:\n        bad=1\n        print(\"limit differs\",g[4],\"|\",g[5],\"|\",o)\nprint(\"known limits checked:\",n,\"of\",tot)\nsys.exit(bad)\n")' docs/languages/vi.md
see: docs/languages/index.md, docs/extraction.md
-->

This page records where each construction of the Vietnamese (`vi`) locale comes from, which ones rest on weaker evidence and which ones it refuses. numtag reads the numbers (`NUMTAG_LANGS` in `chronologia/extract/numlayer.py`), and `chronologia/extract/numlayer_vi.py` keeps the number words that a date phrase reads as words.

Vietnamese has no inflection at all, which removes most of the difficulty other locales spend their vocabulary files on and replaces it with a different one: several of the most useful temporal words collide exactly with other words. The collisions are not resolvable from the string alone. Most of this locale's refusals are those collisions.

`năm` is the noun "year" and, separately, the numeral five. One spelling, one tone. Vietnamese itself avoids the clash inside compounds by switching to `lăm`, which is the language's own admission that the bare word cannot be disambiguated. A bare `năm` is therefore never read as five. Right before a unit of time it counts that unit: `năm ngày trước` is five days ago.

The clock runs in both directions, and which way depends on the word rather than on the language. `rưỡi` counts forward from the hour already named, the English "half past" direction: `ba giờ rưỡi chiều` is 3:30 PM. `kém` names the hour being approached and subtracts from it: `ba giờ kém mười` is 02:50. Both are in daily use and neither can be made the locale's default.

## Try it

To read a phrase, call `extract_timespan` with the phrase, the locale code and an anchor datetime. It returns the span that the phrase names and the text that it left unread.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> span, rest = extract_timespan('ba giờ kém mười', "vi", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T02:50:00', '')

## What ships

**Weekdays are ordinal-numbered.** `thứ` means "rank", and the weekdays count from Sunday. Which is not counted but named, `chủ nhật`, "lord's day". Monday is therefore "rank two". CLDR spells the same construction two ways, the wide `Thứ Hai` and the abbreviated `Thứ 2`. Both are listed, because they are one construction in two spellings rather than a name and an abbreviation of it.

**Dates** start with the day noun `ngày` and the month noun `tháng`: `ngày 5 tháng 3`. `năm` introduces a Gregorian year.

**Relative offsets** work from either side, again as a property of the word. `trước` means both "before" and "ago" and trails the duration it counts back over: `ba ngày trước`. `cách đây` is the dedicated "ago" adverb and precedes the duration: `cách đây ba ngày`. Both orders are declared. `sau` is the mirror for the future. The same pair doubles as the last/next period markers postposed to a unit noun: `tuần trước` is last week, `tuần sau` next week.

**Day parts** come from CLDR's `vi` calendar data. Three of them shift an hour past midday (`chiều` (12:00-18:00), `tối` (18:00-21:00) and the noon point `trưa`) and one does not: `đêm` runs from 21:00 round to 04:00 and crosses midnight. It is not a flat twelve-hour shift. `một giờ đêm` is 01:00, not 13:00.

**Ordinals** are made by prefixing `thứ` to a numeral. Because the same word names a weekday when the numeral is a single word, the prefix is optional wherever the ordinal is already unambiguous: `thế kỷ 20` and `thế kỷ thứ 20` are the same twentieth century. After `thế kỷ`, a one-word numeral is an ordinal too: `thế kỷ thứ hai` is the second century, and `thứ hai` alone is Monday.

**The era** `trước Công Nguyên` ships with its usual abbreviation `tcn`.

**The minimal pair `hôm kia` / `ngày kia`** points in opposite directions. Both close on `kia`, and only the head noun says which way: `hôm` for the past family, `ngày` for the future. Matching on `kia` alone would put the answer four days wrong, so each is a whole surface in its own file.

## What refuses

A test pins every refusal.

**`cn`.** CLDR abbreviates `chủ nhật` as `CN`, and bare `cn` is also the era abbreviation for `Công Nguyên`. Admitting it would let an era marker resolve to a day of the week, so the abbreviation is withheld.

**Bare `mốt`.** It is the southern short form of `ngày mốt`, the day after tomorrow, and in a tens compound it is the numeral one: `hai mươi mốt` is twenty-one. Only the unambiguous `ngày mốt` ships.

**Bare `năm` as a five**, as above. Where no unit noun follows to be counted, the numeral reading is declined.

**The additive clock without `phút`.** `bốn giờ năm` is four-oh-five with the minute noun left off. But the same string also reads as four hours and five of anything. Its last word is the year/five collision besides. The additive minute is read only when `phút` closes it: `bốn giờ năm phút` is 04:05, while `bốn giờ năm` returns four o'clock with `năm` in the remainder.

**"Since" and "until".** `kể từ` and `cho đến` surfaced only as aggregate mentions with no worked example. Neither ships and the range they would open does not resolve.

**Ranges.** "From A to B" and "between A and B" have no attested marker in the sources consulted. A range never binds and at most one endpoint resolves.

**Recurrence.** `hàng` appears only as a bound compounding prefix in the sources consulted, with no evidence that it stands free. `hàng ngày`, `hàng tuần` and `hàng tháng` do not resolve.

**"This <unit>".** `tuần này` and `năm nay` are not read. A marker takes the unit on either side, so `này` in `việc này tuần trước` ("this matter, last week") would make the current week. The unit noun alone names no span.

**Amounts.** A spelled number counts only when the word beside it takes a number: a unit, a month or the year word. An amount of money keeps its words beside a date: `trả hai triệu ngày mai` is tomorrow, with `trả hai triệu` in the remainder, and `trả hai triệu tuần trước` is last week. 100,000 or more counts no days, weeks or months, and 1,000,000 or more no hours, minutes or seconds. Before a named period, 1,000 or more counts nothing: `trả năm nghìn ngày hôm qua` is yesterday and has no length. Tens straight after `nghìn` or `triệu` are a number of their own, because a zero in the hundreds is spoken `không trăm`: `trả hai triệu mười giờ sáng` is ten in the morning. Beside `trước` or `sau`, a number of 1,000 or more counts no weeks or months, and a number of 10,000 or more counts no days or hours: `một nghìn tuần trước` is last week. A digit after an amount counts the unit after it: `chuyển hai triệu ba giờ trước` is three hours ago. After the year word the digit is a unit digit: `năm hai nghìn ba` is 2003. The locale has no deep-time grammar, so `một triệu năm trước` returns nothing. `doanh thu năm tỷ năm trước` returns nothing too, because the same words can say "five billion years ago" and "five billion, last year".

## Open questions for a native speaker

1. What are the ordinary "since" and "until" constructions, with worked examples?
2. What marks a from-to range and a between range?
3. Does `hàng` stand free, or only as a bound prefix, and what is the ordinary way to say "every week"?
4. Does `này` or `tới` ever stand before the unit that it marks?
5. Is the additive clock ever written without `phút` in a way that could be read unambiguously?

## Checked examples

Each example below runs as a doctest with a fixed anchor, so the output does not depend on the machine. The first one shows which reader handles the numbers of this locale.

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> from chronologia.extract.numlayer import reads
    >>> reads("vi")
    True
    >>> span, rest = extract_timespan('ba giờ kém mười', "vi", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T02:50:00', '')
    >>> span, rest = extract_timespan('một giờ đêm', "vi", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T01:00:00', '')
    >>> span, rest = extract_timespan('bốn giờ năm phút', "vi", datetime(2017, 6, 27, 0, 5))
    >>> span.start_datetime.isoformat(), rest
    ('2017-06-27T04:05:00', '')
    >>> anchor = datetime(2017, 6, 27, 13, 4)
    >>> extract_timespan('hàng ngày', "vi", anchor) is None
    True
    >>> extract_timespan('hàng tuần', "vi", anchor) is None
    True
    >>> extract_timespan('hàng tháng', "vi", anchor) is None
    True

---
[← Ukrainian](uk.md) · [Home](../index.md) · [Welsh →](cy.md)
