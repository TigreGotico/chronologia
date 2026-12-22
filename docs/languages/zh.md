# Chinese (`zh`)

<!-- agent-hint
covers: what the Chinese locale reads and how it cuts unspaced text into words
source: chronologia/locale/zh/lang.json, chronologia/extract/segment_cjk.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/zh.md
see: docs/languages/index.md, docs/extraction.md
-->

The Chinese (`zh`) locale ships these word sets from Unicode CLDR 47:

- The wide weekday names, `星期一` to `星期日` (`dates/calendars/gregorian/days/format/wide`), and the abbreviated names `周一` to `周日` (`.../format/abbreviated`). `星期天` is also Sunday (教育部重編國語辭典 «也稱為「星期日」», CC-CEDICT).
- The week markers `本`, `下` and `上` and the week word `周`, from `本周`, `下周` and `上周` (`dates/fields/field[@type="week"]/relative`) and `本周一`, `下周一` and `上周一` (`field[@type="mon"]/relative`). The Leipzig zho corpus (900K sentences) has 233 hits of `本周` + weekday and 189 of `下周` + weekday. `这个星期` + weekday has 4 news hits, so `这个` and `星期` are also a marker and a week word. `这` «this» (CC-CEDICT 這) is also a week marker: Tatoeba 343825 has `这周` and 1435459 has `这星期五`. `礼拜` «(coll.) week» and `礼拜一` to `礼拜天` come from CC-CEDICT. CC-CEDICT has the entries `上星期` «last week», `下星期` «next week» and `本星期` «this week».
- The relative day words `前天`, `昨天`, `今天`, `明天` and `后天`, for the offsets -2 to +2 (`dates/fields/field[@type="day"]/relative`).
- The units and markers of the counted offsets: `天` (day), `小时` (hour), `后` (later) and `前` (earlier), from the patterns `{0}天后`, `{0}天前`, `{0}小时后` and `{0}小时前` (`dates/fields/field[@type="day"]/relativeTime` and the same path for `hour`). `个小时` («个» is the general classifier, CC-CEDICT) and `分钟` (minute, CC-CEDICT) are also units, so `两个小时` and `五分钟` are durations.
- The clock words: `点` (o'clock, CC-CEDICT 點), `分` (minute), `半` (half), the day-period words `上午`, `下午`, `凌晨`, `晚上` and their kin (CLDR `dayPeriods`, CC-CEDICT), and the clock form `23:30`. `三点十分` is 3:10 and `三点半` is 3:30. The evening and night words are a band that crosses midnight, so `晚上十二点` is midnight. `中午` and `晌午` fix no half of the day, so the hour after them does not read (`clock_unread_after.txt`). `一点` is «a bit» and «1 o'clock» (CC-CEDICT): it reads as an hour only behind `上午` or `下午`, before `半`, or as `一点钟` (`clock_ambiguous.txt`).

The locale turns on three base constructions, the clock construction `clock_time` and the date construction `calendar_date`. `calendar_date` reads `2017年7月3日`, `7月3日` and `2017年7月` from the CLDR long date pattern `y年M月d日`; `7月3号` also reads (CC-CEDICT 號 «day of a month»), and so does `七月三日` (CLDR wide month names). A year before a month needs four digits: `民国106年7月3日` and `5年7月3日` read nothing, because an era year is no year of the calendar. A date without a year is the next occurrence. `clock_time` reads a clock alone or after a day word (`明天下午三点`). `named_day` reads a relative day word. `weekday_ref` reads a bare weekday as its next occurrence, or as the anchor day when the anchor is that weekday. `weekday_of_week` reads a weekday after a week marker, in a week that starts on Monday (CLDR `supplementalData.xml` weekData, `firstDay day="mon"` for CN). Each relative marker then shifts that week. It also turns on the locale construction `relative_offset` with the order `NUM UNIT MARKER`. It disables every other base construction. Each word that the locale adds needs a source.

## Word segmentation

Chinese writes no spaces between words. The `segment_cjk` module in `chronologia/extract/` cuts each Han or kana run into the words of the locale's `.voc` files. At each position it takes the longest word. Each span with no word becomes one filler token, and a filler binds no slot. The words in `segment_blocklist.txt` always become filler. A run longer than 256 characters becomes one filler. A unit word reads only directly after a numeral, or at the start of a run, where a digit can come before it. Elsewhere it is filler, as `天` in `天气` ("weather"). Directly after a unit word, a marker wins over a longer word: in `三天后天气很好` the marker `后` binds to `三天`, and `后天` does not read.

A week marker reads only directly before a week word, and a week word reads only directly after a week marker. Elsewhere both are filler, so `周` the surname in `周先生` binds nothing. In `下周一` the weekday `周一` starts with the week word `周`: the segmenter cuts `周` off, and the weekday token keeps the text `周一`.

CC-CEDICT has no entry for `这个周`, and no source gives a second week word after `上周`, `下周` or `本周`. Thus `这个周`, `上周星期`, `下周星期` and `本周星期` are also blocklist words: `这个周三` and `下周星期三` read nothing.

`每`, `每个` and `每個` mean «every» (CC-CEDICT), so `每周一` is a weekly rule for `extract_recurrence`. `周一次`, `星期一次` and `礼拜一次` are blocklist words: `每周一次` is «once a week» and names no Monday.

`到` and `至` (CC-CEDICT «until», «to») join two weekdays: `周一到周五` is Monday to the end of Friday. They are words between two weekdays only, so a clock range such as `三点到五点` reads its first clock.

A count and a unit with no marker after them read nothing: `一天` ("one day") and `二十五日` give no offset. No source gives `N天以后`, so `五天以后` reads nothing.

The blocklist holds the CC-CEDICT words that contain a day word but have another sense: `大前天` ("three days ago"), `大后天` ("in three days"), `后天性` ("acquired"), `先天与后天` ("nature versus nurture") and `也有今天` ("to get one's just deserts"). It also holds `一共` and `一起`, so that `一` in these words never reads as a number, and `马上` ("at once") and `加上` ("plus"), so that their `上` is not the marker "last". `早上` and `晚上` are day-period words, so the scan takes them whole.

CC-CEDICT gives `今天` a second sense, "the present time", as in `今天的中国` ("present-day China"). It also gives `后天` the sense "acquired". The locale reads both words as days. The segmenter cannot separate the senses.

## Try it

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> extract_timespan('2017年7月3日', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 7, 3)
    >>> extract_timespan('我们明天下午去公园散步吧。', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 28)
    >>> extract_timespan('我们的新书发布会定在三天后举行。', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 30)
    >>> extract_timespan('下周三开会', "zh", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 7, 5)
    >>> from chronologia import extract_recurrence
    >>> str(extract_recurrence('每周一开会', "zh", datetime(2017, 6, 27, 13, 4)).recurrence)
    'FREQ=WEEKLY;BYDAY=MO'
    >>> extract_timespan('周一到周五上班', "zh", datetime(2017, 6, 27, 13, 4)).span.end.date()
    datetime.date(2017, 7, 8)

---
[← Catalan](ca.md) · [Home](../index.md) · [Croatian →](hr.md)
