# Adding a language

<!-- agent-hint
covers: the steps for teaching chronologia a new language with word lists and a test corpus
source: chronologia/locale/en/lang.json, chronologia/extract/schema.py, chronologia/extract/numlayer.py, test/test_language_parity.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/adding-a-language.md
see: docs/extraction.md, docs/languages/index.md
-->

This page answers: how do I teach chronologia a new language without writing Python?

**Who this is for:** you speak a language chronologia does not yet read well, and you would like it to. You do **not** need to be a programmer. Adding a language is mostly *editing small lists of words in plain text files*. Each file holds one idea, such as "the words my language uses for January" or "the words that mean *next*". If you can use a text editor and you know your language, you can do this.

**What you will produce:** a folder, `chronologia/locale/<your-language-code>/`, holding those little word lists and one small settings file. When you are done, chronologia will understand phrases like *"next Friday"*, *"3 days ago"*, or *"5 June 2027"* written in your language.

**How long it takes:** a first, useful version, months, weekdays, and the common "next / last / in / ago" phrases, is an afternoon's work. You can stop there and it will be genuinely useful, then come back and add more later.

**The one rule that matters most:** every word you add must come from a *real source*. A source is a dictionary, a grammar book or your own knowledge as a native speaker. Note the source in the file. This is how the project stays trustworthy. We come back to it near the end, but keep it in mind from the start.

> Already a developer and just want the terse reference? The
> ["How a language works"](locale-data.md) section of the locale data page is the
> compact version. This page is the friendly, step-by-step one.

---

## What a "locale" is

A **locale** is one folder that holds everything chronologia needs to read dates in one language. It lives here:

```text
chronologia/
└── locale/
    ├── en/          ← English
    ├── ms/          ← Malay
    ├── de/          ← German
    └── <your code>/ ← the folder you will create
```

The folder name is your language's short **code**, the standard two-letter (or three-letter) ISO 639 code. English is `en`, Malay is `ms`, German is `de`, Kabyle is `kab`. If you are not sure of yours, search "ISO 639 code" plus your language's name.

Inside that folder is a **pile of small text files**. Almost all of them end in `.voc` (short for *vocabulary*). Each `.voc` file is a list of the words your language uses for **one single idea**. There is one more file, `lang.json`, which holds a few settings. That is the whole locale. Here is a real, small one, Kabyle:

```text
chronologia/locale/kab/
├── lang.json          ← the settings file (one per language)
├── month_1.voc        ← words for January
├── month_2.voc        ← words for February
│   … (through month_12.voc)
├── weekday_0.voc      ← words for Monday
│   … (through weekday_6.voc)
├── unit_day.voc       ← words meaning "day"
├── unit_week.voc      ← words meaning "week"
├── named_day_0.voc    ← words meaning "today"
├── named_day_1.voc    ← words meaning "tomorrow"
├── named_day_-1.voc   ← words meaning "yesterday"
└── marker_and.voc     ← the connecting word "and"
```

Nothing about *how dates work* lives in these files. The clever part, knowing that "3 days ago" means subtract three days, is shared code that every language reuses. Your files only supply **the words**. That is why no programming is needed: you are translating a vocabulary, not writing logic.

---

## The `.voc` file explained

A `.voc` file is the simplest thing imaginable: **one phrase per line**. Here is the real English file for January, `en/month_1.voc`:

```text
january
jan
ianuariis
```

These are three surfaces that all mean the first month. A **surface** is "a way of writing the word". The three are the full name, the common abbreviation and an old Latin form. When someone writes any of these, chronologia knows they mean month 1.

The rules for a `.voc` file are short:

- **One surface per line**. If your language writes January two ways, put both, each on its own line.
- **Lowercase**. Write everything in lowercase. chronologia lowercases the text it reads before matching. So `January` and `january` are the same to it. Writing lowercase keeps the files tidy and consistent.
- **Multi-word surfaces are fine**. A phrase like `hari ini` (Malay for "today") or `day after tomorrow` goes on one line, spaces and all.
- **Lines starting with `#` are comments**. They are notes for humans and are ignored by chronologia. This is where you write your **source** (more on that below). For example:

```text
# Month names from the Dewan Bahasa dan Pustaka standard dictionary.
# Confirmed by a native speaker (your name here), 2026.
januari
```

That is genuinely all there is to a `.voc` file. The *name* of the file tells chronologia which idea the words belong to, `month_1.voc` for January, `weekday_0.voc` for Monday, and so on. The next sections give you the exact list of file names to create.

---

## Tier 1, make it read dates at all

Start here. This tier gives you a language that can already read months, weekdays, "today / tomorrow / yesterday", and "in N days / N days ago". It is a real, shippable language on its own.

Create the folder `chronologia/locale/<your code>/` and, inside it, these files. The **left column is the exact file name**. The name is not decoration. It is how chronologia knows what the words mean, so copy it exactly.

### Months (12 files)

| File | Put in it |
|---|---|
| `month_1.voc` | your words for January |
| `month_2.voc` | February |
| … | … |
| `month_12.voc` | December |

One file per month, numbered 1 to 12. Each holds the month's name (and any common short form) in your language, one per line.

### Weekdays (7 files)

| File | Put in it |
|---|---|
| `weekday_0.voc` | Monday |
| `weekday_1.voc` | Tuesday |
| … | … |
| `weekday_6.voc` | Sunday |

Note the numbering: **Monday is 0**, Sunday is 6. (This matches the way most of the world's calendars count, and chronologia's shared code. If your culture starts the week on Sunday, do not worry. That is a *setting* that you flip in `lang.json`, not a change to these file names.)

### The unit words (the "day / week / month / year" nouns)

| File | Put in it |
|---|---|
| `unit_day.voc` | your word(s) for "day" |
| `unit_week.voc` | "week" |
| `unit_month.voc` | "month" (the noun, e.g. in "3 months ago") |
| `unit_year.voc` | "year" |
| `unit_hour.voc` | "hour" |
| `unit_minute.voc` | "minute" |

These are the nouns that appear in phrases like "3 **days** ago" or "in 2 **weeks**".

### The direction markers (this is what makes "ago" vs "in" work)

| File | Put in it |
|---|---|
| `marker_past.voc` | the word that points **backwards** in time, English "ago" |
| `marker_future.voc` | the word that points **forwards**, English "in" / "hence" |

These two are important and subtle, so here is why they matter. chronologia never guesses direction. In "3 days ago", the word *ago* is what tells it to subtract. You list here whatever word your language uses for that, and the shared code does the rest. Malay uses `lepas` for the past and `lagi` for the future. You do not write any "subtract" logic. You just name the word.

### The "next / last / this" markers

| File | Put in it |
|---|---|
| `marker_next.voc` | "next" (as in "next Friday", "next week") |
| `marker_last.voc` | "last" (as in "last Tuesday") |
| `marker_this.voc` | "this" (as in "this week") |

### The named days (today / tomorrow / yesterday)

These are single words that name a day by how far it is from *today*. The number in the file name is that offset in days: `0` is today, `1` is tomorrow, `-1` is yesterday.

| File | Put in it |
|---|---|
| `named_day_0.voc` | "today" |
| `named_day_1.voc` | "tomorrow" |
| `named_day_-1.voc` | "yesterday" |
| `named_day_2.voc` | (optional) "the day after tomorrow", if your language has one word for it |

### The settings file `lang.json`

Finally, one small settings file. The gentlest way to make it is to **copy an existing one and edit it**. A good starting point is Malay (`ms/lang.json`). It is compact and covers the common cases. `lang.json` is explained in its own section below. For Tier 1 you can copy Malay's and change very little.

That's Tier 1. With those files in place, chronologia can already read months, weekdays, "today/tomorrow/yesterday", relative offsets, and simple calendar dates in your language.

> **A note on numbers**. In "3 days ago", the `3` is a *digit*. Chronologia
> reads digits directly in every language, no setup needed. If you also want it
> to read the *spelled-out* number ("three days ago"), that needs one extra
> piece, the number backend, covered in [its own section](#numbers-digits-vs-spelled-out-words).
> You can skip it. Digits work regardless.

---

## Tier 2, times of day and clocks

Once dates work, you can teach clock times and parts of the day. These are optional. Add them when you're ready.

### Clock landmarks and dayparts

| File | Put in it |
|---|---|
| `clock_landmark_0.voc` | "midnight" (0 minutes past midnight) |
| `clock_landmark_720.voc` | "noon" / "midday" (720 minutes = 12:00) |
| `daypart_morning.voc` | words for the morning band |
| `daypart_evening.voc` | words for the evening band |
| `daypart_night.voc` | words for the night band |
| `marker_day_or_longer.voc` | (optional) every form of the nouns for a day, 24 hours, a week, a month and a year, from their inflection tables: Danish `dagen`, `dagene`, `ugerne`. Only one rule reads it: a night word whose band starts at midnight takes 21, 22 and 23 as its hour with no day beside it (`om natten klokken 23`) where the locale has this file and the text has none of its words unread. `på den sidste dag om natten klokken 23` gives no time. Leave the file out if the list is not complete |
| `marker_minutes_to_after.voc` | (optional, with `marker_minute.voc`) the words that "ten minutes to six" follows as a clock time, where the word "to" also ends a range. Behind any other word it is a length and a time: English `delayed 30 minutes to 8 pm` is 20:00. The start of a clause and a day word need no entry |
| `marker_minute_article.voc` | (optional) article forms that are never a minute after the o'clock word. In German `um 8 Uhr ein`, `ein` is no minute, because the numeral that stands alone is `eins` |
| `clause_clock_led.voc` | (optional) words that make a lone hour a clock only behind a clock lead or an article, or at the start of the text, or behind a day when no other word follows: Serbian `časova` in `u 8 časova`, and not in `radim 8 časova`. An ordinal with one of them is never a clock: `3. čas` is the third lesson |
| `clause_clock_follow.voc` | (optional) words that can follow a clock time with minutes and that no number counts: prepositions, conjunctions, articles. A clock of `lead_orders` or `hour_word_orders` with minutes and no part of the day reads only before one of these words, a day word or the end of the clause. Spanish `a las tres treinta en casa` is 03:30, and `a las tres treinta sillas` is 03:00. The list also ends the hour of a numbered day: Spanish `el 24 a las 9 en casa` is the 24th, and `el 5 a las 3 chicas` is not the 5th |
| `marker_day_article.voc` | (optional) words before the number of a day with no month, for the order `day_article ORD` of `month_day_ref`, which also stands in `closed_orders`: French `le` in `le 24 à 23h`. The order reads only beside a clock |
| `clause_day_excluder.voc` | (optional, with `marker_day_article.voc`) words directly before such a day that leave it out: Catalan `menys` in `cada dia menys el 24 a les 9`, and `no`. Only this rule reads the list, so a word that is also "minus" may stand in it |
| `clause_minute_follow.voc` | (optional, in place of `clause_clock_follow.voc`) the same words, where an ordinal before one of them stays a word. Russian `или` ends the minutes in `в шесть тридцать или в семь`, and `купить первый или второй том` keeps its ordinals |
| `clause_number_join.voc` | (optional, with `clause_clock_follow.voc` or `marker_counted_dose.voc`) words that join two numbers which count the same thing. In Spanish `a las tres treinta o cuarenta personas`, the numbers are no minutes |
| `clause_count_tail.voc` | (optional, with `clause_clock_follow.voc`) words that end a count after a joining word: Spanish `ciento` in `20 por ciento` and `pico` in `treinta y pico invitados` |
| `clause_hour_ordinal_ending.voc` | the ending of an ordinal that names the hour behind "after", where another ending names the day of the month: Polish `ej` in `po piątej` (after five), and not `po piątym` (after the fifth) |
| `clause_day_number_tail.voc` | a word behind a number that makes it the day of the month: Lithuanian `dienos` in `po 15 dienos`, Polish `tego miesiąca` |
| `clause_day_number_article.voc` | the article joined to the front of a number word that is the day of the month: Hebrew `ה` in `אחרי החמישה עשר` |
| `clause_hour_article.voc` | (needed with `clause_clock_follow.voc` for a clock with minutes) the article of an hour above one, alone or joined to its preposition. Spanish `las`, Galician `as` and `ás` |
| `clause_dated_at.voc` | (optional) the clock prepositions that hold an article and open a clock after a day of the month. A bare number after a month and an article is a day of the month, and these words cancel that rule when the month has its day. They do so only when that date is the one time in the text, with no range word and no word for "after". Italian `alle` in `il 5 giugno alle 9` |
| `clockless_daypart_<band>.voc` | (optional) words for a part of today that are read only where they are the only time in the text, as Croatian `večeras` (this evening). A known evening word keeps a bare hour as it is written, so `u 8 igra Hajduk večeras` would be 08:00. The band is the band of a `daypart_<band>.voc` file |
| `clock_meridiem_pm_open.voc` | (optional) words for a part of the day after noon that has a start and no end. They read as the words of `clock_meridiem_pm.voc`, and they also hold each hour from 13 to 23. Add a word only with a dictionary that gives its start and no end. Romanian `după-amiaza` is "de la ora 12 înainte" (from 12 o'clock onwards), so `la ora 18 după-amiaza` is 18:00 |
| `clock_meridiem_am_digit.voc`, `clock_meridiem_pm_digit.voc` | (optional) the international `am` and `pm`, in a language that says the half of the day with words of its own. They stand behind a clock in digits, "9:30 am", and say nothing about the spoken clock. Two bare numbers stay a count: Polish "od 10 do 12 stron" is ten to twelve pages. Each word stands in one file only, so not in `clock_meridiem_am.voc` too |
| `marker_clock_as_written.voc` | (optional) a word behind a digit clock with minutes that leaves the clock as it is written, where the word also has another meaning, so that it cannot go into `clock_meridiem_am.voc`: German `am`. "9:30 am" is 09:30, and "um 8 am Abend" is 20:00 |
| `marker_meridiem_named_hour.voc` | (optional) words of `clock_meridiem_am.voc` that belong to the hour that is said, not to the time that is meant. "A quarter to twelve" beside one of them is 23:45, and beside a word for the morning it is 11:45. List a mark such as Hindi `am`, and a word for the small hours such as Asturian `madrugada`. Leave out a mark that the locale also lists with dots (`a.m.`), and a word whose `daypart_*.voc` band holds 01:00 |
| `clause_counted_meridiem.voc` | (needed with the clock order `na HOUR MERIDIEM ZONE?`) words for a part of the day that 2, 3 and 4 also count. Russian `на 3 дня` is three days, so it gives no clock. With this file, an hour with a part of the day and no preposition (`HOUR MERIDIEM ZONE?`) is a clock only at an end of a range: `с 9 утра до 6 вечера` |
| `clause_counted_meridiem_hour.voc` | (optional, with the flag `minute_needs_zero`) the parts of the day that 2, 3 and 4 also count, each with the hours that are said with it, as `3 дня`. A minute that ends in 2, 3 or 4 is read before such a word only behind these hours, and only when the word ends the clause: Russian `в пять тридцать три дня` is 17:33. `в пять тридцать три дня в неделю` and `в семь тридцать два дня подряд` read only the hour |
| `clause_hour_ending.voc` | (optional, with `clause_counted_meridiem.voc`) the endings of an hour said as an ordinal. Ukrainian `у` in `на шосту ранку`. Also the case ending that makes a number word an hour: Turkish `de` in `her sabah yedide` |
| `clause_place_lead.voc` | (optional) the words that open a phrase of place or company between a clock and a later part of the day: English `in`, `at`, `with` in "at 8 in the cinema tonight". Leave out a word that often makes a preposition with the noun behind it (French `en` in "en attendant ce soir"), or that opens an exception (French `à` in "à part ce soir"; list `à la` and `à l`), or that also names a topic (Norwegian `på` in "minn meg på konserten"). Add a sentence for each word to `test/place_leads.tsv` |
| `clause_place_phrase.voc` | (optional) whole phrases of place or company, where the first word also opens another phrase: Croatian `na trgu` (in the square) beside "na koncert" (to the concert), and `za dvoje` (for two). Add a sentence for each one to `test/place_leads.tsv` |
| `clause_relative_phrase.voc` | (optional) phrases of a part of the day that also open a relative clause with a day word: German `an dem morgen` in "der Tisch, an dem morgen gegessen wird", where "morgen" is tomorrow. Behind a comma, or before a part of the day, such a phrase is no part of the day |
| `clause_request.voc` | (optional, where the word "to" of a range also marks a verb) a verb and its person that open a request: English `remind me`. In "remind me at 8 to call mum tonight" the range word ends no range, and "tonight" belongs to the clock |
| `clause_determiner.voc` | (optional, with `clause_place_lead.voc`) the articles and possessives that may stand before the noun: English `my` in "at 8 at my place tonight". Leave out a word that is also an object pronoun: "at 9 with her except tonight" excludes the evening |
| `clause_postposition.voc` | (optional, where such words stand behind the noun) the words for "except", "instead of", "because of", "before" and "after": Turkish `hariç`. In "saat 9'da bu akşam hariç" the evening does not belong to the clock |
| `clause_request_topic.voc` | (optional, with `clause_request.voc` or `clause_reminder.voc`) words that give the time behind them to a thing: English `for`, `about`, `regarding` in "remind me at 8 to buy wine for tonight" |
| `clause_request_deed.voc` | (optional, with `clause_reminder.voc`) words behind a request to remind that open something to do or a told clause: Portuguese `de` in "lembra-me às 9 de ligar à mãe esta noite", which is 21:00. A word that can also mean "about" stands here only. Add the word for "that" when `clause_subordinator.voc` does not hold it |
| `clause_contrast.voc` | (optional) the word that opens a clause against the one before it: English `but` in "tomorrow we rest but at 9 we work" |
| `clause_subordinator.voc` | (optional) the words that open a clause inside another one: English `that`, `if`, `because`. In "call me tomorrow if the meeting is at 9" the clock does not go to tomorrow. |
| `clause_choice.voc` | (where `marker_month_or.voc` is not possible) the word for "or": English `or`, Russian `или`. In "call me at 3 pm or on tuesday" the clock does not go to Tuesday |
| `clause_day_genitive.voc` | (optional) the ending that digits take in the genitive of a day: Russian `го` in "24-го в 23:00", which is the 24th at 23:00 |
| `clause_distal.voc` | (optional) the word behind a day that makes it another day than today: French `là` in "ce jour-là" |
| `marker_planned_for.voc` | (optional) words that name the time a thing is planned for: English `for`, German `für`. An ordinal behind one can be a day: "a table for the nineteenth at 8" |
| `marker_neuter_day_lead.voc` | (optional) prepositions behind which an ordinal in the accusative neuter beside a clock is a day: Russian `на`. "На пятое в 9" is the 5th at 09:00, and "на пятом в 9" names no day |
| `marker_dayparttoday.voc` | (optional) part-of-day words that name today by themselves: English `tonight`, Dutch `vanmiddag`, Kabyle `ṣṣbeḥ-a`. Each word also stands in the `daypart_*.voc` file of its band |
| `marker_thisdeixis.voc` | (optional) the word beside a part of the day that makes it the one of today: English `this`, Danish `i` in "i formiddag", Vietnamese `nay` in "chiều nay" |
| `marker_abbreviation.voc` | (optional) abbreviations with their closing dot, which ends no sentence: English `ca.`, Danish `kl.`. "Tomorrow ca. 9 pm" is one time |
| `clause_reminder.voc` | (optional, with `clause_request_topic.voc`) the forms of "to remind" and the noun for a reminder: English `remind`, `reminder`, German `erinnere`. A topic word counts behind one of them, so German `an` is no topic in "wir treffen uns morgen an der Schule" |
| `clause_reminder_bound.voc` | (optional, with `clause_reminder.voc`) words of limit or cause: English `before`, `because of`, German `wegen`. In "remind me at 6 to shower before the concert tonight" the evening belongs to the concert, so the clock reads as it does with no part of the day. Without this file the locale has no such rule |
| `clause_ring_once.voc` | (optional, where the word "to" of a range also counts minutes before the hour) the words of an alarm or a reminder: English `wake`, `alarm`, `remind`, Croatian `probudi`, Czech `budík`. An alarm rings once, so "wake me up every weekday 5 to 7 am" is 06:55, and "gym every weekday 5 to 7 am" is a range |
| `clause_not_hour.voc` | (optional) number words that are no hour of a clock, alone or with the word before them. Romanian `o` and `a doua`: `o seara` is an evening and `a doua seara` the second one, but `ora unu` is 1 o'clock. Portuguese `para dois` is for two people, because the hour is `duas` |
| `clause_not_lone_hour.voc` | (optional) the same where the hour stands alone, with no minutes and no part of the day. Polish `na 5` is a count or a setting, and `na 5 rano` is a clock |
| `clause_lead_hour_ending.voc` | (optional, with `marker_clock_lead.voc`) the endings of an ordinal hour behind a clock lead. Polish `ą`: `na piątą` is five o'clock, and `na piątym` is the fifth floor. A part of the day behind the hour lifts the limit |
| `clause_zone_word.voc` | (optional, with `clause_counted_meridiem.voc`) the prepositions and words that can name a time zone, such as Russian `по` in `по Киеву` and `времени`. The zone is not read, so an hour of that order gives no clock when the text holds one of them anywhere |
| `clause_unread_day.voc` | (optional, with `clause_counted_meridiem.voc`) the words for a day that no other file reads, such as Russian `среде` in `к среде`. An hour of that order beside one of them gives no clock, because it is not today |
| `clause_range_end_lead.voc` | (optional) the words that may stand between a `to` that is never `until` and the clock that ends its range: words of approximation such as `about`. Between a day and a clock with no day of its own, any other unread word there makes the `to` the sign of a verb or a preposition of place, and there is no range: `tomorrow to call mom at 8`. With a word of `clause_range_end_word.voc` between them the range stays. Articles, units, numbers, the `of` words and the word before one of them (`the start of`) do not need a row. Without the file every such `to` opens a range |
| `clause_range_end_word.voc` | (optional, with `clause_range_end_lead.voc`) the words that say that an end follows, such as `until`, `by` and `no later than`. One of them anywhere between the `to` and the clock keeps the range: `tomorrow to work until the meeting at 6`. A word too many only keeps a range that the rule would refuse, so the list may be long. Write a space for an apostrophe or a hyphen: French `jusqu` covers `jusqu'à` and `jusqu à` |
| `clause_hour_lead.voc` | (optional) prepositions joined to the article of an hour. The number after one is an hour when a date follows it: Italian `dalle 9 del 5 giugno alle 11`. A form that also opens a day stands with its hour: `dall una`, because `dall'8 giugno` is a day |
| `marker_clock_link.voc` | (optional) words that stand between the word for the clock and its hour (Danish `er` and `præcis` in *klokken er præcis fem*). The number after them is then no part of a length: `extract_duration` reads *klokken er fem en halv time* as 30 minutes, not five and a half hours. The file does not make the clock itself read |
| `clock_zone_<minutes>.voc` | zone names that only your language uses, one file for each offset in minutes (`clock_zone_60.voc` holds German `mez`) |

The international codes (`CET`, `EST`, `PST`, `JST`, `UTC` and others) are not words of a language. They are in the shared file `chronologia/data/zone_codes.tab` and need no `.voc` file. A language that lists the order slot `ZONE?` at the end of its clock orders reads them after a clock time ("um 18 Uhr CET"). The engine reads such a code only when the text writes it in capitals next to lower-case words, so a word of your language that equals a code ("est" in French) stays a word. A code that you list in `clock_zone_<minutes>.voc` is read in any case.

A **landmark** is a named clock instant. The number in the file name is the minutes past midnight. A **daypart** names a stretch of the day.

Here is the part that surprises people: **the hours are not the same in every language. You must not assume English's**. Spanish runs one *tarde* from noon until eight in the evening, across what English splits into afternoon and evening. German has six bands, and *Nachmittag* does not start at noon. Swedish and Norwegian have a *förmiddag* / *formiddag*, a late-morning band English cannot name in one word at all. So the bands are **data**, listed per language in `chronologia/dayparts.py`, and your job is to say what your language's bands actually are.

Two steps, then:

1. **Find your language's bands**. The `chronologia/dayparts.py` file holds the known bands. Each comes from the [Unicode CLDR day-period chart](https://www.unicode.org/cldr/charts/47/supplemental/day_periods.html), which lists them for many languages. If yours is there, add its rows the same way, citing the chart. If it is not, use your national dictionary or language academy and cite that instead. If you cannot find a source, leave the band out. An honest gap is much better than invented hours.
2. **Name the `.voc` file after the band**. A band that belongs to one language is registered under a key like `tarde_es` or `kveld_nb`, and the file is `daypart_tarde_es.voc`. Only a band shared by every language, English's plain `morning`, `afternoon`, `evening`, `night`, uses the bare name.

Two traps worth knowing before you write the files:

- **One word per surface**. A day-part surface has to be a single token. So a hyphenated or two-word name (French *après-midi*, Romanian *după-amiază*) cannot be listed. The tokenizer splits it. Those bands stay registered without vocabulary rather than being faked.
- **Watch for a word that already means something else**. Your day-part word may also be your word for *tomorrow* (Spanish *mañana*, German *morgen*) or for *noon* (Dutch *middag*). If you list it plainly, you break the reading that people mean. See the licensing note below.

[The words that join or part two times](locale-data.md#the-words-that-join-or-part-two-times) shows, for the files that the constraint core reads, one sentence each and its wrong reading without the file.

### When a daypart word is also another word

Spanish *mañana* is both "morning" and "tomorrow". If you list it plainly, "mañana" on its own stops meaning tomorrow. That is a silent, wrong answer, and this library does not ship wrong answers.

The fix is to **license the day-part reading positionally**: leave the bare `DAYPART` order out of your `daypart_ref` construction. So the word is read as a day-part only in a position where the other meaning cannot occur. Spanish says *esta mañana*, *por la mañana*, *de mañana*, always with a demonstrative, an article or a preposition. So those orders are listed and the bare one is not:

```text
"daypart_ref": {
  "orders": [
    "REL_MARKER DAYPART",   ← "esta mañana"
    "article DAYPART",      ← "por la mañana"
    "of DAYPART"            ← "de mañana"
  ]
}
```

Bare "mañana" then keeps its tomorrow reading, and "mañana por la tarde" still reads as tomorrow afternoon.

A second way is `marker_daypart_after_day.voc`. For one day-part word, use one way only: the second way needs the bare `DAYPART` order that the first way removes. List the day-part word in two files: in the `daypart_*.voc` file of its band, which gives it the band, and in `marker_daypart_after_day.voc`, which limits the place where it names the band. For a day-part word, the second file alone changes nothing. A band of your own, such as `daypart_morgen_nb.voc`, also needs its row in `chronologia/dayparts.py`. Without the row the file has no effect and no error shows.

The word before it decides:

- A word that is not in a `named_day_*.voc` file needs a word from such a file directly before it, such as *today* or *tomorrow*. Danish and Norwegian list *tidlig*, so *i morgen tidlig* is tomorrow morning and *for tidlig* is no date. It does not read after a weekday or a date: *lørdag tidlig* is the whole Saturday, with *tidlig* in the remainder.
- A word that is also in a `named_day_*.voc` file needs a weekday. Norwegian *lørdag morgen* is Saturday morning, and *morgen* alone is tomorrow.

The file can also hold a preposition that opens a day-part phrase. Asturian lists *de*, *d* and *del*, so *el llunes de mañana* is Monday morning, and *a partir de mañana* is from tomorrow. List such a word in `marker_of.voc` too, and keep the `of DAYPART` order of the first way. Do not put it in a `daypart_*.voc` file. It opens the day part only directly after a weekday or a word from a `named_day_*.voc` file, not after a date.

The second way does not read a word for tomorrow after *today*. For that, use the `after_day` rows of `number_fold` (below). German *heute Morgen* is this morning, and *morgen* stays tomorrow in all other places.

### The clock-fraction words and the convention flags

Here is the interesting part. Many languages say things like "half nine" or "quarter to ten". But **different languages mean different things by the same shape**, and chronologia will not guess. You *tell* it, with a setting called a **convention flag** in `lang.json`.

First, the fraction words:

| File | Put in it |
|---|---|
| `clock_fraction_30.voc` | your word for the "half" fraction |
| `clock_fraction_15.voc` | your word for the "quarter" fraction |
| `clock_dir_past.voc` | the word meaning "past" (e.g. "half **past** nine") |
| `clock_dir_to.voc` | the word meaning "to" / "before" (e.g. "quarter **to** ten") |
| `marker_clock_minutes_first.voc` | a word of `clock_dir_to.voc` that never stands after the hour: Portuguese "dez **para** sete" is 06:50, and "sete **menos** dez" keeps the hour first. The convention `bare_to_minutes` lists the numbers that it holds for |

An order slot `CLOCKDIR` binds a word from either direction file. The slot `CLOCKTO` binds only a word from `clock_dir_to.voc`. Use `CLOCKTO` in an order that puts the minutes before the hour, such as Portuguese `MINUTE CLOCKTO article? HOUR` ("dez **para** as três", 14:50). With `CLOCKDIR` there, the past word also binds, and "três **e** dez" gets a second reading as 10:03.

When the direction word is *spoken* ("half **past** nine"), there is no ambiguity. The flags below only decide what a **bare** fraction, one with *no* direction word, means in your language:

| Flag in `lang.json` | Set it to `true` if, in your language… |
|---|---|
| `bare_half_past` | "half nine" means **9:30** (English colloquial: half *past* nine) |
| `bare_half_to` | "half nine" means **8:30** (German/Dutch/Scandinavian: the half *before* nine, "halb neun") |
| `bare_quarter_to` | a bare quarter counts *toward* the coming hour (Hungarian/Estonian: "quarter nine" = 8:15) |
| `lone_twelve_noon` | a lone spoken twelve with no am/pm word and no part of the day is noon, not the next of noon and midnight (ruling 17). German sets it: "um 12 Uhr" is 12:00. A night word still gives midnight ("um zwölf Uhr nachts") |
| `clock_word_24h` | a clock with the clock word is the 24-hour clock, so ruling 17 does not read it as the next of two twelve-hour readings. German, French, Spanish, Catalan and Galician set it: "um 9 Uhr" and "à 9 heures" said at 13:04 are 09:00 on the next day. A clock with a fraction or a to/past offset ("halb drei Uhr", "trois heures et quart") keeps the ruling |
| `clock_word_minutes_24h` | the 24-hour count of `clock_word_24h` also covers minutes with a "past" word after the clock word. Catalan sets it: "les vuit hores i cinc minuts" is 08:05 |
| `landmark_minute_closes` | minutes with no direction word after a named hour are read only at the end of a phrase. French sets it: "à midi deux amis" names noon |
| `landmark_dir_minute_closes` | the same for minutes with a direction word. Italian sets it: "a mezzogiorno e venti persone" names noon |
| `bare_to_minutes` | the numbers that count minutes before a word of `marker_clock_minutes_first.voc` and an hour with no article. Portuguese and Spanish list 5, 10, 15, 20 and 25: "dez para sete" is 06:50, and the eight of "às oito para quatro" is no count of minutes. In digits, a number over 12 behind a word of `clause_hour_lead.voc` is an hour: "às 20 para 4" |
| `toward_hour_12h` | in a toward-the-hour system, renames the hour before one as *twelve* on the toward-hour path. A bare "half toward one" still resolves to the next of 00:30 and 12:30, whichever comes first after the anchor (ruling 17). The locales Slovenian, Russian, Polish and Czech set it |

Pick the one that matches how *your* language actually speaks. If none applies, because your language always says the direction word out loud, leave them all off (the default). The plain-language question to ask yourself is: *"In my language, does 'half nine' mean 8:30 or 9:30?"*, and set the flag accordingly.

### When the clock preposition also counts ("a las 3 vecinas")

In some languages the word before a clock hour also introduces a counted group: English "wave at 5 people", Spanish "a las 3 vecinas" (to the three neighbours), Dutch "om 3 mensen" (about three people). Two optional files let chronologia tell the two apart. Leave them out if your language has no such clash.

| File | Put in it |
|---|---|
| `marker_at_counts.voc` | the clock prepositions that also introduce a counted group ("at", "a", "om") |
| `marker_counted_noun.voc` | nouns that count people or things a clock never takes ("people", "vecinas", "mensen"), singular and plural, each gender. |
| `marker_year_counted_noun.voc` | (optional) more nouns that stop a year and no clock: `1000 residents` is a count, and `tomorrow at 9 visitors arrive` stays 09:00. A noun that often follows an hour belongs here, not in `marker_counted_noun.voc`. In a locale with `marker_clock_minutes_first.voc`, a number between that word and a noun of either list is no part of the clock: "às dez para três clientes" is 10:00 |
| `marker_counted_genitive.voc` | (optional) nouns for the same rule in a form that only a number asks for, such as the Russian genitive plural `жителей`. Before one of them a round hundred is a count also behind a preposition that opens a year: `с 2000 рублей`. Leave out a form that is a subject too, such as `человек` |
| `marker_year_lead.voc` | (optional) words that open a year and are in no list for "in", "since", "from", "until", "by", "before", "after" or "during". They keep the year before a counted noun: Macedonian `во 2000 луѓе`, Catalan `el 2000 persones`, English `prior to 1900 people used horses` |
| `marker_counted_dose.voc` | (only where the clock reader takes a number behind the hour as its minutes) nouns that count a dose of a medicine, plural, each case. German `um 10 Uhr zwei Tabletten` is 10:00 and not 10:02. A bare hour before one of them stays a clock: `um 8 Tabletten nehmen` |
| `marker_counted_one.voc` | (with `marker_counted_dose.voc`) counted nouns in a form that is only singular. Behind an hour only a one counts them: `um 8 Uhr 1 Tablette` is 08:00, and `um 8 Uhr 5 Spritze geben` is 08:05. Leave out a word with one form for both numbers, such as `Tropfen` |
| `marker_day_range_from.voc` | the words of `marker_from.voc` that open a range of days of the month and never one of hours (fr "du", it "dal", de "vom"). Behind a part of the day, a bare number after such a word is a day, so "la nuit du 24 à 23h" is no range from 24:00 |
| `marker_day_range_to.voc` | a range word that joins days of the month and never hours, so two bare numbers around it have no clock (fr "au" in "du 10 au 12", it "al" in "dal 10 al 12"). The first number must be the lower one. Behind a part of the day the start of a range is also no clock when such a word stands directly before its second number (pt "na noite de 24 para 25 às 23h"). It does not need the two files above |
| `marker_participle_aux.voc` | forms of the auxiliary that a word with a season reading follows as a past participle (fr "avoir" before "été") |

A bare hour behind one of those prepositions and directly before one of those nouns is read as a count. Any other word after the hour, a verb included, leaves the clock as it is ("a las 8 llegamos" is 08:00). The nouns also stop a year: `1000 people` is a count and no year, with or without `marker_at_counts.voc`. Cite a dictionary entry that shows the class of each noun in the file header, and keep the fetched page with your audit.

### When a month name is also a common word ("می")

Persian "می" is May and also the prefix of the continuous verb ("می کشد", it
takes). Put such a month word in `marker_month_homograph.voc`. A day or a year
beside the word still makes it the month ("۵ می ۲۰۲۰"). With no day or year,
the word is the month only after the month noun ("ماه می"), at the end of the
text or clause ("تا می"), or before "next", "last", "year", "until" or "and"
("می آینده", "می سال آینده", "از می تا ژوئن"). Leave the file out if your
language has no such clash.

Some words need a stricter rule. Czech "pro" is the short form of December and
also "for", so "next week" and a number can follow it with no month in the text
("pro příští týden", "pro 4 osoby"). Put such a word in
`marker_month_after_day.voc`. It is then the month only right after the ordinal
of the day ("5. pro 2026", "pátého pro"), or after a plain day number in
"24-pro", "24/pro" and "24 pro 2024".

When the other word also stands behind a preposition's place, as Romanian "mai"
(May, and "more" in "nu mai avem nimic", we have nothing more), use these files:

| File | Put in it |
|---|---|
| `marker_homograph_month.voc` | the month names that alone take the other sense. The word is the month beside a preposition, an article, a number or a year, next to another month, or behind "next", "last" or the word for "month" |
| `marker_homograph_month_short.voc` | the short month forms that are a frequent word: Romanian `noi` (Nov, and "we"). The word is the month only in a date ("15 noi"), in a list of months ("oct - noi") or as the whole input. `la noi` is "at our place" |
| `marker_homograph_month_day_ending.voc` | the endings of an ordinal behind a hyphen that make a day number of the digits: Bulgarian `ти` in `24-ти май` |
| `marker_homograph_month_rank.voc` | the articles in front of an ordinal, and the ordinals without one, that make it the other word in front of a further word: Romanian `al` in `al 2-lea mai mare` (the second largest) |
| `marker_homograph_month_count.voc` | words in front of a number that do the same: Romanian `cele` in `cele 3 mai mari orașe` (the three largest cities) |
| `marker_month_or.voc` | the word for "or" between two months or two counts: Romanian `sau` in `aprilie sau mai`, Italian `o` in `1500 o 2000 persone`. be, pl, ru and sl have no such file: there an ordinal before a word of a `.voc` file becomes a number, and a title such as `первый или второй том` loses its word |
| `marker_homograph_month_cue.voc` | words that make it the month when they stand right before it, and are in no other file: Danish `senest` in `senest maj` (May at the latest). With a capital the word stays a name: "det handler omkring Maj" |
| `marker_homograph_month_capital.voc` | the words of the first file that a capital inside a sentence makes the month: English `may` ("How was May?", "I may go") |
| `marker_homograph_month_no_cue.voc` | words that make it the other word when they stand right before it: Romanian `cel` in `cel mai bun` (the best), German `mit` in `treffen mit jan` (Jan the person). Two words of `marker_homograph_month_cue.voc` in front of it keep the month: Portuguese `mês de` in `mês de marco`. Only with this file does `extract_timespans` look for a cue in front of the word and a clock time or a part of the day: Romanian `luna` in `luna mai la ora 8` |
| `marker_homograph_month_no_daypart.voc` | the words of the first file that a part of the day right behind them does not make the month, except at the start of the text: Dutch `jan` in `vraag jan vanavond` (ask Jan tonight). Without this file the part of the day is a cue: Danish `koncert maj aften` |
| `marker_homograph_month_after.voc` | words that make it the month when they stand right behind it: English `weather` in `may weather`. An article does that only in front of an ordinal: `may the first` |

### Counting quarters toward the hour ("dos quarts de deu")

Some languages don't just shift the hour. They *count* how many quarters of the coming hour have already struck. Catalan's traditional **sistema de campanar** is the clearest case, and Catalan speaks it alongside the ordinary additive clock, so both have to work at once:

| Catalan | Time | Same time, ordinary clock |
|---|---|---|
| `un quart de deu` | 09:15 | `les nou i quart` |
| `dos quarts de deu` | 09:30 | `les nou i mitja` |
| `tres quarts de deu` | 09:45 | `les deu menys quart` |

The named hour is the one being *approached*, so the reading is `(hour − 1) + N×15` minutes, `un quart de deu` is quarter past **nine**. The hour before one is spoken as twelve, so `un quart d'una` is 12:15.

This is a different *shape*, not a flag: it needs its own word list and its own construction order.

| File | Put in it |
|---|---|
| `marker_quarters.voc` | your word for "quarter(s)" in this counting sense, all inflections (Catalan: `quart`, `quarts`) |

Then add the order to `clock_time` in `lang.json`, before the other clock orders:

```json
"at? QUARTS quarters of HOUR of? article? MERIDIEM? ZONE?"
```

`QUARTS` binds the count. Only one, two and three quarters exist. A fourth quarter is the whole hour, so the library refuses counts outside 1-3 and does not guess.

---

## Tier 3, the rich stuff

When the basics are solid, chronologia can read much more, each backed by its own `.voc` files and construction orders. You don't need any of this to contribute something useful, but here's where to look:

- **Seasons**: `season_spring.voc`, `season_summer.voc`, … (plus a `hemisphere` setting in `lang.json` for southern-hemisphere languages).
- **Eras**: "44 BC", "1492 AD": `marker_bc.voc`, `marker_ad.voc`. List the short marks there. List the full words ("before Christ", "antes de Cristo") in `marker_bc_name.voc`: they do not date a number across a comma, before a capital letter ("in 1998 before Christ Church closed") or after a clock word ("at 5 before Christ"). The [Unicode CLDR](https://github.com/unicode-org/cldr-json) file `ca-gregorian.json` gives the era names of a language. The shared grammar reads the mark after the year ("in the year 44 BC") and after a century. If your language writes the mark first (Turkish `MÖ 44`), add the orders `bc NUM` and `bc ORD CMUNIT` to `lang.json`, and list the case forms of the century word in `marker_century_case.voc`. If a century number without an ordinal mark is a count in your language ("3 yüzyıl", three centuries), set the guard `bare_number_counts_centuries`.
- **Weekends**: `special_weekend.voc` (and the `weekend_start` setting for languages whose weekend is Friday-Saturday).
- **Quarters, ISO weeks, decades, fuzzy periods** ("early 90s"), see the constructions in an existing full language like `en/lang.json`.
- **Holidays**: you do **not** list these by hand. Holiday names come automatically from the shared holidays engine once your language code is known to it. See [civil-holidays.md](civil-holidays.md).
- **Non-Gregorian calendars** (Islamic, Hebrew, …), use `month_<calendar>_<n>.voc`, e.g. `month_islamic_civil_9.voc` for Ramadan. See [calendars.md](calendars.md) for the calendar names.

The best way to learn Tier 3 is to open a mature language (`en`, `de`, `pt`) and copy the pattern for the one feature you want.

---

## Tier 4, recurrence ("every Friday", "the third Tuesday of every month")

A locale that stops at Tier 3 can read a single date. But it does not read a *repeating* one. "Every Friday", "daily at 9" and "the third Tuesday of every month" each name a rule, not a single day. That rule is the RFC 5545 `RRULE` grammar that [recurrence.md](recurrence.md) covers. This tier is what teaches your language the words that name a recurrence. The RRULE machinery itself is shared engine code, so, same as everywhere else in this guide, you are only supplying vocabulary.

### The `every` / `other` markers

| File | Put in it |
|---|---|
| `marker_every.voc` | "every" / "each" (as in "every Friday", "every 2 weeks") |
| `marker_recur_other.voc` | "other" / "alternate" (as in "every **other** week") |

### The concessive markers

A season word under a concessive focus particle ("même en plein été") names no date.

| File | Put in it |
|---|---|
| `marker_concessive.voc` | focus particle "even" that directly precedes the season phrase; a multi-word entry is allowed |
| `marker_concessive_lead.voc` | intensifier between the particle and the season ("plein", "midden") |
| `marker_concessive_not_after.voc` | words after which the particle is another word ("quand même") |
| `marker_concessive_clause.voc` | clause opener "even if" ("ook al", "चाहे"): every season word in its clause names no date |

### The frequency adverbs

Some recurrences are said as a single adverb rather than "every + unit":

| File | Put in it |
|---|---|
| `marker_freq_daily.voc` | "daily" |
| `marker_freq_weekly.voc` | "weekly" |
| `marker_freq_monthly.voc` | "monthly" |
| `marker_freq_yearly.voc` | "yearly" / "annually" |
| `marker_freq_biweekly.voc` | "biweekly" / "fortnightly", read as *every two weeks*, the more common sense (Merriam-Webster's usage note), not "twice a week" |
| `marker_freq_quarterly.voc` | "quarterly". Every three months |
| `marker_freq_joined.voc` | the frequency words that count periods when a number is written onto them: German `täglich` in `14-täglich` and `dreitäglich`, Dutch `maandelijks` in `driemaandelijks`. Without a row, `14-` before a frequency word gives no rule. Leave out an ending that names a length: German `-tägig` |
| `marker_freq_prefix.voc` | a word that changes the rhythm when a hyphen joins it to a frequency word: English `semi` in `semi-weekly`. The joined word gives no rule, unless another file lists it, as `marker_freq_biweekly.voc` lists `bi-weekly` |
| `marker_freq_workdays.voc` | a word or phrase that alone names every working day: Russian `по будням`, Ukrainian `щобудня`. An entry can have more than one word. Leave out a phrase that also names one certain day |
| `marker_recur_part_of_day.voc` | an adverb that names a part of every day: English `mornings`. With a clock it is a daily rule (`mornings at 8`), and behind a weekday it is a weekly one. Leave out a word that also names one certain day: German `abends` |
| `marker_oclock_sure.voc` | the words of `marker_oclock.voc` that also count hours, but name a clock behind a range: Dutch `uur` in `elke avond van 7 tot 9 uur`. Leave out a word that more often gives a length there: Spanish `horas` in `de 7 a 9 horas` |
| `marker_freq_weekends.voc` | the same for every weekend: Russian `по выходным`. `в выходные` stays out, because it also names one weekend |
| `marker_no_weekend_noun.voc` | a noun that turns such a weekend phrase into another one: Russian `данным` in `по выходным данным` (from the output data) |
| `freq_weekday_<n>.voc` | one word that alone names every such weekday: Ukrainian `щовівторка`, German `dienstags`. `<n>` is 0 for Monday |
| `marker_freq_interval.voc` | an interval that no reader takes: Finnish `välein` in `kahden viikon välein` (every two weeks). A weekday in the same text then names no weekly rule |
| `marker_freq_count.voc` | a count per month or year: `twice a month`, German `im Monat` in `einmal im Monat`. A weekday after it in the same clause names no weekly rule, and a weekday directly before it does not either |
| `marker_genitive_article.voc` | the article that turns such a word into the genitive of one day: German `des` in `im Laufe des Montags` |
| `marker_of_bare.voc` | the word of `marker_of.voc` that has no article in it, where `marker_article.voc` lists it too: Italian `di` in `due giorni prima di partire` |
| `marker_of_the_plural.voc` | "of the" before a plural noun, where the language writes it as one word: Portuguese `dos` and `das`, Italian `dei`. After a number it counts something and names no day, so `Em 2005, um dos alunos saiu` keeps the year. A language that writes two words (`of the`, `de los`) needs no such file: `marker_of.voc` and `marker_article.voc` give it. |
| `marker_needs_of.voc` | the words of `marker_before.voc` and `marker_after.voc` that need a word of `marker_of.voc` in front of their noun: Spanish `antes` in `dos días antes de la boda` |
| `marker_freq_except.voc` | "except" before such a word: Hungarian `kivéve`, Finnish `paitsi`. German uses `marker_exclusion.voc`. The word then names no rule |
| `marker_freq_closed.voc` | "not" or "closed" after the working days or the weekend: German `geschlossen` in `täglich, an Wochenenden geschlossen`. The daily rule then stays daily. Directly in front of "every day but Friday" it keeps the Friday: "closed every day but Friday" |

### The recurrence-specific markers

| File | Put in it |
|---|---|
| `marker_recur_once.voc` | "once" (as in "once a week") |
| `marker_recur_per.voc` | "per" (as in "twice per month") |
| `marker_recur_for.voc` | "for" (as in "every Monday **for** 6 weeks", bounds the rule with a `COUNT`) |
| `marker_until.voc` | "until" / "till" (as in "every Friday **until** June", bounds the rule with an `UNTIL`) |
| `marker_weekday.voc` | the class noun "weekday(s)" (as in "every weekday", distinct from any one named weekday). An entry can have more than one word: Spanish `día laborable`, French `jour de semaine` |
| `marker_weekday_count.voc` | the plural forms of the class noun that name a count ("5 weekdays of the month"), never an ordinal |
| `marker_clause_opener.voc` | words of `marker_on.voc`, `marker_in.voc` and `marker_at.voc` that can also open a clause, when `marker_article.voc` does not have them: French "a" is also the verb "avoir". "At 10 next week in the office" reads as the week, because a preposition stays in its clause; a word of this list does not |
| `marker_goal.voc` | (optional) the words that give the new time of a thing that moves, where the "to" of a range is another word: German `auf`. In "verschiebe das Treffen um 10 auf heute Nachmittag" the clock stays 10:00 |
| `marker_greeting.voc` | greetings that hold a word for a part of the day or for tomorrow ("good night", German `guten Morgen`). Their words name no time at the start of the text, after a break, and at the end of a clause directly behind a reading. In the middle of a clause they do ("a good night at 9"). A phrase that also starts a time expression stays out: French "bon matin" is in "de bon matin" |
| `marker_weekend.voc` | the class noun "weekend(s)" (as in "every weekend") |
| `marker_on_weekend.voc` | the forms of that noun that name a weekly rule after a word of `marker_on.voc` ("on weekends"). Leave out a form that names one weekend after an article ("el fin de semana") |
| `marker_recur_habitual.voc` | (optional) a habitual preposition some languages use instead of "every" before a weekday, Portuguese marks it with `à` / `às` / `ao` / `aos` ("**à** segunda" = "on Mondays, habitually") |
| `habitual_weekday_<n>.voc` | (optional) the weekday form that the habitual preposition takes, when only that form means "every". `<n>` is 0 for Monday. Danish puts `mandagen` here for `om mandagen`. Russian puts `вторникам` here for `по вторникам`. When the form can also name one certain day, set `habitual_weekday_ambiguous` in `lang.json`: the rule then needs a clock in the text or a phrase that is the whole text |

`special_weekend.voc` (Tier 3) and the weekday and month files (Tier 1) do double duty here. "Every weekend", "every Friday" and "the third Tuesday of November" all resolve through the weekday and month vocabulary that you already wrote. There is nothing to add for those.

With these files in place, chronologia reads these phrases in your language: "every Friday", "every other week", "daily", "once a week on Monday" and "the last Monday of May". It also reads the bounded forms "every Monday for 6 weeks" and "every Friday until June". Each resolves to the `Recurrence` object that [recurrence.md](recurrence.md) describes. Read that page to see what the rule looks like once your words are folded onto it.

---

## `lang.json` explained gently

`lang.json` is the one non-`.voc` file. It is a small **settings** file that tells chronologia which sentence shapes your language uses and a few calendar conventions. You will almost always start by copying an existing one.

It has four parts worth understanding:

**1. `tokenizer`**: three on/off switches for how text is chopped into words. Most languages leave them all `false`. The flag `split_contractions` splits words like French *l'année*. The flag `ordinal_dot` treats "3." as an ordinal, as German does.

The flag `dotted_date` reads the continental numeric date "15.06.2020" as one date. It belongs to every language whose everyday written date has that shape: German, Russian, Polish, Czech, Finnish, Turkish, Dutch and their neighbours. It does not belong to a language that writes the numeric date only with slashes.

**2. `constructions`**: this is the heart of it. A **construction** is a *recipe* for one kind of date phrase, and each recipe lists the **word order** your language uses. An order is a short sequence of **slots** and **connector words**. A slot is an uppercase name for "a thing that goes here".

A connector word is lowercase and matches a `.voc` file. Read the uppercase names as placeholders. For example, from Malay:

```text
"calendar_date": {
  "orders": [
    "DAY MONTH YEAR?",     ← "17 July 2026"  (day, then month, then optional year)
    "MONTH DAY? YEAR?"     ← "July 2026" or "July 17 2026"
  ]
}
```

- `DAY`, `MONTH`, `YEAR` are **slots**. Chronologia fills them from the numbers and month words in the sentence.
- A trailing `?` means "**optional**", `YEAR?` reads a year if one is present, but the phrase still works without it.
- A relative offset like Malay "3 days ago" uses the order `"NUM UNIT MARKER"`, a number, then a unit word, then a direction marker (`ago`). English says the marker differently ("in 3 days"). So English lists a different order. **The word order is the main thing you adjust for your language**. If your language puts the month before the day, list `MONTH DAY`. If after, list `DAY MONTH`. You are describing your grammar, not inventing it.

The safest approach is to copy the `constructions` block from the language closest to yours. Then reorder the slots inside each order to match how *your* language arranges the words. If a construction uses words your language doesn't have, just remove that construction. Chronologia checks on load that every recipe has the words it needs, and will tell you clearly if one is missing its vocabulary.

**3. `conventions`**: a handful of calendar facts:

- `week_start`: `"monday"` or `"sunday"`.
- `dmy`: `true` if your language writes day-before-month (15/06), `false` for month-before-day (06/15).
- `weekend_start`: first day of the two-day weekend, as a number with Monday=0. The value `5` is Saturday, for most of the world. The value `4` is Friday, for Israel and much of the Arab world.
- the clock flags from Tier 2 (`bare_half_past`, `bare_half_to`, …).
- `hemisphere`: `"south"` if seasons should be flipped, else leave it out.

**4. `number_fold`**: the number-folding settings. They turn spelled-out numbers ("three", "twenty-five") into digits before matching. A language that numtag reads (next section) needs only the object, and it can be empty:

```json
"number_fold": {}
```

The object lists what the `.voc` files cannot say. Every key is optional:

- `word_numbers`: rows `{"words": {word: value}, "ordinal": bool}` for words numtag does not read, as in `{"words": {"annen": 2, "annet": 2}, "ordinal": true}`.
- `ordinal_suffixes`: the lone suffixes of a digit ordinal. The tokenizer reads "21e" as "21" and "e", and a suffix in this list merges back into an ordinal.
- `phrase_numbers`: rows `{"words": "een paar", "value": 2}` for two words that name one number.
- `compounds`: rows `{"heads": {head: reading}, "tails": [...]}`. A word that is exactly a head and a tail splits into two tokens before range detection, so "morgenochtend" reads as "morgen" and "ochtend". `tails` can also be an object `{tail: reading}` for a tail that reads as another word: German "Montagmorgen" is "Montag" and "am morgen", because "morgen" alone is tomorrow. A word with a hyphen and a noun behind it is part of a name and stays whole: "Samstagabend-Film".
- `after_day`: rows `{"days": [...], "words": {word: reading}}` for a word that has another reading right after a day: German "heute Morgen" reads as "heute am morgen". A word after a comma keeps its own reading. `not_in_list_with` holds the days that make the phrase a list, as in "heute morgen und übermorgen".
- `fraction_counts`: rows that fold the count 1 and a fraction word into the fraction. A row names `word` and `value`. A row with `unit` makes the fraction word name that unit ("en kvart" is a quarter of an hour), unless the next word is in `not_before`.
- `h_clock_markers`: the words before which "21h30" is a clock time. Without a marker "21h30" is a duration.

Every row may carry a `source`, a string that cites where its data comes from: a dictionary entry, a corpus sentence, a numtag issue. The schema refuses any other key in a row, so a misspelt key is an error and not a silent default.

The fold also reads the `clock_fraction_*.voc`, `scale_*.voc`, `marker_since.voc`, `marker_until.voc`, `unit_*.voc`, `month_*.voc` and `currency*.voc` files of the locale. They tell a count from a year and keep the half of a clock hour a word.

If your language has no number fold, leave `number_fold` out. chronologia still reads digits, but not spelled-out number words. Nothing else in `lang.json` depends on it.

A few languages still name code with three other keys. `hook` points at a fold function, and a locale that sets it leaves `number_fold` out. `pre_hook` runs once on the whole token stream before range detection and number folding. `post_hook` runs once on the whole stream after the number fold, with the tokens and the language spec. French uses it to read "dans 2 heures moins 10 secondes" as one length:

```json
"post_hook": "chronologia.extract.numlayer_fr:fold_fr_hour_length"
```

---

## Numbers: digits vs spelled-out words

chronologia reads **digits** (`3`, `2027`, `15:30`) in every language with no setup at all. The only thing that needs help is **spelled-out** numbers, "three days ago" instead of "3 days ago".

Turning "three" into `3` is a separate, specialised job. Two kinds of number fold exist.

Most languages read their numbers through [numtag](https://github.com/TigreGotico/numtag). numtag keeps one lexicon file per language, with the source of every rule inside the file. A language reads through numtag when it has an entry in `NUMTAG_LANGS` in `chronologia/extract/numlayer.py`. A numtag lexicon alone is not enough.

The other languages (for example `sr`, `cy`, `ga` and `is`) read spelled numbers with a `numfold_*.py` module of chronologia's own, which owns its number words as closed tables.

**To read your language through numtag:** first make sure numtag ships a lexicon for it. Adding one is described in numtag's [adding-a-language guide](https://github.com/TigreGotico/numtag/blob/dev/docs/adding-a-language.md). Then add the language to `NUMTAG_LANGS` and add a `number_fold` object to its `lang.json` (compare `locale/ms/lang.json`).

**If your language has no number fold:** that is completely fine. Leave `number_fold` out, ship your language with digit reading only, and it still passes all its tests. Spelled-out number support is a good follow-up, not a blocker.

---

## Testing, how you prove it works

This is the most important section, and it is friendlier than it sounds.

chronologia follows a simple discipline: **you do not claim that your language works. You show it, with examples**. Every language has a folder of tests at `test/nl_corpus_<your code>/`. It holds *real sentences a person would say*, each paired with the exact date it should mean. The test runner checks that chronologia agrees. It is required: **a language must ship these examples.**

### What a green corpus does and does not tell you

A passing corpus means the engine returns the value the example says it should. It does not mean a speaker of that language has read the example.

Most locales are **unverified but internally consistent**: their expected values are derived by arithmetic independent of the parser. That arithmetic has been re-derived against implementations sharing no code with it, but the *phrases* have had no native reader. An unidiomatic sentence with a correct date attached passes every check the project can run alone.

A locale becomes verified when a speaker of it signs the corpus off. The reviewer is named where that has happened, with something a reader can go and check. Danish has one: @andlo, whose native review of the open questions in `docs/languages/da.md` is recorded there. Every other locale waits for a reader. Until a reader checks it, its corpus shows that the engine is self-consistent. It does not show that the engine understands the language.

Being a reviewer for a locale elsewhere in the organisation is not a record here. The name goes on this page when the person has read these files and said so where it can be cited.

This is why the vocabulary comment convention above asks for a name and not a verdict: "confirmed by a native speaker" is a claim about a person, and only a person can make it. No automated check, corpus frequency count or model reading may be written up as a native review. A speaker outranks every signal the project owns, which is precisely what makes the word worth protecting.

Two things make it approachable:

**1. The examples are just phrases and expected answers**. Here is a real one from the Malay corpus. You can see it's readable even if you don't code:

```text
("esok",           1)   # "esok" (tomorrow) should be 1 day after today
("semalam",       -1)   # "semalam" (yesterday) should be 1 day before today
("hari ini",       0)   # "hari ini" (today) should be today
```

You write the phrase in your language and the answer you *know* is right as a native speaker. That's the whole idea.

**2. The parity block proves the *meaning* matches English**. Alongside the examples, each language ships a small list called the **parity block** (`parity.py`). It pairs a phrase in your language with the English phrase that means the same thing:

```text
('minggu depan', 'next week'),
('esok',         'tomorrow'),
('17 julai 2026','july 17 2026'),
('44 sm',        '44 bc'),
```

The test runner reads *both*, resolves them, and insists they land on the **exact same span**. This check proves your Malay "next week" means the same instant of time as English "next week", with no hand-tuning. Every language needs **at least 25** such pairs. The corpus as a whole needs **at least 100 example cases** total (across all the little `test_nl_*.py` files). The easiest path is to copy the structure of an existing corpus folder (Malay's `nl_corpus_ms/` is a good, compact model) and translate the phrases.

**3. The confusables file holds words that only *look* like dates**. A mature corpus also includes a `test_nl_confusables.py`. It lists sentences with words that resemble dates but do not mean one.

Two examples are a month name used as a person's name and a "second" that means "a moment", not the time unit. These assert that chronologia does *not* wrongly grab them. This one is worth adding once the happy path works, because it catches over-eager matching.

### Running your language's tests

From the top of the repository, run just your language's tests like this:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest test/nl_corpus_<your code>/ -q
```

(The `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` part keeps unrelated plugins from interfering. Use the Python that has chronologia installed.)

A green run, no failures, means your language works. That's the moment you're aiming for.

---

## The citation rule, and why it matters

Here is the rule the project cares about most, and the reason for it.

Every word you add must trace to a **real source**. This holds for a month name, a marker and a season word. A real source is a dictionary, a published grammar, a language authority or your own confirmation as a native speaker. And you *write that source down*, as a `#` comment at the top of the `.voc` file.

**Why.** chronologia is used to read dates people wrote, in dozens of languages its maintainers cannot all speak. The only thing that makes a Kabyle or Tagalog month list trustworthy to someone who doesn't speak it is a **source they can check**. A citation turns "someone typed this in" into "this is documented." That is the difference between data people can rely on and data they cannot.

**How**. Put one or two comment lines at the top of the file:

```text
# Month names from the Dewan Bahasa dan Pustaka standard dictionary (2015 ed.).
# https://prpm.dbp.gov.my/
januari
```

**A native speaker's confirmation counts**: you are a valid source for your own language. Just say so plainly:

```text
# Colloquial forms confirmed by a native speaker, 2026.
# Standard forms cross-checked against Wiktionary.
esok
```

The goal is not bureaucracy. It's that the next person, maintainer or contributor, can see *where this came from* and trust it.

---

## When the right answer is to leave it out

Sooner or later you will reach a construction your language does not have, or has in a way your sources cannot agree on. Leaving it out is a correct outcome. A locale that ships fewer constructions honestly is worth more than one that ships them all by guessing. Nobody will ask you to fill every file.

The three shapes this takes are all normal. Your language may simply lack the concept. Maltese has no word for the day before yesterday, so it ships no `named_day_-2.voc` and that phrase returns nothing. A word may have a form about which your sources contradict each other. Serbian *nedelja* is Sunday in one dictionary and the week in another, in the very case that "last" and "next" use.

So that word answers neither, and the unambiguous *sedmica* carries the week reading. Or the reference data may define no boundaries for something that another language pins down. Several locales ship no day-period bands at all, and invent no clock times for "morning".

The one thing that is never acceptable is a form you made up because the neighbouring language has one. That produces a confident wrong answer, which the caller cannot detect and cannot argue with.

**Pin the refusal, don't just omit it**. An empty gap looks identical to an oversight, and the next contributor will helpfully fill it. Two habits prevent that. Write the reason as a `#` header comment in the nearest related file, the file that *does* ship. Name the source you consulted and what it failed to establish:

```text
# pitgħada, "the day after tomorrow", with its attested variant bitgħada.
# There is no named_day_-2 file: Maltese has no sourced word for the day
# before yesterday, CLDR carries no relative-type--2 field for mt, and none
# is invented here.  en.wiktionary.org, pitgħada.
pitgħada
```

Then assert the refusal in your corpus, the same way you assert the readings that work. Some locales keep a dedicated `test_<code>_refusals.py` module for exactly this:

```python
# doctest: skip
@pytest.mark.parametrize("text", ["qabel ilbieraħ", "ilbieraħ l-ieħor"])
def test_the_day_before_yesterday_is_not_guessed(text):
    r = parse(text)
    assert r is None or r[0].start.date().isoformat() != "2027-05-10"
```

Note the shape of that assertion. The refusal being pinned is not "this returns `None`", it is "this never returns the *wrong day*". A phrase whose construction does not exist may still parse partially. The parser consumes the words it knows and leaves the rest in the remainder. That is a fair outcome. What must never happen is the confident wrong date.

A pinned refusal is a decision with evidence behind it. An unpinned one is indistinguishable from a to-do, and it will quietly become a wrong answer the first time someone tidies up.

---

## Submitting your work

You don't need to be a git expert. The gentle version:

1. **Fork** the repository on GitHub (a "fork" is your own copy) using the Fork button.
2. **Create a branch** with a clear name like `add-language-<your code>`.
3. **Add your files**: the `chronologia/locale/<your code>/` folder and the `test/nl_corpus_<your code>/` folder.
4. **Run the tests** for your language (the command above) and make sure they're green.
5. **Open a pull request** back to the project, describing the language you added and citing your sources.

If any of that is unfamiliar, say so in an issue first. The maintainers prefer to help you land a good language over leaving you alone with git. Check for a `CONTRIBUTING` guide in the repository for the project's exact preferences on branches and commits.

---

## A worked mini-example: adding one month spelling

Let's walk the smallest possible change end to end, so you can see the whole loop. Suppose Malay already works, but you notice that April is missing a common spelling your region uses, and you want to add it.

**Step 1, find the file**. April is month 4, so the file is `chronologia/locale/ms/month_4.voc`. Open it in a text editor.

**Step 2, add the surface and its source**. Add your spelling on its own line, lowercase, and note where it comes from:

```text
# Standard month name from Dewan Bahasa dan Pustaka.
# Regional spelling confirmed by a native speaker, 2026.
april
```

**Step 3, add a test that proves it reads**. Open the Malay calendar test, `test/nl_corpus_ms/test_nl_calendar.py`. Add a case that uses the spelling you add in a full date, with the date you know it means.

**Step 4, run it**. From the top of the repo:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest test/nl_corpus_ms/ -q
```

**Step 5, see green**. No failures means chronologia reads your spelling and still reads everything it read before. You're done: commit and open a pull request.

That five-step loop is the whole rhythm of contributing a language. The steps are *find the file, add the word with a source, add a test, run it, see green*. It is the same loop for one spelling and for a whole locale.

---

## Seeing it work in code

Once your locale is in place, this is what reading a date looks like. The same call works for every language, yours included:

```python
from datetime import datetime

from chronologia import extract_timespan

# Pretend "now" is noon on Wednesday, 15 July 2026.
anchor = datetime(2026, 7, 15, 12, 0)

result = extract_timespan("next friday", "en", anchor)
# result.span is the stretch of time it found; result.remainder is the
# leftover text that was not part of the date.
assert result.span.start.year == 2026
assert result.span.start.month == 7
assert result.span.start.day == 17
```

Swap `"en"` for your language code and `"next friday"` for the equivalent phrase in your language. Once your locale ships those words, the phrase resolves to the same Friday. That is the whole promise of adding a language: the shared engine already knows what dates *mean*. You are simply teaching it the words your language uses to say them.

---

*Ready for the technical reference? The ["How a language works, and how to add one"](locale-data.md) section of the locale data page is the compact, developer-facing companion to this page.*

---
[← Language coverage](language-coverage.md) · [Home](index.md) · [Events and iCalendar: one sentence in, a calendar entry out →](events.md)
