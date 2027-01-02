# Saying a date inside a sentence

<!-- agent-hint
covers: the forms of chronologia.spoken that fill a slot of a sentence: standalone=True, at=True and a date with a time
source: chronologia/spoken.py, chronologia/locale/*/spoken.json
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/spoken-in-a-sentence.md
see: docs/spoken.md, docs/spoken-data.md
-->

This page answers: which words does a date or a time need when a program puts it into a sentence?

```python
from chronologia.spoken import spoken_date, spoken_time

print(spoken_time("es", 7, 5, clock="12h", style="phrase"))                    # siete y cinco
print(spoken_time("es", 7, 5, clock="12h", style="phrase", standalone=True))   # las siete y cinco
print(spoken_time("es", 7, 5, clock="12h", style="phrase", at=True))           # a las siete y cinco
```

- The default reading fits a slot that has the article or the preposition before it.
- `standalone=True` fits a slot with no word before it: `Son {time}`.
- `at=True` fits a slot that says when something happens: `La alarma suena {time}`.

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

---
[← Saying a date](spoken.md) · [Home](index.md) · [The writer data →](spoken-data.md)
