# -*- coding: utf-8 -*-
"""The noun after the minutes of a Kabyle clock ("ddqayeq", "dqayeq").

Sources: kab.wikipedia, Tafsut n Yimaziɣen (revision 116328), writes "ɣef
lxemsa u xemsin n ddqayeq" (5:50).  Dallet, Dictionnaire kabyle-français (SELAF
1982), p. 150, writes a count of minutes without "n": "xemsa ddqayeq".
Tatoeba 12007743 writes the noun with one "d": "Mazal ɛecra n dqayeq."  The
sources give the words; the sentences here are built from them.  Two sentences
are quoted: Tatoeba 8239869 ("He came at seven minutes after ten.") and Tatoeba
11866128 ("Il s'est lassé après quinze minutes.").

Anchor Wednesday 2026-12-23 10:00.  Gold is worked out by hand from the anchor:
a range of two hours with no day part starts at the next 5:00, and a lone clock
takes the next twelve-hour reading (ruling 17).
"""
import unicodedata
from datetime import datetime, timedelta

import pytest
from chronologia import (extract_duration, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)
from chronologia.extract.loader import load_lang_spec

NOW = datetime(2026, 12, 23, 10, 0)

# (text, start, last minute, remainder)
_CLOCKS = [
    ("seg lxemsa ar ssetta u ɛecra n {}", (24, 5, 0), (24, 6, 10), ""),
    ("seg lxemsa u ɛecra n {} ar ssetta", (24, 5, 10), (24, 6, 0), ""),
    ("seg lxemsa u ɛecra n {} ar ssetta u ɛecra n {}",
     (24, 5, 10), (24, 6, 10), ""),
    ("seg lxemsa ar ssetta u xemsa u ɛecrin n {}",
     (24, 5, 0), (24, 6, 25), ""),
    ("seg lxemsa ar ssetta ɣir ɛecra n {}", (24, 5, 0), (24, 5, 50), ""),
    ("seg lxemsa ar ssetta u ɛecra {}", (24, 5, 0), (24, 6, 10), ""),
    ("azekka seg ttesɛa ar lɛecṛa u ɛecrin n {}",
     (24, 9, 0), (24, 10, 20), ""),
    ("timlilit seg ttmanya ar ttesɛa u xemsa n {}",
     (24, 8, 0), (24, 9, 5), "timlilit"),
    ("ɣef lxemsa u xemsa n {}", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa u xemsa {}", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa u xemsa {} n tmeddit", (23, 17, 5), (23, 17, 5), ""),
    ("ɣef lxemsa ɣir xemsa {}", (23, 16, 55), (23, 16, 55), ""),
    ("ɣef 23 u 10 n {}", (23, 23, 10), (23, 23, 10), ""),
    # ten to midnight
    ("ɣef 24 ɣir 10 n {}", (23, 23, 50), (23, 23, 50), ""),
    ("ɣef 24 u 00 n {}", (24, 0, 0), (24, 0, 0), ""),
    ("azekka ɣef 24 ɣir 10 n {}", (24, 23, 50), (24, 23, 50), ""),
    ("seg 22:00 ar 24 ɣir 5 n {}", (23, 22, 0), (23, 23, 55), ""),
    ("seg lxemsa n tmeddit ar 24 ɣir 10 n {}",
     (23, 17, 0), (23, 23, 50), ""),
    # "u" makes a clock with a plain hour too
    ("5 u 10 n {}", (23, 17, 10), (23, 17, 10), ""),
    ("azekka 5 u 10 n {}", (24, 5, 10), (24, 5, 10), ""),
    ("seg 5 u 10 n {} ar 6", (24, 5, 10), (24, 6, 0), ""),
    ("ɣef 5 d 10 n {}", (23, 17, 10), (23, 17, 10), ""),
    ("ɣef 5 d 10 {}", (23, 17, 10), (23, 17, 10), ""),
    ("ttnac d mraw n {}", (23, 12, 10), (23, 12, 10), ""),
    ("azekka ttnac d mraw n {}", (24, 12, 10), (24, 12, 10), ""),
    ("seg lxemsa ar ssetta d ɛecra n {}", (24, 5, 0), (24, 6, 10), ""),
    ("seg lxemsa d ɛecra n {} n tmeddit ar ssetta n tmeddit",
     (23, 17, 10), (23, 18, 0), ""),
    ("Yewweḍ-d ɣef lεacra u sebεa n {}.",
     (23, 10, 7), (23, 10, 7), "Yewweḍ-d"),
    ("azekka ttesεa d mraw n {}", (24, 9, 10), (24, 9, 10), ""),
    # an hour after a day and its month
    ("25 n dujembeṛ 5 u 10 n {}", (25, 5, 10), (25, 5, 10), ""),
    ("dujembeṛ 25 5 u 10 n {}", (25, 5, 10), (25, 5, 10), ""),
    ("25 dujembeṛ lxemsa d ɛecra n {}", (25, 5, 10), (25, 5, 10), ""),
    # a sentence end before the hour is outside the clock
    ("Azul. 5 u 10 n {}", (23, 17, 10), (23, 17, 10), "Azul"),
    # a day part after the noun: a clock, also with a plain hour
    ("5 d 10 n {} n tmeddit", (23, 17, 10), (23, 17, 10), ""),
    ("5 d 10 n {} tmeddit", (23, 17, 10), (23, 17, 10), ""),
    ("5 d 10 n {} n tameddit", (23, 17, 10), (23, 17, 10), ""),
    ("5 d 10 n {} tameddit-a", (23, 17, 10), (23, 17, 10), ""),
    ("tlata d mraw n {} n ṣṣbeḥ", (24, 3, 10), (24, 3, 10), ""),
    ("ɣef tizi n jjuj d mraw n {} n tmeddit",
     (23, 14, 10), (23, 14, 10), "ɣef tizi n"),
    ("seg xemsa d ɛecra n {} n tmeddit ar ttesɛa n tmeddit",
     (23, 17, 10), (23, 21, 0), ""),
    ("seg xemsa ar tmanya d ɛecra n {} n tmeddit",
     (23, 17, 0), (23, 20, 10), ""),
    ("seg lweḥda n tmeddit ar tmanya d xemsa u ɛecrin n {} n tmeddit",
     (23, 13, 0), (23, 20, 25), ""),
    ("seg ssebεa d mraw n {} n tmeddit ar ttesεa n tmeddit",
     (23, 19, 10), (23, 21, 0), ""),
    # a day word and no "seg" (from) directly before the first clock
    ("iḍelli 5 ar ttesɛa u ɛecra n {} n tmeddit",
     (22, 17, 0), (22, 21, 10), ""),
    ("iḍelli ɣef lxemsa u 10 n {} ar ttesɛa n tmeddit",
     (22, 5, 10), (22, 21, 0), ""),
    ("timlilit azekka 5 ar ttesɛa ɣir 10 n {} n tmeddit",
     (24, 17, 0), (24, 20, 50), "timlilit"),
    ("letnayen 5 ar tesɛa u ɛecra n {} n tmeddit",
     (28, 17, 0), (28, 21, 10), ""),
    # a day word between the noun and the second clock
    ("seg lxemsa u ɛecra n {} azekka ar ssetta",
     (24, 5, 10), (24, 6, 0), ""),
    # the noun occurs again behind the range
    ("Timlilit seg ttesɛa ar lɛecṛa u ɛecra n {}. Ad nesteɛfu xemsa n {}.",
     (23, 9, 0), (23, 10, 10), "Timlilit Ad nesteɛfu xemsa n {}"),
    ("seg lxemsa ar ssetta u ɛecra n {}. Mazal ɛecra n {}.",
     (24, 5, 0), (24, 6, 10), "Mazal ɛecra n {}"),
    ("azekka seg ttesɛa ar lɛecṛa u xemsa n {} kra n {}",
     (24, 9, 0), (24, 10, 5), "kra n {}"),
    # the count behind the range follows a digital clock or noon
    ("Timlilit seg xemsa ar 5:15. Mazal xemsa n {}.",
     (24, 5, 0), (24, 5, 15), "Timlilit Mazal xemsa n {}"),
    ("si xemsa ar 10:15, 5 n {} i yal yiwen",
     (23, 5, 0), (23, 10, 15), "5 n {} i yal yiwen"),
    ("seg xemsa ar 10:15 xemsa n {}",
     (23, 5, 0), (23, 10, 15), "xemsa n {}"),
    ("azekka seg ttesɛa ar azal. Ad nesteɛfu 10 n {}.",
     (24, 9, 0), (24, 12, 0), "Ad nesteɛfu 10 n {}"),
    # the noun opens the next sentence: "The minutes run."
    ("seg lxemsa ar tmanya. {} ttazzalent.",
     (24, 5, 0), (24, 8, 0), "{} ttazzalent"),
    # "from 9 to 10 we have no minutes", "from 5 to six and some minutes"
    ("seg 9 ar 10 ur nesɛi ara {}",
     (23, 9, 0), (23, 10, 0), "ur nesɛi ara {}"),
    ("seg 5 ar ssetta u kra n {}", (24, 5, 0), (24, 6, 0), "u kra n {}"),
    ("seg 9 ar 10 ulac {}", (23, 9, 0), (23, 10, 0), "ulac {}"),
    # a length before the range: "Five minutes left.  Tomorrow 5 to 10 pm"
    ("Mazal xemsa n {}. azekka 5 ar 10 n tmeddit",
     (24, 17, 0), (24, 22, 0), "Mazal xemsa n {}"),
    ("Timlilit n ɛecrin n {} iḍelli 6 ar 7 n tmeddit",
     (22, 18, 0), (22, 19, 0), "Timlilit n ɛecrin n {}"),
    ("Nesteɛfa ɛecra n {}, azekka 9 ar 10 n ṣṣbeḥ",
     (24, 9, 0), (24, 10, 0), "Nesteɛfa ɛecra n {}"),
    ("Mazal xemsa n {}. azekka ssetta u ɛecra n {} ar 7 n tmeddit",
     (24, 18, 10), (24, 19, 0), "Mazal xemsa n {}"),
    ("Mazal xemsa n {}. azekka seg ssetta u ɛecra n {} ar 7",
     (24, 6, 10), (24, 7, 0), "Mazal xemsa n {}"),
    # the number next to "ar" follows a digital clock
    ("azekka seg 6:15 u 10 n {} ar 7", (24, 6, 15), (24, 7, 0), "u 10 n {}"),
    # the part of the day of the first clock holds for the end too
    ("letnayen seg 5 n tmeddit ar ttmanya u 20 n {}",
     (28, 17, 0), (28, 20, 20), ""),
    ("azekka 6:20 n tmeddit ar ssebɛa u 15 {}",
     (24, 18, 20), (24, 19, 15), ""),
    # both ends are in the morning: the end is on the next day
    ("seg 10 u 10 n {} n ṣṣbeḥ ar 8 u 10 n {} n ṣṣbeḥ",
     (23, 10, 10), (24, 8, 10), ""),
    ("seg 10 n ṣṣbeḥ ar 8 u 10 n {} ṣṣbeḥ", (23, 10, 0), (24, 8, 10), ""),
    # in a range, "d" makes a clock with a plain hour too
    ("seg 5 d 10 n {} ar 6", (24, 5, 10), (24, 6, 0), ""),
    ("seg 5 d 10 n {} ar 6 n tmeddit", (23, 17, 10), (23, 18, 0), ""),
    ("seg 5 d 10 n {} armi 6 n tmeddit", (23, 17, 10), (23, 18, 0), ""),
    ("azekka seg 9 d 10 n {} ar 5 n tmeddit", (24, 9, 10), (24, 17, 0), ""),
    ("azekka seg 5 d 10 n {} ar 8 n tmeddit akked Karim",
     (24, 17, 10), (24, 20, 0), "akked Karim"),
    ("seg 9 d 10 n {} ar 11 n ṣṣbeḥ azekka", (24, 9, 10), (24, 11, 0), ""),
    ("azekka 5 d 10 n {} ar 8 n tmeddit", (24, 17, 10), (24, 20, 0), ""),
    ("azekka seg 5:15 ar 8 d 10 n {} tameddit",
     (24, 17, 15), (24, 20, 10), ""),
    ("seg lxemsa ar tmanya d ɛecra n {}", (24, 5, 0), (24, 8, 10), ""),
    ("seg lxemsa armi tmanya d ɛecra n {}", (24, 5, 0), (24, 8, 10), ""),
    # the last minute of an hour and of the day
    ("ɣef 5 u 59 n {}", (23, 17, 59), (23, 17, 59), ""),
]


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, start, last, remainder", _CLOCKS)
def test_the_noun_belongs_to_the_clock(text, start, last, remainder, noun):
    got = extract_timespan(text.replace("{}", noun), "kab", anchor=NOW)
    assert got is not None
    assert (got.span.start.datetime(), got.span.end.datetime(),
            got.remainder) == (
        datetime(2026, 12, *start),
        datetime(2026, 12, *last) + timedelta(minutes=1),
        remainder.replace("{}", noun))


# every word of marker_clock_hour.voc, and the hour that comes after 10:00
_ARTICLE_HOURS = {
    "lweḥda": 13, "lwehda": 13, "ssaɛtin": 14, "ssaεtin": 14,
    "ṛṛebɛa": 16, "ṛṛebεa": 16, "rrebɛa": 16, "rrebεa": 16,
    "lxemsa": 17, "elxemsa": 17, "ssetta": 18,
    "ssebɛa": 19, "ssebεa": 19, "ssebɛ": 19, "ssebε": 19, "essebɛa": 19,
    "ttmanya": 20, "ttesɛa": 21, "ttesεa": 21,
    "lɛecṛa": 10, "lεecṛa": 10, "lɛecra": 10, "lεecra": 10,
    "lɛacra": 10, "lεacra": 10, "elɛecṛa": 10,
    "leḥdac": 11, "leḥḍac": 11, "lehdac": 11,
    "ttnac": 12, "ṭṭnac": 12, "eṭṭnac": 12,
}


def test_the_article_hours_are_the_words_of_the_locale_file():
    assert load_lang_spec("kab").connectors["clock_hour"] == set(_ARTICLE_HOURS)


@pytest.mark.parametrize("word, hour", [
    *_ARTICLE_HOURS.items(),
    # decomposed letters; "eṭṭnac" and "elɛecṛa" are no number in that form
    # (chronologia#1353)
    *((unicodedata.normalize("NFD", word), _ARTICLE_HOURS[word])
      for word in ("lweḥda", "ṛṛebɛa", "lɛecṛa", "leḥḍac", "ṭṭnac")),
])
def test_an_article_hour_makes_a_clock_with_and(word, hour):
    got = extract_timespan(word + " d mraw n ddqayeq", "kab", anchor=NOW)
    assert got is not None
    assert (got.span.start.datetime(), got.remainder) == (
        datetime(2026, 12, 23, hour, 10), "")


@pytest.mark.parametrize("text", [
    "Timlilit ɣef 5. Ɣir 10 n dqayeq.",       # Meeting at 5. Only 10 minutes.
    "Timlilit ɣef lxemsa, ɣir ɛecra n dqayeq.",
    "Timlilit ɣef lxemsa. U ɛecra n dqayeq.",
    "Timlilit ɣef lxemsa! D ɛecra n dqayeq kan.",
    "timlilit ass n 12, ɣir 10 n dqayeq",     # on the 12th
    "Timlilit ɣef 5 u. 10 n dqayeq.",
    "5 u 10, n dqayeq",
    "5 u 10 n, dqayeq",
])
def test_a_clock_has_no_punctuation_inside(text):
    assert extract_timespan(text, "kab", anchor=NOW) is None
    assert extract_event(text, "kab", anchor=NOW) is None
    assert extract_duration(text, "kab").duration == timedelta(minutes=10)


@pytest.mark.parametrize("text, minutes", [
    ("24 u 10 n dqayeq", 10),                 # no clock 24:10
    ("24 u 5 n dqayeq", 5),
    ("5 u 60 n dqayeq", 60),                  # no minute 60
    ("seg ɛecra n dqayeq ar xemsa", 10),      # the unit is on the left side
    ("seg 5 ar 6 n dqayeq", 6),               # from 5 to 6 minutes
    ("seg xemsa ar ɛecra n dqayeq", 10),
    # 25: the "u" is inside the number
    ("seg xemsa ar xemsa u ɛecrin n dqayeq", 25),
    ("xemsa u ɛecrin dqayeq", 25),
    ("seg 5 ar d 10 n dqayeq", 10),           # "d" with no hour before it
    ("yiwet n ssaɛa u xemsa n dqayeq", 65),   # an hour and five minutes
    ("deg 2026 ɣir 10 n dqayeq", 10),         # in 2026 only 10 minutes
    ("ɣir 10 n dqayeq i 5", 10),              # only 10 minutes for 5
    ("5 u 90 n dqayeq", 90),
    ("24 u 1 n dqayeq", 1),
    ("seg 5 ar 6 ɣef 10 n dqayeq", 10),       # "ɣef" (at) joins no hour and minutes
])
def test_a_count_of_minutes_is_no_clock(text, minutes):
    assert extract_timespan(text, "kab", anchor=NOW) is None
    got = extract_duration(text, "kab")
    assert got is not None and got.duration == timedelta(minutes=minutes)


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text", [
    "Semmus d mraw n {} kan yeɛya.",          # fifteen minutes
    "Semmus d mraw n {}. Tameddit ad nruḥ.",  # the day part is in a new sentence
    "Semmus d mraw n {}, tameddit ad nruḥ.",
    "ger 5 d 10 n {}",                        # between 5 and 10 minutes
    "ger 5 d 10 {}",
    "d semmus d mraw n {}",                   # it is fifteen minutes
    "5 d 10 n {} ɣef",
    "Ad nruḥ ar taddart. Semmus d mraw n {} kan.",  # "ar" is in the sentence before
])
def test_two_counts_joined_by_and_are_no_clock(text, noun):
    text = text.replace("{}", noun)
    assert extract_timespan(text, "kab", anchor=NOW) is None


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, start, last", [
    ("timlilit seg lxemsa ar ssetta u ɛecra n {}", (24, 5, 0), (24, 6, 10)),
    ("timlilit seg lxemsa u ɛecra n {} ar ssetta", (24, 5, 10), (24, 6, 0)),
    ("timlilit azekka ɣef lxemsa u xemsa n {}", (24, 5, 5), (24, 5, 5)),
    ("timlilit azekka ttnac d mraw n {}", (24, 12, 10), (24, 12, 10)),
    # a unit word behind the part of the day: "on Monday"
    ("timlilit seg 9 ar 10 u 15 n {} n ṣṣbeḥ ass n letnayen",
     (28, 9, 0), (28, 10, 15)),
    ("timlilit seg 5 d 10 n {} ar 6 n tmeddit", (23, 17, 10), (23, 18, 0)),
    ("timlilit azekka seg 5 d 10 n {} ar 6:15 n tmeddit",
     (24, 17, 10), (24, 18, 15)),
    ("timlilit seg 5 d 10 n {} alamma d 6 n tmeddit",
     (23, 17, 10), (23, 18, 0)),
    ("timlilit seg 5 d 10 n {} ar 6 d wezgen n tmeddit",
     (23, 17, 10), (23, 18, 30)),
    ("timlilit seg lxemsa ar tmanya d ɛecra n {}", (24, 5, 0), (24, 8, 10)),
    ("timlilit seg 5 d 10 n {} ar 6 u 10 n {} n tmeddit",
     (23, 17, 10), (23, 18, 10)),
])
def test_the_minutes_of_a_clock_are_not_the_length_of_the_event(
        text, start, last, noun):
    text = text.replace("{}", noun)
    got = extract_event(text, "kab", anchor=NOW)
    assert (got.span.start.datetime(), got.span.end.datetime(),
            got.duration, got.summary) == (
        datetime(2026, 12, *start),
        datetime(2026, 12, *last) + timedelta(minutes=1), None, "timlilit")
    assert extract_duration(text, "kab") is None


def test_and_outside_the_range_joins_two_counts():
    # fifteen minutes from 5 to 6
    text = "semmus d mraw n dqayeq seg 5 ar 6"
    got = extract_timespan(text, "kab", anchor=NOW)
    assert (got.span.start.datetime(), got.span.end.datetime(),
            got.remainder) == (
        datetime(2026, 12, 24, 5), datetime(2026, 12, 24, 6, 1),
        "semmus d mraw n dqayeq")
    assert extract_duration(text, "kab") is not None


def test_an_event_has_a_clock_and_a_length():
    got = extract_event("timlilit ɣef lxemsa u xemsa n dqayeq i ɛecra n dqayeq",
                        "kab", anchor=NOW)
    assert got.span.start.datetime() == datetime(2026, 12, 23, 17, 5)
    assert got.duration == timedelta(minutes=10)


@pytest.mark.parametrize("text, day", [
    # "meeting 12 January, only 10 minutes"
    ("timlilit yennayer 12, ɣir 10 n dqayeq", datetime(2027, 1, 12)),
    ("timlilit letnayen 11, ɣir 10 n dqayeq", datetime(2026, 12, 28)),
])
def test_a_day_before_a_comma_is_no_hour(text, day):
    got = extract_event(text, "kab", anchor=NOW)
    assert got.span.start.datetime() == day
    assert got.duration == timedelta(minutes=10)


def test_the_length_after_another_minute_noun_stays():
    # "tesdatin" is a length unit and no word of marker_minute_noun.voc
    assert extract_duration("ɣef 5 u 10 n tesdatin",
                            "kab").duration == timedelta(minutes=10)


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, rest", [
    ("D ɛecra n {}.", "D"),                      # it is ten minutes
    ("Yemmeslay ɣef ɛecra n {}.", "Yemmeslay ɣef"),
    ("Ṛǧiɣ ɛecra n {} tameddit-a.", "Ṛǧiɣ tameddit-a"),
])
def test_minutes_with_no_hour_are_a_length(text, rest, noun):
    got = extract_duration(text.replace("{}", noun), "kab")
    assert got is not None
    assert (got.duration, got.remainder) == (timedelta(minutes=10), rest)


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, start, last", [
    ("seg lxemsa ar 18:10 n {}", (23, 5, 0), (23, 18, 10)),
    ("seg 5:10 n {} ar 6", (24, 5, 10), (24, 6, 0)),
])
def test_a_range_with_a_digital_clock_and_the_noun(text, start, last, noun):
    got = extract_timespan(text.replace("{}", noun), "kab", anchor=NOW)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        datetime(2026, 12, *start),
        datetime(2026, 12, *last) + timedelta(minutes=1))


def test_another_unit_after_the_number_is_no_clock():
    # "from 5 to 6 and 10 days" is no range from 5:00 to 6:10
    got = extract_timespan("seg 5 ar 6 u 10 n wussan", "kab", anchor=NOW)
    assert got is None or got.span.start.datetime() != datetime(2026, 12, 24, 5)


def test_a_day_word_before_and_is_no_hour():
    got = extract_timespan("seg 5 ar azekka u 10 n dqayeq", "kab", anchor=NOW)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        datetime(2026, 12, 24), datetime(2026, 12, 25))


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text", [
    "seg 5 ar 6 n {}",                        # from 5 to 6 minutes
    "seg 5 ar 6 {}",
    "seg 5 n {} ar 6",
    "azekka, 5 n {} ar ttesɛa",
    "25 dujembeṛ, 5 n {} ar ttesɛa",
    "azekka seg lxemsa u 10 n {} ar 11 n {}",
    "letnayen seg lxemsa ar 11 n {} kra n {}",
])
def test_a_range_with_a_count_of_minutes_is_no_clock_range(text, noun):
    assert extract_timespan(text.replace("{}", noun), "kab", anchor=NOW) is None


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text", [
    "Mazal xemsa u ɛecrin n {}. Tameddit ad nruḥ.",
    "Mazal xemsa u ɛecrin n {}, tameddit ad nruḥ.",
])
def test_a_day_part_behind_punctuation_leaves_the_length(text, noun):
    # 25 minutes left; we go in the evening
    got = extract_duration(text.replace("{}", noun), "kab")
    assert got is not None and got.duration == timedelta(minutes=25)


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text", [
    # hours of Tatoeba that the number reader does not know (chronologia#2032)
    "azekka ɣef ttmenya u ɛecra n {} n ṣṣbeḥ",
    "timlilit ɣef sseɛtin ɣir xemsa n {} tameddit azekka",
    "azekka ttmenya u ɛecra n {} n ṣṣbeḥ",
    "azekka ɣef ttmenya d ɛecra n {} n ṣṣbeḥ",
    "azekka ɣef tizi n ttmenya ɣir ɛecra n {} n ṣṣbeḥ",
    "azekka seg 5 armi ttmenya ɣir ɛecra n {} n ṣṣbeḥ",
    "azekka seg 5 alarmi ttmenya d ɛecra n {} n ṣṣbeḥ",
    "azekka seg 5 alamma d ttmenya ɣir ɛecra n {} n ṣṣbeḥ",
    "azekka seg 5 alamma d tizi n ttmenya d ɛecra n {} n ṣṣbeḥ",
])
def test_the_minutes_after_an_unknown_hour_are_no_length(text, noun):
    text = text.replace("{}", noun)
    assert extract_duration(text, "kab") is None
    assert extract_event(text, "kab", anchor=NOW) is None


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, minutes", [
    ("Yella d ɛecra n {} n tmeddit", 10),
    ("Ṛǧiɣ ɣir ɛecra n {} tameddit-a", 10),        # I waited only ten minutes
    ("yiwet n ssaɛa u 10 n {} n tmeddit", 70),     # an hour and ten minutes
    ("5 u 90 n {} n tmeddit", 90),
    ("xemsa u 90 n {} n tmeddit", 90),
    ("semmus d mraw n {} ar ɛecrin n {} n tmeddit", 20),
    ("Timlilit ɣef 6:15 ɣir 10 n {} tameddit", 10),  # at 6:15, only 10 minutes
    ("Mazal 5 d 10 n {}. Ar 6 n tmeddit!", 10),    # "Until six!"
    ("Nemmeslay ɣef Tom, ɣir 10 n {} tameddit-a", 10),
    ("Yella d Karim ɣir 10 n {} tameddit-a", 10),  # "d" (with) leads no hour
    ("D Karim ɣir 10 n {} tameddit-a", 10),        # it is Karim
    ("Yemmeslay ɣef Tom ɣir 10 n {}", 10),         # about Tom, only 10 minutes
    ("Nerǧa armi yusa Tom ɣir 10 n {} tameddit-a", 10),  # until Tom came
])
def test_a_length_before_a_part_of_the_day(text, minutes, noun):
    got = extract_duration(text.replace("{}", noun), "kab")
    assert got is not None and got.duration == timedelta(minutes=minutes)


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, spans", [
    # "ar" stands before a place, behind the clock and before it
    ("timlilit letnayen 5 d 10 n {} ar tɣiwant", [((28, 5, 10), (28, 5, 10))]),
    ("Ad nruḥ ar taddart letnayen setta d ɛecra n {}",
     [((28, 6, 10), (28, 6, 10))]),
    ("letnayen 5 d 10 n {} ar 6", [((28, 5, 10), (28, 5, 10))]),
    # a part of the day before the clock, and one behind it
    ("azekka tameddit 5 d 10 n {} tameddit-a",
     [((24, 17, 10), (24, 17, 10)), ((23, 18, 0), (23, 20, 59))]),
    ("seg letnayen ar lexmis 5 d 10 n {}", [((28, 0, 0), (31, 5, 10))]),
    # fifteen minutes from 5:10 to 6: the first "d" is outside the range
    ("letnayen semmus d mraw n {} seg 5 d 10 n {} ar 6",
     [((28, 5, 10), (28, 6, 0))]),
])
def test_every_mention_has_its_clock_on_its_day(text, spans, noun):
    got = extract_timespans(text.replace("{}", noun), "kab", anchor=NOW)
    assert [(m.span.start.datetime(), m.span.end.datetime()) for m in got] == [
        (datetime(2026, 12, *start), datetime(2026, 12, *last) + timedelta(minutes=1))
        for start, last in spans]


def test_the_range_of_one_text_leaves_the_next_text_alone():
    clock = "letnayen 5 d 10 n ddqayeq"
    assert extract_timespans(clock + " ar 6", "kab", anchor=NOW)
    assert extract_timespan(clock, "kab", anchor=NOW) is None


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, rule", [
    # each day at 5:10, until Thursday
    ("yal ass seg lxemsa d ɛecra n {} ar lexmis",
     "FREQ=DAILY;UNTIL=20261225T000000;BYHOUR=5;BYMINUTE=10"),
    ("yal letnayen seg 5 d 10 n {} ar lexmis",
     "FREQ=WEEKLY;UNTIL=20261225T000000;BYDAY=MO;BYHOUR=5;BYMINUTE=10"),
    # from Monday to Thursday at 5:10
    ("yal ass seg letnayen ar lexmis 5 d 10 n {}",
     "FREQ=DAILY;UNTIL=20261224T051000"),
    # the end is a clock, so it is no last day of the rule
    ("yal ass seg letnayen ar 5 d 10 n {}", "FREQ=DAILY;BYHOUR=5;BYMINUTE=10"),
    # until Thursday at 5:10
    ("yal ass armi lexmis 5 d 10 n {}", "FREQ=DAILY;UNTIL=20261224T051000"),
    ("yal ass armi letnayen lxemsa d ɛecra n {}", "FREQ=DAILY;UNTIL=20261228T051000"),
    # the first clock is of the end, the second one of the rule
    ("yal ass armi lexmis lxemsa d 10 n {} akked lɛecṛa d 5 {}",
     "FREQ=DAILY;UNTIL=20261224T051000;BYHOUR=10;BYMINUTE=5"),
    ("yal ass alarmi lexmis lxemsa d 10 n {} akked ssetta d 5 {}",
     "FREQ=DAILY;UNTIL=20261224T051000;BYHOUR=6;BYMINUTE=5"),
    # a range with no "seg"
    ("yal letnayen 5 d 10 n {} ar 6 d 20 n {}",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=5;BYMINUTE=10"),
    ("yal tameddit lxemsa d ɛecra n {} ar ssetta d ɛecrin n {}",
     "FREQ=DAILY;BYHOUR=17;BYMINUTE=10"),
    # a range with a dash has its sign in the words behind it
    ("yal ass 7 d 20 n {} - 7 d 40 n {} armi yennayer",
     "FREQ=DAILY;UNTIL=20270101T000000;BYHOUR=7;BYMINUTE=20"),
    ("yal letnayen 5 d 10 n {} - 7 d 20 n {} n tmeddit armi yennayer",
     "FREQ=WEEKLY;UNTIL=20270101T000000;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
    # the part of the day stands before the clock
    ("yal letnayen tameddit 5 d 10 n {} ar tɣiwant",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
])
def test_a_rule_keeps_the_clock_of_a_range(text, rule, noun):
    got = extract_recurrence(text.replace("{}", noun), "kab", anchor=NOW)
    assert got.recurrence.to_string() == rule


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
@pytest.mark.parametrize("text, rule", [
    # the article of the hour makes the clock, and the number 5 has none
    ("yal letnayen tameddit lxemsa d ɛecra n {}",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
    ("yal letnayen tameddit lxemsa d ɛecra {}",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
    # the small hours of Monday night are on Tuesday
    ("yal letnayen iḍ lxemsa d ɛecra n {}",
     "FREQ=WEEKLY;BYDAY=TU;BYHOUR=5;BYMINUTE=10"),
    ("yal letnayen tameddit ɣef 5 d 10 n {}",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
    ("yal letnayen 5 d 10 n {} n tmeddit",
     "FREQ=WEEKLY;BYDAY=MO;BYHOUR=17;BYMINUTE=10"),
])
def test_a_rule_keeps_the_clock_beside_a_part_of_the_day(text, rule, noun):
    got = extract_recurrence(text.replace("{}", noun), "kab", anchor=NOW)
    assert (got.recurrence.to_string(), got.remainder) == (rule, "")


@pytest.mark.parametrize("noun", ["ddqayeq", "dqayeq"])
def test_two_counts_beside_a_rule_are_no_clock(noun):
    # each day, fifteen minutes
    got = extract_recurrence(f"yal ass semmus d mraw n {noun}", "kab", anchor=NOW)
    assert got.recurrence.to_string() == "FREQ=DAILY"
