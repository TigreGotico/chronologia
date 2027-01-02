# Language provenance pages

<!-- agent-hint
covers: which languages and regional tags chronologia supports, per feature, and which reader handles the numbers of each tag
source: tools/language_support.py, chronologia/locale/*/, test/nl_corpus_*/, docs/benchmarks/odp_vs_chronologia.json, chronologia/locale/*/lang.json, chronologia/extract/numlayer.py:NUMTAG_LANGS
generated: the support table, by tools/language_support.py write
verify: .venv/bin/python -m pytest -q test/test_docs_language_support.py
see: docs/index.md, docs/extraction.md
-->

This page lists the locales, one page for each, and gives the support of each language, feature by feature. Open the page for your language to see where its words come from, what it refuses and what a native speaker could still settle.

chronologia never guesses a linguistic surface. A construction ships in a locale only where an attested source supports it. Where the sources conflict, or nothing attests the phrase, the locale ships nothing and the phrase returns nothing. That rule makes a wrong answer rare. It also explains why an ordinary phrase in your language can come back empty.

Every locale has a page. The vocabulary files carry their sources in comment headers. Reading `chronologia/locale/<code>/*.voc` answers the same question at a finer grain.

## How to read a page

Each page opens with a short example you can run, then follows one shape. The links at the foot lead through the pages in the order of the English names.

**What ships** walks the constructions in the order a reader meets them: weekdays and months, the date line, relative offsets, the clock, day parts, numerals and markers. It names the source for each group, precisely enough to fetch it again. Where two independent sources agree, the page says so, because that agreement tells you how far to trust a surface.

**Weaker provenance** collects the surfaces that ship on thinner evidence than the rest of the page. These surfaces work. They are the first place to look when a locale disagrees with a native speaker.

**What refuses** lists the constructions that the locale deliberately leaves out, each with its reason. A refusal is a design decision, not a missing feature. The library declines to invent a surface it cannot attest, or declines to pick a reading where the language is ambiguous.

**Open questions** are the items that a native speaker would settle. No page resolves them by analogy.

**Checked examples** run as doctests, so the output on the page is the output of the code.

**Saying dates and times as words** shows what `chronologia.spoken` writes in the language, and the forms that it refuses. A language with a writer has this section. The sections of German and Dutch lead to [Speaking dates, times, years and lengths of time](../spoken.md), which also has Bosnian and Luxembourgish, two languages with a writer and no page here.

**Known limits** closes the page. Each line is a bug that has an open issue and a strict `xfail` test. An example names its reader, language and anchor date, and the page's verify command runs it again. A limit leaves the page when its issue closes.

## Citation discipline

A source named on these pages was consulted directly. Author and year appear where a claim is standard. A section or page locator appears only where that exact locator was checked. Where a source was sought and not reached, the page says so. The output of another date parser is never evidence about a language.

## How numbers are read

numtag reads the spelled numbers of the locales in `NUMTAG_LANGS` in `chronologia/extract/numlayer.py`. chronologia keeps no number words for them. The other locales read numbers with their own `numfold_*` module in `chronologia/extract/`. Latvian and Lithuanian keep their own number words: the shared rule of `numlayer.py` has no place for an ordinal that ranks the noun after it, or for a clock pair such as `be penkių trys` (five to three). The Numbers column of the table names the reader of each tag. The tags `pt-BR`, `fr-BE` and `fr-CH` read numbers with a regional numtag lexicon.

## Support table

The script `tools/language_support.py` writes this table. It reads the locale data in `chronologia/locale/<code>/` and the names of the test files. The test `test/test_docs_language_support.py` writes the table again and fails when this page differs.

Each cell gives a status for that locale and feature. The status does not measure coverage of the language. A feature can show "yes" and still fail most phrases that a speaker uses. For coverage, read the outside date benchmark in [benchmarks.md](../benchmarks.md).

The status follows this rule:

- **yes**: the locale data for the feature exists, and the locale has a test file for it. "yes" does not mean that the feature is complete.
- **partial**: only one of the two exists.
- **no**: neither exists.

A test file belongs to a feature when its name in `test/nl_corpus_<code>/` matches the pattern of the feature in `FEATURES` in the script. The Spoken column reads `chronologia.spoken.writes(tag)` for the data and `test/test_spoken*_<code>.py` for the test files. A tag that writes some forms but not the date, the time and the year together, as Mirandese, is "partial".

The test suite runs every row of these files, and a row that fails stops the change. A known failure is a strict `xfail` row.

The Ready column compares chronologia with ovos-date-parser 0.29 on the outside date benchmark. A tag is ready only when chronologia is correct at least as often as ovos-date-parser on every bench class for that tag. One lower class makes the tag "no", also when the total rate of chronologia is higher. A tag with no bench rows shows "not measured". The flag comes from `docs/benchmarks/odp_vs_chronologia.json`, and [benchmarks.md](../benchmarks.md#against-ovos-date-parser) gives the numbers. A consumer can use that file to select chronologia in place of ovos-date-parser for a tag.

A regional tag reads the data of its base language, named in the Data column. The page of each language lists the forms that differ by region. The languages that have a [language leader](../language-coverage.md) come first. The other languages follow by name.

To write the table again, run this command:

```bash
python tools/language_support.py write
```

<!-- support-table:start -->
| Language | Tag | Data | Numbers | Dates | Clock | Durations | Relative days | Ranges | Recurrence | Holidays | Spoken | Ready |
|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|
| [Portuguese (Portugal)](pt.md) | pt-PT | pt | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Portuguese (Brazil)](pt.md) | pt-BR | pt | numtag (pt-BR lexicon) | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Spanish (Colombia)](es.md) | es-CO | es | numtag | yes | yes | yes | yes | yes | yes | yes | yes | not measured |
| [French (France)](fr.md) | fr-FR | fr | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Italian (Italy)](it.md) | it-IT | it | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [German (Germany)](de.md) | de-DE | de | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Dutch (Netherlands)](nl.md) | nl-NL | nl | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Danish (Denmark)](da.md) | da-DK | da | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Kabyle](kab.md) | kab | kab | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Hindi (India)](hi.md) | hi-IN | hi | numtag | yes | yes | partial | yes | yes | yes | no | no | no |
| [Bengali (India)](bn.md) | bn-IN | bn | numtag | partial | yes | partial | yes | partial | partial | no | no | not measured |
| [Marwari](mwr.md) | mwr | mwr | numtag | yes | yes | partial | yes | partial | no | no | no | not measured |
| [Albanian](sq.md) | sq | sq | numfold_albanian | partial | yes | partial | yes | partial | partial | no | no | no |
| [Arabic](ar.md) | ar | ar | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Aragonese](an.md) | an | an | numtag | yes | yes | yes | yes | yes | yes | no | yes | no |
| [Armenian](hy.md) | hy | hy | numfold_armenian | yes | yes | partial | partial | partial | partial | no | no | not measured |
| [Asturian](ast.md) | ast | ast | numtag | yes | yes | yes | yes | yes | yes | no | yes | no |
| [Azerbaijani](az.md) | az | az | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Basque](eu.md) | eu | eu | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Belarusian](be.md) | be | be | numtag | yes | yes | partial | yes | partial | partial | no | no | not measured |
| [Bulgarian](bg.md) | bg | bg | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Catalan](ca.md) | ca | ca | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Chinese](zh.md) | zh | zh | numtag | partial | partial | partial | partial | partial | no | no | no | no |
| [Croatian](hr.md) | hr | hr | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Czech](cs.md) | cs | cs | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [English](en.md) | en | en | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Esperanto](eo.md) | eo | eo | numfold_esperanto | yes | yes | partial | partial | no | yes | no | no | no |
| [Estonian](et.md) | et | et | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Filipino](fil.md) | fil | fil | numfold_filipino | yes | yes | partial | yes | partial | partial | no | no | not measured |
| [Finnish](fi.md) | fi | fi | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Galician](gl.md) | gl | gl | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Georgian](ka.md) | ka | ka | numfold_georgian | yes | yes | partial | yes | no | no | no | no | not measured |
| [Greek](el.md) | el | el | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Hausa](ha.md) | ha | ha | numfold_chadic | yes | yes | yes | yes | yes | partial | no | no | not measured |
| [Hebrew](he.md) | he | he | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Hungarian](hu.md) | hu | hu | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Icelandic](is.md) | is | is | numfold_icelandic | yes | yes | partial | yes | no | partial | no | no | not measured |
| [Indonesian](id.md) | id | id | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Irish](ga.md) | ga | ga | numfold_irish | yes | yes | partial | yes | yes | partial | no | no | not measured |
| [Japanese](ja.md) | ja | ja | numtag | partial | partial | partial | partial | no | no | no | no | no |
| [Korean](ko.md) | ko | ko | numtag | yes | yes | yes | yes | no | no | no | no | not measured |
| [Latvian](lv.md) | lv | lv | numfold_latvian | yes | yes | partial | yes | partial | partial | no | no | not measured |
| [Lithuanian](lt.md) | lt | lt | numfold_baltic | yes | yes | partial | yes | yes | partial | no | no | no |
| [Macedonian](mk.md) | mk | mk | numtag | yes | yes | partial | yes | partial | partial | no | no | not measured |
| [Malay](ms.md) | ms | ms | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Maltese](mt.md) | mt | mt | numfold_maltese | yes | yes | partial | partial | partial | partial | no | no | no |
| [Mirandese](mwl.md) | mwl | mwl | numtag | yes | yes | yes | yes | yes | yes | no | partial | no |
| [Norwegian Bokmål](nb.md) | nb | nb | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Norwegian Nynorsk](nn.md) | nn | nn | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Occitan](oc.md) | oc | oc | numtag | yes | yes | yes | yes | yes | yes | no | yes | no |
| [Persian](fa.md) | fa | fa | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Polish](pl.md) | pl | pl | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Romanian](ro.md) | ro | ro | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Russian](ru.md) | ru | ru | numtag | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| [Serbian](sr.md) | sr | sr | numfold_slavic | yes | yes | partial | partial | partial | partial | no | no | no |
| [Slovak](sk.md) | sk | sk | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Slovenian](sl.md) | sl | sl | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Swahili](sw.md) | sw | sw | numtag | yes | yes | yes | yes | partial | partial | no | no | not measured |
| [Swedish](sv.md) | sv | sv | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Tamil](ta.md) | ta | ta | numfold_dravidian | yes | yes | partial | yes | no | partial | no | no | not measured |
| [Thai](th.md) | th | th | numfold_thai | yes | yes | partial | yes | partial | partial | no | no | not measured |
| [Turkish](tr.md) | tr | tr | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Ukrainian](uk.md) | uk | uk | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
| [Vietnamese](vi.md) | vi | vi | numtag | yes | yes | partial | yes | partial | no | no | no | not measured |
| [Welsh](cy.md) | cy | cy | numfold_welsh | yes | yes | partial | yes | no | yes | no | no | not measured |
| [West Frisian](fy.md) | fy | fy | numtag | yes | yes | yes | yes | yes | yes | yes | yes | no |
<!-- support-table:end -->

---
[← Transparency: how correctness is checked](../transparency.md) · [Home](../index.md) · [Albanian →](sq.md)
