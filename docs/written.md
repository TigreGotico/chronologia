# Dates and times for a screen

<!-- agent-hint
covers: how chronologia.written formats a date, a clock time and a length of time in digits and names for a screen, and how the data is built from Unicode CLDR
source: chronologia/written.py, tools/written_data.py, chronologia/locale/*/written.json, test/test_written.py
generated: no
verify: .venv/bin/python -c 'exec("import ast,io,re,sys,contextlib as c\np=sys.argv[1];t=open(p).read();ns={};n=bad=0\nfor b in re.findall(r\"\\x60\\x60\\x60python\\n(.*?)\\x60\\x60\\x60\",t,re.S):\n    if \"# doctest: skip\" in b: continue\n    L=b.split(\"\\n\")\n    for s in ast.parse(b).body:\n        o=io.StringIO()\n        with c.redirect_stdout(o): exec(compile(ast.Module([s],[]),p,\"exec\"),ns)\n        n+=isinstance(s,ast.Assert)\n        m=re.match(r\"^\\s*print\\(.*\\)\\s+# (.+)$\",L[s.end_lineno-1]) if isinstance(s,ast.Expr) and s.lineno==s.end_lineno else None\n        if m: n+=1; bad|=m[1].strip()!=o.getvalue().strip()\nsys.exit(bad or n==0)\n")' docs/written.md
see: docs/spoken.md, docs/locale-data.md
-->

This page answers: how do I show a date, a clock time or a length of time in the format that a language uses?

`chronologia.written` gives the short written form: digits, names and marks. [`chronologia.spoken`](spoken.md) gives the words that a person says.

```python
from chronologia.written import written_date, written_day_period, written_time

print(written_time("en-US", 18, 30))   # 6:30 PM
print(written_time("pt-PT", 18, 30))   # 18:30
print(written_time("fi", 18, 30))      # 18.30

print(written_date("en-US", day=24, month=12, year=2026))   # 12/24/2026
print(written_date("de-DE", day=24, month=12, year=2026))   # 24.12.2026
print(written_date("hu-HU", day=24, month=12, year=2026))   # 2026. 12. 24.
```

## A clock time

`clock` is `"12h"` or `"24h"`. With no `clock`, the function uses the clock of the locale. When a user has a setting for the clock, pass it.

```python
print(written_time("en-US", 9, 7, clock="24h"))   # 09:07
print(written_time("nl-NL", 9, 7, clock="12h"))   # 9:07 a.m.
print(written_time("en-US", 9, 7, 5))             # 9:07:05 AM
```

In Azerbaijani, German, Russian and Ukrainian, the 12-hour clock names the part of the day. CLDR has the words and the hours at which each one starts:

```python
print(written_time("de-DE", 18, 30, clock="12h"))   # 6:30 abends
print(written_time("ru", 0, 5, clock="12h"))        # 12:05 ночи
print(written_time("ru", 12, 5, clock="12h"))       # 12:05 дня
print(written_time("az", 9, 7, clock="12h"))        # səhər 9:07
```

One hour is not that of CLDR 47: the Russian night (`ночи`) starts there at 22:00. Here the evening (`вечера`) goes on until midnight, as in `chronologia.spoken`, so 22:30 is `10:30 вечера`.

The time in Taiwan (`zh-TW`) has such words too. Every other language has its texts for AM and PM.

With no minute, the function gives the hour alone, with the mark that the language puts there:

```python
print(written_time("en-US", 9))   # 9 AM
print(written_time("de-DE", 9))   # 09 Uhr
print(written_time("ja", 9))      # 9時
```

A screen can have one field for the time and one for the part of the day. `period=False` leaves the part of the day out of the time, and `written_day_period` gives it alone:

```python
print(written_time("en-US", 18, 30, period=False))   # 6:30
print(written_day_period("en-US", 18, 30))           # PM
```

Some languages put this text before the time, as Hungarian does: `du. 6:30`. The two separate fields do not show that order.

## A date

`written_date` takes `day`, `month`, `year` and `weekday`. `weekday` is 0 for Monday, as in `datetime.weekday()`. Each part works alone. A weekday beside another part needs a day, and a day beside a year needs a month.

`width` selects the form:

| `width` | Month | `en-US` | `de-DE` |
| :--- | :--- | :--- | :--- |
| `"short"` (default) | digits | 12/24/2026 | 24.12.2026 |
| `"abbreviated"` | short name | Dec 24, 2026 | 24. Dez. 2026 |
| `"long"` | full name | December 24, 2026 | 24. Dezember 2026 |

```python
print(written_date("en-US", day=24, month=12, weekday=3, width="long"))   # Thursday, December 24
print(written_date("de-DE", day=24, month=12, weekday=3, width="long"))   # Donnerstag, 24. Dezember
print(written_date("en-US", weekday=3, width="abbreviated"))              # Thu
print(written_date("fi", month=12, width="long"))                         # joulukuu
print(written_date("fi", day=24, month=12, width="long"))                 # 24. joulukuuta
```

Some languages write the abbreviated date with digits: Finnish gives `24.12.2026`, and European Portuguese gives `24/12/2026`. A weekday has no digits, so the short form uses its short name.

A screen can have one field for the day and one for the month. `beside_day=True` gives a month alone the form that it has beside a day. In Catalan and Occitan that form has the preposition:

```python
print(written_date("ru", month=12, width="long"))                    # декабрь
print(written_date("ru", month=12, width="long", beside_day=True))   # декабря
print(written_date("cs", month=12, width="long"))                    # prosinec
print(written_date("cs", month=12, width="long", beside_day=True))   # prosince
print(written_date("ca", month=4, width="long", beside_day=True))    # d’abril
print(written_date("oc", month=12, width="long", beside_day=True))   # de decembre
```

### The order of the user

`order` is `"DMY"`, `"MDY"`, `"YMD"` or `"YDM"`. It changes the order of the digits. The separator and the zero padding stay those of the locale:

```python
print(written_date("en-US", day=4, month=3, year=2026))                # 3/4/2026
print(written_date("en-US", day=4, month=3, year=2026, order="DMY"))   # 4/3/2026
print(written_date("de-DE", day=4, month=3, year=2026, order="YMD"))   # 2026.03.04
```

The other two widths take an order that the language has for a month name. English has two: the function takes the format of the tag, then the format of `en`, then the format of `en-001`, the English of the world.

```python
print(written_date("en-US", day=24, month=12, weekday=3, width="long", order="DMY"))   # Thursday, 24 December
print(written_date("en-GB", day=24, month=12, weekday=3, width="long", order="MDY"))   # Thursday, December 24
```

Each other language has one order for a month name. An order that the language does not have raises `UnsupportedForm`.

## A length of time

`written_duration` takes a number of seconds or a `timedelta`, and gives the clock form that a timer shows. It rounds a fraction to the nearest second, and a half rounds up. A negative length starts with `-`.

```python
from chronologia.written import written_duration

print(written_duration("en", 5))           # 0:05
print(written_duration("en", 90))          # 1:30
print(written_duration("en", 3600))        # 1:00:00
print(written_duration("en", -90))         # -1:30
print(written_duration("en", 26 * 3600))   # 1d 2:00:00
print(written_duration("de", 26 * 3600))   # 1 T 2:00:00
```

The sign for the days is the narrow unit of CLDR. It is the only part that depends on the language, so each tag has the lengths below one day.

## Languages and regions

The data covers each language that chronologia reads, and Bosnian and Luxembourgish. CLDR has no data for Mirandese (`mwl`) and Marwari (`mwr`), and for Aragonese (`an`) and Azerbaijani in Arabic letters (`az-IR`) it has only the values of the CLDR root. These have the neutral formats of the root: `18:30`, `6:30 PM` and `1 d 2:00:00`, with the 24-hour clock by default. `written_date` raises `UnsupportedForm` for them. Occitan has the root order in its full date, so it has no date with a month name beside a day or a year. Its dates in digits and its names alone work.

A language that chronologia does not read, such as Luxembourgish (`lb`), raises `UnsupportedForm`.

A region has its own format where CLDR has one: `en-GB`, `pt-BR`, `es-MX`, `fr-CA`. Another region reads as the language. A tag can name a script. The region gives the script when the tag does not: `zh-TW` reads as Traditional Chinese, and `sr-ME` reads as Serbian in Latin letters. A script that CLDR does not have for the language raises `UnsupportedForm`.

```python
from chronologia.spoken import UnsupportedForm

print(written_date("sr", day=24, month=12, width="long"))        # 24. децембар
print(written_date("sr-Latn", day=24, month=12, width="long"))   # 24. decembar

try:
    written_time("lb", 9, 7)
except UnsupportedForm as err:
    print(err)   # lb: no written time reading for this language
```

## Digits, spaces and direction marks

- The digits are always 0 to 9, also where a country uses other digits, such as Egypt or Iran. To show other digits, translate the result: `text.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))`.
- Each space is the usual space (U+0020). CLDR has a narrow no-break space (U+202F) before AM and PM, which some screen fonts do not have.
- An Arabic date in digits has a right-to-left mark (U+200F) after the day and after the month. The mark makes the day stand on the right. It is not visible, but it counts in the length of the string. A Hebrew hour alone on the 12-hour clock starts with the same mark.
- In Arabic, Persian and Hebrew, show the text in a right-to-left paragraph. In a left-to-right paragraph, a part of the day or a weekday can stand on the wrong side of the digits.
- The year has all its digits. CLDR has a two-digit year in the short format of many locales.
- The calendar is the Gregorian calendar in every locale.

## The data

Each `chronologia/locale/<code>/written.json` holds the templates and the names of one language, and for each region or script only what differs. [`tools/written_data.py`](../tools/written_data.py) builds the files from Unicode CLDR 47.0.0:

```bash
python tools/written_data.py write   # write the files
python tools/written_data.py check   # exit 1 when a file differs from CLDR
```

Do not edit the files by hand. A workflow compares them with a fresh build when a pull request changes them.

A short date is the short date format of CLDR with a full year. A date with fewer parts is the CLDR format for those parts. Where CLDR did not fill a format for a language, it gives the format of its root, which puts the month before the day. Hausa has `24/12/2026` for the full date and `12/24` for the day and the month. In that case the builder makes the format from the full date, so the day and the month have one order in a language.

The clock of a locale is the clock of its short time format. Kabyle has the 12-hour clock in CLDR.

The data is under the Unicode License V3, in `LICENSE-CLDR`. The sentences of `test/real_clocks.tsv` have their own licences, which the first lines of the file name: CC BY 4.0 for MASSIVE and SLURP, and CC BY 2.0 FR for Tatoeba.

---
[← Speaking dates, times and years](spoken.md) · [Home](index.md) · [How the extraction pipeline works →](architecture.md)
