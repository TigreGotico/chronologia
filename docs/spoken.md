# Speaking dates, times, years and lengths of time

<!-- agent-hint
covers: how chronologia.spoken writes a date, a clock time, a year and a length of time as words, and which languages have writer data
source: chronologia/spoken.py, chronologia/locale/pt/spoken.json, chronologia/locale/it/spoken.json, chronologia/locale/nl/spoken.json, chronologia/locale/es/spoken.json, chronologia/locale/fr/spoken.json, chronologia/locale/de/spoken.json, chronologia/locale/da/spoken.json, chronologia/locale/ca/spoken.json, chronologia/locale/gl/spoken.json, chronologia/locale/sv/spoken.json, chronologia/locale/nb/spoken.json, chronologia/locale/nn/spoken.json, chronologia/locale/oc/spoken.json, chronologia/locale/ast/spoken.json, chronologia/locale/an/spoken.json, chronologia/locale/ro/spoken.json, chronologia/locale/id/spoken.json, chronologia/locale/ms/spoken.json, chronologia/locale/ru/spoken.json, chronologia/locale/pl/spoken.json, chronologia/locale/cs/spoken.json, chronologia/locale/ar/spoken.json, chronologia/locale/kab/spoken.json, chronologia/locale/tr/spoken.json, chronologia/locale/eu/spoken.json, chronologia/locale/uk/spoken.json, chronologia/locale/fi/spoken.json, chronologia/locale/et/spoken.json, chronologia/locale/hu/spoken.json, chronologia/locale/el/spoken.json, chronologia/locale/mwl/spoken.json, chronologia/locale/bg/spoken.json, chronologia/locale/hr/spoken.json, chronologia/locale/sk/spoken.json, chronologia/locale/sl/spoken.json, chronologia/locale/fa/spoken.json, chronologia/locale/he/spoken.json, chronologia/locale/az/spoken.json, chronologia/locale/fy/spoken.json
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/spoken.md
see: docs/extraction.md, docs/languages/pt.md
-->

This page answers: how do I turn a date, a time, a year or a length of time into the words a person says aloud?

The functions of `chronologia.spoken` are the reverse of `extract_timespan`. They take a language tag and numbers, and they return words only. Portuguese, Italian, Dutch, Spanish, French, German, Danish, Catalan, Galician, Swedish, Norwegian Bokmål, Norwegian Nynorsk, English, Aragonese, Asturian, Occitan, Romanian, Indonesian, Malay, Russian, Polish, Czech, Arabic, Kabyle, Turkish, Basque, Ukrainian, Finnish, Estonian, Hungarian, Greek, Bulgarian, Croatian, Bosnian, Slovak, Slovenian, Persian, Hebrew, Azerbaijani, West Frisian, Luxembourgish and Mirandese have writer data. Mirandese has no writer for the 24-hour clock (see [Mirandese](#mirandese)). Every other language raises `UnsupportedForm`.

```python
from chronologia.spoken import spoken_date, spoken_time, spoken_year

print(spoken_date("pt-PT", day=5, month=6, year=2027))   # cinco de junho de dois mil e vinte e sete
print(spoken_time("pt-PT", 13, 30))                      # treze e trinta
print(spoken_year("pt-PT", 1999))                        # mil novecentos e noventa e nove

print(spoken_date("it-IT", day=1, month=5, year=2024))   # primo maggio duemilaventiquattro
print(spoken_time("it-IT", 13, 30))                      # tredici e trenta
print(spoken_year("it-IT", 2003))                        # duemilatré
```

By default, the words leave out what the sentence around them gives, such as the article of the hour in Spanish. Pass `standalone=True` when the words fill a slot with no word before them. Pass `at=True` when the words say when something happens. [The form that stands alone](#the-form-that-stands-alone) and [the form that says when](#the-form-that-says-when) give the details.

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

## Italian

Italian dates have no joiner between the day, the month and the year, and day 1 is `primo`. The article and the preposition belong to the text around the date. A whole hour has no noun, and the hour 1 is `una`. `it-SM` and `it-VA` read as `it-IT`. A phrase that names the next hour takes the period of that hour: `sei meno un quarto di sera` at 17:45. The `units` style has no Italian reading and raises `UnsupportedForm`.

```python
print(spoken_date("it", day=12, month=3, year=2024, weekday=1))   # martedì dodici marzo duemilaventiquattro
print(spoken_date("it", day=31, month=3))                         # trentuno marzo
print(spoken_time("it", 21))                                      # ventuno
print(spoken_time("it", 1, 30))                                   # una e trenta
print(spoken_time("it", 12, 0, clock="12h", period=True))         # mezzogiorno
print(spoken_time("it", 14, 45, clock="12h", style="phrase"))     # tre meno un quarto
print(spoken_time("it", 14, 30, clock="12h", style="phrase", period=True))   # due e mezza del pomeriggio
```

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

## Spanish

Spanish dates join the fields with `de`. Day 1 is `uno` for `es` and `es-ES`, and `primero` for `es-419` and for the Spanish of each country of the Americas: `es-AR`, `es-BO`, `es-CL`, `es-CO`, `es-CR`, `es-CU`, `es-DO`, `es-EC`, `es-SV`, `es-GT`, `es-HN`, `es-MX`, `es-NI`, `es-PA`, `es-PY`, `es-PE`, `es-PR`, `es-UY`, `es-VE` and `es-US`, and also `es-005`, `es-013`, `es-029`, `es-BZ` and `es-BR`. The regions `es-019`, `es-003` and `es-021` include the United States and Canada, so they read as `es`. These tags read the clock as `es`, except `es-MX`, `es-CO` and `es-US`. The article before a time (`las`, `la`) belongs to the text around it, and the writer gives the words after it. A whole hour on the 24-hour clock keeps `horas`, except the hour 1, which is `una`. The phrase style says `menos` for the minutes 35, 40, 45, 50 and 55, and `es-MX` and `es-CO` say `para` and keep the article of the next hour. The `units` style has no Spanish reading and raises `UnsupportedForm`. With a day period, the hour 12, from 12:00 to 12:59, takes `del mediodía`, and `de la tarde` starts at 13:00. A phrase that names the next hour takes the period of that hour: `una menos cuarto de la tarde` at 12:45, `seis menos cuarto de la mañana` at 5:45. `es-US` reads as `es-MX`. Any other tag, such as `es-GQ` or `es-PH`, reads as `es`.

```python
print(spoken_date("es", day=3, month=5, year=2020))                  # tres de mayo de dos mil veinte
print(spoken_date("es-ES", day=1, month=5, year=2024))               # uno de mayo de dos mil veinticuatro
print(spoken_date("es-MX", day=1, month=5, year=2024))               # primero de mayo de dos mil veinticuatro
print(spoken_time("es", 14, 30))                                     # catorce treinta
print(spoken_time("es", 19))                                         # diecinueve horas
print(spoken_time("es", 1))                                          # una
print(spoken_time("es", 14, 40, clock="12h", style="phrase"))        # tres menos veinte
print(spoken_time("es-CO", 14, 40, clock="12h", style="phrase"))     # veinte para las tres
print(spoken_time("es", 16, 30, clock="12h", style="phrase", period=True))   # cuatro y media de la tarde
print(spoken_time("es", 0, 0, clock="12h", period=True))             # doce de la noche
print(spoken_time("es", 12, 0, clock="12h", period=True))            # doce del mediodía
print(spoken_time("es", 12, 15, clock="12h", style="phrase", period=True))   # doce y cuarto del mediodía
print(spoken_time("es", 13, 0, clock="12h", style="phrase", period=True))    # una de la tarde
print(spoken_time("es", 12, 45, clock="12h", style="phrase", period=True))   # una menos cuarto de la tarde
```

## French

French dates have no joiner between the day, the month and the year, and day 1 is `premier`. The article (`le`) belongs to the text around the date. The hour takes the feminine and its noun, `une heure` and `deux heures`, and the minutes take the feminine too, `une heure une`. The words `midi` and `minuit` name the hours 12 and 0, also with minutes, and no day period follows them. A year keeps `cent` and `quatre-vingt` without an `s`, as in `l’an mille neuf cent`. The phrase style says `moins` for the minutes 35, 40, 45, 50 and 55, `et demi` after `midi` and `minuit`, and reads the hour and the minutes for every other minute (`huit heures sept`, `huit heures trente et une`). `fr-BE` and `fr-CH` read `septante` and `nonante`, and `fr-CH` reads `huitante`. `fr-LU` reads as `fr-FR`, with `soixante-dix`. `fr-TN` and `fr-DZ` read as `fr`. The `units` style has no French reading and raises `UnsupportedForm`.

```python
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

## Danish

Danish dates have no joiner, and the day is an ordinal for every day: `første maj`, `enogtyvende maj`. The article `den` belongs to the text around the date, except after the weekday of a standalone date (`onsdag den fjerde marts`). The year 1100 to 1999 reads as hundreds with `og` before the rest (`nitten hundrede og fjorten`), and every other year is one cardinal (`to tusind og seksogtyve`). The 1 of a year is the neuter `et` (`to tusind og et`). The phrase style names the next hour after `halv`, `kvart i` and `fem i halv`. It says `fem over`, `kvart over`, `tyve over`, `fem i halv`, `halv`, `fem over halv`, `tyve i`, `kvart i` and `fem i` for the minutes 5, 15, 20, 25, 30, 35, 40, 45 and 55. Every other minute reads the hour and the minutes (`otte tolv`, `otte nul fire`). The hour 1 is `et`. The word `klokken` belongs to the text around the time. The day periods are `om natten`, `om morgenen`, `om formiddagen` (from 9:30), `om eftermiddagen` and `om aftenen` (from 18:00), and 12:00 with a period is `middag`. The `units` style has no Danish reading and raises `UnsupportedForm`.

```python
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

## Catalan

Catalan dates join the day, the month and the year with `de`, and `d'` stands before a month that starts with a vowel: `u d'abril de dos mil vint-i-sis`. The day is a cardinal, and the days 1, 21 and 31 end in `u`, as does a year such as 2001 (`dos mil u`). The article (`el`) belongs to the text around the date. The phrase style is the quarter system, in which the quarters count toward the next hour: `un quart de nou` is 8:15, `dos quarts de nou` is 8:30 and `tres quarts de nou` is 8:45. The minutes 20, 40, 50 and 55 keep the minutes after the quarters (`dos quarts de nou i deu minuts`), the minutes 1 to 14 name the hour (`vuit i cinc`), and every other minute reads as the digits style (`vuit hores i setze`). The article before a time (`les`, `la`) belongs to the text around the time, except in the standalone form (`les vuit i cinc`, `la una`). A reading that a quarter leads takes no article there: `un quart de nou`. The day period depends on the minute and follows the IEC table: 5:14 is `de la matinada` and 5:15 is `del matí`. The `units` style gives the international notation, `vint hores i cinc minuts`. The Valencian and Balearic forms (`les vuit i mitja`, `les nou menys quart`) are not written.

```python
print(spoken_date("ca", day=1, month=4, year=2026))                          # u d'abril de dos mil vint-i-sis
print(spoken_date("ca", day=9, month=9, year=2023, weekday=5))               # dissabte nou de setembre de dos mil vint-i-tres
print(spoken_year("ca", 1914))                                               # mil nou-cents catorze
print(spoken_time("ca", 20, 5, style="units"))                               # vint hores i cinc minuts
print(spoken_time("ca", 20, 5, clock="12h", style="phrase"))                 # vuit i cinc
print(spoken_time("ca", 20, 30, clock="12h", style="phrase"))                # dos quarts de nou
print(spoken_time("ca", 20, 40, clock="12h", style="phrase"))                # dos quarts de nou i deu minuts
print(spoken_time("ca", 5, 15, clock="12h", style="phrase", period=True))    # un quart de sis del matí
print(spoken_time("ca", 22, 45, clock="12h", style="phrase", period=True))   # tres quarts d'onze de la nit
print(spoken_time("ca", 5, 14, clock="12h", style="phrase", period=True))    # cinc i catorze de la matinada
print(spoken_time("ca", 0, 15, clock="12h", style="phrase", period=True))    # un quart d'una de la matinada
print(spoken_time("ca", 20, 5, clock="12h", style="phrase", standalone=True))    # les vuit i cinc
print(spoken_time("ca", 20, 15, clock="12h", style="phrase", standalone=True))   # un quart de nou
```

## Galician

Galician dates join the day, the month and the year with `de`, and the day is a cardinal: `un de maio de dous mil vinte e seis`. The article (`o`) belongs to the text around the date. The hour takes the feminine (`unha`, `dúas`), and only the standalone form gives its article (`as dez e cuarto`, `a unha`). On the 24-hour clock a whole hour takes `horas` (`dezaoito horas`), except the hour 1 (`unha`), and the minutes follow with `cero` before 1 to 9 (`oito cero cinco`). The phrase style has three forms that a source shows: `en punto` after a whole hour (`dez en punto`), `e cuarto` for the minute 15 and `e media` for the minute 30. `E media` has a learner-tier source only. With a day period the whole hour has no `en punto` (`dez da mañá`). Every other minute reads the hour and the minutes (`oito vinte e cinco`). The forms `menos cuarto` and `menos vinte e cinco` have no source for a clock time and are not written. The day periods are `da madrugada`, `da mañá`, `da tarde` and `da noite`. The `units` style has no Galician reading and raises `UnsupportedForm`.

```python
print(spoken_date("gl", day=1, month=5, year=2026))                          # un de maio de dous mil vinte e seis
print(spoken_date("gl", day=2, month=1, year=2026, weekday=4))               # venres dous de xaneiro de dous mil vinte e seis
print(spoken_year("gl", 1914))                                               # mil novecentos catorce
print(spoken_time("gl", 18, 0))                                              # dezaoito horas
print(spoken_time("gl", 8, 5))                                               # oito cero cinco
print(spoken_time("gl", 10, 0, clock="12h", style="phrase"))                 # dez en punto
print(spoken_time("gl", 10, 15, clock="12h", style="phrase"))                # dez e cuarto
print(spoken_time("gl", 14, 30, clock="12h", style="phrase", period=True))   # dúas e media da tarde
print(spoken_time("gl", 10, 0, clock="12h", style="phrase", period=True))    # dez da mañá
print(spoken_time("gl", 8, 25, clock="12h", style="phrase"))                 # oito vinte e cinco
print(spoken_time("gl", 10, 15, clock="12h", style="phrase", standalone=True))   # as dez e cuarto
```

## Swedish

Swedish dates have no joiner, and the day is an ordinal for every day: `första maj`, `tjugoförsta maj`. The article `den` belongs to the text around the date. The year 1100 to 2099 reads as hundreds in one word (`nittonhundrafjorton`, `tjugohundratjugosex`; 2000 is `tjugohundra`), and every other year is one cardinal (`ettusentvå`, `tvåtusenetthundra`). The phrase style follows the 5-minute grid: `fem över`, `tio över`, `kvart över`, `tjugo över`, `fem i halv`, `halv` (which names the next hour: `halv nio` is 8:30), `fem över halv`, `tjugo i`, `kvart i`, `tio i` and `fem i`. `fem i halv`, `fem över halv` and `tjugo i` come from a Språkrådet answer; the others come from learner-tier and wiki-tier pages. The minutes 2 to 29 off the grid read `N minuter över <hour>` (`arton minuter över åtta`). The minutes 41 to 58 read `N minuter i <next hour>` (`tre minuter i sex`): no source prints this form, and it follows a general rule of a learner page; `9 minuter i halv` is also usual for 21 to 29. The minutes 1, 31 to 34, 36 to 39 and 59 read the hour and the minutes (`åtta noll ett`, `åtta trettiotre`). The hour 1 is `ett`. The word `klockan` belongs to the text around the time. The day periods are `på natten`, `på morgonen` (from 5:00), `på förmiddagen` (from 10:00), `på eftermiddagen` and `på kvällen` (from 18:00), and midnight with a period is `midnatt`. The `units` style has no Swedish reading and raises `UnsupportedForm`.

```python
print(spoken_date("sv", day=1, month=5, year=2026))                          # första maj tjugohundratjugosex
print(spoken_date("sv", day=21, month=3, year=2026, weekday=5))              # lördag tjugoförsta mars tjugohundratjugosex
print(spoken_year("sv", 1914))                                               # nittonhundrafjorton
print(spoken_time("sv", 14, 30))                                             # fjorton trettio
print(spoken_time("sv", 13, 30, clock="12h", style="phrase"))                # halv två
print(spoken_time("sv", 9, 15, clock="12h", style="phrase"))                 # kvart över nio
print(spoken_time("sv", 9, 45, clock="12h", style="phrase"))                 # kvart i tio
print(spoken_time("sv", 8, 25, clock="12h", style="phrase"))                 # fem i halv nio
print(spoken_time("sv", 8, 35, clock="12h", style="phrase"))                 # fem över halv nio
print(spoken_time("sv", 8, 40, clock="12h", style="phrase"))                 # tjugo i nio
print(spoken_year("sv", 2026))                                               # tjugohundratjugosex
print(spoken_time("sv", 8, 12, clock="12h", style="phrase"))                 # tolv minuter över åtta
print(spoken_time("sv", 17, 45, clock="12h", style="phrase", period=True))   # kvart i sex på eftermiddagen
print(spoken_time("sv", 0, 0, clock="12h", period=True))                     # midnatt
```

## Norwegian Bokmål

Norwegian Bokmål dates have no joiner, and the day is an ordinal for every day: `første mai`, `tjueførste mai`. The article `den` belongs to the text around the date. The year 1100 to 1999 reads as hundreds with `og` before the rest (`nitten hundre og fjorten`), and every other year is one cardinal (`to tusen og tjueseks`). The phrase style has `halv`, which names the next hour (`halv ni` is 8:30), `kvart over` for the minute 15 and `kvart på` for the minute 45. The minutes 5 and 10 read `fem over åtte` and `ti over åtte`, the minutes 20 and 25 read `ti på halv ni` and `fem på halv ni`, the minutes 35 and 40 read `fem over halv ni` and `ti over halv ni`, and the minutes 50 and 55 read `ti på ni` and `fem på ni`. These eight forms are from a learner course (NTNU LearnNow), not from a dictionary. Every other minute reads the hour and the minutes (`åtte tolv`, `åtte null sju`). Norwegian Nynorsk has no source for the minute forms and keeps the digits for them. The hour 1 is `ett`. The word `klokka` belongs to the text around the time. The day periods are `på natten`, `på morgenen` (from 6:00), `på formiddagen` (from 10:00), `på ettermiddagen` and `på kvelden` (from 18:00), and midnight with a period is `midnatt`. The `units` style has no Norwegian reading and raises `UnsupportedForm`.

```python
print(spoken_date("nb", day=1, month=5, year=2026))                          # første mai to tusen og tjueseks
print(spoken_date("nb", day=21, month=3, year=2026, weekday=5))              # lørdag tjueførste mars to tusen og tjueseks
print(spoken_year("nb", 1914))                                               # nitten hundre og fjorten
print(spoken_time("nb", 14, 30))                                             # fjorten tretti
print(spoken_time("nb", 13, 30, clock="12h", style="phrase"))                # halv to
print(spoken_time("nb", 9, 15, clock="12h", style="phrase"))                 # kvart over ni
print(spoken_time("nb", 9, 45, clock="12h", style="phrase"))                 # kvart på ti
print(spoken_time("nb", 8, 5, clock="12h", style="phrase"))                  # fem over åtte
print(spoken_time("nb", 8, 25, clock="12h", style="phrase"))                 # fem på halv ni
print(spoken_time("nb", 8, 40, clock="12h", style="phrase"))                 # ti over halv ni
print(spoken_time("nb", 8, 50, clock="12h", style="phrase"))                 # ti på ni
print(spoken_time("nb", 8, 12, clock="12h", style="phrase"))                 # åtte tolv
print(spoken_time("nb", 17, 45, clock="12h", style="phrase", period=True))   # kvart på seks på ettermiddagen
print(spoken_time("nb", 0, 0, clock="12h", period=True))                     # midnatt
```

## Norwegian Nynorsk

Norwegian Nynorsk dates have no joiner, and the day is an ordinal for every day: `første mai`, `tjueførste mai`. The article `den` belongs to the text around the date. The year 1100 to 1999 reads as hundreds with `og` before the rest (`nitten hundre og fjorten`), and every other year is one cardinal (`to tusen og tjueseks`). The phrase style has three forms: `halv` names the next hour (`halv ni` is 8:30), `kvart over` is the minute 15 and `kvart på` is the minute 45. Every other minute reads the hour and the minutes (`åtte ti`, `åtte null eitt`). The hour 1 is `eitt`. The word `klokka` belongs to the text around the time. The day periods are `på natta`, `på morgonen` (from 6:00), `på formiddagen` (from 10:00), `på ettermiddagen` and `på kvelden` (from 18:00), and midnight with a period is `midnatt`. The `units` style has no Norwegian reading and raises `UnsupportedForm`.

```python
print(spoken_date("nn", day=1, month=5, year=2026))                          # første mai to tusen og tjueseks
print(spoken_date("nn", day=21, month=3, year=2026, weekday=5))              # laurdag tjueførste mars to tusen og tjueseks
print(spoken_year("nn", 1914))                                               # nitten hundre og fjorten
print(spoken_time("nn", 14, 30))                                             # fjorten tretti
print(spoken_time("nn", 13, 30, clock="12h", style="phrase"))                # halv to
print(spoken_time("nn", 9, 15, clock="12h", style="phrase"))                 # kvart over ni
print(spoken_time("nn", 9, 45, clock="12h", style="phrase"))                 # kvart på ti
print(spoken_time("nn", 8, 1, clock="12h", style="phrase"))                  # åtte null eitt
print(spoken_time("nn", 17, 45, clock="12h", style="phrase", period=True))   # kvart på seks på ettermiddagen
print(spoken_time("nn", 0, 0, clock="12h", period=True))                     # midnatt
```

## English

English dates run month, day, year in en-US, en-CA and `en`, and day, `of`, month, year in en-GB, en-AU, en-IN, en-IE, en-NZ and en-ZA: `May first twenty twenty-six` and `first of May twenty twenty-six`. The plain date has no article `the`. With `at=True`, the day-first tags give it: `on the first of May`, `on Friday, the fifth of June`. The day is an ordinal. A year from 200 to 2099 reads as two numbers (`twenty twenty-six`, `nineteen ninety-nine`), a round hundred as `nineteen hundred`, and a low part from 1 to 9 as `oh-` and the digit (`nineteen oh-one`). The years 1000 to 1009 and 2000 to 2009 and the years below 200 or above 2099 are one cardinal: en-US `two thousand five` and en-GB `two thousand and five`. The 24-hour clock reads a whole hour with `hundred` and a leading zero (`zero eight hundred`, `fourteen hundred`) and the other minutes as two numbers (`fourteen thirty`, `fourteen oh four`). The 12-hour clock reads `eight o'clock`, `eight oh five` and `two thirty`. The phrase style reads `quarter past`, `half past` and `quarter to`, and every other minute as `past` the hour (minutes 1 to 29) or `to` the next hour (minutes 31 to 59): `twenty-five to nine`, `twenty-two minutes past eight`. Minutes that are not a multiple of 5 keep the word `minutes`. The North American `after` and `of` and the British `half eight` are not written. The day periods are `in the morning`, `in the afternoon` (from 12:00), `in the evening` (from 18:00) and `at night` (from 21:00). On the 12-hour clock with a period, the exact hours 0 and 12 read `midnight` and `noon`, and `midday` in en-AU. A phrase that names the next hour takes the period of that hour: `quarter to six in the evening` at 17:45, `quarter to one in the afternoon` at 12:45. A phrase that names twelve takes the period before it: `quarter to twelve in the morning` at 11:45, `quarter to twelve at night` at 23:45. The marks `a.m.` and `p.m.` belong to the text around the time. The `units` style has no English reading and raises `UnsupportedForm`.

```python
print(spoken_date("en-GB", day=1, month=5, year=2026))                        # first of May twenty twenty-six
print(spoken_date("en-US", day=1, month=5, year=2026))                        # May first twenty twenty-six
print(spoken_date("en-GB", day=21, month=3, year=2026, weekday=5))            # Saturday twenty-first of March twenty twenty-six
print(spoken_year("en-US", 2005))                                             # two thousand five
print(spoken_year("en-GB", 2005))                                             # two thousand and five
print(spoken_year("en", 1901))                                                # nineteen oh-one
print(spoken_year("en", 2026))                                                # twenty twenty-six
print(spoken_time("en", 14, 30))                                              # fourteen thirty
print(spoken_time("en", 8, 0))                                                # zero eight hundred
print(spoken_time("en", 14, 0, clock="12h"))                                  # two o'clock
print(spoken_time("en", 14, 5, clock="12h"))                                  # two oh five
print(spoken_time("en", 13, 30, clock="12h", style="phrase"))                 # half past one
print(spoken_time("en", 9, 15, clock="12h", style="phrase"))                  # quarter past nine
print(spoken_time("en", 9, 45, clock="12h", style="phrase"))                  # quarter to ten
print(spoken_time("en", 8, 35, clock="12h", style="phrase"))                  # twenty-five to nine
print(spoken_time("en", 8, 22, clock="12h", style="phrase"))                  # twenty-two minutes past eight
print(spoken_time("en", 17, 45, clock="12h", style="phrase", period=True))    # quarter to six in the afternoon
print(spoken_time("en", 11, 45, clock="12h", style="phrase", period=True))    # quarter to twelve in the morning
print(spoken_time("en", 12, 0, clock="12h", period=True))                     # noon
print(spoken_time("en-AU", 12, 0, clock="12h", period=True))                  # midday
```

## Aragonese

Aragonese dates join the day, the month and the year with `de`, and `d'` stands before a month or a year that starts with a, e, i or o: `uno d'abril`. The day is a cardinal, and day 1 is `uno`. The article before a date belongs to the text around it. The writer has no units style. The 12-hour clock names a whole hour with `oradas`. The phrase style gives a form only for the minutes that the textbook of the Gobierno de Aragón shows: 0, 10, 15, 30, 40 and 45. `d'as` (past) and `ta as` (to) belong to the form. The other minutes read the hour and the minutes, with `zero` before 1 to 9. The day period follows the hour: `d'o maitín`, `d'a tarde`, `d'a nueit` and `d'a maitinada`. The sources are learner or wiki tier and are in `chronologia/locale/an/spoken.json`.

```python
print(spoken_date("an", day=1, month=5, year=2026))                          # uno de mayo de dos mil vintiséis
print(spoken_date("an", day=1, month=4))                                     # uno d'abril
print(spoken_date("an", day=2, month=1, year=2026, weekday=4))               # viernes dos de chinero de dos mil vintiséis
print(spoken_year("an", 1914))                                               # mil noucientos catorce
print(spoken_time("an", 14, 30))                                             # catorce trenta
print(spoken_time("an", 14, 5))                                              # catorce zero cinco
print(spoken_time("an", 15, 0, clock="12h"))                                 # tres oradas
print(spoken_time("an", 10, 15, clock="12h", style="phrase"))                # o cuarto d'as diez
print(spoken_time("an", 8, 30, clock="12h", style="phrase"))                 # meya ta as nueu
print(spoken_time("an", 4, 45, clock="12h", style="phrase"))                 # o cuarto ta as cinco
print(spoken_time("an", 4, 10, clock="12h", style="phrase"))                 # diez d'as cuatro
print(spoken_time("an", 5, 40, clock="12h", style="phrase"))                 # vinte ta as seis
print(spoken_time("an", 13, 15, clock="12h", style="phrase"))                # o cuarto d'a una
print(spoken_time("an", 14, 30, clock="12h", style="phrase", period=True))   # meya ta as tres d'a tarde
```

## Asturian

Asturian dates join the day, the month and the year with `de`, and `d'` stands before a month or a year that starts with a, e, i or o: `un d'abril`. The day is a cardinal, and day 1 is `un`. The article before a date or a time (`les`, `la`) belongs to the text around it, except in the standalone time, which gives it (`les siete`, `la una menos cuartu`). The writer has no units style. The phrase style gives a form for the minutes 15 (`y cuartu`), 30 (`y media`) and 45 (`menos cuartu`, with the next hour), and the bare hour for a whole hour. The other minutes read the hour and the minutes, with `cero` before 1 to 9. On the 24-hour clock a whole hour takes `hores`, and the hour 1 stays `una`. The day period follows the hour: `de la madrugada`, `de la mañana`, `de la tarde` and `de la nueche`. The clock forms rest on wiki-tier sources, listed in `chronologia/locale/ast/spoken.json`.

```python
print(spoken_date("ast", day=1, month=5, year=2026))                          # un de mayu de dos mil ventiséis
print(spoken_date("ast", day=6, month=1))                                     # seis de xineru
print(spoken_date("ast", day=21, month=12, year=800))                         # ventiún d'avientu d'ochocientos
print(spoken_date("ast", day=9, month=9, year=2023, weekday=5))               # sábadu nueve de setiembre de dos mil ventitrés
print(spoken_year("ast", 1914))                                               # mil novecientos catorce
print(spoken_time("ast", 14, 0))                                              # catorce hores
print(spoken_time("ast", 14, 5))                                              # catorce cero cinco
print(spoken_time("ast", 7, 0, clock="12h", style="phrase"))                  # siete
print(spoken_time("ast", 2, 15, clock="12h", style="phrase"))                 # dos y cuartu
print(spoken_time("ast", 8, 30, clock="12h", style="phrase"))                 # ocho y media
print(spoken_time("ast", 12, 45, clock="12h", style="phrase"))                # una menos cuartu
print(spoken_time("ast", 2, 10, clock="12h", style="phrase"))                 # dos diez
print(spoken_time("ast", 19, 0, clock="12h", style="phrase", period=True))    # siete de la tarde
print(spoken_time("ast", 23, 45, clock="12h", style="phrase", period=True))   # doce menos cuartu de la nueche
print(spoken_time("ast", 12, 45, clock="12h", style="phrase", standalone=True))   # la una menos cuartu
```

## Occitan

Occitan dates join the day, the month and the year with `de`, and `d'` stands before a month or a year that starts with a vowel: `un d'abril`. The day is a masculine cardinal, and day 1 is `un`. The articles and the words `es` and `son` before a time belong to the text around it. The writer has no units style. The phrase style follows the Languedocian system for every minute: `e` and the minutes up to 29, `e un quart`, `e mièja`, and from 31 `manca` with the minutes to the next hour, as `manca un quart`. A whole hour is the hour with its noun, `cinc oras` and `una ora`. Noon and midnight are `miègjorn` and `mièjanuèch`, and they take no day period. The day period follows the hour: `del matin`, `de l'après-miègjorn`, `del ser` and `de la nuèch`. The 24-hour clock reads the hour, its noun and the minutes, with `zèro` before 1 to 9. The clock forms rest on wiki-tier sources, listed in `chronologia/locale/oc/spoken.json`.

```python
print(spoken_date("oc", day=1, month=4, year=2026))                         # un d'abril de dos mila vint e sièis
print(spoken_date("oc", day=2, month=1, year=2026, weekday=4))              # divendres dos de genièr de dos mila vint e sièis
print(spoken_year("oc", 2026))                                              # dos mila vint e sièis
print(spoken_year("oc", 1914))                                              # mila nòu cents catòrze
print(spoken_time("oc", 14, 30))                                            # catòrze oras trenta
print(spoken_time("oc", 14, 5))                                             # catòrze oras zèro cinc
print(spoken_time("oc", 0, 0))                                              # mièjanuèch
print(spoken_time("oc", 5, 0, clock="12h", style="phrase"))                 # cinc oras
print(spoken_time("oc", 5, 15, clock="12h", style="phrase"))                # cinc oras e un quart
print(spoken_time("oc", 17, 20, clock="12h", style="phrase"))               # cinc oras e vint
print(spoken_time("oc", 5, 30, clock="12h", style="phrase"))                # cinc oras e mièja
print(spoken_time("oc", 5, 45, clock="12h", style="phrase"))                # sièis oras manca un quart
print(spoken_time("oc", 10, 50, clock="12h", style="phrase"))               # onze oras manca dètz
print(spoken_time("oc", 12, 30, clock="12h", style="phrase"))               # miègjorn e mièg
print(spoken_time("oc", 17, 0, clock="12h", style="phrase", period=True))   # cinc oras de l'après-miègjorn
print(spoken_time("oc", 4, 30, clock="12h", style="phrase", period=True))   # quatre oras e mièja del matin
```

## Romanian

Romanian dates have no joiner between the day, the month and the year. The day is a cardinal, and day 1 is `întâi`. The months and the weekdays start with a lowercase letter. The words `ora` and `la ora` before a time belong to the text around it. The writer has no units style. The hour takes the form that gives `unu` and `două`, and the minutes take the feminine (`una`, `două`). The digits style reads the hour, `zero` before the minutes 1 to 9 and the minutes, and a whole hour takes `fix`. The phrase style says `și` and the minutes up to 29, `și un sfert`, `și jumătate`, and from 31 `fără` with the minutes to the next hour, as `fără un sfert`. A whole hour is the hour and `fix`, except with a day period.

```python
print(spoken_date("ro", day=1, month=5, year=2026))                          # întâi mai două mii douăzeci și șase
print(spoken_date("ro", day=2, month=1, year=2026, weekday=4))               # vineri doi ianuarie două mii douăzeci și șase
print(spoken_year("ro", 1914))                                               # o mie nouă sute paisprezece
print(spoken_time("ro", 14, 30))                                             # paisprezece treizeci
print(spoken_time("ro", 14, 5))                                              # paisprezece zero cinci
print(spoken_time("ro", 14, 0))                                              # paisprezece fix
print(spoken_time("ro", 14, 0, clock="12h", style="phrase"))                 # două fix
print(spoken_time("ro", 14, 15, clock="12h", style="phrase"))                # două și un sfert
print(spoken_time("ro", 14, 30, clock="12h", style="phrase"))                # două și jumătate
print(spoken_time("ro", 14, 45, clock="12h", style="phrase"))                # trei fără un sfert
print(spoken_time("ro", 14, 55, clock="12h", style="phrase"))                # trei fără cinci
print(spoken_time("ro", 17, 20, clock="12h", style="phrase", period=True))   # cinci și douăzeci după-amiaza
print(spoken_time("ro", 20, 45, clock="12h", style="phrase", period=True))   # nouă fără un sfert seara
```

## Indonesian

Indonesian dates have no joiner between the day, the month and the year, and the day is a cardinal. The month and the weekday start with a capital letter. A time starts with `pukul`. The digits style reads `pukul`, the hour, `lewat` and the minutes. The phrase style says `lewat` with the minutes and `menit` up to 29, `lewat seperempat`, `setengah` with the next hour (`pukul setengah delapan` is 7:30), `kurang seperempat`, and from 31 `kurang` with the minutes to the next hour. Midnight and noon with a day period are `tengah malam` and `tengah hari`. The word `tanggal` before a date belongs to the text around it. The writer has no units style.

```python
print(spoken_date("id", day=14, month=9, year=2026, weekday=0))              # Senin empat belas September dua ribu dua puluh enam
print(spoken_year("id", 1945))                                               # seribu sembilan ratus empat puluh lima
print(spoken_time("id", 14, 20))                                             # pukul empat belas lewat dua puluh
print(spoken_time("id", 9, 0, clock="12h", style="phrase"))                  # pukul sembilan
print(spoken_time("id", 9, 15, clock="12h", style="phrase"))                 # pukul sembilan lewat seperempat
print(spoken_time("id", 7, 30, clock="12h", style="phrase"))                 # pukul setengah delapan
print(spoken_time("id", 9, 45, clock="12h", style="phrase"))                 # pukul sepuluh kurang seperempat
print(spoken_time("id", 6, 55, clock="12h", style="phrase"))                 # pukul tujuh kurang lima menit
print(spoken_time("id", 9, 10, clock="12h", style="phrase"))                 # pukul sembilan lewat sepuluh menit
print(spoken_time("id", 13, 30, clock="12h", style="phrase", period=True))   # pukul setengah dua siang
print(spoken_time("id", 0, 0, clock="12h", period=True))                     # tengah malam
```

## Malay

Malay dates have no joiner between the day, the month and the year, and the day is a cardinal. The month and the weekday start with a capital letter. A time starts with `pukul`. The digits style reads `pukul`, the hour, `lewat` and the minutes. The phrase style says `lewat` with the minutes and `minit` up to 29, `suku` after the hour (`pukul tiga suku` is 3:15), `setengah` after the hour (`pukul lapan setengah` is 8:30), `kurang suku`, and from 31 `kurang` with the minutes to the next hour. Midnight and noon with a day period are `tengah malam` and `tengah hari`. The writer has no units style.

```python
print(spoken_date("ms", day=31, month=8, year=1957, weekday=5))              # Sabtu tiga puluh satu Ogos seribu sembilan ratus lima puluh tujuh
print(spoken_year("ms", 2026))                                               # dua ribu dua puluh enam
print(spoken_time("ms", 14, 20))                                             # pukul empat belas lewat dua puluh
print(spoken_time("ms", 8, 30, clock="12h", style="phrase"))                 # pukul lapan setengah
print(spoken_time("ms", 3, 15, clock="12h", style="phrase"))                 # pukul tiga suku
print(spoken_time("ms", 3, 45, clock="12h", style="phrase"))                 # pukul empat kurang suku
print(spoken_time("ms", 7, 20, clock="12h", style="phrase"))                 # pukul tujuh lewat dua puluh minit
print(spoken_time("ms", 7, 50, clock="12h", style="phrase"))                 # pukul lapan kurang sepuluh minit
print(spoken_time("ms", 23, 15, clock="12h", style="phrase", period=True))   # pukul sebelas suku malam
print(spoken_time("ms", 16, 45, clock="12h", style="phrase", period=True))   # pukul lima kurang suku petang
```

## Russian

Russian declines the day, the year and the numbers of a clock time, and the caller gives the case: the word before the date asks for it. `spoken_date`, `spoken_year` and the digits style of `spoken_time` take `case`, and numtag spells the form. The day is the ordinal of the neuter noun `число`, in the nominative by default (`первое мая`) and in the genitive after `до` or `с` (`первого мая`). The month is the genitive when a day is given. The year in a date is the genitive ordinal followed by `года`. `spoken_year` alone is the nominative (`две тысячи двадцать шестой год`) and takes the case of the phrase (`в … году`). The words before a date or a time belong to the text around it.

The digits style reads the hour, `ноль` before the minutes 1 to 9, and `ноль-ноль` on a whole hour. The phrase style on the 12-hour clock reads `половина` and the genitive ordinal of the next hour at 30, `четверть` at 15, `без четверти` at 45, the minutes and the noun `минута`, `минуты` or `минут` with the genitive ordinal of the next hour for the minutes 1 to 29, and `без` with the genitive minutes and the next hour from 31. A whole hour is the bare hour (`девять`), and a day period can follow it (`девять утра`). The hour 1 is the word `час`, not the numeral: `час`, `час ночи`, `час дня`, `без четверти час`, `без пяти минут час`. The writer has no units style.

```python
print(spoken_date("ru", day=1, month=5))                                     # первое мая
print(spoken_date("ru", day=1, month=5, case="genitive"))                    # первого мая
print(spoken_date("ru", day=25, month=12, year=2026, case="genitive"))       # двадцать пятого декабря две тысячи двадцать шестого года
print(spoken_date("ru", day=12, month=3, case="dative"))                     # двенадцатому марта
print(spoken_date("ru", day=9, month=5, year=1945, weekday=2))               # среда девятое мая тысяча девятьсот сорок пятого года
print(spoken_year("ru", 2026))                                               # две тысячи двадцать шестой год
print(spoken_year("ru", 1965, case="locative"))                              # тысяча девятьсот шестьдесят пятом году
print(spoken_year("ru", 2030, case="dative"))                                # две тысячи тридцатому году
print(spoken_time("ru", 14, 30))                                             # четырнадцать тридцать
print(spoken_time("ru", 18, 30, case="genitive"))                            # восемнадцати тридцати
print(spoken_time("ru", 9, 5))                                               # девять ноль пять
print(spoken_time("ru", 8, 15, clock="12h", style="phrase", period=True))    # четверть девятого утра
print(spoken_time("ru", 8, 30, clock="12h", style="phrase", period=True))    # половина девятого утра
print(spoken_time("ru", 8, 45, clock="12h", style="phrase", period=True))    # без четверти девять утра
print(spoken_time("ru", 8, 5, clock="12h", style="phrase", period=True))     # пять минут девятого утра
print(spoken_time("ru", 20, 55, clock="12h", style="phrase", period=True))   # без пяти минут девять вечера
print(spoken_time("ru", 13, 0, clock="12h", style="phrase", period=True))    # час дня
print(spoken_time("ru", 12, 45, clock="12h", style="phrase"))                # без четверти час
print(spoken_time("ru", 9, 0, clock="12h", style="phrase"))                  # девять
print(spoken_time("ru", 0, 0, clock="12h", period=True))                     # полночь
```

## Polish

A Polish date with a day reads the genitive ordinal of the day and of the year (`pierwszego maja`, `pierwszego maja dwa tysiące dwudziestego szóstego roku`). The year alone is the nominative ordinal. The digits style reads the feminine ordinal hour and the cardinal minutes (`trzynasta szesnaście`), and a whole hour is the bare ordinal. The phrase style reads `dziesięć po` at 10 and `kwadrans po` at 15 with the locative ordinal of the hour (`kwadrans po ósmej`), `wpół do` at 30 with the genitive ordinal of the next hour (`wpół do dziewiątej`), and `za kwadrans` at 45 and `za pięć` at 55 with the nominative ordinal of the next hour (`za kwadrans dziewiąta`). The other minutes read as the digits style (`ósma dwadzieścia`).

```python
print(spoken_year("pl", 2026))                                              # dwa tysiące dwudziesty szósty
print(spoken_year("pl", 1999))                                              # tysiąc dziewięćset dziewięćdziesiąty dziewiąty
print(spoken_date("pl", month=5))                                           # maj
print(spoken_date("pl", day=1, month=5))                                    # pierwszego maja
print(spoken_date("pl", day=1, month=5, year=2026))                         # pierwszego maja dwa tysiące dwudziestego szóstego roku
print(spoken_time("pl", 14, 30))                                            # czternasta trzydzieści
print(spoken_time("pl", 13, 16))                                            # trzynasta szesnaście
print(spoken_time("pl", 13, 0))                                             # trzynasta
print(spoken_time("pl", 8, 45, clock="12h", style="phrase"))                # za kwadrans dziewiąta
print(spoken_time("pl", 11, 55, clock="12h", style="phrase"))               # za pięć dwunasta
print(spoken_time("pl", 2, 10, clock="12h", style="phrase"))                # dziesięć po drugiej
print(spoken_time("pl", 7, 30, clock="12h", style="phrase"))                # wpół do ósmej
print(spoken_time("pl", 8, 20, clock="12h", style="phrase"))                # ósma dwadzieścia
print(spoken_time("pl", 8, 15, clock="12h", style="phrase", period=True))   # kwadrans po ósmej rano
print(spoken_time("pl", 0, 0, clock="12h", period=True))                    # dwunasta w nocy
```

## Czech

A Czech date with a day reads the genitive ordinal of the day (`prvního května`, `dvacátého pátého prosince`). The digits style reads the feminine cardinal hour and the minutes (`dvacet patnáct`), and a whole hour is the bare hour. The phrase style reads `čtvrt na` and `tři čtvrtě na` with the cardinal of the next hour, and `půl` with the ordinal of the next hour (`půl deváté`). Before the hour 1, the forms are `čtvrt na jednu`, `půl jedné` and `tři čtvrtě na jednu`. The other minutes read as the digits style.

```python
print(spoken_year("cs", 2026))                                               # dva tisíce dvacet šest
print(spoken_date("cs", month=9, year=2026))                                 # září dva tisíce dvacet šest
print(spoken_date("cs", day=25, month=12))                                   # dvacátého pátého prosince
print(spoken_date("cs", day=5, month=5, year=2026, weekday=1))               # úterý pátého května dva tisíce dvacet šest
print(spoken_time("cs", 20, 15))                                             # dvacet patnáct
print(spoken_time("cs", 18, 42))                                             # osmnáct čtyřicet dva
print(spoken_time("cs", 5, 0))                                               # pět
print(spoken_time("cs", 7, 15, clock="12h", style="phrase"))                 # čtvrt na osm
print(spoken_time("cs", 7, 30, clock="12h", style="phrase"))                 # půl osmé
print(spoken_time("cs", 7, 45, clock="12h", style="phrase"))                 # tři čtvrtě na osm
print(spoken_time("cs", 12, 30, clock="12h", style="phrase"))                # půl jedné
print(spoken_time("cs", 0, 15, clock="12h", style="phrase"))                 # čtvrt na jednu
print(spoken_time("cs", 15, 45, clock="12h", style="phrase", period=True))   # tři čtvrtě na čtyři odpoledne
print(spoken_time("cs", 23, 30, clock="12h", style="phrase", period=True))   # půl dvanácté v noci
print(spoken_time("cs", 12, 0, clock="12h", period=True))                    # poledne
```

## Arabic

Arabic dates read the day as a masculine ordinal, join it to the month with `من`, and put the year in the genitive: `الثاني عشر من مارس ألفين وأربعة وعشرين`. The hundreds of a year are one word (`ألف وتسعمئة`). A year alone is nominative (`ألفان وستة وعشرون`). The month names follow CLDR for each tag: `ar` and the tags of Egypt and the Gulf say `يناير`, `ar-IQ`, `ar-JO`, `ar-LB`, `ar-PS` and `ar-SY` say `كانون الثاني`, `ar-DZ` and `ar-TN` say `جانفي`, `ar-MA` says `ماي`, `يوليوز` and `غشت`, and `ar-MR` has its own names. `case="genitive"` gives the day in the oblique case. The word before a date (`يوم`, `في`) belongs to the text around it. A time starts with `الساعة` and reads the hour as a feminine ordinal; the hour 1 is `الواحدة`. The phrase style says `والربع`, `والثلث` and `والنصف`, `إلا` with the next hour for the minutes 35, 40, 45, 50, 55, 56 and 57, and the minutes with their noun for the others (`وخمس دقائق`, `ودقيقتان`, `وخمس وعشرين دقيقة`). The digits style, the default, reads the hour and the minutes with no fraction. The day periods follow CLDR. The tashkeel stays in the words. The writer has no units style.

```python
print(spoken_date("ar", day=12, month=3, year=2024, weekday=1))               # الثلاثاء الثاني عشر من مارس ألفين وأربعة وعشرين
print(spoken_date("ar", day=1, month=8))                                      # الأول من أغسطس
print(spoken_date("ar-MA", day=12, month=8, year=2024))                       # الثاني عشر من غشت ألفين وأربعة وعشرين
print(spoken_date("ar-IQ", day=14, month=7, year=1958))                       # الرابع عشر من تموز ألف وتسعمئة وثمانية وخمسين
print(spoken_date("ar-DZ", day=5, month=7, year=2024))                        # الخامس من جويلية ألفين وأربعة وعشرين
print(spoken_date("ar", day=21, month=6, case="genitive"))                    # الحادي والعشرين من يونيو
print(spoken_year("ar", 2026))                                                # ألفان وستة وعشرون
print(spoken_year("ar", 1914))                                                # ألف وتسعمئة وأربعة عشر
print(spoken_time("ar", 15, 30))                                              # الساعة الخامسة عشرة وثلاثين دقيقة
print(spoken_time("ar", 6, 5, clock="12h", style="phrase"))                   # الساعة السادسة وخمس دقائق
print(spoken_time("ar", 6, 15, clock="12h", style="phrase"))                  # الساعة السادسة والربع
print(spoken_time("ar", 6, 30, clock="12h", style="phrase"))                  # الساعة السادسة والنصف
print(spoken_time("ar", 6, 35, clock="12h", style="phrase"))                  # الساعة السابعة إلا خمس وعشرين دقيقة
print(spoken_time("ar", 6, 40, clock="12h", style="phrase"))                  # الساعة السابعة إلا ثلثًا
print(spoken_time("ar", 6, 45, clock="12h", style="phrase"))                  # الساعة السابعة إلا ربعًا
print(spoken_time("ar", 1, 2, clock="12h", style="phrase"))                   # الساعة الواحدة ودقيقتان
print(spoken_time("ar", 19, 15, clock="12h", style="phrase", period=True))    # الساعة السابعة والربع مساءً
print(spoken_time("ar", 14, 30, clock="12h", style="phrase", period=True))    # الساعة الثانية والنصف بعد الظهر
print(spoken_time("ar", 0, 0, clock="12h", period=True))                      # منتصف الليل
```

## Kabyle

Kabyle dates have no joiner, and the day is a cardinal (`tnac nunembeṛ`). The weekdays are the everyday names of Dallet, and the months are the CLDR names in lowercase. The copula `d` and the preposition `ɣef` before a time belong to the text around it. The hours are Arabic-borrowed nouns (`lweḥda`, `ssaɛtin`, `lɛecṛa`). The phrase style says `u ṛbeɛ` and `d wezgen`. The quarter to names the next hour (`ttmanya ɣir ṛṛbeɛ` is 7:45), and the minutes 40, 50 and 55 read `ɣir` with the minutes left. Every other minute reads the hour, `u` and the count. The day periods are `n tṣebḥit` and `n tmeddit`, and 12:00 and 00:00 with a period read `ttnac n uzal` and `ttnac n yiḍ`. The forms that wait for a native answer are not written. The writer has no units style.

```python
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

## Turkish

A Turkish date reads the day and the year as cardinals, in the CLDR order: day, month, year, and the weekday last (`bir Mayıs iki bin yirmi altı`). The month and weekday names are those of CLDR. The digits style reads the hour and the minutes as cardinals (`on iki otuz`), a whole hour is the bare hour, and the minutes 1 to 9 take `sıfır` (`dokuz sıfır beş`). The phrase style on the 12-hour clock reads `çeyrek` after the hour at 15 (`beş çeyrek`) and `buçuk` after the hour at 30 (`beş buçuk`); the other minutes read as the digits style. The day period comes before the time (`sabah dokuz`), and the exact midnight and noon read `gece yarısı` and `öğle`. The forms with `geçe` and `kala` (`dokuzu beş geçe`, `yediye çeyrek kala`) need the hour in the accusative or the dative, which numtag does not spell, so the writer does not give them. The hour 0 on the 24-hour clock reads `sıfır` (`sıfır otuz`), a form with no printed source. The units style raises `UnsupportedForm`.

```python
print(spoken_year("tr", 2026))                                     # iki bin yirmi altı
print(spoken_date("tr", month=5))                                  # Mayıs
print(spoken_date("tr", day=1, month=5))                           # bir Mayıs
print(spoken_date("tr", day=29, month=10, year=1923))              # yirmi dokuz Ekim bin dokuz yüz yirmi üç
print(spoken_date("tr", day=4, month=12, year=2026, weekday=4))    # dört Aralık iki bin yirmi altı Cuma
print(spoken_time("tr", 12, 30))                                   # on iki otuz
print(spoken_time("tr", 23, 59))                                   # yirmi üç elli dokuz
print(spoken_time("tr", 17, 30, clock="12h"))                      # beş otuz
print(spoken_time("tr", 9, 5))                                     # dokuz sıfır beş
print(spoken_time("tr", 0, 30))                                    # sıfır otuz
print(spoken_time("tr", 17, 30, clock="12h", style="phrase"))      # beş buçuk
print(spoken_time("tr", 5, 15, clock="12h", style="phrase"))       # beş çeyrek
print(spoken_time("tr", 9, 0, clock="12h", style="phrase", period=True))     # sabah dokuz
print(spoken_time("tr", 18, 30, clock="12h", style="phrase", period=True))   # akşamüstü altı buçuk
```

## Basque

A Basque date reads the year with `-ko`, the month in the genitive and the day with the article, in that order (`bi mila eta hogeita seiko maiatzaren bata`). The weekday comes last. `case` declines the day: `inessive` gives `martxoaren zazpian`. The digits style reads the hour in the plural absolutive, `eta` and the minutes (`hamabostak eta bost`), and the hour 1 is `ordu bata`. The hour 0 on the 24-hour clock is `zero ordua`. The phrase style on the 12-hour clock puts `ordu` before the hours 1 and 2 (`ordu biak`). It reads `eta laurden` at 15, the bare hour and `eta erdiak` at 30 (`bost eta erdiak`), and the next hour and `laurden gutxi` at 45 (`bostak laurden gutxi`). The minutes 1 to 29 follow the hour and `eta`. From 31, the phrase is the next hour, the minutes that are left and `gutxi` (`hamarrak hamar gutxi`). The day period comes before the time (`arratsaldeko hirurak eta bost`), and a phrase with `gutxi` takes the period of the hour that it names. The units style raises `UnsupportedForm`.

```python
print(spoken_year("eu", 1983))                                     # mila bederatziehun eta laurogeita hiru
print(spoken_date("eu", month=3))                                  # martxoa
print(spoken_date("eu", day=20, month=1))                          # urtarrilaren hogeia
print(spoken_date("eu", day=7, month=3, year=1983))                # mila bederatziehun eta laurogeita hiruko martxoaren zazpia
print(spoken_date("eu", day=14, month=2, case="inessive"))         # otsailaren hamalauan
print(spoken_date("eu", day=7, month=3, year=1983, weekday=0))     # mila bederatziehun eta laurogeita hiruko martxoaren zazpia astelehena
print(spoken_time("eu", 1, 2))                                     # ordu bata eta bi
print(spoken_time("eu", 15, 5))                                    # hamabostak eta bost
print(spoken_time("eu", 16, 0, clock="12h"))                       # laurak
print(spoken_time("eu", 0, 30))                                    # zero ordua eta hogeita hamar
print(spoken_time("eu", 17, 30, clock="12h", style="phrase"))      # bost eta erdiak
print(spoken_time("eu", 14, 15, clock="12h", style="phrase"))      # ordu biak eta laurden
print(spoken_time("eu", 4, 45, clock="12h", style="phrase"))       # bostak laurden gutxi
print(spoken_time("eu", 9, 50, clock="12h", style="phrase"))       # hamarrak hamar gutxi
print(spoken_time("eu", 15, 5, clock="12h", style="phrase", period=True))    # arratsaldeko hirurak eta bost
print(spoken_time("eu", 11, 45, clock="12h", style="phrase", period=True))   # eguerdiko hamabiak laurden gutxi
```

## Ukrainian

A Ukrainian date reads the day as the neuter ordinal and the month in the genitive (`друге лютого`). The year in a date is the genitive ordinal followed by `року` (`дві тисячі двадцять шостого року`). `spoken_year` gives the same form, and `case="locative"` gives `дві тисячі двадцять шостому році`. numtag spells no case for Ukrainian, so the data gives the endings of the last word of the year, and the day has no case: a `case` for a day raises `UnsupportedForm`. The digits style reads the hour as the feminine ordinal and the minutes as cardinals (`сьома сорок пʼять`). A whole hour takes `година`, and the minutes 1 to 9 take `година` and the noun of the minutes (`сьома година пʼять хвилин`). The hour 0 on the 24-hour clock, the phrase style and the units style raise `UnsupportedForm`.

```python
print(spoken_date("uk", day=2, month=2, year=2026))   # друге лютого дві тисячі двадцять шостого року
print(spoken_date("uk", day=8, month=3))              # восьме березня
print(spoken_year("uk", 2026, case="locative"))       # дві тисячі двадцять шостому році
print(spoken_time("uk", 7, 45))                       # сьома сорок пʼять
print(spoken_time("uk", 7, 30, clock="12h", period=True))   # сьома тридцять ранку
print(spoken_time("uk", 12, 0, clock="12h", period=True))   # дванадцята година дня
```

## Bulgarian

A Bulgarian date reads the day as a masculine ordinal with no article and the year as a feminine ordinal with `година` (`първи януари`). `spoken_year` alone gives the ordinal with no noun. The digits style reads the masculine hour, `и` and the feminine minutes, and a whole hour takes `часа`. The phrase style reads `и четвърт` at 15 and `и половина` at 30, and the half names the current hour. From 35, the minutes that are a multiple of 5 name the next hour with `без`. The other minutes read as the digits style. The writer has no units style.

```python
print(spoken_date("bg", day=1, month=1))                                     # първи януари
print(spoken_date("bg", day=21, month=4, year=2026))                         # двайсет и първи април две хиляди двайсет и шеста година
print(spoken_time("bg", 7, 13))                                              # седем и тринайсет
print(spoken_time("bg", 17, 0))                                              # седемнайсет часа
print(spoken_time("bg", 8, 15, clock="12h", style="phrase"))                 # осем и четвърт
print(spoken_time("bg", 5, 30, clock="12h", style="phrase"))                 # пет и половина
print(spoken_time("bg", 7, 55, clock="12h", style="phrase"))                 # осем без пет
print(spoken_time("bg", 14, 0, clock="12h", period=True))                    # два часа следобед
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

## Croatian

A Croatian date reads the genitive ordinal of the day, the genitive month and the genitive feminine ordinal of the year, and only the last word of a number is declined. The year alone is the nominative ordinal. The digits style reads the hour, `i` and the minutes, and a whole hour takes `sat`, `sata` or `sati`. The minutes that end in 1 or 2 keep their noun (`dvadeset dvije minute`). The phrase style reads `pola` with the next hour at 30, and `do` with the next hour at 45, 50 and 55. `Pola devet` is the form of the north for 8:30. The south says `osam i pol`, `osam i kvarat` and `devet manje petnaest`, and the writer does not give these forms. The writer has no units style.

```python
print(spoken_date("hr", day=1, month=5, year=1978))                          # prvog svibnja tisuću devetsto sedamdeset osme
print(spoken_year("hr", 2026))                                               # dvije tisuće dvadeset šesta
print(spoken_time("hr", 22, 0))                                              # dvadeset dva sata
print(spoken_time("hr", 14, 30))                                             # četrnaest i trideset
print(spoken_time("hr", 6, 22))                                              # šest i dvadeset dvije minute
print(spoken_time("hr", 2, 30, clock="12h", style="phrase"))                 # pola tri
print(spoken_time("hr", 8, 45, clock="12h", style="phrase"))                 # petnaest do devet
print(spoken_time("hr", 22, 16, clock="12h", period=True))                   # deset i šesnaest navečer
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

## Slovak

A Slovak date reads the genitive ordinal of the day and the genitive month (`prvého januára`), and the year is a cardinal. The digits style reads the feminine hour and the minutes with no joiner. A whole hour takes `hodina`, `hodiny` or `hodín`, and the minutes 1 to 9 read with both nouns. A number from 21 keeps the masculine `jeden` and `dva` before each noun (`dvadsaťjeden hodín`). The phrase style reads `štvrť na` and `trištvrte na` with the next hour, and `pol` with the genitive ordinal of the next hour. The hour 1 is `jednu` or `jednej`. The other minutes read as the digits style. The writer has no units style.

```python
print(spoken_date("sk", day=21, month=4))                                    # dvadsiateho prvého apríla
print(spoken_year("sk", 2005))                                               # dvetisícpäť
print(spoken_time("sk", 10, 15))                                             # desať pätnásť
print(spoken_time("sk", 2, 0))                                               # dve hodiny
print(spoken_time("sk", 8, 5))                                               # osem hodín päť minút
print(spoken_time("sk", 7, 15, clock="12h", style="phrase"))                 # štvrť na osem
print(spoken_time("sk", 5, 30, clock="12h", style="phrase"))                 # pol šiestej
print(spoken_time("sk", 12, 45, clock="12h", style="phrase"))                # trištvrte na jednu
```

## Slovenian

A Slovenian date reads the genitive ordinal of the day and the genitive month (`prvega januarja`), and the year is a cardinal. The digits style reads the feminine hour and the minutes, with `nič` before the minutes 1 to 9. A whole hour is the bare hour, and 0:00 is `nič nič`. The phrase style reads `čez` with the current hour at 5, 10, 15 and 20, and `pol` and `do` with the genitive of the next hour at 25, 30, 40, 45, 50 and 55. `Četrt na sedem` (6:15) and `tri četrt na sedem` (6:45) are forms that not all speakers understand, and the writer does not give them. The other minutes read as the digits style. The writer has no units style.

```python
print(spoken_date("sl", day=1, month=10))                                    # prvega oktobra
print(spoken_year("sl", 2002))                                               # dva tisoč dve
print(spoken_time("sl", 7, 5))                                               # sedem nič pet
print(spoken_time("sl", 0, 0))                                               # nič nič
print(spoken_time("sl", 6, 15, clock="12h", style="phrase"))                 # četrt čez šest
print(spoken_time("sl", 9, 25, clock="12h", style="phrase"))                 # pet do pol desetih
print(spoken_time("sl", 5, 30, clock="12h", style="phrase"))                 # pol šestih
print(spoken_time("sl", 4, 45, clock="12h", style="phrase"))                 # četrt do petih
print(spoken_time("sl", 22, 0, clock="12h", period=True))                    # deset zvečer
```

## Finnish

A Finnish date reads the day as an ordinal, the month in the partitive and the year as a cardinal (`neljäs kesäkuuta`). A `case` raises `UnsupportedForm`, because numtag spells no case for Finnish. The digits style reads two numbers, with `nolla` before the minutes 1 to 9. The phrase style says `yli` after the hour and `vaille` before the next hour, and `puoli` names the next hour: `puoli kuusi` is 5:30. A standalone time takes `kello`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("fi", day=4, month=6))                                  # neljäs kesäkuuta
print(spoken_time("fi", 6, 5))                                            # kuusi nolla viisi
print(spoken_time("fi", 17, 30, clock="12h", style="phrase"))             # puoli kuusi
print(spoken_time("fi", 13, 40, clock="12h", style="phrase"))             # kaksikymmentä vaille kaksi
print(spoken_time("fi", 8, 0, clock="12h", period=True, standalone=True))   # kello kahdeksan aamulla
```

## Estonian

An Estonian date reads the day as an ordinal and the month in the nominative (`viies detsember`). A `case` raises `UnsupportedForm`, because the month would take the same case and the data has no case forms. The digits style reads `ja` and the noun `minut` for the minutes 1 to 9, and two numbers for the others. The hour 0 is `null`. In the phrase style, `veerand`, `pool` and `kolmveerand` name the next hour: `veerand viis` is 4:15. The minutes 1 to 29 take `läbi`. The minutes 31 to 59 read as in the digits style. A standalone time takes `kell`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("et", day=5, month=12))                                 # viies detsember
print(spoken_time("et", 8, 3))                                            # kaheksa ja kolm minutit
print(spoken_time("et", 0, 30))                                           # null kolmkümmend
print(spoken_time("et", 4, 15, clock="12h", style="phrase"))              # veerand viis
print(spoken_time("et", 8, 3, clock="12h", style="phrase"))               # kolm minutit kaheksa läbi
print(spoken_time("et", 0, 45, clock="12h", style="phrase", period=True))   # kolmveerand üks öösel
```

## Hungarian

A Hungarian date reads the year, the month and the day, and the weekday comes last. The day is the ordinal with the possessive ending (`elseje`, `harmadika`). A `case` raises `UnsupportedForm`. The digits style names both units, `óra` and `perc`, and the number 2 before them is `két`. In the phrase style, `negyed`, `fél` and `háromnegyed` name the next hour: `negyed hat` is 5:15. The other minutes read as in the digits style. The day period comes before the time. The units style raises `UnsupportedForm`: the digits style already names the units.

```python
print(spoken_date("hu", day=3, month=3, year=2026, weekday=1))            # kétezerhuszonhat március harmadika kedd
print(spoken_time("hu", 9, 23))                                           # kilenc óra huszonhárom perc
print(spoken_time("hu", 12, 2))                                           # tizenkét óra két perc
print(spoken_time("hu", 17, 15, clock="12h", style="phrase", period=True))   # délután negyed hat
print(spoken_time("hu", 21, 0, clock="12h", period=True))                 # este kilenc óra
print(spoken_time("hu", 17, 45, clock="12h", style="phrase"))             # háromnegyed hat
```

## Greek

A Greek date reads the day as a feminine cardinal and the month in the genitive (`τρεις Μαρτίου`). Day 1 is the ordinal `πρώτη`. A `case` raises `UnsupportedForm`. The hour is feminine and the minutes are neuter, and `και` joins them. The phrase style says `και τέταρτο`, `και μισή` and `ακριβώς`, and `παρά` counts back from the next hour from the minute 35. The hour 0 on the 24-hour clock is `μηδέν`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("el", day=1, month=5))                                  # πρώτη Μαΐου
print(spoken_date("el", day=3, month=3, year=2026))                       # τρεις Μαρτίου δύο χιλιάδες είκοσι έξι
print(spoken_time("el", 3, 18))                                           # τρεις και δεκαοκτώ
print(spoken_time("el", 13, 30, clock="12h", style="phrase"))             # μία και μισή
print(spoken_time("el", 13, 35, clock="12h", style="phrase"))             # δύο παρά είκοσι πέντε
print(spoken_time("el", 15, 0, clock="12h", period=True))                 # τρεις το απόγευμα
```

## Persian

A Persian date reads the day as an ordinal, then the month and the year, all of the Gregorian calendar. The ezafe after the day is spoken and not written. A month that ends in a vowel takes its written ezafe before a year (`ژانویهٔ`). The digits style reads the hour, `و`, the minutes and `دقیقه`. The phrase style says `و ربع` and `و نیم` after the hour, and `یک ربع به` before the next hour. From the minute 31, the minutes count to the next hour with `به`. The word `ساعت` belongs to the text around the time. The day period follows the time, and midnight and noon are `نیمه‌شب` and `ظهر`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("fa", day=10, month=4))                                   # دهم آوریل
print(spoken_date("fa", day=1, month=1, year=2026, weekday=3))              # پنجشنبه اول ژانویهٔ دو هزار و بیست و شش
print(spoken_time("fa", 13, 30))                                            # سیزده و سی دقیقه
print(spoken_time("fa", 16, 30, clock="12h", style="phrase", period=True))  # چهار و نیم بعدازظهر
print(spoken_time("fa", 6, 45, clock="12h", style="phrase"))                # یک ربع به هفت
```

## Hebrew

A Hebrew date reads the day as a masculine cardinal and puts `ב` before the month (`חמישה באוגוסט`). The year is a feminine cardinal. The hour and the minutes are feminine. The digits style reads the hour and the minutes, and the minutes 1 to 9 take `ו` and their noun (`שמונה וחמש דקות`). The phrase style says `ורבע` and `וחצי` after the hour, and `רבע ל` before the next hour. The other minutes take `דקות`. The words `השעה` and `בשעה` belong to the text around the time. The hour 0 on the 24-hour clock is `אפס`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("he", day=5, month=8))                                    # חמישה באוגוסט
print(spoken_date("he", day=22, month=4, year=2026))                        # עשרים ושניים באפריל אלפיים עשרים ושש
print(spoken_time("he", 13, 30))                                            # שלוש עשרה שלושים
print(spoken_time("he", 0, 30))                                             # אפס שלושים
print(spoken_time("he", 8, 30, clock="12h", style="phrase", period=True))   # שמונה וחצי בבוקר
print(spoken_time("he", 6, 45, clock="12h", style="phrase"))                # רבע לשבע
```

## Azerbaijani

An Azerbaijani date reads the day and the year as cardinals: day, month, year, and the weekday last. The digits style reads the hour and the minutes as cardinals, with `sıfır` before the minutes 1 to 9. The hour 0 on the 24-hour clock is `sıfır sıfır`. The phrase style counts in the next hour: `yarısı` follows the hour in the genitive, so `altının yarısı` is 5:30. The minutes 1 to 29 take the hour in the dative and `dəqiqə işləyib`, and the minutes 31 to 59 take `dəqiqə qalıb`. The day period comes before the time. The word `saat` belongs to the text around the time. The units style raises `UnsupportedForm`.

```python
print(spoken_date("az", day=25, month=9, year=2017))                        # iyirmi beş sentyabr iki min on yeddi
print(spoken_time("az", 13, 30))                                            # on üç otuz
print(spoken_time("az", 0, 5))                                              # sıfır sıfır sıfır beş
print(spoken_time("az", 5, 30, clock="12h", style="phrase"))                # altının yarısı
print(spoken_time("az", 1, 15, clock="12h", style="phrase"))                # ikiyə on beş dəqiqə işləyib
print(spoken_time("az", 15, 40, clock="12h", style="phrase", period=True))  # gündüz dördə iyirmi dəqiqə qalıb
```

## West Frisian

A West Frisian date reads the day as an ordinal, and the month has a capital. The article `de` belongs to the text around the date. The digits style reads the hour, `oere` and the minutes. The phrase style says `kertier oer` and `kertier foar`, and `healwei` names the next hour: `healwei seizen` is 5:30. The hour takes its inflected form after these words. The minutes 25 and 35 count from the half hour. The minutes 21 to 24, 26 to 29, 31 to 34 and 36 to 39 read as in the digits style. The hour 0 on the 24-hour clock is `nul oere`. The units style raises `UnsupportedForm`.

```python
print(spoken_date("fy", day=10, month=12, year=2005, weekday=5))            # sneon tsiende Desimber twatûzen fiif
print(spoken_time("fy", 16, 15))                                            # sechstjin oere fyftjin
print(spoken_time("fy", 5, 30, clock="12h", style="phrase"))                # healwei seizen
print(spoken_time("fy", 8, 15, clock="12h", style="phrase", period=True))   # kertier oer achten moarns
print(spoken_time("fy", 6, 35, clock="12h", style="phrase"))                # fiif oer healwei sânen
```

## Mirandese

A Mirandese date joins the day, the month and the year with `de`. Day 1 is `purmeiro`, and the other days are cardinals. The month and weekday names are those of the Convenção Ortográfica (1999), in lowercase: `junho` and `julho`, not `júnio` and `júlio`. A weekday reads only alone: a weekday with a date raises `UnsupportedForm`, because no source joins them. The year is one cardinal from numtag. The hour is a feminine cardinal (`ũa`, `dues`), the minutes follow `i`, and the minute 30 is `i meia`. The hour 12 is `meidie` and the hour 0 is `meia nuite`. The phrase style says `dues menos un quarto` at 1:45. The article before a time (`la`, `las`) belongs to the text around it, except in the standalone form, where the writer gives it (`las seis i meia`, `la ũa`); a reading led by `meidie` or `meia nuite` takes no article. These forms raise `UnsupportedForm`, because no source reads them: the hours 13 to 23 on the 24-hour clock, the minutes of the hour 0 after 0:00, the minute 15, the minute 45 in the digits style, the day periods, the units style and a standalone date that names a day, a month or a year (the sources lead a date with different words, «l purmeiro de dezembre» and «Die 17 de setembre de 2014», and no source gives the bare form). So `writes("mwl")` is `False`, while `spoken_date` and `spoken_year` read. `chronologia/locale/mwl/spoken.json` quotes the sources, and [the Mirandese page](languages/mwl.md) lists the questions for a native speaker.

```python
from chronologia.spoken import writes

print(spoken_date("mwl", day=17, month=9, year=2014))                  # dezassiete de setembre de dous mil i catorze
print(spoken_date("mwl", day=1, month=12))                             # purmeiro de dezembre
print(spoken_date("mwl", weekday=6))                                   # demingo
print(spoken_year("mwl", 2026))                                        # dous mil i bint'i seis
print(spoken_time("mwl", 18, 30, clock="12h"))                         # seis i meia
print(spoken_time("mwl", 13, 45, clock="12h", style="phrase"))         # dues menos un quarto
print(spoken_time("mwl", 12, 20))                                      # meidie i binte
print(spoken_time("mwl", 0, 0))                                        # meia nuite
print(spoken_time("mwl", 18, 30, clock="12h", standalone=True))       # las seis i meia
print(spoken_time("mwl", 13, 0, clock="12h", standalone=True))        # la ũa
print(spoken_time("mwl", 12, 20, standalone=True))                     # meidie i binte
print(writes("mwl"))                                                   # False
```

## The form that stands alone

The default reading leaves out the words that the sentence around it gives: the article of the hour in Spanish, Catalan, Galician, Asturian, Mirandese, Italian and Aragonese, the comma after the weekday. A caller that fills a sentence slot with no word before it, as `Son {time}` or `Es ist {date}`, passes `standalone=True`.

```python
print(spoken_time("es", 7, 5, clock="12h", style="phrase", standalone=True))      # las siete y cinco
print(spoken_time("es", 13, 0, clock="12h", style="phrase", standalone=True))     # la una en punto
print(spoken_time("es-CO", 18, 40, clock="12h", style="phrase", standalone=True)) # veinte para las siete
print(spoken_time("es", 13, 2, standalone=True))                                  # las trece cero dos
print(spoken_time("it", 13, 0, clock="12h", style="phrase", period=True, standalone=True))   # l'una del pomeriggio
print(spoken_time("it", 14, 30, clock="12h", style="phrase", period=True, standalone=True))  # le due e mezza del pomeriggio
print(spoken_time("it", 0, 0, clock="12h", style="phrase", period=True, standalone=True))    # mezzanotte
print(spoken_time("an", 13, 0, clock="12h", standalone=True))                     # la una orada
print(spoken_time("an", 8, 30, clock="12h", style="phrase", standalone=True))     # meya ta as nueu
print(spoken_date("de-DE", day=4, month=3, year=2026, weekday=2, standalone=True))  # Mittwoch, vierter März zweitausendsechsundzwanzig
print(spoken_date("it", day=28, month=3, year=2024, weekday=3, standalone=True))    # giovedì, ventotto marzo duemilaventiquattro
print(spoken_date("fr", day=7, month=3, year=2024, weekday=3, standalone=True))     # jeudi sept mars deux mille vingt-quatre
print(spoken_time("mwl", 18, 30, clock="12h", standalone=True))                    # las seis i meia
print(spoken_time("mwl", 12, 0, standalone=True))                                   # meidie
```

A phrase that holds its own article (`veinte para las siete`) takes no other article, and a Catalan phrase that a quarter leads (`un quart de nou`) takes none. So does an Aragonese phrase that the minutes lead (`meya ta as nueu`). The Italian `mezzogiorno` and `mezzanotte` take no article. In German, the day takes the strong ordinal (`vierter`), the form with no article before it. A `case` or a `declension` from the caller replaces the strong ordinal. A language whose data has no `time_article` or `weekday_separator` key gives the default reading. In Mirandese the standalone time takes the article (`las seis i meia`, `la ũa`), except a reading led by `meidie` or `meia nuite`; a standalone date that names a day, a month or a year raises `UnsupportedForm`, and a weekday alone reads (`demingo`).

## The form that says when

A sentence such as "the alarm rings {time}" needs the time with its preposition, its contraction or its case. The caller passes `at=True` and writes no preposition before the slot.

```python
print(spoken_time("pt-PT", 1, 0, clock="12h", style="phrase", period=True, at=True))   # à uma da madrugada
print(spoken_time("pt-PT", 12, 0, clock="12h", period=True, at=True))                  # ao meio-dia
print(spoken_time("it", 13, 0, clock="12h", period=True, at=True))                     # all'una del pomeriggio
print(spoken_time("es-MX", 5, 45, clock="12h", style="phrase", at=True))               # a un cuarto para las seis
print(spoken_time("ru", 9, 30, clock="12h", style="phrase", at=True))                  # в половине десятого
print(spoken_time("eu", 15, 30, clock="12h", style="phrase", at=True))                 # hiru eta erdietan
```

`at=True` works with each clock and style, with or without a day period. It gives the article itself and it governs the case, so `at` with `standalone` or `case` raises `ValueError`. A time for which no source shows the form raises `UnsupportedForm`. The table names what each language gives; the 09:30 column is the phrase style, and the other columns are the digits style on the 24-hour clock.

| Language | 01:00 | 09:00 | 09:30, phrase | Midnight, noon | No at form |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `pt` | à uma hora | às nove horas | às nove e meia | à meia-noite, ao meio-dia | |
| `it` | all'una | alle nove | alle nove e mezza | a mezzanotte, a mezzogiorno | |
| `es` | a la una | a las nueve horas | a las nueve y media | a las doce de la noche, a las doce del mediodía | |
| `ca` | a la una hora | a les nou hores | a dos quarts de deu | a les dotze hores de la nit, a les dotze hores del migdia | |
| `gl` | á unha | ás nove horas | ás nove e media | ás doce da madrugada, ás doce da tarde | |
| `fr` | à une heure | à neuf heures | à neuf heures et demie | à minuit, à midi | |
| `de` | um ein Uhr | um neun Uhr | um halb zehn | um Mitternacht, um zwölf Uhr mittags | |
| `nl` | om één uur | om negen uur | om halftien | om middernacht, om twaalf uur 's middags | |
| `en` | at zero one hundred | at zero nine hundred | at half past nine | at midnight, at noon | |
| `da` | klokken et | klokken ni | klokken halv ti | klokken tolv om natten, klokken tolv middag | |
| `nb` | klokka ett | klokka ni | klokka halv ti | ved midnatt, klokka tolv på ettermiddagen | |
| `nn` | klokka eitt | klokka ni | klokka halv ti | ved midnatt, klokka tolv på ettermiddagen | |
| `sv` | klockan ett | klockan nio | klockan halv tio | vid midnatt, klockan tolv på eftermiddagen | the phrases with counted minutes (`fem över nio`) |
| `fi` | kello yksi | kello yhdeksän | none | keskiyöllä, keskipäivällä | the phrases with a half, a quarter or counted minutes |
| `cs` | v jednu | v devět | v půl desáté | o půlnoci, v poledne | on the 24-hour clock the hour 0 |
| `pl` | o pierwszej | o dziewiątej | o wpół do dziesiątej | o dwunastej w nocy, o dwunastej w południe | the phrases with `po` and `za` (`kwadrans po trzeciej`) |
| `ru` | в один ноль-ноль | в девять ноль-ноль | в половине десятого | в полночь, в полдень | the minutes of the next hour (`пять минут десятого`) |
| `bs` | u jedan sat | u devet sati | u pola deset | u ponoć, u podne | |
| `hu` | egy órakor | kilenc órakor | fél tízkor | éjfélkor, délben | |
| `eu` | ordu batean | bederatzietan | bederatzi eta erdietan | gaueko hamabietan, eguerdiko hamabietan | |
| `fa` | ساعت یک | ساعت نه | ساعت نه و نیم | none | midnight, noon and the phrases with `به` |
| `kab` | ɣef lweḥda | ɣef ttesɛa | ɣef ttesɛa d wezgen | ɣef ttnac n yiḍ, ɣef ttnac n uzal | the hour 0 |

Some forms have no preposition, because the sources show none: Danish `klokken`, Norwegian `klokka`, Swedish `kvart över tre`, Russian `без четверти девять`. Finnish gives `kello viisi`; the ablative `viideltä` needs a case that numtag does not spell. Each `spoken.json` quotes the sources in the line that starts with `at:`. The other languages of the writer raise `UnsupportedForm` for every time. The missing forms are in [issue 2063](https://github.com/TigreGotico/chronologia/issues/2063).

### A date

`spoken_date` takes `at=True` too. It gives the preposition, the article or the case of the date. A day word has none, so it stays as it is: with `now=date(2026, 6, 4)`, the 5th of June 2026 is `amanhã` in Portuguese, and `spoken_date_time` gives `amanhã às nove da manhã`.

```python
print(spoken_date("en", weekday=4, at=True))                    # on Friday
print(spoken_date("pt", weekday=4, day=5, month=6, at=True))    # na sexta-feira, dia cinco de junho
print(spoken_date("de", weekday=4, day=5, month=6, at=True))    # am Freitag, dem fünften Juni
print(spoken_date("cs", weekday=2, at=True))                    # ve středu
```

`at` with `standalone`, `case` or `declension` raises `ValueError`. A set of fields for which no source shows the form raises `UnsupportedForm`; the table marks it "none". A date with a day can also carry its year.

| Language | A weekday | A weekday, a day and a month | A day | A day and a month | A month | A year |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pt` | na sexta-feira | na sexta-feira, dia cinco de junho | no dia cinco | no dia cinco de junho | em junho | em dois mil e vinte e seis |
| `it` | venerdì | venerdì cinque giugno | il cinque | il cinque giugno | in giugno | nel duemilaventisei |
| `es` | el viernes | el viernes cinco de junio | el cinco | el cinco de junio | en junio | en dos mil veintiséis |
| `ca` | divendres | el divendres cinc de juny | el dia cinc | el dia cinc de juny | al juny | l'any dos mil vint-i-sis |
| `gl` | o venres | o venres cinco de xuño | o día cinco | o día cinco de xuño | en xuño | en dous mil vinte e seis |
| `fr` | vendredi | le vendredi cinq juin | le cinq | le cinq juin | en juin | en deux mille vingt-six |
| `de` | am Freitag | am Freitag, dem fünften Juni | am Fünften | am fünften Juni | im Juni | im Jahr zweitausendsechsundzwanzig |
| `nl` | op vrijdag | op vrijdag vijf juni | none | op vijf juni | in juni | in tweeduizend zesentwintig |
| `en` | on Friday | on Friday, June fifth | on the fifth | on June fifth | in June | in twenty twenty-six |
| `en-GB` | on Friday | on Friday, the fifth of June | on the fifth | on the fifth of June | in June | in twenty twenty-six |
| `da` | på fredag | fredag den femte juni | den femte | den femte juni | i juni | i to tusind og seksogtyve |
| `nb` | på fredag | fredag den femte juni | den femte | den femte juni | i juni | i to tusen og tjueseks |
| `nn` | på fredag | fredag den femte juni | none | den femte juni | i juni | i to tusen og tjueseks |
| `sv` | på fredag | fredagen den femte juni | none | den femte juni | i juni | none |
| `fi` | perjantaina | perjantaina viides kesäkuuta | none | viides kesäkuuta | kesäkuussa | vuonna kaksituhatta kaksikymmentäkuusi |
| `cs` | v pátek | v pátek pátého června | none | pátého června | v červnu | v roce dva tisíce dvacet šest |
| `pl` | w piątek | w piątek piątego czerwca | none | piątego czerwca | w czerwcu | none |
| `ru` | в пятницу | в пятницу, пятого июня | none | пятого июня | в июне | none |
| `bs` | u petak | u petak, petog juna | none | petog juna | u junu | dvije hiljade dvadeset šeste godine |
| `hu` | pénteken | június ötödikén, pénteken | ötödikén | június ötödikén | júniusban | none |
| `eu` | ostiralean | ekainaren bostean, ostiralean | hilaren bostean | ekainaren bostean | ekainean | none |

When a set raises, give fewer or more fields:

- A day alone: add the month. Every language in the table has the form of a day with its month.
- A weekday with a day and no month: add the month, or drop the day. Portuguese alone has this form (`na sexta-feira, dia cinco`).
- A month with a year, in Catalan, Galician and Hungarian: drop the year.
- A year alone: no other set of fields says the same.

The tags en-AU, en-IN, en-IE, en-NZ and en-ZA read as `en-GB`.

The languages of the writer that are not in the table raise `UnsupportedForm` for every date. The missing forms are in [issue 2063](https://github.com/TigreGotico/chronologia/issues/2063).

### A date with a time

`spoken_date_time` writes a date and a clock time in one text. The time has its preposition always. `at=True` gives the date its preposition too.

```python
from chronologia.spoken import spoken_date_time

morning = {"clock": "12h", "style": "phrase", "period": True}
print(spoken_date_time("en", 9, weekday=4, **morning))              # Friday at nine o'clock in the morning
print(spoken_date_time("en", 9, weekday=4, at=True, **morning))     # on Friday at nine o'clock in the morning
print(spoken_date_time("pt", 9, weekday=4, at=True, **morning))     # na sexta-feira às nove da manhã
print(spoken_date_time("fr", 19, weekday=4, day=5, month=6, at=True))   # le vendredi cinq juin, à dix-neuf heures
```

The other options are those of `spoken_date` and `spoken_time`. A date with no weekday and no day raises `ValueError`. A language that is not in the table of the dates raises `UnsupportedForm`.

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

## The writer data

Each `chronologia/locale/<lang>/spoken.json` file lists the names, the day periods and the sources of one language. These optional keys change how the writer reads a form. A key that is absent leaves the default reading. `test/test_locale_schema.py` refuses an unknown key of `phrase`, `digits`, `at_form`, `at_date`, `date_time` or a table entry.

| Key | Effect |
| :--- | :--- |
| `date_order` | The order of the date fields, a list of `day`, `month` and `year`. The default is `day`, `month`, `year`. English en-US says `May first twenty twenty-six`. |
| `near_days` | The words for yesterday, today and tomorrow, for a language with no reader. The other languages take them from `named_day_-1.voc`, `named_day_0.voc` and `named_day_1.voc`. |
| `day_words` | A map from a day number to the word that the writer says for that day: Romanian says `întâi` for day 1. |
| `date_joiner` | The word between the date fields. Empty means one space. A map from two field names (`day month`) to a word puts the word between those two fields only: en-GB says `first of May twenty twenty-six`. |
| `year_era` | The reading of a year with its era: `bc` is a template in which `{year}` is the year (Turkish `milattan önce {year}`). Without this key, `era` raises `UnsupportedForm`. |
| `year_hundreds` | `from`, `to`, `word` and `one`: a year in the range reads as the hundreds, the hundreds word and the rest, in one word. `joiner` goes before the rest: Danish says `nitten hundrede og fjorten`. `skip` is a list of `[first, last]` ranges inside `from` and `to` that read as one cardinal. `low_prefix` goes before a rest below 10 (`nineteen oh-one`). `round` ends a year with no rest (`nineteen hundred`). `pair_low` drops the hundreds word when the rest is that number or more, and writes the hundreds and the rest as two words (`negentien vierentachtig`). `one` is optional. |
| `day_gender` | The gender of the day ordinal, when it differs from the gender of the year (`year_gender`): Danish says `anden maj` and `to tusind og et`. |
| `day_case` | `gender`, `default` (the case), `default_declension`, `standalone_declension` and `declensions`: the day is declined for the case that `spoken_date` gets, or for `default` when it gets none. `standalone_declension` is the declension of a standalone date when the caller gives no case and no declension. `declensions` maps `weak` and `strong` to the numtag spelling reason that each one takes. Without this key, a case or a declension raises `UnsupportedForm`. |
| `day_endings` | A list of `[old, new]` endings. The day takes the first entry that fits its last word: Hungarian `harmadik` gives `harmadika`, and Croatian `prvi` gives `prvog`. It applies to a day with no `day_case`. With `day_endings_each`, each word of the day takes its ending: Slovak `dvadsiaty prvý` gives `dvadsiateho prvého`. |
| `final_n_before` | The letters before which the ending `-en` of a word keeps its `n`: Luxembourgish `éischten Abrëll` and `éischte Mäerz`. The last word of a text keeps its `n`. |
| `before_noun` | A list of `[old, new]` endings for a number that stands before its noun: Hungarian `kettő` gives `két óra` and `két perc`, Slovak `dvadsaťjedna` gives `dvadsaťjeden`, and Slovenian `trije` gives `tri`. It applies to `{hours}`, `{next_hours}`, `{n}` and to the counts of `spoken_duration`. An entry `["", ""]` keeps every other number. |
| `months_day` | The month names that stand beside a day, when they differ from `months`: the Russian genitive `мая` beside a day and `май` alone. |
| `months_year` | The month names that stand before a year, when they differ: the Persian `ژانویهٔ` has a written ezafe, and `ژانویه` has none. |
| `year_exact` | A map from a year, as a string, to its words. The year reads as that text and no other rule applies (Swedish `1000` reads `ettusen`). |
| `year_form` | A numtag `SpokenForm` value: the year is the first numtag spelling in that form, and `year_hundreds` does not apply. German `"year"` gives `hundertfünfzig` and `neunzehnhundertvierundachtzig`. numtag must list the form in `capabilities(tag)["forms"]`; a test checks this for every language that sets the key. |
| `year_ordinal` | `gender`, `default` (the case of `spoken_year` with no `case`), `date_case` (the case of the year in a date), `nouns` (the noun after the year, by case) and `endings` (by case, a list of `[old, new]` endings of the last word, for a language whose numtag lexicon has no case: Ukrainian `ий` to `ого`): the year is an ordinal, and a case that numtag does not spell and `endings` does not list raises `UnsupportedForm`. `join_thousands` writes a counted thousand as one word: Croatian `dvijetisućita`. |
| `time_case` | When true, the digits style takes `case` and declines the hour and the minutes. |
| `hour_form` | `ordinal` makes the hour an ordinal in the digits and phrase styles (Polish `trzynasta`). `ordinal_from_one` is the same except that the hour 0 stays a cardinal (Arabic `الثالثة`). The default is the cardinal. |
| `year_final` | A map from the last word of a year to its form: `cents` becomes `cent`. |
| `year_spelling` | The variant names of the numtag spelling that a year takes: Arabic `["joined"]` gives `تسعمئة`. When no spelling has these names, the year takes the first spelling. |
| `hour_names` | A word for an hour, keyed by the 24-hour number: `midi` for 12 and `minuit` for 0. The word replaces the hour and its noun in the digits and phrase styles, and no day period follows it. |
| `hour_words` | A map from the hour number to its word, before the numeral: Arabic `1` is `الواحدة` and Kabyle `1` is `lweḥda`. |
| `count_case` | The case of the minute count (`{n}`) in a phrase entry: Arabic uses `genitive`. |
| `date_year_case` | The case of the year inside a date. A year alone has no case. |
| `digits` | The digits style names the hour. `hour_word` follows the hour on the clocks in `hour_word_clocks`, and on a whole hour only when `hour_word_minutes` is false. It is a string, or a list `[singular, plural]` where the hour 1 takes the singular, or a map from the plural category of `duration.plural` to the noun (Croatian `sat`, `sata`, `sati`). The hours in `bare_hours` take no word. `minute_and` goes before the minutes. `minute_zero` goes before the minutes 1 to 9. `hour_word_24h` replaces `hour_word` on the 24-hour clock (English `hundred`). `hour_zero_24h` goes before the hours 0 to 9 on the 24-hour clock (English `zero`). `hour_prefix` goes before the hour (Indonesian `pukul`); a map from the hour number to a word puts the word before that hour only (Basque `ordu bata`). `whole_hour` follows the hour on a whole hour (Romanian `fix`). The hours in `refuse_hours` (the hour as the clock shows it) and the minutes in `refuse_minutes` raise `UnsupportedForm`. |
| `day_periods` | Without this key, a day period raises `UnsupportedForm`. A list of `[hour, word]` entries, or `[hour, word, minute]` where the period starts in the middle of an hour. The period of a time is the last entry that starts at or before it. |
| `joiner_elision` | `before` (the letters) and `form`: the joiner and the space before a word that starts with one of the letters become `form`, as the Catalan `d'abril`. |
| `period_of` | `named_hour` gives a phrase that names the next hour (`{next}`, `{next_ord}`, `{next_hours}`, `{half}`, `{article_next}` in `phrase.table`, or a minute in `phrase.before_minutes`) the day period of that hour at minute 0. With no key, the period is the one of the clock time. |
| `period_first` | `true` puts the day period before the time (Turkish `sabah altı otuz`, Hungarian `délután negyed hat`, Azerbaijani `axşamüstü yeddinin yarısı`, Basque `arratsaldeko hirurak`). With no key, it follows the time. |
| `exact_periods` | The whole reading of an exact hour on the 12-hour clock with a day period, keyed by the 24-hour number. |
| `digits.table` | A list of entries as in `phrase.table`. The digits style reads the table with the hour of the clock in use. `{hour}` is the 24-hour number on the 24-hour clock. An entry with `named` uses that text when the hour is in `hour_names`, as in `phrase.table`. Arabic and Mirandese use it. `refuse_hour`, `hour_case` and `hour_texts` work as in `phrase.table`: the Slovenian `"0": "{hour} {n}"` gives `nič nič`. |
| `phrase.table` | The phrase style as a list of entries. An entry holds the minutes in `at`, or the range `from` to `to`, or neither (the last entry). `text` names `{hour}`, `{next}`, `{ord}`, `{next_ord}`, `{hours}`, `{next_hours}`, `{half}`, `{article}`, `{article_next}` and `{n}`. `{hours}` and `{next_hours}` are the hour with its noun from `digits.hour_word`, or the word in `hour_names`. An entry with `named` uses that text when the hour is in `hour_names`. `n` is `[scale, offset]`, and the minute count is `scale * minute + offset`; `n_case` declines it. `hour_case` is the case in which numtag spells `{hour}` and `{next}` in that entry: Basque `absolutive-plural` gives `bostak laurden gutxi`, and the entry with no `hour_case` gives `bost eta erdiak`. `hour_texts` maps an hour as the clock shows it (1 to 12 in the phrase style) to the text of the entry at that hour, for a reading that is not the numeral of the hour: at 12:45 the Russian `"12": "без четверти час"`, at 12:30 the Czech `"12": "půl jedné"`. The text can name the fields of `text`. When `phrase.hour_endings` lists that case, its endings give the form. `refuse_hour` and `refuse_next` list the hours (1 to 12) for which the entry raises `UnsupportedForm`: the hour or the next hour has a form that numtag cannot spell. Without a `phrase` key, the phrase style raises `UnsupportedForm`. |
| `phrase.ordinal` | `gender` and `case` of the ordinal that `{ord}` and `{next_ord}` name: the Russian `половина девятого` is the genitive. A table entry with `ord_case` uses that case: the Polish `wpół do ósmej` is the genitive and `kwadrans po ósmej` the locative. `cardinal_hours` lists the hours that stay cardinals (Slovak `pol jednej`). |
| `phrase.hour_gender` | The gender of the hour numeral in the phrase style, when it differs from `hour_gender`: German says `ein Uhr` and `Viertel nach eins`. |
| `phrase.hour_endings` | A map from a case name to a list of `[old, new]` endings, for a case that numtag does not spell. An hour in that case (`hour_case`, `ord_case` or the `case` of `phrase.ordinal`) is the plain number of numtag, and its last word takes the first entry that fits. An empty `old` fits every word. The digits and phrase tables use it. Azerbaijani `altı` gives `altının` and `altıya`, West Frisian `seis` gives `seizen`, Slovenian `pet` gives `petih` and the Slovak ordinal `druhá` gives `druhej`. |
| `phrase.half` | `prefix` and `fuse`: the word for the next hour in the half-hour form, as `halfnegen`. `fuse` maps a number word to its form inside the compound. |
| `duration` | The words of `spoken_duration`. `units` maps `day`, `hour`, `minute` and `second` to the `gender` of the noun and to one pattern for each plural category (`zero`, `one`, `two`, `few`, `many`, `other`), where `{0}` is the number: `{0} hora`. A pattern with no `{0}` holds the count itself. `plural` is a list of `[category, condition]` pairs, and the first condition that a count meets gives the category. In a condition, `in` lists the ranges of the count, or of its remainder by `mod`; `not_mod_100` lists the remainders by 100 that do not meet it; `min` is the lowest count. A count that meets no condition takes `other`. With no `plural`, the count 1 takes `one`. `million_of` gives a whole number of millions the category `many`. `joiner` goes between the parts (default: a space). `rounding` `truncate` drops the fraction of a second. `refuse_ending` lists the endings of a number word that raise `UnsupportedForm`. A category with no pattern raises it too, so a category name outside CLDR refuses a set of counts: Arabic `tail_1_2` holds the counts above 100 that end in 01 or 02. A language with no `duration` key also raises it. |
| `time_article` | The article before a standalone time (`standalone=True`), keyed by the hour number that leads the reading, with a `default`: Spanish `la una`, `las siete`, Galician `a unha`, `as sete`. A phrase entry that names `{article}` or `{article_next}` takes none. A reading led by a named hour (`hour_names`) takes no article: Mirandese `meidie`, `meia nuite`. A key can also be the first word of the reading: Finnish `keskiyö` and Italian `mezzogiorno` have an empty article. An article that ends in an apostrophe has no space after it: Italian `l'una`. |
| `weekday_separator` | The text between the weekday and the rest of a standalone date (`standalone=True`): `, ` gives `Mittwoch, vierter März`, and ` den ` gives Danish `onsdag den fjerde marts`. Without this key, a space. |
| `at_date` | The form of a date for `at=True`. `templates` maps the fields of the date (`weekday`, `weekday day month`, `day`, `month year`) to a template. `{date}` is the date with no weekday, `{Date}` the same with a capital, and `{weekday}` the weekday. A map in place of a template is keyed by the number of the first field, with a `default`: Portuguese `"5": "no {weekday}"`. A set of fields that is absent raises `UnsupportedForm`. The year is not named when there is a day. `case` is the case of the day. `weekdays`, `months` and `day_endings` replace those of the language: Czech `ve středu`, Hungarian `ötödikén`. |
| `date_time` | A map from the fields of a date, or `day word`, to the text between the date and the time. The default is one space. Portuguese has `, ` after `na sexta-feira, dia cinco de junho`, because the comma closes what the first comma opens. A language with no `date_time` raises `UnsupportedForm` in `spoken_date_time`. |
| `standalone_date` | The keys that replace those of the language in a standalone date (`standalone=True`): the Bosnian nominative month `maj` in `months_day`, and `day_endings` that leave the ordinal as it is. |
| `at_form` | The form for `at=True`. `templates` maps a reading to a template, where `{}` is the reading: Italian `"una": "all'{}"`. The writer takes the first key that it finds: the whole reading, then its first word (or `phrase` when the phrase holds its own article: Spanish `un cuarto para las seis`), then `default`. A `null` template raises `UnsupportedForm`. `hour_words` and `digits` hold keys that replace those of the language. `entries` maps the `text` of a `phrase.table` entry to the keys that replace those of the entry, and `"text": null` raises `UnsupportedForm`. `refuse_minutes` lists the minutes that raise it in every style. A language with no `at_form` raises it for every time. |
| `phrase.articles` | The article of the next hour (`{article_next}`) or of the hour itself (`{article}`), by number, with a `default`. |
| `weekday_alone` | When true, a weekday reads only alone: a weekday with a day, a month or a year raises `UnsupportedForm`. Mirandese has no source that joins them. |
| `refuse_standalone_date` | When true, a standalone date (`standalone=True`) that names a day, a month or a year raises `UnsupportedForm`; a weekday alone still reads. The Mirandese sources lead a date with different words («l purmeiro», «Die 17»), and no source gives the bare standalone form. |
| `refuse_times` | A list of `[hour, first minute, last minute]`, on the 24-hour number: the times in a range raise `UnsupportedForm` in every style. Mirandese `[0, 1, 59]` leaves only `meia nuite` for the hour 0. |
| `weekday_last` | When true, the weekday follows the date (Turkish `dört Aralık iki bin yirmi altı Cuma`). The default puts it first. |
| `digits.hour_case` | The case in which numtag spells the hour in the digits style: Basque `absolutive-plural` gives `bostak`. A `case` from the caller replaces it. An hour that numtag cannot spell in the case raises `UnsupportedForm`. |
| `regions` | A block of keys for one tag, over the language keys. A string instead of a block names another tag whose block applies: `"es-US": "es-MX"`. A tag in `tags` with no entry reads as the language keys alone. |

## Which languages write

`writes(tag)` answers `True` when the tag has a date, a time and a year writer. `UnsupportedForm` is a subclass of `ValueError`. Its message names the tag and the form that has no reading.

```python
from chronologia.spoken import writes, UnsupportedForm

print(writes("pt"), writes("pt-BR"), writes("it-IT"), writes("nl-NL"), writes("es-CO"), writes("es-US"), writes("fr-CH"), writes("fr-LU"), writes("fr-TN"), writes("de-AT"), writes("de-LI"), writes("it-SM"), writes("da-DK"), writes("ca-ES"), writes("gl"), writes("sv"), writes("nb"), writes("nn"), writes("en"), writes("en-IE"), writes("an"), writes("ast"), writes("oc"), writes("ro"), writes("id"), writes("ms"), writes("ru"), writes("pl"), writes("cs"), writes("ar"), writes("kab"), writes("tr"), writes("eu"), writes("uk"), writes("fi"), writes("et"), writes("hu"), writes("el"), writes("bg"), writes("hr"), writes("sk"), writes("sl"), writes("fa"), writes("he"), writes("az"), writes("fy"))   # True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True True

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

---
[← Troubleshooting: why did I get None or a wrong date](troubleshooting.md) · [Home](index.md) · [Dates and times for a screen →](written.md)
