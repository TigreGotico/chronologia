# Language coverage

<!-- agent-hint
covers: the three depth bands of the 65 locales and the constructions that early locales omit
source: chronologia/locale/
generated: no
verify: test $(find chronologia/locale -mindepth 1 -maxdepth 1 -type d | wc -l) -eq 65
see: docs/languages/index.md, docs/adding-a-language.md, CONTRIBUTING.md
-->

This page answers: how well does each language read, and which constructions do the early locales omit?

Sixty-five languages load. They are not all tested to the same depth, and three bands say how deep. Inside each band, the languages that have a language leader come first, in leader order. The other languages follow in code order.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/support_rows-dark.svg">
  <img alt="Test rows that pass, by feature and leader locale. Spoken rows exist for Portuguese (1143), Spanish, French, Italian, German, Dutch, Danish and Kabyle; Hindi, Bengali and Marwari have none. Bengali has rows for only two features and Marwari for three." src="img/support_rows.svg">
</picture>

`img/plot_support.py` makes this figure from `languages/support.json`. [The support table](languages/index.md#support-table) gives the same counts with the status of each feature.

**Reviewed in depth:** Portuguese, Spanish, French, German, Dutch, Arabic, English, Hebrew and Russian. Each has a large phrase corpus that covers everyday speech, not only textbook forms: "quarter to four", "tonight at 8", "om de twee weken", "без пяти девять". Expect these languages to handle what a person types.

**Broadly covered:** Italian, Danish, Azerbaijani, Bulgarian, Catalan, Czech, Greek, Estonian, Basque, Persian, Finnish, Frisian, Galician, Croatian, Hungarian, Indonesian, Malay, Norwegian (Bokmål and Nynorsk), Polish, Romanian, Slovak, Slovenian, Swedish, Turkish and Ukrainian. Each has its own test corpus. The tests run again whenever a shared mechanism changes, so the common constructions work. The idiomatic long tail is thinner, and bug reports help most there.

**Early:** Kabyle, Hindi, Bengali, Marwari, Aragonese, Asturian, Belarusian, Welsh, Esperanto, Filipino, Irish, Hausa, Armenian, Icelandic, Japanese, Georgian, Korean, Lithuanian, Latvian, Macedonian, Maltese, Mirandese, Occitan, Albanian, Serbian, Swahili, Tamil, Thai, Vietnamese and Chinese. The vocabulary is in place and the engine is shared, so a lot already works. No native speaker has read these languages end to end. Several omit constructions that their source grammars do not use in the same way:

- Welsh has no seasons and no millennium unit.
- Chinese and Japanese read relative day words, weekdays, a weekday in a relative week, relative offsets, calendar dates and clocks (`named_day`, `weekday_ref`, `weekday_of_week`, `relative_offset`, `calendar_date` and `clock_time`). They disable every other construction, so seasons, ranges and recurrence read nothing. See [Chinese](languages/zh.md) and [Japanese](languages/ja.md).
- Irish and Esperanto have no day parts.
- Georgian has no century unit and no "every" quantifier. Armenian omits several markers.
- Macedonian has no minutes-to-the-hour clock, because its own style guides count only forward from the hour.
- Swahili refuses its sunrise-counted clock. Hausa shows no such ambiguity, so it reads its spoken hour.
- Thai refuses a bare "N โมง" hour, because nothing in the phrase says which half of the day it names.
- Korean ships no single-syllable weekday abbreviations, because each one is also an everyday word (일 is the day, the numeral one and Sunday at once). It ships no spelled month names.
- Vietnamese reads no bare "năm" as five.

Occitan shows how a locale deepens. A native speaker reviewed its word lists, and "davant-ièr" reads as the day before yesterday.

These omissions are the design at work. A locale ships a construction only where its sources attest one. Where the sources conflict or say nothing, the phrase returns nothing, because a wrong span is worse than no span. To tell a deliberate refusal from a bug, read [when a language declines a phrase](extraction-refusals.md#when-a-language-declines-a-phrase).

Suppose your language is in the second or third band and a phrase reads wrong. Report the phrase, what you expected and what you got. The [contributing guide](../CONTRIBUTING.md) explains how a language gets deeper. The guide [adding a language](adding-a-language.md) is the full walk-through for another language.

---
[← Locale data files](locale-data.md) · [Home](index.md) · [Adding a language →](adding-a-language.md)
