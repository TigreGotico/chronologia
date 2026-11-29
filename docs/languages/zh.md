# Chinese (`zh`)

<!-- agent-hint
covers: what the Chinese locale reads and how it cuts unspaced text into words
source: chronologia/locale/zh/lang.json, chronologia/extract/segment_cjk.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/zh.md
see: docs/languages/index.md, docs/extraction.md
-->

The Chinese (`zh`) locale ships three word sets from Unicode CLDR 47:

- The wide weekday names, `星期一` to `星期日` (`dates/calendars/gregorian/days/format/wide`). No construction reads them.
- The relative day words `前天`, `昨天`, `今天`, `明天` and `后天`, for the offsets -2 to +2 (`dates/fields/field[@type="day"]/relative`).
- The units and markers of the counted offsets: `天` (day), `小时` (hour), `后` (later) and `前` (earlier), from the patterns `{0}天后`, `{0}天前`, `{0}小时后` and `{0}小时前` (`dates/fields/field[@type="day"]/relativeTime` and the same path for `hour`).

The locale turns on one base construction, `named_day`, which reads a relative day word. It also turns on the locale construction `relative_offset` with the order `NUM UNIT MARKER`. It disables every other base construction. Each word that the locale adds needs a source.

## Word segmentation

Chinese writes no spaces between words. The `segment_cjk` module in `chronologia/extract/` cuts each Han or kana run into the words of the locale's `.voc` files. At each position it takes the longest word. Each span with no word becomes one filler token, and a filler binds no slot. The words in `segment_blocklist.txt` always become filler. A run longer than 256 characters becomes one filler. A unit word reads only directly after a numeral, or at the start of a run, where a digit can come before it. Elsewhere it is filler, as `天` in `天气` ("weather"). Directly after a unit word, a marker wins over a longer word: in `三天后天气很好` the marker `后` binds to `三天`, and `后天` does not read.

A count and a unit with no marker after them read nothing: `一天` ("one day") and `二十五日` give no offset. No source gives `N天以后`, so `五天以后` reads nothing.

The blocklist holds the CC-CEDICT words that contain a day word but have another sense: `大前天` ("three days ago"), `大后天` ("in three days"), `后天性` ("acquired"), `先天与后天` ("nature versus nurture") and `也有今天` ("to get one's just deserts"). It also holds `一共` and `一起`, so that `一` in these words never reads as a number.

CC-CEDICT gives `今天` a second sense, "the present time", as in `今天的中国` ("present-day China"). It also gives `后天` the sense "acquired". The locale reads both words as days. The segmenter cannot separate the senses.

## Try it

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> extract_timespan('2017年6月27日', "zh", datetime(2017, 6, 27, 13, 4)) is None
    True
    >>> extract_timespan('我们明天下午去公园散步吧。', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 28)
    >>> extract_timespan('我们的新书发布会定在三天后举行。', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 30)
