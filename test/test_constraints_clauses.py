"""A clock and a day that stand in two clauses, or in one."""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2026, 6, 10, 9)      # a Wednesday


def start_of(text, lang):
    return extract_timespan(text, lang, NOW).span.start


def spans(text, lang):
    return [(mention.span.start, mention.span.end) for mention in extract_timespans(text, lang, NOW)]


@pytest.mark.parametrize("lang, text", [
    ("en", "remind me at one that the exam is on friday"),
    ("de", "erinnere mich um eins dass die prüfung am freitag ist"),
    ("es", "avísame a la una que el examen es el viernes"),
    ("pt", "lembra-me à uma que o exame é na sexta"),
    ("it", "ricordami all'una che l'esame è venerdì"),
    ("fi", "muistuta minua kello yksi että koe on perjantaina"),
    ("nl", "herinner me om één dat het examen vrijdag is"),
    ("sv", "påminn mig klockan ett att provet är på fredag"),
    ("pl", "przypomnij mi o pierwszej że egzamin jest w piątek"),
    ("cs", "připomeň mi v jednu že zkouška je v pátek"),
    ("ro", "amintește-mi la unu că examenul este vineri"),
    ("ca", "recorda'm a la una que l'examen és divendres"),
    ("gl", "lémbrame á unha que o exame é o venres"),
    ("hu", "emlékeztess egykor hogy pénteken vizsga van"),
    ("tr", "saat birde annemi ara cuma sınavım var"),
    ("el", "θύμισέ μου στη μία ότι η εξέταση είναι την παρασκευή"),
    ("hr", "podsjeti me u jedan da je ispit u petak"),
])
def test_one_behind_a_clock_word_is_a_clock(lang, text):
    assert start_of(text, lang) == datetime(2026, 6, 10, 13)


@pytest.mark.parametrize("lang, text, start", [
    ("en", "tomorrow we leave at one sharp", datetime(2026, 6, 11, 1)),
    ("de", "morgen holst du mich um eins ab", datetime(2026, 6, 11, 1)),
    ("en", "call one friend at 5 tomorrow", datetime(2026, 6, 11, 5)),
])
def test_one_beside_a_day(lang, text, start):
    assert start_of(text, lang) == start
