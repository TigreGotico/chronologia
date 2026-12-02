"""A minute count after a closed clock is not the clock's minutes.

"at 5 pm 10 minutes late" names 17:00; the ten minutes are a length or a
delay.  Only a locale that lists its hour words in
``marker_hour_no_minutes.voc`` refuses a bare hour with a minute count after
it.  Gold is the hour the speaker said, read off the sentence.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 1, 5, 10, 0)


@pytest.mark.parametrize("lang, text, hour", [
    ("en", "the bus leaves at 5 pm 10 minutes late", 17),
    ("en", "at noon 15 minutes break", 12),
    ("pt-PT", "às 17 horas 10 minutos de pausa", 17),
    ("es-CO", "a las 5 de la tarde 10 minutos de descanso", 17),
    ("it", "alle 17 10 minuti di pausa", 17),
    ("nl", "om 17 uur 10 minuten pauze", 17),
    ("nl", "om 5 uur 10 minuten lang", 17),
    ("hi", "शाम 5 बजे 10 मिनट का ब्रेक", 17),
    ("hi", "5 बजे 10 मिनट के लिए", 17),
    ("hi", "कल 5 बजे 30 मिनट की बैठक है", 17),
    ("bn", "বিকেল ৫টায় ১০ মিনিটের বিরতি", 17),
    ("bn", "৫টায় ১০ মিনিটের জন্য", 17),
    # तांई (until, for) makes "दस मिनट" a length: five o'clock, for ten minutes.
    ("mwr", "पांच वज्या दस मिनट तांई", 17),
])
def test_clock_stays(lang, text, hour):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None, text
    s = r.span.start_datetime
    assert (s.hour, s.minute) == (hour, 0)


def test_bare_nine_keeps_its_clock():
    # "às 9" with no day part: 9:00 or 21:00, never a refusal.
    r = extract_timespan("às 9, 30 minutos antes", "pt-PT", ANCHOR)
    assert r is not None
    s = r.span.start_datetime
    assert (s.hour % 12, s.minute) == (9, 0)
