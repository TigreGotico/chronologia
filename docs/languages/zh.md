# Chinese (`zh`)

<!-- agent-hint
covers: what the Chinese locale reads and how it cuts unspaced text into words
source: chronologia/locale/zh/lang.json, chronologia/extract/segment_cjk.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/zh.md
see: docs/languages/index.md, docs/extraction.md
-->

The Chinese (`zh`) locale ships two word sets from Unicode CLDR 47:

- The wide weekday names, `星期一` to `星期日` (`dates/calendars/gregorian/days/format/wide`). No construction reads them.
- The relative day words `前天`, `昨天`, `今天`, `明天` and `后天`, for the offsets -2 to +2 (`dates/fields/field[@type="day"]/relative`).

The locale turns on one base construction, `named_day`, which reads a relative day word. It disables every other base construction. Each word that the locale adds needs a source.

## Word segmentation

Chinese writes no spaces between words. The `segment_cjk` module in `chronologia/extract/` cuts each Han or kana run into the words of the locale's `.voc` files. At each position it takes the longest word. Each span with no word becomes one filler token, and a filler binds no slot. The words in `segment_blocklist.txt` always become filler. A run longer than 256 characters becomes one filler.

The blocklist holds the CC-CEDICT words that contain a day word but have another sense: `大前天` ("three days ago"), `大后天` ("three days from now"), `后天性` ("acquired"), `先天与后天` ("nature versus nurture") and `也有今天` ("to get one's just deserts"). It also holds `一共` and `一起`, so that `一` in these words never reads as a number.

CC-CEDICT gives `今天` a second sense, "the present time", as in `今天的中国` ("present-day China"). It also gives `后天` the sense "acquired". The locale reads both words as days. The segmenter cannot separate the senses.

## Try it

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> extract_timespan('2017年6月27日', "zh", datetime(2017, 6, 27, 13, 4)) is None
    True
    >>> extract_timespan('我们明天下午去公园散步吧。', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 28)
