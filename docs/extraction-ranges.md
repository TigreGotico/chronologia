# Ranges and open-ended ranges

<!-- agent-hint
covers: how extract_timespan reads from-to ranges, until and since phrases, and the position of each marker
source: chronologia/extract/ranges.py, chronologia/extract/timespan.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-ranges.md
see: docs/extraction.md, docs/extraction-dates.md, docs/rulings.md
-->

This page answers: how does a phrase with two ends, or one end and the present, become one span?

```python
from datetime import datetime, timedelta
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon; the examples below reuse it
```

A range framed with "from A to B" or "between A and B" has two endpoints. It runs from the start of the left endpoint to the end of the right endpoint:

```python
from chronologia import extract_timespan
from datetime import datetime

span, _ = extract_timespan("from june 5th to june 12th", "en",
                           datetime(2017, 6, 27))
print(span.start_datetime.date(), "->", span.end_datetime.date())  # 2018-06-05 -> 2018-06-13
```

(June 5-12 is already past the June-27 anchor, so it rolls to the next year: the engine prefers the future for bare calendar dates.)

Both endpoints resolve in the **same** frame: the future preference is applied to the range as a whole, never to one endpoint alone. So a range that *straddles* the anchor keeps both edges in the current cycle. The left endpoint does not leap a year ahead of the right. Spoken on July 22, "from july 20 to july 25" is this year's July 20-25, not next year's.

A cross-year span like "from december 28 to january 3" simply rolls the *end* into the following year so it never inverts. Any endpoint that resolves to a date works. Bare dates, dates with years and holidays ("from christmas to new year's day") all compose, in dash form too ("july 20 - july 25").

**A day after two clocks dates both**. "from 2pm to 4pm tomorrow" is 14:00 to 16:01 tomorrow, and "from 14:00 to 16:00 on the 14th" starts and ends on the 14th. When the start clock is not before the end clock, a weekday or a date is the day of the start: "from 22:00 to 2:00 on the 14th" ends on the 15th. The day dates the right end only in four cases:

- The day is before the right clock: "from 14:00 until christmas at 16:00". When that clock is the midnight that ends the day, the range starts on the day too: "from 20:00 until christmas at 12 at night".
- The left end has a day or a word of its own: "from tonight at 8 to 4pm on the 14th" starts today.
- The left end has no clock of its own, as a word for the present moment.
- The day moves with the anchor, and the start clock is not before the end clock: "from 10pm to 6am tomorrow" starts today. A night word after the clocks makes it the day of the start: "from 10 to 2 at night tomorrow" starts tomorrow. A range that ends at midnight starts on that day too: "from 10 to 12 in the evening tomorrow".

**The "to" of a request can mark a verb**. "remind me at 8 to call mum tonight" is 20:00 and no range, where [the clock and "tonight" are the only times](extraction-clocks.md). Beside another day, clock or length the "to" keeps its range: "remind me at 9 to about 5 pm" ends at 17:01, and "remind me tomorrow to end of day friday" ends with Friday.

**A bare end hour is the first one after the start**. It stays on the day of the start where one half of that day fits: "from 9 to 5" ends at 17:01, and "from 10 pm to 11" ends at 23:01. Where none fits, the range ends the next day: "from 11 pm to 6" and "from 22:00 to 6" end at 06:01, and "from 11 pm to 12" ends at 00:01. This needs one sign of a clock on either side: a half or part of the day, an hour word or minutes. Two bare numbers can be a count ("the temperature fell from 22 to 2"), so "open from 22 to 2" does not end the next day. A weekday before or behind such a range is the day of the start.

**Two bare numbers can be a count or two days**. Before a noun of `marker_counted_noun.voc` they are a count: "from 10 to 12 people tomorrow" is tomorrow, and "from 10 to 12 people" reads nothing ([ruling 22](rulings.md)). There are two frames: a "to" word between the numbers, or "between" before them and "and" between them. Each number is bare. An article of the hours (it "tra le 9 e le 12 ragazzi", `clause_hour_lead.voc` for "dalle" and "alle"), an hour word or a clock preposition earlier in the clause keeps the clocks. "From" or "between" right before the first number cuts such a word off: "at the party tomorrow from 10 to 12 people" is tomorrow. English has no article that marks the hours, so "from 9 to 5 people work" has no clock. With nothing beside them they can be a count too, so say the day or the part of the day: Polish "jutro od 9 do 5" is tomorrow from 9:00 to 17:00, and "od 9 do 5" alone has no reading.

A range word with the masculine article joins days of the month, because the noun for "hour" is feminine: es "del 10 al 12", fr "du 10 au 12" and it "dal 10 al 12" have no clock, and with a month they are dates. `marker_day_range_to.voc` holds these words. `marker_day_range_from.voc` holds the words that open such a range, so behind a part of the day fr "la nuit du 24 à 23h" is no range from 24:00. Pt "para" joins two days as well, so "na noite de 24 para 25 às 23h" has no clock at 23:35 (24:00 less 25 minutes). Behind "de", "para" between two bare numbers that rise gives no clock. With another word between "para" and the number, "das dez para as onze" is 10:50. "Subiu de 10 para 11 em 2005" is 2005. "De 10 a 12" and "dalle 10 alle 12" stay clocks, and so does "de 9 al 5", because days rise.

**The start takes the half of the day of the end**. "from 6:30 to 8 pm" and "from 6:00 to 8:00 pm" start in the evening, as "from 6 to 8 pm" does. The start keeps its own half where the "pm" puts it after the end ("from 11:30 to 1 pm" starts at 11:30), and where it has a leading zero, a half or a part of the day of its own. So the opening hours "from 9:30 to 10 pm" are 21:30 to 22:00, and "from 9:30 am to 10 pm" starts in the morning. A range past midnight keeps the morning: "from 10:30 to 1:15 am" starts at 10:30. Words before the clock of the end keep the start too: "wake me up at 6:30 to run, dinner at 8 pm" starts at 06:30. So does an end with a day before its clock: "tomorrow from 6:30 to friday 8 pm" and "tomorrow from 6:30 to christmas eve at 8 pm" start tomorrow at 06:30.

**The end is the next time that its clock shows**. A start with a part of the day or an "am" says where the range is, so "friday evening 6:30 to 8:00" and "from 6:30 in the evening to 8:00" end at 20:00 of the same day, and "from 9 am to 5:30" ends at 17:30. Behind only a "pm", an end with minutes that can still come before midnight is on the next morning, as in "sleep from 9 pm to 10:00" ([#2513](https://github.com/TigreGotico/chronologia/issues/2513)). "friday night 11:30 to 6:00" ends on Saturday at 06:00.

An end that says its own half keeps it: "friday morning from 6:30 to 8 pm" ends at 20:00, and "friday evening from 7 to 9 am" ends on Saturday at 09:00. So does "18:30" or "08:00": "friday evening 7:00 to 09:00" ends on Saturday. Two hours with no sign of a clock and no "from" can be a count, so "friday evening 7 to 9" is the whole evening.

**A day before two clocks dates both**. "tomorrow from 2 to 4 in the afternoon" is 14:00 to 16:01 tomorrow, and "friday from 10pm to 2am" ends on Saturday. The day can stand before other words of the same clause: "in two days a meeting from 8:30 to 11". A longer period or a part of a day does not take the hours. A comma ends the clause, so in "closed on sunday, open from 9 to 5" the Sunday does not date the range. An end that names a day of its own keeps that day: "tomorrow from 9 to 5 on friday" is on Friday. The day can also follow a part of the day: "from 10 to 12 at night on friday". A part of a named day before the range says which half of the day the hours are in: "friday evening from 8 to 24:00" is 20:00 on Friday to midnight.

Two weekdays keep their own days when they carry a clock or a part of the day. The range ends on the second weekday, at the end of what its words name. A clock is one minute wide, so "10am" ends at 10:01:

```python
span, _ = extract_timespan("from monday 9am to friday 10am", "en",
                           datetime(2026, 12, 9, 10))
print(span.start_datetime, "->", span.end_datetime)  # 2026-12-14 09:00:00 -> 2026-12-18 10:01:00
```

**A week behind the second weekday holds both days**. "from friday evening to sunday evening next week" starts on the Friday of next week:

```python
span, _ = extract_timespan("from friday evening to sunday evening next week",
                           "en", datetime(2026, 6, 10, 9))
print(span.start_datetime, "->", span.end_datetime)  # 2026-06-19 18:00:00 -> 2026-06-21 21:00:00
```

A range over the weekend leaves the week in the remainder, because its start can be in the week of the end or in the one before: "from saturday evening to monday morning next week" ([#1453](https://github.com/TigreGotico/chronologia/issues/1453)). A month holds many such days, so "from friday evening to sunday evening in october" is October, with the weekdays and their times in the remainder.

**The end of the week is in the week of the start**. So are the weekend and the end of the month. Said on Wednesday 10 June 2026, Monday is in the next week:

```python
from datetime import datetime
from chronologia import extract_timespan

span, _ = extract_timespan("from monday to the end of the week", "en", datetime(2026, 6, 10, 9))
assert (span.start, span.end) == (datetime(2026, 6, 15), datetime(2026, 6, 22))
```

This holds only when the words are surely a range. A word for "from" stands directly in front of the start, the start is a weekday or a day counted from the anchor such as "tomorrow", and no unread word stands between the start and the end. "remind me on monday to finish the report by the end of the week" is the Monday. Some words for "from" have a second meaning. Where the word is also "of", as fr "de", the joint must be a word for "until": "de lundi jusqu'à la fin de la semaine" is a range, and "la réunion de lundi à la fin de la semaine" is the Monday. Where the word is also "since", as es "desde" and it "da", a weekday does not count: "da domani alla fine della settimana" is a range to the end of the week. It does not hold for a start that is written as a date with no year, such as "march 3". [Ruling 1](rulings.md) reads that date.

In a part of every day, `extract_recurrence` puts the hours in that part: "every evening from 7 to 9" is daily at 19:00, and "every night from 12 to 5" is daily at 00:00. Bare numbers are hours only when the sentence holds nothing but the range and the rule: "rate your mood every evening from 1 to 5" gives no rule. With "from" and a sign of a clock, the range reads beside other words: "yoga every evening from 7 pm to 9 pm", "from 7:00 to 9:00", es "de las 7 a las 9". So does "open every morning 7:00-9:00". The small hours need "am" or a leading zero: "every night from 1 to 5" gives no rule, and "every night from 1 am to 5 am" is daily at 01:00.

Beside a day, a part of the day and the range are one phrase for `extract_recurrence`: "every friday evening from 7 to 9" is weekly at 19:00. With no "from", the second clock must be a clock on its own: "every friday 6:30 to 8 pm" is weekly at 18:30, and "every monday 6:30 to 8 kids" keeps 06:30 and leaves "to 8 kids". "every day 8:30 to 9:15 dose" reads as a range to 09:15, too. In "every monday at 10 to 7 pm" the "to" counts minutes, and the clock is 18:50. "every weekday 10 to 7 am" is 06:50 in the same way, because a range would end on the next day. "every day 20 to 9 pm" is 20:40, because 20 is a 24-hour number and 9 pm is not, and "every friday 20 to 22:00" is a range. An alarm or a reminder rings once, so beside one of the words of `clause_ring_once.voc` a 5, a 10 or another number that divides by five counts minutes: "wake me up every weekday 5 to 7 am" is 06:55 and "remind me every day 10 to 5 pm" is 16:50, but "gym every weekday 5 to 7 am" is a range from 05:00. A bare number starts such a range only where no unread word or sign stands directly in front of it: "every friday 7 to 9 pm", "yoga every friday 7 to 9 pm" and "every friday yoga, 7 to 9 pm" are ranges. "every friday table 4 until 9 pm" is 21:00, and so is "every friday yoga 7 until 9 pm" ([#2558](https://github.com/TigreGotico/chronologia/issues/2558)). "every friday yoga 7 pm to 9 pm" has no bare number and is a range. Where the word for "to" is a word for "at" too, as in Spanish and French, the first clock must be more than a number and have no "at" in front: es "18:30 a las 20:00" is a range, "mesa para 4 a las 21:00" is 21:00, and "a las 8:00 a las 14:00" is two hours.

Give each weekday its own clock. "monday to friday from 9 to 5" gives the whole five days, and "from 9 to 5" stays in the remainder. The hours of each day belong to `extract_recurrence` ([#1425](https://github.com/TigreGotico/chronologia/issues/1425)). Without "from", "monday to friday 9 to 5" does not read as the hours of five days. The Danish "fra i morgen kl. 9 til fredag kl. 17" loses the Friday ([#1970](https://github.com/TigreGotico/chronologia/issues/1970)).

**The month may be named once for the pair**. These all read as 5-12 June: "del 5 al 12 de junio" (es), "du 5 au 12 juin" (fr), "dal 5 al 12 giugno" (it) and "с 5 по 12 июня" (ru). So does the English "June 5 to 12". The endpoint that carries only a bare day is read through the words of its partner, so the day is never dropped. This is one rule over the token stream.

The partner's slice is rebuilt with its numeral replaced. So the language's own glue ("de", "di") and word order come along without a per-locale spelling. Two bare numbers lend each other nothing. This is why "from 9 to 5" is still a working day and "quarter to five" is still a clock.

**The "until" word of a language closes a range and also opens one**. English "until" is the open marker ("until friday"). It is also a `to` connector ("from june 5 until june 12"). Every language's `marker_until` surface does the same job. So Persian "از ۵ ژوئن تا ۱۲ ژوئن", Indonesian "5 Juni sampai 12 Juni" and Malay "12 Jun hingga 20 Jun" are closed ranges.

They are not open ranges that run to the anchor. The named limit is included. This matches the open-range convention below. Three sources state it for those languages. They are Ожегов s.v. «по» II.1 ("Отпуск по воскресенье"), KBBI s.v. *sampai* sense 6 ("perjanjian itu berlaku sampai tahun depan") and Kamus Dewan s.v. *hingga*.

**Open-ended ranges** name a single endpoint and pin the other edge to the anchor. The named endpoint keeps the closed-range convention. The *until* endpoint contributes its end, and the span includes it in full, like the right endpoint of "from A to B". The *since* endpoint contributes its start:

```python
extract_timespan("until friday", "en", datetime(2017, 6, 27, 13, 4))[0]
# [2017-06-27 13:04, 2017-07-01)  -- the anchor through the whole of Friday
extract_timespan("since 2010", "en", datetime(2017, 6, 27, 13, 4))[0]
# [2010-01-01, 2017-06-27 13:04)  -- start of 2010 up to the anchor
```

The `until`/`through` (open start) and `since` (open end) surfaces are per-language range markers. "bis freitag" / "seit 2010" (de), "jusqu'à vendredi" / "depuis 2010" (fr), "até sexta-feira" / "desde 2010" (pt) and "hasta viernes" / "desde 2010" (es) behave the same way.

### Marker positionality

*Where* a marker sits relative to its date is a per-language fact. `lang.json` declares it as `positions`. This is a role → position map over the open-range and recurrence-bound markers `until`, `since` and `for`. Three positions are recognised. The default, when a role is undeclared, is `pre`:

- **`pre`**: the marker **leads** its date ("until friday", German "bis freitag", French "jusqu'à vendredi"). The English/Romance default.
- **`post`**: the marker is a **postposed bound word trailing** its date, the native order for many agglutinative languages: Finnish "perjantai asti" / "2020 saakka", Turkish "cumaya kadar", Basque "ostirala arte", Azerbaijani "2020 qədər", Hungarian "2010 óta" (since). The engine scans for the marker after the resolved endpoint.
- **`affix`**: the marker is a **bound suffix fused onto the date's final surface token**, with no space or separator. Hungarian's until case suffix `-ig` is the canonical case: "péntekig" = "péntek" (Friday) + "ig", "hétfőig", "2026-ig". The engine splits a known affix off the last token and re-resolves the stripped host. It accepts the split **only when the host without the affix parses as a date**. So a common word ending in the same letters ("nadrágig" = "trousers-until") never misfires. A bare affix with no host is never a range.

The `positions` fact drives which readings the engine attempts. A language declares `until: affix` or `since: post` alongside the ordinary `marker_until` / `marker_since` vocabulary that lists the surface. The postposed open-range markers (Finnish `asti`/`saakka`, Turkish `kadar`, Basque `arte`, Azerbaijani `qədər`) and the Hungarian `-ig` affix and `óta` postposition resolve natively.

Basque `arte` is genuinely ambiguous: it means both "until" and "art". So it only reads as the range marker when the head parses as a date endpoint. A bare "arte" is never a range. Turkish/Azerbaijani add a dative suffix to the date noun in careful speech, which is a downstream morphology concern. The engine reads the bare head.

---
[← Clocks, parts of the day and time zones](extraction-clocks.md) · [Home](index.md) · [Durations, several mentions and character offsets →](extraction-durations.md)
