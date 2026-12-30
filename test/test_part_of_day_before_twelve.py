"""A clock that counts back from twelve, beside a part of the day.

A word for the morning, the evening or the night places the time that is meant:
nl "kwart voor twaalf 's ochtends" is 11:45.  An am/pm mark and a word for the
small hours stay with the hour that is said (en "quarter to twelve pm", 11:45).
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_recurrence, extract_timespan

ANCHORS = [datetime(2026, 3, 4, h, 7) for h in (3, 10, 14, 22)]


def known(issue, *row):
    return pytest.param(*row, marks=pytest.mark.xfail(
        strict=True, reason=f"TigreGotico/chronologia#{issue}"))


WORDS = [
    ("nl", "kwart voor twaalf 's ochtends", "11:45"),
    ("nl", "half twaalf 's ochtends", "11:30"),
    ("nl", "tien voor twaalf 's avonds", "23:50"),
    ("nl", "kwart voor twaalf 's nachts", "23:45"),
    ("nl", "kwart voor twaalf 's middags", "11:45"),
    ("de", "viertel zwölf morgens", "11:15"),
    ("de", "halb zwölf morgens", "11:30"),
    ("de", "dreiviertel zwölf morgens", "11:45"),
    ("de", "viertel vor zwölf morgens", "11:45"),
    ("de", "halb zwölf vormittags", "11:30"),
    ("de", "halb zwölf abends", "23:30"),
    ("de", "viertel vor zwölf nachts", "23:45"),
    ("de", "viertel vor zwölf nachmittags", "11:45"),
    ("da", "halv tolv om morgenen", "11:30"),
    ("da", "kvart i tolv om morgenen", "11:45"),
    ("da", "halv tolv om aftenen", "23:30"),
    ("da", "kvart i tolv om natten", "23:45"),
    ("sv", "halv tolv på morgonen", "11:30"),
    ("sv", "kvart i tolv på morgonen", "11:45"),
    ("sv", "kvart i tolv på kvällen", "23:45"),
    ("nb", "halv tolv på morgenen", "11:30"),
    ("ru", "без четверти двенадцать утра", "11:45"),
    ("ru", "без четверти двенадцать вечера", "23:45"),
    ("ru", "без четверти двенадцать ночи", "23:45"),
    ("ru", "без четверти двенадцать дня", "11:45"),
    ("ru", "половина двенадцатого утра", "11:30"),
    ("ru", "половина двенадцатого вечера", "23:30"),
    ("uk", "пів на дванадцяту ранку", "11:30"),
    ("uk", "пів на дванадцяту вечора", "23:30"),
    ("be", "палова дванаццатай ранку", "11:30"),
    ("cs", "půl dvanácté dopoledne", "11:30"),
    ("cs", "tři čtvrtě na dvanáct dopoledne", "11:45"),
    ("cs", "půl dvanácté večer", "23:30"),
    ("sk", "trištvrte na dvanásť dopoludnia", "11:45"),
    ("sl", "pol dvanajstih dopoldne", "11:30"),
    ("fi", "puoli kaksitoista aamulla", "11:30"),
    ("fi", "varttia vaille kaksitoista aamulla", "11:45"),
    ("fi", "puoli kaksitoista illalla", "23:30"),
    ("lt", "be penkiolikos dvylika priešpiet", "11:45"),
    ("sq", "dymbëdhjetë pa një çerek të mëngjesit", "11:45"),
    ("sq", "dymbëdhjetë pa një çerek të mbrëmjes", "23:45"),
    ("ar", "الثانية عشرة إلا ربع صباحا", "11:45"),
    ("mt", "it-tnax nieqes kwart filgħodu", "11:45"),
    ("es", "las doce menos cuarto de la mañana", "11:45"),
    ("es", "las doce menos cuarto de la noche", "23:45"),
    ("it", "le dodici meno un quarto del mattino", "11:45"),
    ("en", "quarter to twelve in the morning", "11:45"),
    ("en", "quarter to twelve at night", "23:45"),
    known(2516, "be", "без чвэрці дванаццаць вечара", "23:45"),
    known(2516, "oc", "dotze oras mens lo quart del ser", "23:45"),
    known(2516, "mt", "it-tnax nieqes kwart filgħaxija", "23:45"),
    ("nb", "halv tolv om morgenen", "11:30"),
    ("nb", "halv åtte om kvelden", "19:30"),
    ("nn", "halv tolv om morgonen", "11:30"),
    ("nb", "kvart på tolv om morgenen", "11:45"),
    known(2514, "cy", "chwarter i ddeuddeg y bore", "11:45"),
]

# The mark, or the word for the small hours, belongs to the twelve.
NAMED_HOUR = [
    ("es", "las doce menos cuarto a.m.", "23:45"),
    ("es", "las doce menos cuarto p.m.", "11:45"),
    ("es", "las doce menos cuarto de la madrugada", "23:45"),
    ("et", "pool kaksteist e.l.", "23:30"),
    ("fi", "varttia vaille kaksitoista ap.", "23:45"),
    ("hu", "háromnegyed tizenkettő de.", "23:45"),
    ("hu", "háromnegyed tizenkettő du.", "11:45"),
    ("el", "δώδεκα παρά τέταρτο π.μ.", "23:45"),
    ("is", "korter í tólf f.h.", "23:45"),
    ("ga", "ceathrú chun a dó dhéag r.n.", "23:45"),
    ("hi", "पौने बारह बजे am", "23:45"),
    ("mt", "it-tnax nieqes kwart am", "23:45"),
    ("cy", "chwarter i ddeuddeg yb", "23:45"),
    ("ar", "الثانية عشرة إلا ربع فجرا", "23:45"),
    ("ast", "les doce menos cuartu de la madrugada", "23:45"),
    ("mwl", "las doze menos quarto de la madrugada", "23:45"),
    ("an", "las dotze menos quarto de maitinada", "23:45"),
    known(2417, "en", "quarter to twelve a.m.", "11:45"),
    known(2417, "en", "quarter to twelve p.m.", "23:45"),
]

OTHER_HOURS = [
    ("en", "quarter to one in the afternoon", "12:45"),
    ("en", "quarter to one at night", "00:45"),
    ("en", "quarter to seven in the morning", "06:45"),
    ("en", "quarter to five p.m.", "16:45"),
    ("nl", "kwart voor een 's middags", "12:45"),
    ("nl", "kwart voor een 's nachts", "00:45"),
    ("nl", "kwart voor zeven 's avonds", "18:45"),
    ("nl", "half vijf 's ochtends", "04:30"),
    ("nb", "halv sju om morgenen", "06:30"),
    ("nb", "kvart over sju om morgenen", "07:15"),
    ("nb", "halv ett om ettermiddagen", "12:30"),
    ("nn", "kvart over sju om morgonen", "07:15"),
    ("nb", "kvart over tolv om formiddagen", "12:15"),
    ("nb", "ti over tolv om formiddagen", "12:10"),
    ("nb", "klokka tolv om formiddagen", "12:00"),
    ("nb", "halv tolv om formiddagen", "11:30"),
    ("nb", "kvart over tolv om morgenen", "00:15"),
    ("nn", "kvart over tolv om føremiddagen", "12:15"),
    ("nn", "ti over tolv om føremiddagen", "12:10"),
    ("nn", "kvart over tolv om formiddagen", "12:15"),
    known(2522, "nb", "halv ett om formiddagen", "12:30"),
    known(2522, "nn", "halv eitt om føremiddagen", "12:30"),
    ("de", "viertel vor eins nachts", "00:45"),
    ("de", "halb sieben abends", "18:30"),
    ("de", "viertel vor fünf morgens", "04:45"),
    ("da", "kvart i et om eftermiddagen", "12:45"),
    ("da", "kvart i syv om morgenen", "06:45"),
    ("da", "halv fem om eftermiddagen", "16:30"),
    ("sv", "kvart i ett på natten", "00:45"),
    ("sv", "kvart i sju på kvällen", "18:45"),
    ("sv", "halv fem på morgonen", "04:30"),
    ("ru", "половина первого ночи", "00:30"),
    ("ru", "половина первого дня", "12:30"),
    ("ru", "без четверти семь вечера", "18:45"),
    ("ru", "без четверти пять утра", "04:45"),
    ("cs", "tři čtvrtě na jednu odpoledne", "12:45"),
    ("cs", "půl sedmé ráno", "06:30"),
    ("cs", "půl páté odpoledne", "16:30"),
    ("fi", "puoli yksi iltapäivällä", "12:30"),
    ("fi", "varttia vaille seitsemän aamulla", "06:45"),
    ("fi", "puoli viisi iltapäivällä", "16:30"),
    ("uk", "пів на першу ночі", "00:30"),
    ("uk", "пів на сьому вечора", "18:30"),
    ("uk", "пів на п'яту ранку", "04:30"),
    ("es", "la una menos cuarto de la tarde", "12:45"),
    ("es", "las siete menos cuarto de la mañana", "06:45"),
    ("es", "las cinco menos cuarto de la madrugada", "04:45"),
]


@pytest.mark.parametrize("anchor", ANCHORS, ids=lambda a: f"{a:%H:%M}")
@pytest.mark.parametrize("lang,text,clock", WORDS + NAMED_HOUR + OTHER_HOURS)
def test_clock(lang, text, clock, anchor):
    hour, minute = map(int, clock.split(":"))
    at = anchor.replace(hour=hour, minute=minute)
    if at < anchor:
        at += timedelta(days=1)
    assert extract_timespan(text, lang, anchor)[0].start == at


# The anchor is Wednesday, 4 March 2026, 10:07.
@pytest.mark.parametrize("lang,text,start,end", [
    ("de", "von halb elf bis halb zwölf morgens", (4, 10, 30), (4, 11, 31)),
    ("de", "von halb zwölf morgens bis 2 uhr nachmittags",
     (4, 11, 30), (4, 14, 1)),
    ("nl", "van half twaalf 's ochtends tot twee uur 's middags",
     (4, 11, 30), (4, 14, 1)),
    ("sv", "från halv elva till halv tolv på morgonen",
     (4, 10, 30), (4, 11, 31)),
    ("da", "fra halv elleve til halv tolv om morgenen",
     (4, 10, 30), (4, 11, 31)),
    ("ru", "с десяти до без четверти двенадцать вечера",
     (4, 22, 0), (4, 23, 46)),
    ("de", "morgen um halb zwölf", (5, 11, 30), (5, 11, 31)),
    ("de", "viertel vor zwölf morgen", (5, 11, 45), (5, 11, 46)),
    ("nl", "morgen om half twaalf 's ochtends", (5, 11, 30), (5, 11, 31)),
    ("nl", "vandaag om kwart voor twaalf 's avonds", (4, 23, 45), (4, 23, 46)),
    ("nb", "fra halv sju til kvart på tolv om morgenen",
     (5, 6, 30), (5, 11, 46)),
    ("nb", "fra kvart over tolv om formiddagen til to",
     (4, 12, 15), (4, 14, 1)),
    ("nb", "møtet er på fredag kvart over tolv om formiddagen",
     (6, 12, 15), (6, 12, 16)),
    known(1811, "de", "heute Morgen um halb zwölf", (4, 11, 30), (4, 11, 31)),
])
def test_range_or_day(lang, text, start, end):
    span, _ = extract_timespan(text, lang, ANCHORS[1])
    assert (span.start, span.end) == (datetime(2026, 3, *start),
                                      datetime(2026, 3, *end))


@pytest.mark.parametrize("lang,text,rule", [
    ("de", "jeden Morgen um halb zwölf", "FREQ=DAILY;BYHOUR=11;BYMINUTE=30"),
    ("de", "jeden Tag um halb zwölf morgens",
     "FREQ=DAILY;BYHOUR=11;BYMINUTE=30"),
    ("de", "jeden Montag um viertel vor zwölf morgens",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=11;BYMINUTE=45"),
    ("nl", "elke vrijdag om tien voor twaalf 's avonds",
     "FREQ=WEEKLY;BYDAY=FR;BYHOUR=23;BYMINUTE=50"),
    ("nb", "hver dag halv sju om morgenen", "FREQ=DAILY;BYHOUR=6;BYMINUTE=30"),
    ("nb", "hver dag kvart over tolv om formiddagen",
     "FREQ=DAILY;BYHOUR=12;BYMINUTE=15"),
    ("nn", "kvar dag kvart over tolv om føremiddagen",
     "FREQ=DAILY;BYHOUR=12;BYMINUTE=15"),
    ("ru", "каждый день без четверти двенадцать утра",
     "FREQ=DAILY;BYHOUR=11;BYMINUTE=45"),
    ("cs", "každý den v půl dvanácté dopoledne",
     "FREQ=DAILY;BYHOUR=11;BYMINUTE=30"),
])
def test_rule(lang, text, rule):
    assert str(extract_recurrence(text, lang, ANCHORS[1]).recurrence) == rule


@pytest.mark.xfail(strict=True, reason="TigreGotico/chronologia#2515")
def test_half_an_hour_past_noon_when_it_has_passed():
    span, _ = extract_timespan("halb eins mittags", "de", ANCHORS[2])
    assert span.start == datetime(2026, 3, 5, 12, 30)
