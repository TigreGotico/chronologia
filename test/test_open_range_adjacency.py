"""An open range ignores a sentence end before its endpoint, and a trailing
marker far from its endpoint.

Anchor: Tuesday 2017-06-27 13:04.  The must-change golds are calendar
arithmetic from it; the unchanged table holds the readings of origin/dev.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
FRI = ((2017, 6, 30, 0, 0), (2017, 7, 1, 0, 0))


def _read(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    if got is None:
        return "None"
    return f"{got.span.start:%Y-%m-%d %H:%M}..{got.span.end:%Y-%m-%d %H:%M}"


def _span(text, lang):
    a, b = _read(text, lang).split("..")
    parts = lambda s: tuple(int(x) for x in s.replace("-", " ").replace(
        ":", " ").split())
    return parts(a), parts(b)


@pytest.mark.parametrize("lang,text,gold", [
    ("en", "until about. Friday we rest", FRI),
    ("en", "until late. Friday is a holiday", FRI),
    ("de", "bis etwa.\nAm Freitag ruhen wir", FRI),
    ("de", "bis Ende. Am Freitag ruhen wir", FRI),
    ("en", "Until later! Friday works for me", FRI),
    ("en", "Until you call me, I will wait. See you friday.", FRI),
    ("nl", "Tot laat! Vrijdag zie ik je", FRI),
    # "vente litt til" = wait a bit more: "til" is no marker
    ("nb", "Pakken kommer om en dag, så vi må vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("nn", "Pakken kjem fram om ein dag, så vi lyt vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("sv", "Paketet levereras om två arbetsdagar, så vi får vänta lite till.",
     ((2017, 6, 29, 0, 0), (2017, 6, 30, 0, 0))),
    ("ms", "Tukang tala piano akan datang ke rumah kita pukul tiga petang "
           "ini, jadi tolong kemaskan ruang tamu sebelum dia sampai",
     ((2017, 6, 27, 15, 0), (2017, 6, 27, 15, 1))),
])
def test_clause_apart_from_marker_is_no_open_range(lang, text, gold):
    assert _span(text, lang) == gold


# readings of origin/dev, which the change must keep
UNCHANGED = [
    ('nl', 'tot en met vrijdag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('nb', 'til og med fredag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('da', 'til og med fredag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('sv', 'till och med den 15 augusti',
     '2017-06-27 13:04..2017-08-16 00:00'),
    ('en', 'until exactly 3pm',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('en', 'until almost midnight',
     '2017-06-27 13:04..2017-06-28 00:01'),
    ('en', 'until sometime next week',
     '2017-06-27 13:04..2017-07-10 00:00'),
    ('en', 'since just before christmas',
     '2016-12-25 00:00..2017-06-27 13:04'),
    ('fr', "jusqu'à exactement 15h",
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('fr', 'depuis juste avant Noël',
     '2016-12-25 00:00..2017-06-27 13:04'),
    ('de', 'bis einschließlich Freitag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('de', 'bis genau 15 Uhr',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('de', 'bis kurz vor Mitternacht',
     '2017-06-27 13:04..2017-06-28 00:01'),
    ('de', 'seit kurz nach Weihnachten',
     '2016-12-25 00:00..2017-06-27 13:04'),
    ('pt', 'até quase meia-noite',
     '2017-06-27 13:04..2017-06-28 00:01'),
    ('pt', 'até pouco antes das 15h',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('pt', 'desde pouco antes do Natal',
     '2016-12-25 00:00..2017-06-27 13:04'),
    ('it', 'fino a quasi mezzanotte',
     '2017-06-27 13:04..2017-06-28 00:01'),
    ('es', 'desde más o menos 2010',
     '2010-01-01 00:00..2017-06-27 13:04'),
    ('gl', 'ata arredor das 15h',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('tr', "saat 15'e kadar",
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('tr', 'yarın sabaha kadar',
     '2017-06-27 13:04..2017-06-29 00:00'),
    ('ro', 'din luna martie',
     '2017-03-01 00:00..2017-06-27 13:04'),
    ('ro', 'până la sfârșitul lunii martie',
     '2017-06-27 13:04..2018-04-01 00:00'),
    ('eu', 'martxoaren amaierara arte',
     '2017-06-27 13:04..2018-04-01 00:00'),
    ('hi', 'मार्च के अंत तक',
     '2017-06-27 13:04..2018-04-01 00:00'),
    ('hu', 'május elejéig',
     '2017-06-27 13:04..2018-06-01 00:00'),
    ('fi', 'toukokuun alkuun asti',
     '2017-06-27 13:04..2018-06-01 00:00'),
    ('ca', 'fins almenys divendres',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('cs', 'do asi 15 hodin',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('de', 'bis ca. 15 Uhr',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('en', 'until about\n3pm',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('en', 'UNTIL ABOUT 3PM',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('en', 'until about 3pm',
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('en', 'Until then, the shop stays closed on friday.',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('en', 'until friday',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('en', 'since christmas',
     '2016-12-25 00:00..2017-06-27 13:04'),
    ('nb', 'til fredag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('nb', 'Til fredag må vi være ferdige med rapporten',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('sv', 'till fredag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('da', 'indtil fredag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('fi', 'perjantaihin asti',
     'None'),
    ('fi', 'Perjantaihin asti kaupat ovat kiinni',
     'None'),
    ('tr', 'cumaya kadar',
     'None'),
    ('eu', 'ostirala arte',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('hu', 'péntekig',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('hi', 'शुक्रवार तक',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('ms', 'hingga Jumaat',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('en', 'until about friday, then we rest',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('de', 'bis etwa Freitag\nbleiben wir zu',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('fr', "jusqu'à environ 15h",
     '2017-06-27 13:04..2017-06-27 15:01'),
    ('nl', 'tot ongeveer vrijdag',
     '2017-06-27 13:04..2017-07-01 00:00'),
    ('en', 'since early may, we rest on friday',
     '2017-05-01 00:00..2017-06-27 13:04'),
    ('tr', 'mart ayının sonuna kadar',
     '2017-06-27 13:04..2018-04-01 00:00'),
]


# an abbreviation dot is no sentence end
@pytest.mark.parametrize("lang,text,gold", [
    ("de", "bis einschl. Freitag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("de", "bis inkl. Freitag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "until approx. Friday", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "until e.g. Friday", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("nl", "tot o.a. vrijdag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("nl", "tot ca. vrijdag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("de", "von Montag bis einschl. Freitag",
     ((2017, 7, 3, 0, 0), (2017, 7, 8, 0, 0))),
])
def test_abbreviation_dot_keeps_open_range(lang, text, gold):
    assert _span(text, lang) == gold


@pytest.mark.parametrize("lang,text,gold", UNCHANGED)
def test_reading_unchanged(lang, text, gold):
    assert _read(text, lang) == gold
