# -*- coding: utf-8 -*-
"""A zone code after a clock time is read in every language.

The codes are international, so one table (``chronologia/data/zone_codes.tab``)
serves all locales.  A code from that table counts only when the text writes it
in capitals beside lower-case words (or as the one cased word of the text) and
it stands directly after a clock reading.

Anchor: Tuesday 2017-06-27 13:04 at UTC+01:00.  Every clock below is 18:00 or
later, so it falls on the same day.  Each expected instant is the wall clock
in the written zone; the offsets are hand-listed from the IANA tz database
(CET +1:00, EST -5:00, PST -8:00, JST +9:00, KST +9:00, CEST +2:00, UTC 0).
"""
from datetime import datetime, timedelta, timezone

import pytest

from chronologia import Reason
from chronologia.extract import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4, tzinfo=timezone(timedelta(hours=1)))
NAIVE_ANCHOR = datetime(2017, 6, 27, 13, 4)

CET, CEST, EST, PST, JST, KST, UTC = 60, 120, -300, -480, 540, 540, 0

# (language, text, hour, minute, offset in minutes)
READS = [
    ("de", "um 18 Uhr CET", 18, 0, CET),
    ("de", "um 18:00 Uhr CET", 18, 0, CET),
    ("de", "sollte um 18 Uhr CET einschalten", 18, 0, CET),
    ("de", "18:00 CET", 18, 0, CET),
    ("de", "um 18 Uhr 15 EST", 18, 15, EST),
    ("nl", "om 18 uur CET", 18, 0, CET),
    ("nl", "om 18:00 uur CET", 18, 0, CET),
    ("nl", "om 18.00 uur PST", 18, 0, PST),
    ("fr", "à 18 heures EST", 18, 0, EST),
    ("fr", "à 18h EST", 18, 0, EST),
    ("fr", "à 18h30 PST", 18, 30, PST),
    ("fr", "18:00 EST", 18, 0, EST),
    ("it", "alle 18:00 EST", 18, 0, EST),
    ("it", "alle 18 CET", 18, 0, CET),
    ("es", "a las 18:00 PST", 18, 0, PST),
    ("es", "a las 6 de la tarde EST", 18, 0, EST),
    ("pt", "às 18h CET", 18, 0, CET),
    ("pt", "às 18:00 JST", 18, 0, JST),
    ("da", "kl. 18 CET", 18, 0, CET),
    ("sv", "klockan 18 CET", 18, 0, CET),
    ("sv", "kl 18 EST", 18, 0, EST),
    ("pl", "o 18:00 CET", 18, 0, CET),
    ("pl", "o 18:00 JST", 18, 0, JST),
    ("ru", "в 18:00 CET", 18, 0, CET),
    ("ru", "в 18 часов EST", 18, 0, EST),
    ("uk", "о 18:00 CET", 18, 0, CET),
    ("cs", "v 18:00 CET", 18, 0, CET),
    ("ro", "la ora 18 CET", 18, 0, CET),
    ("fi", "kello 18 CET", 18, 0, CET),
    ("hu", "18 órakor CET", 18, 0, CET),
    ("el", "στις 18:00 EST", 18, 0, EST),
    ("ar", "الساعة 18:00 EST", 18, 0, EST),
    ("he", "בשעה 18:00 EST", 18, 0, EST),
    ("hi", "18:00 JST", 18, 0, JST),
    ("ja", "18時 JST", 18, 0, JST),
    ("ja", "18時30分 JST", 18, 30, JST),
    ("ja", "午後6時 JST", 18, 0, JST),
    ("zh", "18:00 PST", 18, 0, PST),
    ("zh", "18点 EST", 18, 0, EST),
    ("ko", "18시 EST", 18, 0, EST),
    ("ko", "오후 6시 KST", 18, 0, KST),
    ("th", "18:00 UTC", 18, 0, UTC),
    ("vi", "18:00 UTC", 18, 0, UTC),
    ("lt", "18:00 CET", 18, 0, CET),
    ("is", "18:00 GMT", 18, 0, UTC),
    ("de", "um 18 Uhr CEST", 18, 0, CEST),
    ("de", "um 18 Uhr MEZ", 18, 0, CET),
    ("de", "um 18:00 Uhr MESZ", 18, 0, CEST),
]


def _read(lang, text, anchor=ANCHOR):
    return extract_timespan(text, lang, anchor, refuse=frozenset(Reason))


@pytest.mark.parametrize("lang,text,hour,minute,offset", READS)
def test_zone_code_after_clock_is_read(lang, text, hour, minute, offset):
    got = _read(lang, text)
    want = datetime(2017, 6, 27, hour, minute,
                    tzinfo=timezone(timedelta(minutes=offset)))
    assert got is not None and not any(c in got.remainder for c in ("CET", "EST", "PST", "JST", "KST", "UTC", "GMT", "CEST"))
    assert got.span.start == want
    assert got.span.start.utcoffset() == timedelta(minutes=offset)


@pytest.mark.parametrize("lang,text,hour,minute,offset", READS[:12])
def test_naive_anchor_gives_the_same_zoned_instant(lang, text, hour, minute, offset):
    got = _read(lang, text, NAIVE_ANCHOR)
    want = datetime(2017, 6, 27, hour, minute,
                    tzinfo=timezone(timedelta(minutes=offset)))
    assert got.span.start == want


@pytest.mark.parametrize("lang", ["bn", "cy", "eo", "fil", "ga", "hi", "hy", "is",
                                  "ja", "ka", "ko", "lt", "lv", "mk", "mt", "mwr",
                                  "sq", "sw", "ta", "th", "vi", "zh"])
def test_utc_and_gmt_in_locales_that_listed_no_zone(lang):
    for code in ("UTC", "GMT"):
        got = _read(lang, f"18:00 {code}")
        assert got is not None, (lang, code)
        assert got.span.start == datetime(2017, 6, 27, 18, 0, tzinfo=timezone.utc)
        assert got.span.start.utcoffset() == timedelta(0)


# Texts that must not take a zone: a word equal to a code, a lower-case code,
# a code in an all-capitals text, a code not directly after the clock.
NO_ZONE = [
    # a code that opens the next sentence is not the zone of the clock
    ("pt-PT", "A aula começa às 18h. EST de Setúbal, sala 2."),
    ("pt-BR", "A reunião é às 18h. EST é a sigla da escola."),
    ("es-CO", "La clase es a las 6. EST es la sigla de la escuela."),
    ("fr", "Rendez-vous à 18h. CET après-midi sera long."),
    ("fr", "18 h. EST-CE que tu viens ?"),
    ("it", "Ci vediamo alle 18. EST è il nome della società."),
    ("de", "Wir treffen uns um 18 Uhr. EST steht für die Schule."),
    ("da", "Vi ses kl. 18. EST er navnet på skolen."),
    ("kab", "Ad nemlil ɣef 18:00. EST d isem n uɣerbaz."),
    ("hi", "6 बजे। EST"),
    # a part-of-day word that ends the sentence is no dotted meridiem
    ("pt-PT", "A aula é às 6 da tarde. EST de Setúbal, sala 2."),
    ("pt-BR", "A reunião é às 6 da tarde. EST é a sigla da escola."),
    ("es-CO", "La clase es a las 6 de la tarde. EST es la sigla de la escuela."),
    ("fr", "Rendez-vous à 6 h du soir. CET après-midi sera long."),
    ("fr", "On se voit à 6 h du soir. EST-CE que tu viens ?"),
    ("it", "Ci vediamo alle 6 di sera. EST è il nome della società."),
    ("de", "Wir treffen uns um 6 Uhr abends. EST steht für die Schule."),
    ("da", "Vi ses kl. 6 om aftenen. EST er navnet på skolen."),
    ("fr", "il est 18 heures, est-ce que tu viens"),
    ("fr", "à 18h est arrivé le train"),
    ("fr", "18 h, cet après-midi"),
    ("fr", "à 18h cet homme"),
    ("fr", "à 18h cet"),
    ("fr", "rendez-vous à 18h est"),
    ("fr", "à 18h est-ce possible"),
    ("fr", "il est 18h30, est-ce vrai"),
    ("fr", "à 18h est"),
    ("fr", "à 18h pst"),
    ("fr", "EST à 18h"),
    ("fr", "À 18H EST"),
    ("fr", "IL EST 18 HEURES EST"),
    ("de", "um 18 Uhr cet"),
    ("de", "um 18 Uhr pst"),
    ("de", "um 18 Uhr est"),
    ("de", "um 18 Uhr jst"),
    ("de", "UM 18 UHR CET"),
    ("de", "CET um 18 Uhr"),
    ("de", "um 18 Uhr und danach CET"),
    ("nl", "om 18 uur pst"),
    ("nl", "OM 18 UUR PST"),
    ("it", "alle 18 est"),
    ("it", "ALLE 18 CET"),
    ("ro", "la ora 18 est"),
    ("ro", "la ora 18 cet"),
    ("ca", "a les 18 est"),
    ("ca", "A LES 18:00 EST"),
    ("es", "a las 18:00 est"),
    ("es", "A LAS 18:00 PST"),
    ("pt", "às 18h est"),
    ("da", "KL. 18 CET"),
    ("sv", "kl 18 est"),
    ("pl", "o 18:00 est"),
    ("ru", "В 18:00 CET"),
    ("ja", "18時 jst"),
    ("zh", "下午6点 pst"),
    ("hi", "6 बजे est"),
    ("hi", "6 बजे utc"),
]


@pytest.mark.parametrize("lang,text", NO_ZONE)
def test_no_zone_is_read(lang, text):
    got = _read(lang, text)
    assert got is None or got.span.start.tzinfo is None


def test_there_are_at_least_thirty_must_not_read_texts():
    assert len(NO_ZONE) >= 30


def test_a_code_the_locale_lists_is_read_in_lower_case_and_in_capitals():
    for text in ("om 18 uur cet", "om 18 uur CET"):
        assert _read("nl", text).span.start.utcoffset() == timedelta(hours=1)
    for text in ("at 6 pm est", "at 6 pm EST"):
        assert _read("en", text).span.start.utcoffset() == timedelta(hours=-5)


def test_zone_in_a_part_of_the_day_phrase_keeps_the_wall_clock():
    got = _read("hi", "शाम 6 बजे EST", datetime(2017, 6, 27, 19, 4))
    assert got.span.start.utcoffset() == timedelta(hours=-5)
    assert got.span.start.replace(tzinfo=None).hour == 18


def test_zoned_hour_with_a_pm_word_keeps_its_afternoon_reading():
    # 8 of the evening at CET (+1:00) is 20:00 CET, which is 19:00 UTC.
    got = _read("oc", "Aqueste vèspre a 8 oras CET")
    assert got.span.start == datetime(2017, 6, 27, 19, 0, tzinfo=timezone.utc)
    assert got.span.start.utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize("lang,text", [
    ("ja", "18時 ESTです"), ("ja", "18時 JSTに開始"), ("ja", "18:00 CETで"),
    ("zh", "18:00 EST开始"), ("hi", "6 बजे ESTपर"), ("de", "um 18 Uhr CETÄ"),
    ("en", "at 6 pm ESTです"),
])
def test_a_code_with_a_glued_tail_is_no_zone(lang, text):
    got = _read(lang, text)
    assert got is not None and got.span.start.hour == 18
    assert got.span.start.tzinfo is None


@pytest.mark.parametrize("text,day,hour,offset", [
    ("at 6 p.m. EST", 27, 18, -300),
    ("the call is at 6 p.m. EST tomorrow", 28, 18, -300),
    ("6 a.m. PST", 28, 6, -480),
    ("at 6 p.m. UTC", 27, 18, 0),
    ("at 6 P.M. EST", 27, 18, -300),
    ("at 6.30 p.m. EST", 27, 18, -300),
])
def test_the_dot_of_a_meridiem_is_no_sentence_end(text, day, hour, offset):
    got = _read("en", text, datetime(2017, 6, 27, 13, 4, tzinfo=timezone.utc))
    assert (got.span.start.day, got.span.start.hour) == (day, hour)
    assert got.span.start.utcoffset() == timedelta(minutes=offset)


@pytest.mark.parametrize("lang,text,offset", [
    ("es", "a las 6 p. m. EST", -300), ("es-CO", "a las 6 a. m. PST", -480),
])
def test_a_spaced_dotted_meridiem_keeps_the_zone(lang, text, offset):
    got = _read(lang, text)
    assert got.span.start.utcoffset() == timedelta(minutes=offset)
