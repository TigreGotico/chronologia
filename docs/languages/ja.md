# Japanese (`ja`)

<!-- agent-hint
covers: what the Japanese locale reads and how it cuts unspaced text into words
source: chronologia/locale/ja/lang.json, chronologia/extract/segment_cjk.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/ja.md
see: docs/languages/index.md, docs/extraction.md
-->

The Japanese (`ja`) locale ships only the wide weekday names, `月曜日` to `日曜日`, from Unicode CLDR 47 (`dates/calendars/gregorian/days/format/wide`). It ships no constructions and disables every base construction, so each phrase returns nothing. Each word that the locale adds needs a source.

## Word segmentation

Japanese writes no spaces between words. The `segment_cjk` module in `chronologia/extract/` cuts each Han or kana run into the words of the locale's `.voc` files. At each position it takes the longest word. Each span with no word becomes one filler token, and a filler binds no slot. The words in `segment_blocklist.txt` always become filler. A run longer than 256 characters becomes one filler.

## Try it

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> extract_timespan('2017年6月27日', "ja", datetime(2017, 6, 27, 13, 4)) is None
    True
