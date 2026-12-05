# Japanese (`ja`)

<!-- agent-hint
covers: what the Japanese locale reads and how it cuts unspaced text into words
source: chronologia/locale/ja/lang.json, chronologia/extract/segment_cjk.py
generated: no
verify: .venv/bin/python -m doctest docs/languages/ja.md
see: docs/languages/index.md, docs/extraction.md
-->

The Japanese (`ja`) locale ships these word sets from Unicode CLDR 47:

- The wide weekday names, `月曜日` to `日曜日` (`dates/calendars/gregorian/days/format/wide`).
- The week markers `今`, `来` and `先`, the week word `週` and the connector `の`, from `今週`, `来週` and `先週` (`dates/fields/field[@type="week"]/relative`) and `今週の月曜日`, `来週の月曜日` and `先週の月曜日` (`field[@type="mon"]/relative`).
- The marker `今度`, from デジタル大辞泉 sense ２ «最も近い将来。この次。次回。». `今度の` + weekday is the nearest coming weekday after the anchor day.
- The relative day words `一昨日`, `昨日`, `今日`, `明日` and `明後日`, for the offsets -2 to +2 (`dates/fields/field[@type="day"]/relative`).
- The units and markers of the counted offsets: `日` (day), `時間` (hour), `後` (later) and `前` (earlier), from the patterns `{0} 日後`, `{0} 日前`, `{0} 時間後` and `{0} 時間前` (`dates/fields/field[@type="day"]/relativeTime` and the same path for `hour`). CLDR writes a space after the count. The locale reads the form with the space and the form without it. `分` and `分間` (minute) are also units, so `5分` and `五分間` are durations.
- The week markers `次` (Wiktionary «next, following»), `再来` (+2 weeks, Wiktionary 再来週) and `先々` (-2 weeks, Wiktionary 先々週), and the short weekday names `月曜` to `日曜` (Wiktionary 金曜 «a shortening of 金曜日»).
- The clock words: `時` (o'clock, Wiktionary), `分` (minute), `半` (half), the day-period words `午前`, `午後`, `朝`, `夕方`, `夜` and their kin (CLDR, Wiktionary), and the clock form `13:00` with full-width digits. `午後3時半` is 15:30. `の` may stand between a day word and a clock (`明日の午後3時`) and between a day-period word and the hour (`朝の7時`). `昼`, `正午`, `今朝`, `今夜` and `今晩` fix no half of the day, so the hour after them does not read. `一時` is «one o'clock» and «for a time»: it reads as an hour only behind `午前` or `午後`, or before `半`.

The locale turns on three base constructions, the clock construction `clock_time` and the date construction `calendar_date`. `calendar_date` reads `2017年7月3日`, `7月3日` and `2017年7月` from the CLDR long date pattern `y年M月d日`. A year before a month needs four digits: `令和5年7月3日` and `3年7ヶ月` read nothing, because an era year is no year of the calendar. A date without a year is the next occurrence. `clock_time` reads a clock alone or after a day word. `named_day` reads a relative day word. `weekday_ref` reads a bare weekday as its next occurrence, or as the anchor day when the anchor is that weekday, and reads `今度の` and `次の` + weekday; `次の金曜日` said on a Friday is the Friday after. `weekday_of_week` reads `今週`, `来週`, `先週`, `再来週`, `先々週` and `次週` + weekday, with `の` or without it (ja.wikipedia has `来週月曜日`, `先週金曜日` and `今週木曜日`), in a week that starts on Sunday (CLDR `supplementalData.xml` weekData, `firstDay day="sun"` for JP). From a Tuesday, `今週の日曜日` is the Sunday two days before. It also turns on the locale construction `relative_offset` with the order `NUM UNIT MARKER`. It disables every other base construction. Each word that the locale adds needs a source.

## Word segmentation

Japanese writes no spaces between words. The `segment_cjk` module in `chronologia/extract/` cuts each Han or kana run into the words of the locale's `.voc` files. At each position it takes the longest word. Each span with no word becomes one filler token, and a filler binds no slot. The words in `segment_blocklist.txt` always become filler. A run longer than 256 characters becomes one filler. A unit word reads only directly after a numeral, or at the start of a run, where a digit can come before it. Elsewhere it is filler, as `日` in `日本` ("Japan"). Directly after a unit word, a marker wins over a longer word.

A week marker reads only directly before a week word, or before `の` and a weekday. A week word reads only directly after a week marker. Elsewhere both are filler, so `先` of `先生` binds nothing. The connector `の` is a word only directly after a week word or a marker, or after a day word or a day-period word when a clock follows. Elsewhere it is filler.

In デジタル大辞泉 sense ３, `今度` is «最近。このごろ。», a time before the anchor. `今度` with no weekday after it reads nothing, as in `今度引っ越してきた田中です`. The sense ３ example is «今度九州に転勤しました», with a past verb. When a run ends with a past ending from `past_endings.txt` (`た`, or `だ` after `ん` or `い`, with a sentence-final particle), `今度の` + weekday is filler: `今度の日曜日に行った` reads nothing. `たら` is no past ending, so `今度の日曜日に行ったら楽しいよ` reads the coming Sunday.

A count and a unit with no marker after them read nothing: `二十五日` ("the 25th") gives no offset, and `一日` ("the 1st" or "one day") reads only as `一日後` or `一日前`.

The blocklist holds `今日日` (きょうび, "these days"), from デジタル大辞泉, `十分` (Wiktionary «enough», not ten minutes) and `分の` (the 分 of `三分の一` is «a part», not minutes).

デジタル大辞泉 gives `今日` the second reading こんにち, "the present time", as in `今日の世界情勢`. The locale reads `今日の` + noun as the day, because `今日の会議` ("today's meeting") is also common and the segmenter cannot separate the senses.

## Try it

    >>> from datetime import datetime
    >>> from chronologia import extract_timespan
    >>> extract_timespan('2017年7月3日', "ja", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 7, 3)
    >>> extract_timespan('明日、駅前の新しいパン屋がいよいよ開店するらしいよ。', "ja", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 28)
    >>> extract_timespan('三日後に新しい図書館が開館するそうです。', "ja", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 6, 30)
    >>> extract_timespan('今度の土曜日、夏祭りが開かれるらしいよ。', "ja", datetime(2017, 6, 27, 13, 4)).span.start.date()
    datetime.date(2017, 7, 1)

---
[← Italian](it.md) · [Home](../index.md) · [Kabyle →](kab.md)
