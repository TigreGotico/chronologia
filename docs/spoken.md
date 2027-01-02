# Speaking dates, times, years and lengths of time

<!-- agent-hint
covers: how chronologia.spoken writes a date, a clock time, a year and a length of time as words, and which languages have writer data
source: chronologia/spoken.py, chronologia/locale/*/spoken.json
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/spoken.md
see: docs/spoken-in-a-sentence.md, docs/spoken-data.md, docs/languages/index.md
-->

This page answers: how do I turn a date, a time, a year or a length of time into the words a person says aloud?

The functions of `chronologia.spoken` are the reverse of `extract_timespan`. They take a language tag and numbers, and they return words only. The Spoken column of the [support table](languages/index.md#support-table) shows which languages have a writer. The page of each language shows its forms, under the heading "Saying dates and times as words". A language with no writer raises `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("pt-PT", day=5, month=6, year=2027))   # cinco de junho de dois mil e vinte e sete
print(spoken_time("pt-PT", 13, 30))                      # treze e trinta
print(spoken_year("pt-PT", 1999))                        # mil novecentos e noventa e nove

print(spoken_date("it-IT", day=1, month=5, year=2024))   # primo maggio duemilaventiquattro
print(spoken_time("it-IT", 13, 30))                      # tredici e trenta
print(spoken_year("it-IT", 2003))                        # duemilatré
```

By default, the words leave out what the sentence around them gives, such as the article of the hour in Spanish. Pass `standalone=True` when the words fill a slot with no word before them. Pass `at=True` when the words say when something happens. [Saying a date inside a sentence](spoken-in-a-sentence.md) gives the details.

```python
print(spoken_date("de-DE", day=4, month=3, year=2026, weekday=2, standalone=True))   # Mittwoch, vierter März zweitausendsechsundzwanzig
print(spoken_time("es", 7, 5, clock="12h", style="phrase", standalone=True))         # las siete y cinco
```

The number words come from `numtag.spell`. The month names, the joiner between day, month and year, and the day periods come from `chronologia/locale/<lang>/spoken.json`. A tag that carries a private-use part (`pt-PT-x-lisbon`) falls back to its base tag. A tag whose region is not in the `tags` list of the data reads as the language, as in RFC 4647 lookup: `es-GQ` reads as `es` and `pt-AO` reads as `pt`. A tag whose language has no data has no writer and raises `UnsupportedForm`.

## A date

`spoken_date` takes `day`, `month`, `year` and `weekday` as keyword arguments. Give any subset. `weekday` is 0 for Monday, as in `datetime.weekday()`.

```python
print(spoken_date("pt", day=5, month=6, year=2027, weekday=5))   # sábado cinco de junho de dois mil e vinte e sete
print(spoken_date("pt", day=1))                                  # primeiro
print(spoken_date("pt", month=3))                                # março
print(spoken_date("pt", weekday=0))                              # segunda-feira
```

A date that does not exist raises `ValueError`:

```python
try:
    spoken_date("pt", day=31, month=2, year=2000)
except ValueError as err:
    print(err)   # day 31 does not exist in month 2
```

## Yesterday, today and tomorrow

`spoken_date` takes `now`. A full date that is the day before `now`, the day of `now` or the day after `now` gives the day word alone. The word is the first one that the reader of the language has for that day. Every other date reads in full.

| Call, with `today = date(2026, 12, 15)` | Result |
| :--- | :--- |
| `spoken_date("en", day=16, month=12, year=2026, now=today)` | tomorrow |
| `spoken_date("pt-PT", day=15, month=12, year=2026, now=today)` | hoje |
| `spoken_date("en", day=20, month=12, year=2026, now=today)` | December twentieth twenty twenty-six |

## Lengths of time

`spoken_duration(tag, seconds)` says a length of time. It takes seconds or a `timedelta`. `speech=False` gives the clock form.

```python
from chronologia.spoken import spoken_duration

print(spoken_duration("en", 163))                  # two minutes forty-three seconds
print(spoken_duration("de", 90000))                # ein Tag eine Stunde
print(spoken_duration("kab", 7500))                # snat n sswayeɛ xemsa n ddqayeq
print(spoken_duration("oc", 7500))                 # doas oras cinc minutas
print(spoken_duration("an", 7500))                 # dos horas cinco minutos
print(spoken_duration("en", 163, speech=False))    # 2:43
print(spoken_duration("en", 90061, speech=False))  # 1d 1:01:01
```

The words give the size of the length only, so the sentence around them says its direction. The display form of a negative length starts with "-". A fraction of a second rounds half up. Polish, Russian and Ukrainian drop it. The parts join with a bare space ("two minutes forty-three seconds"), as the `nice_duration` of ovos-date-parser joins them. Arabic and Persian join them with "و". Kabyle puts `n` between the numeral and the noun: `yiwen n wass`, `tlata n wussan`.

A language with no duration data raises `UnsupportedForm`: CLDR 47 gives no full singular and plural nouns for Mirandese. A count with no sourced wording raises it too: an Arabic number of days above 100 that ends in 01 or 02, or whose number word ends in a dual (200, 2000), and a whole number of millions of days in Aragonese, Asturian, Galician and Occitan.

## A clock time

`spoken_time` takes the hour, the minute and options. The `style` option picks `digits` (the default), `units` or `phrase`. The `clock` option picks `24h` (the default) or `12h`. The `period` option adds the part of the day on the 12-hour clock. The `phrase` style needs the 12-hour clock.

```python
print(spoken_time("pt", 13, 30, style="units"))                          # treze horas e trinta minutos
print(spoken_time("pt", 13, 30, clock="12h", style="phrase"))            # uma e meia
print(spoken_time("pt", 13, 30, clock="12h", style="phrase", period=True))   # uma e meia da tarde
print(spoken_time("pt", 0, 0, clock="12h", period=True))                 # meia-noite
print(spoken_time("pt", 18, 45, clock="12h", style="phrase", period=True))   # sete menos um quarto da noite
print(spoken_time("pt-BR", 9, 0, clock="12h", style="phrase"))           # nove em ponto
```

A whole hour in the phrase style with no day period takes `em ponto`, in `pt-PT` and in `pt-BR`.

In `pt`, `it`, `en`, `es` and `eu`, a phrase that names the next hour takes the day period of that hour, not the period of the clock time.

An hour or a minute out of range raises `ValueError`.

`test/test_spoken_time_round_trip.py` gives each 12-hour clock time with its day period to `extract_timespan`, in the `digits` and `phrase` styles. The test compares the hour and the minute of the span start with the input. The clock times that do not read correctly are in `test/data/spoken_time_round_trip_misses.json`. The test fails when a clock time that is not in the file reads incorrectly. It also fails when a clock time in the file reads correctly. Remove that entry, so that the list only gets shorter.

In `en`, `da`, `es`, `nl` and `ca`, `extract_timespan` reads the `digits` form with a day period as one clock time: "three twenty in the afternoon" is 15:20, «tre tyve om eftermiddagen» is 15:20 and «om drie uur dertig 's nachts» is 03:30. An hour from 13 to 23 reads only when the day period holds it: "nineteen twenty in the evening" is 19:20. A minute number directly after an hour number never reads across punctuation, in every order: "he scored three, twenty pm" gives no clock time, and "at 3, 20 pm" reads only "at 3". A minute that has its unit word after a comma still reads in de and fr: "um 3 Uhr, 20 Minuten" and "à 3 heures, 20 minutes" are 03:20. The orders that read a day period after the minute are in `lead_orders` of `clock_time` in `lang.json`. Such an order also refuses punctuation anywhere between the hour and the minute, and reads only when the word before the hour (or before its article) is a clock lead, a preposition of time (`by`, `until`, `around`), a day word or the start of the clause. So "by three thirty in the afternoon" is 15:30, and "room three twenty in the afternoon" gives no clock time. An ordinal is no hour and no minute of this form: "the first twenty in the afternoon" gives no clock time. Two numbers with no day period and no `at` word ("three twenty") give no clock time. In `es` and `gl`, the `digits` form with no day period reads after the article of the hour, when that article starts the clause or follows a clock lead or the verb that states the hour: «las veintitrés treinta», «son las veintitrés treinta» and «as vinte e tres trinta» are 23:30. In `ca`, the minutes after «i» read in the same position, with or without the hour word and the minute word: «les vint-i-tres hores i quaranta-cinc» is 23:45 and «són les vint hores i cinc minuts» is 20:05. A minute under ten has its zero: «las tres cero cinco» is 03:05, and «las tres cinco» reads only «las tres». The number is the minutes only when the clause ends after it, or when a day word or a word of `clause_clock_follow.voc` (a preposition, a conjunction, an article) follows it. So «a las tres treinta en el bar» is 03:30, and «a las tres veinte estudiantes» reads only «a las tres». The same texts with no article give no clock time. A Catalan quarter takes the minutes after it, fewer than fifteen: «un quart de nou del vespre i cinc minuts» is 20:20. In `es`, `gl` and `ca`, a bare hour does not read when a minute count directly after it closes the clause, so a text of this form that no order reads gives no clock time: «vinieron las tres treinta» is not 03:00. The orders of `hour_word_orders` of `clock_time` in `lang.json` (`es` and `gl`) hold an hour with the clock word and no minutes. With only its article, such an hour is a clock time only when it is the whole text, alone or with its weekday: «las doce horas» is 12:00, «las veinte horas del lunes» is Monday at 20:00, and «las dos horas de clase» does not take «horas» as the clock word. In `ru`, `uk`, `bg` and `sr`, `hour_word_orders` also holds an hour with its preposition and its minutes: «в шесть тридцать», «о шостій тридцять», «в шест и петнадесет» and «u sedam i deset». The flag `minute_needs_zero` refuses a minute under ten that has no zero («в два три дня» is two or three days), an ordinal, a day in digits with its ending («в 9 20-го»), a percentage and a price as the minutes. Behind «и» / «i» it also refuses digits and each number from 11 to 23 that is no multiple of five: «в девет и единадесет» is two hours, and «в девет и десет» is 09:10. A minute that ends in 2, 3 or 4 needs an hour of `clause_counted_meridiem_hour.voc` before «дня», «вечера», «ночи» or «утра», and that word must end the clause: «в четыре двадцать два дня» is 16:22, and «в пять тридцать три дня в неделю» reads only the hour. The orders of `article_free_orders` (`fr`) leave the article behind the clock to the next date. A clock with no `at` word reads so only when it is the first word of its text or of its end of a range: «9h le 5 juin» is 5 June at 09:00, and in «un cours de 2h le 5 juin» the «2h» stays a length. A clock between two dates joins none when a number, a month or a weekday stands directly before it: «absent le 5 juin à 18h le 7 juin» gives two days. After a relative day («demain à 18h le 7 juin») it joins that day. `extract_duration` reads both as lengths of time.

## A year

`spoken_year` reads the years 1 to 9999:

```python
print(spoken_year("pt", 2000))   # dois mil
```

`era="bc"` adds the name of the era before Christ. The language decides which side of the year it stands on:

```python
print(spoken_year("pt", 44, era="bc"))   # quarenta e quatro antes de Cristo
print(spoken_year("eu", 44, era="bc"))   # Kristo aurretik berrogeita lau
```

The writer has no era name for Aragonese, Kabyle, Malay and Mirandese, and raises `UnsupportedForm`.

## Which languages write

`writes(tag)` answers `True` when the tag has a date, a time and a year writer. `UnsupportedForm` is a subclass of `ValueError`. Its message names the tag and the form that has no reading.

```python
from chronologia.spoken import writes, UnsupportedForm

print(writes("pt-BR"), writes("es-CO"), writes("ja"))   # True True False

try:
    spoken_time("ja", 13)
except UnsupportedForm as err:
    print(err)   # ja: no time reading for this language

try:
    spoken_year("pt", 2000, ordinal=True)
except UnsupportedForm as err:
    print(err)   # pt: no year reading for an ordinal year
```

`revision()` returns the version string of the writer data.

## The writer data

Each `chronologia/locale/<lang>/spoken.json` file holds the names, the day periods and the sources of one language. [The writer data](spoken-data.md) explains each key.

## Dutch

Dutch dates have no joiner between the day, the month and the year, and day 1 is `één`. Years from 1100 to 1999 read as two numbers without `honderd` (`negentien veertien`). A round hundred and a rest from 1 to 9 keep `honderd` (`negentienhonderd`, `negentienhonderddrie`). Other years read as one cardinal. The digits style names the hour with `uur`, also on a whole hour. The phrase style divides the hour in four, as in `dertien voor halfnegen`, and `halfnegen` names the next hour. The `units` style has no Dutch reading and raises `UnsupportedForm`. `nl-BE` reads as `nl-NL`.

```python
print(spoken_date("nl", day=25, month=12, year=2023, weekday=0))   # maandag vijfentwintig december tweeduizend drieëntwintig
print(spoken_year("nl", 1914))                                     # negentien veertien
print(spoken_year("nl", 1903))                                     # negentienhonderddrie
print(spoken_time("nl", 16, 50))                                   # zestien uur vijftig
print(spoken_time("nl", 9))                                        # negen uur
print(spoken_time("nl", 8, 17, clock="12h", style="phrase"))       # dertien voor halfnegen
print(spoken_time("nl", 8, 45, clock="12h", style="phrase"))       # kwart voor negen
print(spoken_time("nl", 14, 45, clock="12h", style="phrase", period=True))   # kwart voor drie 's middags
print(spoken_time("nl", 0, 0, clock="12h", period=True))           # middernacht
```

## German

German dates have no joiner between the day, the month and the year, and the day is an ordinal. Its ending depends on the case, so `spoken_date` takes `case` for German: `nominative` (the default, `der fünfte Mai`), `accusative` (`den fünften Mai`), `dative` (`am fünften Mai`) or `genitive`. The ending is the weak one that follows an article (`der fünfte Mai`). `declension="strong"` gives the ending with no article (`erster Mai`, `von zwölftem März`). The article and the preposition belong to the text around the date. The month and the weekday start with a capital letter, and `de-AT` says `Jänner`. `de-LI` reads as `de-CH` and `de-LU` as `de-DE`. `de-CH` and `de-LI` write `ss` for `ß` (`vierzehn Uhr dreissig`). Years from 1100 to 1999 read as hundreds. The hour 1 is `ein` before `Uhr` and `eins` in the phrase style. The phrase style names the next hour after `halb`, `Viertel vor` and `Viertel nach`, and says `fünf nach`, `zehn nach`, `Viertel nach`, `zehn vor halb`, `fünf vor halb`, `halb`, `fünf nach halb`, `zwanzig vor`, `Viertel vor`, `zehn vor` and `fünf vor` for the minutes 5 to 55 in steps of five. Every other minute reads the hour, `Uhr` and the minutes (`acht Uhr vier`). The regional forms `viertel neun` and `dreiviertel neun` are not written. The `units` style has no German reading and raises `UnsupportedForm`. A case for a time or a year raises `UnsupportedForm`.

```python
print(spoken_date("de", day=5, month=5, year=2026))                          # fünfte Mai zweitausendsechsundzwanzig
print(spoken_date("de", day=5, month=5, year=2026, case="dative"))           # fünften Mai zweitausendsechsundzwanzig
print(spoken_date("de", day=12, month=3, declension="strong"))               # zwölfter März
print(spoken_date("de-AT", day=3, month=1, year=2024, case="dative"))        # dritten Jänner zweitausendvierundzwanzig
print(spoken_year("de", 1989))                                               # neunzehnhundertneunundachtzig
print(spoken_time("de", 14, 30))                                             # vierzehn Uhr dreißig
print(spoken_time("de-CH", 14, 30))                                          # vierzehn Uhr dreissig
print(spoken_time("de", 1, 0))                                               # ein Uhr
print(spoken_time("de", 21, 5))                                              # einundzwanzig Uhr fünf
print(spoken_time("de", 8, 30, clock="12h", style="phrase"))                 # halb neun
print(spoken_time("de", 8, 45, clock="12h", style="phrase"))                 # Viertel vor neun
print(spoken_time("de", 8, 25, clock="12h", style="phrase"))                 # fünf vor halb neun
print(spoken_time("de", 8, 4, clock="12h", style="phrase"))                  # acht Uhr vier
print(spoken_time("de", 19, 30, clock="12h", style="phrase", period=True))   # halb acht abends
print(spoken_time("de", 0, 0, clock="12h", period=True))                     # Mitternacht
```

## Luxembourgish

A Luxembourgish date reads the masculine ordinal of the day, the month and the year, and the caller writes the article (`den éischten Abrëll`). The year counts hundreds up to 1999. The ending `-en` loses its `n` before most consonants, inside a date, a time and a length of time. The digits style reads the hour, `Auer` and the minutes. The phrase style reads each five minutes, with `op`, `vir` and `hallwer`, and `hallwer` names the next hour. The other minutes from 1 to 24 read `Minutten op`, and those from 41 to 59 read `Minutte vir`. The writer raises `UnsupportedForm` for the times that no source reads: the hour 0 and the minutes 1 and 2 in the digits style, the other minutes from 26 to 39 in the phrase style, a day period and the units style. It also refuses 1:03 to 1:12 in the digits style, because `eng Auer dräi` means about three o'clock.

```python
print(spoken_date("lb", day=4, month=3, year=1935))                          # véierte Mäerz nonzénghonnertfënnefandrësseg
print(spoken_date("lb", day=1, month=4))                                     # éischten Abrëll
print(spoken_time("lb", 20, 0))                                              # zwanzeg Auer
print(spoken_time("lb", 13, 30))                                             # dräizéng Auer drësseg
print(spoken_time("lb", 8, 15, clock="12h", style="phrase"))                 # Véierel op aacht
print(spoken_time("lb", 2, 30, clock="12h", style="phrase"))                 # hallwer dräi
print(spoken_time("lb", 3, 8, clock="12h", style="phrase"))                  # aacht Minutten op dräi
print(spoken_time("lb", 2, 52, clock="12h", style="phrase"))                 # aacht Minutte vir dräi
print(spoken_date("lb", day=7, month=4, weekday=1, standalone=True))         # Dënschdeg, de siwenten Abrëll
print(spoken_duration("lb", 3 * 3600 + 5 * 60))                              # dräi Stonne fënnef Minutten
```

## Bosnian

A Bosnian date reads the genitive ordinal of the day, the genitive month, and the genitive feminine ordinal of the year with `godine`. In a standalone date the day and the month are nominative (`Danas je peti maj`). Only the last word of a number is declined. The year alone is the nominative ordinal with no noun. The digits style reads the hour, `i` and the minutes, and a whole hour takes `sat`, `sata` or `sati`. The phrase style reads `pola` with the next hour at 30, and `do` with the next hour at 45. The minutes that end in 1 or 2, except 11 and 12, take the noun `minuta` or `minute`. The hour 0 reads `nula`. The writer raises `UnsupportedForm` for the units style, which no source reads.

```python
print(spoken_date("bs", day=5, month=5, year=1990))                          # petog maja hiljadu devetsto devedesete godine
print(spoken_date("bs", day=5, month=5, standalone=True))                    # peti maj
print(spoken_date("bs", month=5, at=True))                                   # u maju
print(spoken_year("bs", 2026))                                               # dvije hiljade dvadeset šesta
print(spoken_time("bs", 22, 0))                                              # dvadeset dva sata
print(spoken_time("bs", 14, 15))                                             # četrnaest i petnaest
print(spoken_time("bs", 9, 22))                                              # devet i dvadeset dvije minute
print(spoken_time("bs", 2, 30, clock="12h", style="phrase"))                 # pola tri
print(spoken_time("bs", 8, 45, clock="12h", style="phrase"))                 # petnaest do devet
print(spoken_time("bs", 20, 0, clock="12h", period=True))                    # osam sati navečer
```

---
[← Troubleshooting: why did I get None or a wrong date](troubleshooting.md) · [Home](index.md) · [Saying a date inside a sentence →](spoken-in-a-sentence.md)
