# Locale data files

<!-- agent-hint
covers: how the .voc, lang.json, tab and json files of a locale drive extraction, the conventions of lang.json, the every, concessive and habitual marker families and one worked example of adding a word
source: chronologia/locale/, chronologia/extract/loader.py, chronologia/extract/schema.py, test/test_locale_schema.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/locale-data.md
see: docs/adding-a-language.md, docs/architecture.md, docs/language-coverage.md
-->

This page answers: which file do I edit to change what a language reads?

## The data files

Each file has one job. A change to a file changes only what that file drives.

| File | Folder under `chronologia/` | What it drives |
|---|---|---|
| `<slot>.voc` | `locale/<code>/` | The surface words of one slot, one word per line. A `#` header says where the words come from. |
| `lang.json` | `locale/<code>/` | Tokenizer options, the constructions that the language enables and their orders, calendar conventions and the number fold. |
| `zone_cities.json` | `locale/<code>/` | The cities and the time cues that make a clock time zone-qualified. |
| `spoken.json` | `locale/<code>/` | The writer data of [`chronologia.spoken`](spoken.md). Each key is in [the writer data](spoken.md#the-writer-data); an entry of `phrase.table` or `digits.table` takes `hour_case` (the case of the hour, which numtag spells or `phrase.hour_endings` gives) and `hour_texts` (the text at one hour). |
| `written.json` | `locale/<code>/` | The formats of [`chronologia.written`](written.md). `tools/written_data.py` builds it from Unicode CLDR. |
| `<code>.tab` | `holiday_data/` | The holiday rules of one jurisdiction, with their source. See [civil holidays](civil-holidays.md). |
| `*.tab` | `calendar_data/` | Calendar tables, such as the Umm al-Qura months and the Attic archons. |
| `zone_codes.tab` | `data/` | The international zone codes (`CET`, `EST`, `JST` and others) that every language reads after a clock time, with the offset of each. |
| `branch_priors.json` | `data/` | The priors and the cut-offs of the [confidence score](extraction-confidence.md). |

## How a language works, and how to add one

Every language is **data only**. There is no per-language code: the engine core (tokenizer, normaliser, compiler, matcher, resolver) is shared, and a language is a directory under `chronologia/locale/<code>/`:

- **`*.voc` vocabulary files**: one *slot* per file, one surface form per line. The filename is the slot. `month_6.voc` lists the words for the sixth Gregorian month (`june`, `jun`). `weekday_0.voc` the words for Monday. `unit_day.voc` the words meaning "day". `marker_next.voc` the words meaning "next". Non-Gregorian months use `month_<calendar>_<n>.voc` (e.g. `month_islamic_civil_9.voc` is Ramadan), where `<calendar>` must be a calendar the core knows. In Hebrew, a Hebrew-calendar year in traditional *gematria* letter-numerals reads like the digit form. `15 אדר תשפ״ה` resolves the same as `15 אדר 5785`. The *small count* drops the implied 5000, and the full count `ה׳תשפ״ה` reads too. So a Hebrew month followed by a gematria year lands on the same Gregorian span as its numeric equivalent.
- **`lang.json`** holds one stanza per language: tokenizer options, the constructions that the language enables, and calendar conventions. The conventions are day and month order, hemisphere, week start and `weekend_start`. The setting `weekend_start` is the first day of the two-day weekend, as a weekday index with Monday=0. The default is Saturday. Israel and much of the Arab world set `4` for a Friday-Saturday weekend), and an optional `hook`. The tokenizer is script-agnostic, so right-to-left locales (Arabic, Hebrew) and mixed-direction strings, Western or Arabic-Indic digits embedded in RTL text, need no special handling.

The vocabulary files are loaded through **ovos-spec-tools**, the shared `/locale` convention. Spelled-out numbers ("twenty fifth", "three") are folded to digits before matching. So a slot binds the same whether the writer typed `5` or `five`. **numtag** reads the numbers of most languages ([the table](languages/index.md) lists them).

To add a language, create `chronologia/locale/<code>/`, translate the `.voc` surface forms, and write a `lang.json` that sets the conventions and lists the constructions the language supports. Start by copying the closest existing language and replacing the surfaces, no Python required.

### The locale data contract, validated on load

A locale is not free-form data: it must satisfy a **schema** the engine derives from itself and checks the moment a language is loaded (see `chronologia/extract/schema.py`). The loader checks this eagerly. A broken locale fails **loudly** with the language code and the exact field at fault. It does not silently produce a construction that can never match. The contract is:

- **Order strings use the fixed slot alphabet**. Every `orders` entry is a space-separated sequence of *slots* (uppercase, `MONTH`, `NUM`, `SEASON`, …) and *connector literals* (lowercase, `of`, `year_word`, `ago`). The slot alphabet is exactly the set the matcher's `_bind` recognises. A mistyped slot (`MOMTH`) is rejected. A trailing `?` marks a single optional element (`YEAR?`). A `?` anywhere else is malformed.
- **Every required slot must have vocabulary**. An order is *reachable* only if each non-optional slot and connector has a non-empty backing `.voc` in this locale. `of` needs `marker_of.voc`. `SEASON` needs the `season_*.voc` files. `CAL_MONTH` needs `month_<calendar>_<n>.voc`. An order whose vocabulary was never translated is dead data and is reported. Drop the order, or supply the missing surfaces. Numeric/regex slots (`NUM`, `YEAR`, `ORD`, `ISO`, …) need no vocabulary and are always reachable.
- **Only known keys**. The loader rejects unknown top-level keys, unknown `conventions`, `tokenizer` and `guards` keys, and unknown per-construction flags (the known ones are in `CONSTRUCTION_FLAG_KEYS` of `extract/schema.py`). It rejects construction names that the engine does not rank, and `group` values other than `classical`.
- **Quantifier keys are numeric strings**. Each key under `quantifiers` is the numeric value its surface forms mean (`"2": ["couple", "pair"]`), so a non-numeric key is rejected.

The locale linter in `test/test_locale_schema.py` enforces two further **data-quality** rules. A defect fails the case of that language. A `.voc` must contain no **duplicate** surface and no surface that **normalises to empty**. A non-English `period_part_*.voc` (the early/mid/late words) must not be left byte-identical to English, the tell-tale of an untranslated placeholder. Run `pytest test/test_locale_schema.py` after editing a locale.

### Worked example: add a word

The English phrase "the forthcoming friday" reads only "friday". The word "forthcoming" binds to no slot, so it stays outside the match. The slot that holds "next" is `marker_next`, and its file is `chronologia/locale/en/marker_next.voc`. Adding a line to that file adds a word to the slot.

The example works on a copy of the English locale, so that the installed package stays unchanged. `load_lang_spec` takes the folder of the locales as its second argument:

```python
import os
import shutil
import tempfile

import chronologia
from chronologia.extract import DateTimeEngine, load_lang_spec

locale_dir = os.path.join(os.path.dirname(chronologia.__file__), "locale")
work = tempfile.mkdtemp()
shutil.copytree(os.path.join(locale_dir, "en"), os.path.join(work, "en"))

def read(text):
    engine = DateTimeEngine(load_lang_spec("en", work))
    return [(m.construction, m.span) for m in engine.matcher.match(engine.tokenize(text))]

print(read("the forthcoming friday"))   # [('weekday_ref', (2, 3))]

with open(os.path.join(work, "en", "marker_next.voc"), "a", encoding="utf-8") as voc:
    voc.write("forthcoming\n")

print(read("the forthcoming friday"))   # [('weekday_ref', (1, 3))]
shutil.rmtree(work)
```

The match grew from the token range `(2, 3)`, "friday" alone, to `(1, 3)`, "forthcoming friday". To make the same change for real, take these steps:

1. Add the word to the `.voc` file of the language in `chronologia/locale/<code>/`.
2. Put the source of the word in the `#` header of the file: a dictionary, a grammar, a style guide, or the name of the native speaker who confirmed it. A word with no source does not ship.
3. Add a corpus case with a hand-derived expected span in `test/nl_corpus_<code>/`. See [the corpus convention](#the-corpus-convention-and-the-cross-language-parity-contract).
4. Run `pytest test/test_locale_schema.py` and the corpus of the language.

[Adding a language](adding-a-language.md) shows the same steps for a whole locale.

### Performance: lazy, cached per-locale loading

`import chronologia` reads **no** locale data: not one of the `locale/<code>/` directories is touched at import. The library reads, expands and compiles the vocabulary of a language into an engine the **first** time you call an `extract_*` function for it. It then caches that engine for the lifetime of the process. A second call for the same language never reads a file again.

So an embedded voice target that speaks one language pays for one locale, not all of them, and pays for it once. A lock guards the cache. So concurrent first calls from different threads are safe: each language is compiled once, and every later call returns the identical engine.

The first call for a language expands its `.voc` files and loads its number reader. The first call in a process also loads the numtag lexicons. Depending on the language and the machine, that first call takes from a fraction of a second to a few seconds. Later calls for the same language take milliseconds.

Loading is **linear** in the number of vocabulary files. Reading a locale builds its name→templates map once and expands each file against it. The loader does not scan the whole locale tree again for each file.

The civil-holiday engine loads the same way: a jurisdiction's `.tab` rule file is parsed and cached on first lookup (`holidays_for("PT", 2027)`), never at import, under its own lock.

## The conventions in lang.json

The `conventions` object of `lang.json` holds the facts of a language that the shared code cannot guess. Each key is a fact about speech, not a piece of logic. Each flag defaults to false, except `dmy` and `prefer_future`, which default to true. `week_start` defaults to `monday`, `weekend_start` to 5 (Saturday) and `hemisphere` to none. The loader rejects a key that it does not know.

| Key | Set it to `true` when |
|---|---|
| `dmy` (default true) | a numeric date is day, month, year |
| `prefer_future` (default true) | a date with no year takes the next occurrence |
| `week_start`, `weekend_start`, `hemisphere` | these hold a value, not a flag: the first day of the week (`monday`), the first day of the weekend as a weekday index with Monday as 0 (5), and `south` for the southern hemisphere that names the seasons |
| `bare_half_to`, `bare_quarter_to`, `bare_half_past`, `bare_quarter_past` | a fraction with no direction word counts toward the hour ("halb neun" is 08:30) or past it ("half nine" is 09:30) |
| `toward_hour_12h` | a fraction that counts toward the first hour names twelve, not zero: "pol enih" is 12:30 |
| `since_directional` | "since A until B" starts at the most recent past A, as English "since monday until friday" does. Other languages read it as a forward range |
| `daypart_proper_noun_guard` | a capitalised part of the day at the end of a capitalised phrase, as in "Guy Fawkes Night", is a name and not a part of the day |
| `bare_daypart_initial` | a bare part of the day reads only at the start of a sentence or beside a date or a clock word |
| `lone_twelve_noon` | a lone twelve with no am/pm word and no part of the day is noon. Otherwise it takes the next of noon and midnight |
| `clock_word_24h` | a clock that carries the clock word (`marker_oclock.voc`) is the 24-hour clock and has one reading. German "um 9 Uhr" and French "à 9 heures" are 09:00, not 21:00. A clock with a fraction or a to/past offset keeps the next twelve-hour reading |
| `clock_word_minutes_24h` | the 24-hour count also covers minutes with a "past" word after the clock word. Catalan "les vuit hores i cinc minuts" is 08:05, not 20:05 |
| `bare_at_markers` (default empty) | holds the list of "at" words that carry no article. A bare hour after one of them is not a clock time |
| `bare_to_minutes` (default empty) | holds the numbers that count minutes before a word of `marker_clock_minutes_first.voc` and an hour with no article. Portuguese "dez para sete" is 06:50. In front of any other number the word keeps the hour first |
| `business_article_skips_word_classes` | a word from a noun or adjective list before the article does not count as a link, so the article stays a general statement |
| `business_article_needs_lead` | a spelled-out article "one" before a business-day word is a count only after a lead word ("in", "after", a direction word or an entry of `marker_business_lead.voc`). A modifier after the unit, such as "tão cansativo", makes it a general statement |
| `habitual_weekday_ambiguous` | a form of `habitual_weekday_<n>.voc` after the habitual preposition can also name one certain day, so it is a rule only with a clock in the text or as the whole text. Danish sets it for "om mandagen" |
| `clock_of_recurrence` | the language joins a clock to the recurrence that follows it with an "of" word |
| `second_ends_phrase` | the singular word for the second is also the ordinal, so it is a unit only after one and at the end of the phrase or before a word of `marker_postposed_direction.voc`. Aragonese "en un segundo" is one second, and "un segundo puesto" is a second place |
| `duration_count_follows_unit` | the count follows its unit noun, as in Swahili |
| `night_pm_floor` (default 6) | holds a value, not a flag: the lowest spoken hour a night word moves into the evening. A spoken hour from 6 up to it beside a night word names no time. Danish sets 11, because "klokken otte om natten" is not said |

The optional `region_conventions` object maps a region subtag in lower case to convention overrides, and `hemisphere` is the only key that it accepts. The tag `pt-BR` reads `region_conventions.br` of the `pt` locale, so Brazilian seasons use the southern meteorological blocks (summer December to February). The bare language code keeps the `conventions` value.

[Adding a language](adding-a-language.md#the-clock-fraction-words-and-the-convention-flags) explains the clock flags with their sources. The loaded spec holds the conventions of a locale, so you can check what it sets:

```python
from chronologia.extract import load_lang_spec

print(load_lang_spec("de").conventions.lone_twelve_noon)   # True
print(load_lang_spec("en").conventions.lone_twelve_noon)   # False
print(load_lang_spec("pt").conventions.business_article_skips_word_classes)   # True
```

The business-day convention changes one reading in Portuguese. "em um dia útil" counts one business day after the anchor. A bare "um dia útil" is the article of a general statement, so it reads no date:

```python
from datetime import datetime
from chronologia import extract_timespan

anchor = datetime(2017, 6, 27, 13, 4)
print(extract_timespan("em um dia útil", "pt", anchor).span.start_datetime.date())   # 2017-06-28
print(extract_timespan("um dia útil", "pt", anchor))                                 # None
```

## The marker families

A `marker_<role>.voc` file holds the words of one grammatical role. The role name says what the engine does with the words. Most roles are a connector between two parts of a date ("of", "at", "in", "ago"). The families below change a reading in a way that is easy to miss.

**The every family.** `marker_every.voc` holds "every" and "each". A season or a weekday that follows one of these words names a repeated event, so the span reader returns no single date. The recurrence reader takes the phrase instead.

```python
spec = load_lang_spec("en")
print(sorted(spec.connectors["every"]))           # ['each', 'every']
print(extract_timespan("every summer", "en", anchor))   # None
```

**The concessive family.** `marker_concessive.voc` holds a focus particle such as "even". A season right after the particle is the unlikely case, not a point in time, so it reads no date. The related files add words between the particle and the season (`marker_concessive_lead.voc`), words after which the particle has another sense (`marker_concessive_not_after.voc`) and a clause opener such as "even if" (`marker_concessive_clause.voc`). A year or a relative word keeps the reading.

```python
print(sorted(spec.connectors["concessive"]))             # ['even']
print(extract_timespan("in summer", "en", anchor).span.start_datetime.date())        # 2017-06-01
print(extract_timespan("even in summer", "en", anchor))                              # None
print(extract_timespan("even this summer", "en", anchor).span.start_datetime.date()) # 2017-06-01
```

**The habitual family.** A word of `marker_recur_habitual.voc` stands for "on every" before a weekday. Portuguese writes "ao sábado", and the recurrence reader returns a weekly rule. A language with `habitual_weekday_<n>.voc` limits the marker to those weekday forms (Russian "по вторникам", Danish "om mandagen"). `marker_habitual_adverb.voc` holds frequency adverbs such as "nunca" and "sempre". A clause that has one of them states a custom, so a holiday name in it gets `Reason.HABITUAL`. `refuse={Reason.HABITUAL}` drops that reading.

```python
from chronologia import Reason, extract_recurrence

print(extract_recurrence("ao sábado", "pt", anchor).recurrence.freq)       # WEEKLY
print(sorted(load_lang_spec("pt").connectors["habitual_adverb"]))          # ['nunca', 'sempre']
print(extract_timespan("na consoada", "pt", anchor).span.start_datetime.date())   # 2017-12-24
print(sorted(extract_timespan("nunca falta na consoada", "pt", anchor).reasons))   # [<Reason.HABITUAL: 'habitual'>]
print(extract_timespan("nunca falta na consoada", "pt", anchor, refuse={Reason.HABITUAL}))   # None
```

**The direction files.** `marker_past.voc` and `marker_future.voc` hold the words that give a counted offset its direction. Two optional files limit them. A word of `marker_postposed_direction.voc` follows its count, and no other word of the locale can. A word of `marker_day_count_only.voc` takes a count of days and no other unit.

**The refused day.** `marker_refused_day.voc` holds a phrase that contains a day word and names no day. The reader keeps the phrase as one token, so no construction takes the day word out of it.

```python
spec = load_lang_spec("kab")
print(sorted(spec.connectors["refused_day"]))                     # ['seld uzekka']
print(extract_timespan("uzekka", "kab", anchor) is None)          # False
print(extract_timespan("seld uzekka", "kab", anchor) is None)     # True
```

**The minute noun.** `marker_minute_noun.voc` holds the noun after the minutes of a clock. It works with a `clock_time` order in `lang.json` that names it and has `HOUR CLOCKDIR MINUTE` in this sequence, such as the Kabyle `at? HOUR CLOCKDIR MINUTE of? minute_noun MERIDIEM? ZONE?`. With this file, an order with the minutes first ("ten minutes past five") or with a word between the hour and `CLOCKDIR` ("five o'clock and ten minutes") does not match. Add the file and the order together. With the order alone, the locale does not load. With the file alone, no order takes the noun, and a locale that already reads clocks or lengths with this noun can lose them or read a wrong time. Some locales name `minute_word` (`marker_minute_word.voc`) in their orders instead. It lets the clock take the noun and does nothing else: the rules of this section are only for `minute_noun`. Use one of the two in a locale. `CLOCKDIR` is a word of `clock_dir_past.voc` or `clock_dir_to.voc`. Do not add the file and the order when the word of `clock_dir_to.voc` also joins a range ("5 to 10 minutes"): the range then reads as a clock.

The same noun is often a unit of length too, in `unit_minute.voc`. After an hour, a `CLOCKDIR` word and a number of minutes, with no punctuation between them, it belongs to the clock. The clock can not be later than 24:00. In Kabyle, `extract_duration` then reads no length from it. Test this in each new locale. The Kabyle limits are in [the Kabyle page](languages/kab.md).

A `CLOCKDIR` word can also join two counts: "five and ten minutes". List such a word in `marker_count_and.voc` too. In Kabyle this is "d", and not "u". With the minute noun, a word of `marker_count_and.voc` makes a clock in four cases only:

- A word of `marker_at.voc` stands directly before the hour. A word that is also in `marker_count_and.voc`, such as the Kabyle "d", does not count here.
- The hour is a word of `marker_clock_hour.voc`. That file holds the words that name an hour and no count, such as "lxemsa" (five o'clock) beside "xemsa" (five). A locale without such words does not need it. List each spelling that writers use: each letter must be the same, and the number words can accept more spellings.
- A part of the day follows the noun: a word of a `clock_meridiem_*.voc` or `daypart_*.voc` file, with or without a word of `marker_of.voc` before it. An article or punctuation before the part of the day is not accepted.
- The clock is in a range. A word of `marker_to.voc` or `marker_until.voc` comes before the clock in its sentence, or comes after it with no word of `marker_from.voc` between them.

```python
clock = extract_timespan("seg lxemsa ar ssetta u ɛecra n dqayeq", "kab", anchor).span
print(clock.start_datetime.time(), clock.end_datetime.time())      # 05:00:00 06:11:00
print(extract_timespan("semmus d mraw n dqayeq", "kab", anchor))   # None
print("lxemsa" in spec.connectors["clock_hour"])                   # True
```

The range ends at 6:10, and its last minute is part of it.

### How a veto reads the data

A veto is a short function of the matcher. It never holds a word of any language. It asks the loaded spec for a connector set and tests the tokens against it. The concessive veto asks for `spec.connectors["concessive"]`, looks at the words before the season and refuses the match when one of them is in the set. So a language gains or loses a veto by gaining or losing a word in a `.voc` file. To keep a veto from firing on a phrase, remove the word from the file. To add the veto for a language, create the file with a cited word.

## The words that join or part two times

"At 8 in the cinema tonight" has a clock and an evening. The [constraint core](architecture.md#the-constraint-core-facts-groups-solve-choose) decides whether they are one event, and it knows no word of any language. It reads the words between the two times from these files. Without a file, the locale still loads, and the sentence reads wrong:

| File | What its words say | Example | Without the words |
|---|---|---|---|
| `clause_place_lead.voc` | a place or company follows, and the clause goes on | English "at 8 in the cinema tuesday evening" is Tuesday 20:00 | 08:00 |
| `clause_determiner.voc` | the noun of the place follows | English "at 8 at my place tonight" is 20:00 | 08:00 |
| `clause_reminder.voc` | the text is a reminder, so a day behind a topic word belongs to the thing | English "remind me at 9 for the exam on friday" is the next 9 o'clock | Friday 09:00 |
| `clause_request_topic.voc` | the time of a thing follows | English "email the team at 4 pm about the trip on friday" is today 16:00 | Friday 16:00 |
| `clause_reminder_bound.voc` | a limit follows, and the evening belongs to it | English "remind me at 8 to shower before the concert tonight" said at 07:00 is 08:00 | 20:00 |
| `marker_exclusion.voc` | the time behind it is left out | English "at 9 except tonight" said at 07:00 is 09:00 | 21:00 |
| `clause_subordinator.voc` | a clause of its own follows | English "call me tomorrow if the meeting is at 9" is tomorrow, the whole day | tomorrow 09:00 |
| `clause_postposition.voc` | the same as `marker_exclusion.voc`, behind the noun | Turkish "saat 9'da bu akşam hariç" said at 07:00 is 09:00 | 21:00 |
| `marker_goal.voc` | the new time of a thing follows | German "verschiebe das Treffen um 10 auf heute Nachmittag" is 10:00 | 22:00 |
| `marker_planned_for.voc` | an ordinal behind it is a day | English "a table for the nineteenth at 8" is the 19th at 08:00 | the next 8 o'clock |
| `marker_neuter_day_lead.voc` | an ordinal in the neuter behind it is a day | Russian "на пятое в 9" is the 5th at 09:00 | the next 9 o'clock |
| `clause_day_genitive.voc` | the digits before it are a day | Russian "24-го в 23:00" is the 24th at 23:00 | today 23:00 |
| `clause_distal.voc` | the day is not today | French "ce jour-là à 15h" gives no clock on today | today 15:00 |

The times without a date are for a text said on Tuesday 27 June 2017 at 13:04, where the table gives no other time.

Some words open a topic and also something to do: Portuguese "de" and Swedish "att". Put such a word in `clause_request_deed.voc`, and not in `clause_request_topic.voc`. Then "lembra-me às 9 de ligar à mãe esta noite" is 21:00. With "de" in the topic file, the evening belongs to the thing, and the reminder is at 09:00.

Two more files part two times: `clause_contrast.voc` ("but") and `clause_choice.voc` ("or"). [Adding a language](adding-a-language.md#clock-landmarks-and-dayparts) says what belongs in each file and which words to leave out. Test a word with a sentence that it joins and with a sentence that it parts.

```python
from chronologia import explain

for text in ("at 8 in the cinema tonight", "dentist at 3, tonight we party"):
    span = extract_timespan(text, "en", anchor).span
    reasons = [left.reason for left in explain(text, "en", anchor).left_out]
    print(span.start_datetime.time(), reasons)
# 20:00:00 []
# 15:00:00 ['in another clause']
```

To see what the core did with a sentence, read [`left_out`](architecture.md#a-time-that-the-reading-leaves-out): a wrong reason there often names the missing word.

## The testing doctrine: a corpus first

The contract this module is held to is not "the internals do X". It is "a sentence that a human would say resolves to the right span." So the tests are a **corpus** of hundreds of natural phrases. Each asserts the exact span. Hand work or independent date arithmetic derives the expected value, and it never touches the engine.

A test never pins the engine's own output as the expected answer (that would only prove the code equals itself). When you add a language or a construction, add corpus cases in the same spirit. Write real sentences, and write cases that *break* the parse, not only the happy path.

## The corpus convention (and the cross-language parity contract)

A language opts into span-native extraction by shipping a **corpus package** at `test/nl_corpus_<code>/`. It is a directory of parametrised `test_nl_*.py` modules. Each case is a real sentence that asserts the exact span, with the expected value derived by hand. `test/test_language_parity.py` is the structural guard over that convention.

It is **discovery-based**: it finds corpus packages by directory name, with no hardcoded language list. So a language lands its package and is validated automatically. Parallel branches never collide on that file. It enforces three things per discovered corpus:

- the corpus backs a real `locale/<code>/lang.json`.
- the corpus collects **at least 100 cases**.
- every non-reference corpus ships a **semantic-parity block**. It is `nl_corpus_<code>/parity.py`, a `PARITY` list of `(<code> phrase, English phrase)` pairs. Every pair resolves to the **same span** in that language as in the English reference corpus.

The reference language `en` is exempt from the parity-block requirement. It *is* the reference the others are measured against. Languages whose locale predates the convention have no package. Adding one opts them in.

---
[← How the extraction pipeline works](architecture.md) · [Home](index.md) · [Language coverage →](language-coverage.md)
