# Language coverage

<!-- agent-hint
covers: the three depth bands of the 65 locales and the constructions that early locales omit
source: chronologia/locale/
generated: no
verify: test $(find chronologia/locale -mindepth 1 -maxdepth 1 -type d | wc -l) -eq 65
see: docs/languages/index.md, docs/adding-a-language.md, CONTRIBUTING.md
-->


Sixty-five languages load. They are not all tested to the same depth, and three bands say how deep.

**Reviewed in depth:** English, Spanish, Portuguese, French, German, Dutch, Russian, Arabic and Hebrew. Each has a large phrase corpus that covers everyday speech, not only textbook forms: "quarter to four", "tonight at 8", "om de twee weken", "без пяти девять". Expect these languages to handle what a person types.

**Broadly covered:** Italian, Polish, Czech, Slovak, Slovenian, Croatian, Bulgarian, Ukrainian, Swedish, Danish, Norwegian (Bokmål and Nynorsk), Finnish,
Estonian, Hungarian, Greek, Turkish, Azerbaijani, Persian, Indonesian, Malay, Catalan, Galician, Romanian, Basque and Frisian. Each has its own test corpus. The tests run again whenever a shared mechanism changes, so the common constructions work. The idiomatic long tail is thinner, and bug reports help most there.

**Early:** Albanian, Aragonese, Armenian, Asturian, Belarusian, Bengali, Chinese, Esperanto, Filipino, Georgian, Hausa, Hindi, Icelandic, Irish, Japanese, Kabyle,
Korean, Latvian, Lithuanian, Macedonian, Maltese, Mirandese, Occitan, Serbian, Swahili, Tamil, Thai, Vietnamese and Welsh. The vocabulary is in place and the engine is shared, so a lot already works. No native speaker has read these languages end to end. Several omit constructions that their source grammars do not use in the same way:

- Welsh has no seasons and no millennium unit.
- Chinese and Japanese read only relative day words, weekdays, a weekday in a relative week and relative offsets (`named_day`, `weekday_ref`, `weekday_of_week` and `relative_offset`). They disable every other construction, so calendar dates, month names, seasons and day parts read nothing. See [Chinese](languages/zh.md) and [Japanese](languages/ja.md).
- Irish and Esperanto have no day parts.
- Georgian has no century unit and no "every" quantifier. Armenian omits several markers.
- Macedonian has no minutes-to-the-hour clock, because its own style guides count only forward from the hour.
- Swahili refuses its sunrise-counted clock. Hausa shows no such ambiguity, so it reads its spoken hour.
- Thai refuses a bare "N โมง" hour, because nothing in the phrase says which half of the day it names.
- Korean ships no single-syllable weekday abbreviations, because each one is also an everyday word (일 is the day, the numeral one and Sunday at once). It ships no spelled month names.
- Vietnamese reads no ordinals and no bare "năm" as five.

Occitan shows how a locale deepens. A native speaker reviewed its word lists, and "davant-ièr" reads as the day before yesterday.

These omissions are the design at work. A locale ships a construction only where its sources attest one. Where the sources conflict or say nothing, the phrase returns nothing, because a wrong span is worse than no span. To tell a deliberate refusal from a bug, read [when a language declines a phrase](extraction.md#when-a-language-declines-a-phrase).

Suppose your language is in the second or third band and a phrase reads wrong. Report the phrase, what you expected and what you got. The [contributing guide](../CONTRIBUTING.md) explains how a language gets deeper. The guide [adding a language](adding-a-language.md) is the full walk-through for another language.

---
[Home](index.md) · [Adding a language →](adding-a-language.md)
