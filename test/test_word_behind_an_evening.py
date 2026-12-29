"""A postposition takes the part of the day in front of it off the clock.

tr "saat 9'da bu akşam" is 21:00, and "saat 9'da bu akşam hariç", at 9 except
this evening, is 09:00.  The anchor is Monday 1 June 2026, 07:00.
Issue: https://github.com/TigreGotico/chronologia/issues/2186
"""
from datetime import datetime

import pytest

from chronologia import (extract_event, extract_recurrence, extract_timespan,
                         extract_timespans)

ANCHOR = datetime(2026, 6, 1, 7)

TR = ["hariç", "dışında", "haricinde", "yerine", "önce", "sonra", "için", "değil"]
HU = ["helyett", "miatt", "kívül", "előtt", "után", "kivételével", "kivéve", "nélkül"]
BN = ["ছাড়া", "বাদে", "বদলে", "পরিবর্তে", "জন্য"]
KO = [" 빼고", " 말고", " 제외하고", " 대신", " 전에", " 후에", " 이후", " 이전에", " 외에",
      " 때문에", " 아니고", "까지", "부터"]

# lang, clock and evening, the words behind it, the day
EVENINGS = [
    ("tr", "saat 9'da bu akşam", TR, 1),
    ("tr", "saat 9'da yarın akşam", TR, 2),
    ("tr", "saat 9'da cuma akşamı", TR, 5),
    ("hu", "9 órakor ma este", HU, 1),
    ("hu", "9 órakor holnap este", HU, 2),
    ("hu", "9 órakor péntek este", HU, 5),
    ("bn", "৯টায় আজ সন্ধ্যা", BN, 1),
    ("ko", "9시에 오늘 저녁", KO, 1),
    ("ko", "9시에 내일 저녁", KO, 2),
    ("ko", "9시에 금요일 저녁", KO, 5),
]
BEHIND = pytest.mark.parametrize("lang,text,day", [
    (lang, text + (word if lang == "ko" else f" {word}"), day) for lang, text, words, day in EVENINGS for word in words])


def _starts(lang, text):
    return (extract_timespan(text, lang, ANCHOR).span.start.datetime(),
            extract_timespans(text, lang, ANCHOR)[0].span.start.datetime(),
            extract_event(text, lang, ANCHOR).span.start.datetime())


@pytest.mark.parametrize("lang,text,day", [
    *((lang, text, day) for lang, text, _words, day in EVENINGS),
    # another word behind the evening
    ("tr", "saat 9'da bu akşam buluşalım", 1),
    ("tr", "saat 9'da bu akşam, sonra gideriz", 1),
    ("hu", "9 órakor péntek este találkozunk", 5),
    ("fi", "nähdään kello 9 huomenna illalla", 2),
    ("ko", "9시에 오늘 저녁 만나자", 1),
    ("ko", "9시에 금요일 저녁에 만나자", 5),
])
def test_the_evening_belongs_to_the_clock(lang, text, day):
    assert _starts(lang, text) == (datetime(2026, 6, day, 21),) * 3


@BEHIND
def test_the_evening_belongs_to_the_word_behind_it(lang, text, day):
    assert _starts(lang, text) == (datetime(2026, 6, day, 9),) * 3


@pytest.mark.parametrize("lang,text", [
    *(("tr", f"her gün saat 9'da {evening} {word}")
      for evening in ("bu akşam", "cuma akşamı") for word in TR),
    *(("hu", f"minden nap 9 órakor {evening} {word}")
      for evening in ("ma este", "péntek este") for word in HU
      # "before" is also the bound of a rule
      if word != "előtt"),
    ("tr", "her cuma saat 9'da bu akşam hariç"),
    ("hu", "minden nap 9 órakor kivéve ma este"),
])
def test_the_rule_keeps_its_hour(lang, text):
    assert extract_recurrence(text, lang, ANCHOR)[0].byhour == (9,)
