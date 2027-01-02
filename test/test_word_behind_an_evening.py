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

TR = ["hariç", "dışında", "haricinde", "yerine", "önce", "sonra", "için", "değil",
      "değilse", "hakkında", "ile ilgili", "yüzünden", "öncesi",
      "öncesinde", "sonrası", "sonrasında", "konusunda", "nedeniyle", "sebebiyle",
      "yemeği için", "yemeği hakkında", "yemeği ile ilgili", "yemeği yerine", "yemeği hariç",
      "yemeğini", "yemeğinden önce"]
HU = ["helyett", "miatt", "kívül", "előtt", "után", "kivételével", "kivéve", "nélkül",
      "kapcsán"]

# lang, clock and evening, the words behind it, the day
EVENINGS = [
    ("tr", "saat 9'da bu akşam", TR, 1),
    ("tr", "saat 9'da yarın akşam", TR, 2),
    ("tr", "saat 9'da cuma akşamı", TR, 5),
    ("hu", "9 órakor ma este", HU, 1),
    ("hu", "9 órakor holnap este", HU, 2),
    ("hu", "9 órakor péntek este", HU, 5),
]
BEHIND = pytest.mark.parametrize("lang,text,day", [
    (lang, f"{text} {word}", day) for lang, text, words, day in EVENINGS for word in words])


def _starts(lang, text):
    return (extract_timespan(text, lang, ANCHOR).span.start.datetime(),
            extract_timespans(text, lang, ANCHOR)[0].span.start.datetime(),
            extract_event(text, lang, ANCHOR).span.start.datetime())


@pytest.mark.parametrize("lang,text,day", [
    *((lang, text, day) for lang, text, _words, day in EVENINGS),
    # another word behind the evening
    ("tr", "saat 9'da bu akşam buluşalım", 1),
    ("tr", "saat 9'da bu akşam, sonra gideriz", 1),
    # dinner this evening, at the clock
    ("tr", "saat 9'da bu akşam yemeği var", 1),
    ("tr", "saat 9'da bu akşam yemeğinde buluşalım", 1),
    ("tr", "saat 9'da bu akşam yemeğinden sonra ara", 1),
    ("hu", "9 órakor péntek este találkozunk", 5),
    ("fi", "nähdään kello 9 huomenna illalla", 2),
])
def test_the_evening_belongs_to_the_clock(lang, text, day):
    assert _starts(lang, text) == (datetime(2026, 6, day, 21),) * 3


@pytest.mark.parametrize("lang,text,day", [
    ("ko", "9시에 오늘 저녁에 만나자", 1),
    ("ko", "9시에 금요일 저녁", 5),
    ("bn", "৯টায় আজ সন্ধ্যায় দেখা হবে", 1),
])
def test_an_evening_that_stays_apart(lang, text, day):
    assert _starts(lang, text) == (datetime(2026, 6, day, 21),) * 3


@pytest.mark.parametrize("lang,text", [
    ("ko", "9시에 오늘 저녁 말고는 다 괜찮아"),
    ("ko", "9시에 오늘 저녁에 대해 얘기하자"),
    ("bn", "৯টায় আজ সন্ধ্যা বাদ দিয়ে প্রতিদিন"),
    pytest.param("bn", "৯টায় আজ সন্ধ্যায় নয়, কাল সকালে",
                 marks=pytest.mark.xfail(raises=AssertionError, strict=True,
                                         reason="https://github.com/TigreGotico/chronologia/issues/2687")),
])
def test_except_this_evening_in_korean_and_bengali(lang, text):
    assert _starts(lang, text) == (datetime(2026, 6, 1, 9),) * 3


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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2465")
@pytest.mark.parametrize("evening,day", [("ma este", 1), ("péntek este", 5)])
def test_before_this_evening_ends_the_rule(evening, day):
    rule = extract_recurrence(f"minden nap 9 órakor {evening} előtt", "hu", ANCHOR)[0]
    assert (rule.byhour, rule.until) == ((9,), datetime(2026, 6, day, 18))
