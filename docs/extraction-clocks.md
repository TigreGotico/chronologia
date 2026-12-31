# Clocks, parts of the day and time zones

<!-- agent-hint
covers: how extract_timespan reads a lone hour, a clock with a part of the day, a part of the day alone and a clock with a zone
source: chronologia/extract/resolver.py, chronologia/extract/timespan.py, chronologia/dayparts.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/extraction-clocks.md
see: docs/extraction.md, docs/rulings.md, docs/timezones.md
-->

This page answers: how does a phrase with an hour in it become a span, and which half of the day does a bare hour mean?

```python
from datetime import datetime, timedelta
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon; the examples below reuse it
```

## A lone spoken hour

An hour from 1 to 12 takes the next of its two twelve-hour readings at or after the anchor. This holds when the hour has no am/pm word and no part of the day. "at 8" said at 13:04 is 20:00 the same day, not 08:00 tomorrow. A digit clock `h:mm` with an hour from 1 to 11 and no leading zero reads the same way. Speech recognition writes a spoken "eight thirty" as "8:30": "at 8:30" is 20:30.

"Today" names no part of the day, so "at 3:30 today" said at 15:00 is 15:30. An hour keeps its written value when a day word or a part of the day goes with it. It also keeps its value with a meridiem or a leading zero ("08:30"). The hour 12, the letter "h" and an hour from 13 to 23 keep it too. A morning or evening word that the language lists for a half of the day decides the half when it stands beside the clock. This holds also when the reader does not join the word to the clock:

Dutch "om 8:00 's ochtends" is 08:00 and "om 8:00 's avonds" is 20:00. Only a clock word ("uur"), the word that opens the clock ("om") or an article may stand between them. So Spanish "a las 6:30 que no quiero llegar tarde" ("late") said at 23:00 is 06:30. Spanish, Portuguese and Galician "tarde" is also the adverb "late", so before the clock and after another word of its clause it decides nothing: "llego tarde a las 6:30" is 06:30, while "tarde a las 4:30" is 16:30.

A part of the day after a digit clock joins the clock as it joins a spoken hour: Spanish "a las 6:30 de la tarde" said at 13:04 is 18:30. "a las 6:30 de la mañana" is 06:30 the next day. This holds for `extract_timespan`, `extract_timespans` and the top `extract_candidates` reading, in every language whose vocabulary has meridiem words (`clock_meridiem_*.voc`). The locales `bn`, `eo`, `ja`, `ka`, `lv`, `mwl`, `sw`, `ta`, `th` and `zh` ship none. A recurrence pin names an hour of the day, so `extract_recurrence("daily at 7")` stays `BYHOUR=7`.

A part of the day further on in the clause joins the clock too: "see you at 8 in the cinema tonight" is 20:00 today, and "we meet at 9 in the pub on friday evening" is 21:00 on Friday. The clock needs its own mark, such as "at" or "o'clock", and no am/pm word, and the part of the day must hold the hour. One phrase of place or company may stand between the two, and nothing else: a word of `clause_place_lead.voc` ("in", "at", "with"), at most one article or possessive of `clause_determiner.voc`, and one word. The part of the day stands directly behind that word and closes the clause. A pronoun or a name with 's is a whole phrase, so "at 9 with her except tonight" and "at 9 at anna's place tonight" stay 09:00. The part of the day has no "of" of its own: Spanish "a las 9 en vez de la noche" stays 09:00. In every other case the clock keeps its hour: "at 9 with anna about tonight", "at 8 at the park hotel in york tonight" and "at 8 in the park tonight please" are the next 09:00 and 08:00. The shape does not see what the word means, so "the bill is at 8 in total tonight" is 20:00.

A part of the day and its clock are on the day that opens the text, when they close its clause: "tomorrow we meet in the evening at 8" and "tomorrow we have in the evening a meeting at 8" are 20:00 tomorrow, in both `extract_timespan` and `extract_timespans`. The day opens the text with its own "on" and article (`marker_date_lead.voc`, `marker_article.voc`), and it is not over. A day with other words in front does not take the evening: "until friday we eat in the evening at 8", "the exam is on friday call me in the evening at 8" and "we meet tomorrow at the cinema in the evening at 8" are today. "tonight" and "this evening" stay today. A word that opens a clause keeps the day out too, but Danish "om" directly before a part of the day is "in" and not "if": "i morgen spiser vi om aftenen klokken 8" is 20:00 tomorrow. A small hour of the night is on the day after the named day: "tomorrow we meet at night at 2" is 02:00 on the day after tomorrow, as in "tomorrow at night at 2". A place behind the clock keeps the day out, unless `clause_clock_tail.voc` lists the word that opens it ([#2554](https://github.com/TigreGotico/chronologia/issues/2554)). Two clauses with no comma read as one: "tomorrow i am off call me in the evening at 8" is tomorrow ([#2571](https://github.com/TigreGotico/chronologia/issues/2571)).

In Turkish and Hungarian the word for "except" or "instead of" stands behind the evening. It takes the evening off the clock: "saat 9'da bu akşam" is 21:00, and "saat 9'da bu akşam hariç" is 09:00. The words are in `clause_postposition.voc`. In the locales with the convention `evening_apart` (`ko`, `bn`, `az`, `eu`, `hi`, `mwr`) an evening behind a clock never joins it ([#2464](https://github.com/TigreGotico/chronologia/issues/2464)).

`extract_timespans` gives such a clock and its evening as one mention: "at 8 in the cinema tonight and at 10 in the bar tomorrow night" is 20:00 today and 22:00 tomorrow. With a comma, "tonight, at 10 in the bar" takes the second clock, and the first one keeps its hour.

A phrase of `clause_place_phrase.voc` may stand there too: Croatian "vidimo se u 8 na trgu navečer" and Bulgarian "запази маса в 8 за двама тази вечер" are 20:00.

In English the verb of a request may stand there too: "remind me at 8 to call mum tonight" is 20:00. The hour is a number from 1 to 11, or a written clock in that half of the day. "to" stands right behind it, and "tonight" or "this evening" closes the clause. The sentence has no other day, clock or length. "for", "about" and "of" keep the hour: "remind me at 8 to buy wine for tonight" is 08:00. "except", "but not" and the other words of `marker_exclusion.voc` do so too, directly in front of the evening: "remind me at 8 to take the pill except tonight" is 08:00. "unless it is tonight" does not ([#2484](https://github.com/TigreGotico/chronologia/issues/2484)). Noon and midnight never join.

A request does not tell the evening of the reminder from the evening of the thing. "remind me at 10 to cancel the dinner tonight" and "remind me at 9 to buy tickets to the game tonight" are 22:00 and 21:00 ([#2391](https://github.com/TigreGotico/chronologia/issues/2391)). Requests in other languages, and places with a case ending, keep the hour as said ([#2414](https://github.com/TigreGotico/chronologia/issues/2414)).

The word for "from" joins a day or a part of the day to the clock behind it: Dutch "vanavond vanaf 20 uur" is 20:00 today, and German "freitag ab 20 uhr" is 20:00 on Friday. The last day of a range, a span of more than one day, and a part of the day that does not hold the hour stay apart from it: "von montag bis freitag ab 9 uhr" is Monday to the end of Friday, and "ab 9 uhr" is in the remainder. "today" joins only an hour that can be in one half of the day: "heute ab 20 uhr" is 20:00, and "heute ab 9 uhr" is the day, because the text does not say whether an hour that has passed is meant ([#2229](https://github.com/TigreGotico/chronologia/issues/2229)). "heute ab 12:30" is 12:30, but "heute ab 12 uhr" is the day. The hour must be a clock with no help from that word, so English "tonight from 8" keeps the whole night ([#2402](https://github.com/TigreGotico/chronologia/issues/2402)).

A word for "around" joins them too, where the locale lists it in `marker_hour_approx.voc`: Dutch "morgen rond 10 uur", German "morgen gegen 10 uhr", Croatian "sutra oko 10 sati", Czech "zítra kolem 10 hodin", Bulgarian "утре около 10 часа" and French "demain aux alentours de 10 heures" are 10:00 tomorrow. The word then reads as the word for "at": "von montag bis freitag gegen 9 uhr" ends on Friday at 09:01, as "um 9 uhr" does. "heute nacht gegen 11 uhr" is 23:00, as "um 11 uhr" is. A count behind it is no clock: "morgen gegen 20 personen" is the whole day. A length written with the hour word reads as a clock: "morgen rond 3 uur rijden" (three hours of driving) is 03:00, as "morgen 3 uur rijden" is.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)   # a Tuesday afternoon

assert extract_timespan("at 8", "en", anchor).span.start.datetime() == datetime(2017, 6, 27, 20, 0)
assert extract_timespan("tomorrow at 8", "en", anchor).span.start.datetime() == datetime(2017, 6, 28, 8, 0)
assert extract_timespan("at 8 am", "en", anchor).span.start.datetime() == datetime(2017, 6, 28, 8, 0)
assert extract_timespan("at 8:30", "en", anchor).span.start.datetime() == datetime(2017, 6, 27, 20, 30)
assert extract_timespan("at 08:30", "en", anchor).span.start.datetime() == datetime(2017, 6, 28, 8, 30)
```

## A noon word, and twelve in the morning

Spanish "del mediodía" and Catalan "del migdia" after a clock give the hour that is nearest noon. "la una del mediodía" is 13:00 and "las once del mediodía" is 11:00. Spanish "doce de la mañana" is noon, as the Diccionario panhispánico de dudas writes it.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2026, 6, 1)

assert extract_timespan("la una del mediodía", "es", anchor).span.start.datetime() == datetime(2026, 6, 1, 13, 0)
assert extract_timespan("las doce de la mañana", "es", anchor).span.start.datetime() == datetime(2026, 6, 1, 12, 0)
assert extract_timespan("a les una i deu del migdia", "ca", anchor).span.start.datetime() == datetime(2026, 6, 1, 13, 10)
assert extract_timespan("a las tres cero cinco de la tarde", "es", anchor).span.start.datetime() == datetime(2026, 6, 1, 15, 5)
```

### Time-of-day dayparts ("this morning", "yesterday morning", "tonight")

A **daypart** names a conventional band *within* a day, morning, afternoon, evening, night, and `daypart_ref` resolves one against the anchor. The bands are the Unicode CLDR 47 day-period rules (locale `en`), the same source [`chronologia.dayparts`](../chronologia/dayparts.py) cites:

| daypart | band |
|---------|------|
| morning | `[06:00, 12:00)` |
| afternoon | `[12:00, 18:00)` |
| evening | `[18:00, 21:00)` |
| night | `[21:00, 06:00)`, crosses midnight into the next day |

A daypart is a cultural boundary, not a clock reading the speaker gave, so its span is tagged `reconstructed` (never `exact` the way "at 6am" is). It does not claim a precision nobody stated.

Two ways a daypart resolves:

- **Deictic on its own**. "this morning" is today's morning band. "Tonight" is today's night band (running into tomorrow's small hours). "Last night" is the night that just ended, yesterday's night band, `[yesterday 21:00, today 06:00)`. A bare "morning" defaults to today.
- **Only with no clock**. Croatian and Serbian `večeras` and Bulgarian `довечера` (this evening) are read where they are the only time in the text. Beside a number, a clock, a unit of time or another day they stay in the remainder, and `u 8 igra Hajduk večeras` is the next eight o'clock. A range word in front blocks them too, also where it is no range: `idemo do bake večeras` is unread, and `Večeras idemo do bake` reads.
- **Bound to a named day**. "yesterday morning" is the morning band of *yesterday*. "Tomorrow night" is tomorrow's night band. The composition pass folds a lone daypart onto a lone date construction as it folds a lone clock. It narrows the whole day that the date names down to the band. It does not leave the daypart word stranded in the remainder.

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2024, 3, 6, 12, 0)                 # Wednesday noon
span, _ = extract_timespan("yesterday morning", "en", anchor)
print(span.start_datetime, "->", span.end_datetime)  # 2024-03-05 06:00:00 -> 2024-03-05 12:00:00
print(span.basis)                                    # reconstructed
```

A program that needs one instant and not a stretch, such as an alarm or a forecast, passes the span to `moment`. A part of the day gives its middle, as rulings [10 and 10a](rulings.md) say, and every other span gives its start:

```python
from chronologia import moment

anchor = datetime(2026, 3, 11, 10, 0)                # a Wednesday
span, _ = extract_timespan("tomorrow morning", "en", anchor)
print(moment(span, anchor))                          # 2026-03-12 09:00:00
```

| phrase | said at | `moment` | why |
|---|---|---|---|
| "tomorrow morning" | 10:00 | 12 March 09:00 | the middle of 06:00 to 12:00 |
| "tonight" | 10:00 | 11 March 22:30 | 21:00 to 06:00, cut at midnight |
| "tonight" | 23:00 | 11 March 23:00 | the middle has passed, so the anchor |
| "tomorrow at 5 pm" | 10:00 | 12 March 17:00 | a clock time is its start |
| fr "demain matin" | 10:00 | 12 March 08:00 | the French band is 04:00 to 12:00 |

"tonight" gives the anchor only in the part before midnight. A band that is over stays in the past: "this morning" said at 22:00 is 09:00 of that day. "until friday" gives the anchor, because its span starts there. Take the mention "friday" from `extract_timespans` for the day that it names.

`moment` knows a part of the day by its basis, `reconstructed`, and a width under one day. A clock time with a length is `exact`, so "tomorrow at 6 pm for 3 hours" gives 18:00. `extract_event` reads "tomorrow morning for two hours" as a clock-like span that starts at 06:00, and `moment` gives 06:00 for it.

The answer has no zone. `moment(...).replace(tzinfo=anchor.tzinfo)` adds the zone of the anchor. In the hour that a clock change repeats, this names the first of the two instants.

`noon` and `midnight` remain clock *landmarks* (minute-wide, `exact`), not dayparts. And `at dawn` / `at dusk` are deliberately **not** dayparts: they are astronomical solar events, location-dependent. So the engine does not fake them with a nominal civil-twilight hour, the [solar machinery](../chronologia/solar.py) places them once a location is supplied.

A lone hour before "mediodía", "migdia", "aquest" or "di notte" is a clock only behind an article or a clock word, or when it opens its clause. So "el menú 3 del mediodía" and "hem venut 20 aquest matí" read no clock. A masculine article is no clock article, so "el 3 del mediodía" reads no clock. A range end that borrows its part of the day from the other end is not held to these rules.

In Asturian, an hour and its minutes joined by "y" are a clock when they are the whole clause, or with a clock word ("a les 13 y 30") or a part of the day. So "13 y 30 euros" reads no clock. The words "el", "los", "del", "al" and "de" lead no hour and minutes.

In Aragonese, an hour and its minutes need a lead ("a las tres e diez") or a part of the day. So "13 e 30 euros" reads no clock.

In Italian, "notte" is a clock word after "di" or "della", or with an at-word. "Alle 6 di notte" and "alle 7 di notte" are in the morning, and "alle 10 di notte" is 22:00.

## Timezone-qualified clock times

A clock time trailed by `UTC` or `GMT` (optionally with a fixed signed offset) resolves to an **aware** span. Its `tzinfo` carries the offset. So the same wall time in two zones is two different instants. A city with a time cue ("New York time", "hora de Londres", "Londoner Zeit", Croatian "po londonskom vremenu", Czech "londýnského času") resolves to the IANA zone of the city. The offset is the one on the target date, so DST applies. Each language lists its cities and cue patterns in `chronologia/locale/<lang>/zone_cities.json`. A city word with no time cue ("3pm Berlin", "I flew to New York at 3 pm") does not change the zone: the word stays in the remainder and the time stays naive.

The day roll compares wall times on the anchor clock, because `extract_timespan` drops the tzinfo of the anchor.

```python
anchor = datetime(2017, 6, 27, 13, 4)

span, _ = extract_timespan("3pm UTC", "en", anchor)
assert span.start.utcoffset() == timedelta(0)

span, _ = extract_timespan("3pm UTC+2", "en", anchor)
assert span.start.utcoffset() == timedelta(hours=2)

span, _ = extract_timespan("noon UTC-5", "en", anchor)
assert span.start.utcoffset() == timedelta(hours=-5)

# a city time takes the DST offset of its zone on that date
span, _ = extract_timespan("3pm New York time", "en", anchor)
assert span.start.utcoffset() == timedelta(hours=-4)    # June: EDT

# a bare clock with no zone stays naive
assert extract_timespan("3pm", "en", anchor)[0].start.tzinfo is None
```

---
[← Holidays by name](extraction-holidays.md) · [Home](index.md) · [Ranges and open-ended ranges →](extraction-ranges.md)
