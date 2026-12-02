"""An "until"/"since" marker opens a span only over the endpoint next to it.

Anchor: Tuesday 2017-06-27 13:04.  Each gold is calendar arithmetic from it.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
NOW = (2017, 6, 27, 13, 4)
FRI = ((2017, 6, 30, 0, 0), (2017, 7, 1, 0, 0))
TO_FRI = (NOW, (2017, 7, 1, 0, 0))
TO_3PM = (NOW, (2017, 6, 27, 15, 1))
TO_MARCH = (NOW, (2018, 4, 1, 0, 0))


def _span(text, lang):
    got = extract_timespan(text, lang, ANCHOR)
    assert got is not None
    s, e = got.span.start, got.span.end
    return ((s.year, s.month, s.day, s.hour, s.minute),
            (e.year, e.month, e.day, e.hour, e.minute))


@pytest.mark.parametrize("lang,text,gold", [
    # a reading far from the marker is not its endpoint
    ("en", "Until then, the shop stays closed on friday.",
     ((2017, 6, 30, 0, 0), (2017, 7, 1, 0, 0))),
    # a trailing "til"/"till" ("vente litt til" = wait a bit more)
    ("nb", "Pakken kommer om en dag, så vi må vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("nn", "Pakken kjem fram om ein dag, så vi lyt vente litt til.",
     ((2017, 6, 28, 13, 4), (2017, 6, 29, 13, 4))),
    ("sv", "Paketet levereras om två arbetsdagar, så vi får vänta lite till.",
     ((2017, 6, 29, 0, 0), (2017, 6, 30, 0, 0))),
    ("ms", "Tukang tala piano akan datang ke rumah kita pukul tiga petang "
           "ini, jadi tolong kemaskan ruang tamu sebelum dia sampai",
     ((2017, 6, 27, 15, 0), (2017, 6, 27, 15, 1))),
    # a clause or a sentence break between the marker and the reading
    ("en", "Until we know more about it, the shop opens on friday.", FRI),
    ("en", "until about. Friday we rest.", FRI),
    ("en", "Until about now nobody cared; on friday it changed.", FRI),
    ("de", "Bis wir mehr wissen, bleibt der Laden am Freitag zu.", FRI),
    ("de", "bis etwa.\nAm Freitag ruhen wir.", FRI),
    ("fr", "Jusqu'à ce que tout soit prêt, nous ouvrons vendredi.", FRI),
    ("nl", "Tot we meer weten, gaat de winkel vrijdag dicht.", FRI),
    ("pt", "Até sabermos mais, a loja abre na sexta-feira.", FRI),
    ("ru", "До того как мы узнаем больше, магазин откроется в пятницу.", FRI),
])
def test_no_open_range_without_adjacent_endpoint(lang, text, gold):
    assert _span(text, lang) == gold


@pytest.mark.parametrize("lang,text,gold", [
    ("en", "until friday", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "Until Friday, we stay home.",
     ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("en", "since christmas", ((2016, 12, 25, 0, 0), (2017, 6, 27, 13, 4))),
    ("nb", "til fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("nb", "til mandag morgen", ((2017, 6, 27, 13, 4), (2017, 7, 4, 0, 0))),
    ("nb", "til jul i år", ((2017, 6, 27, 13, 4), (2017, 12, 26, 0, 0))),
    ("nb", "Til fredag, sa hun.", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("da", "indtil fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("sv", "till fredag", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("cs", "do pátku", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
    ("ms", "hingga Jumaat", ((2017, 6, 27, 13, 4), (2017, 7, 1, 0, 0))),
])
def test_real_open_range_kept(lang, text, gold):
    assert _span(text, lang) == gold


@pytest.mark.parametrize("lang,text,gold", [
    # a modifier that the endpoint reading absorbs keeps the range
    ("en", "until early friday", TO_FRI),
    ("en", "until at least friday", TO_FRI),
    ("en", "Until at least Friday, the shop stays shut.", TO_FRI),
    ("en", "until about 3pm", TO_3PM),
    ("en", "UNTIL ABOUT 3PM", TO_3PM),
    ("en", "until about\n3pm", TO_3PM),
    ("en", "until after christmas", (NOW, (2017, 12, 26, 0, 0))),
    ("en", "until roughly the 5th of may", (NOW, (2018, 5, 6, 0, 0))),
    ("en", "until well into next year", (NOW, (2019, 1, 1, 0, 0))),
    ("de", "bis spätestens Freitag", TO_FRI),
    ("de", "BIS SPÄTESTENS FREITAG", TO_FRI),
    ("de", "Bis spätestens Freitag muss der Bericht fertig sein.", TO_FRI),
    ("de", "bis kommenden Montag", (NOW, (2017, 7, 4, 0, 0))),
    ("de", "seit letztem Weihnachten", ((2016, 12, 25, 0, 0), NOW)),
    ("de", "bis etwa 15 Uhr", TO_3PM),
    ("fr", "jusqu'à au moins vendredi", TO_FRI),
    ("fr", "JUSQU'À AU MOINS VENDREDI", TO_FRI),
    ("fr", "jusqu'à environ 15h", TO_3PM),
    ("fr", "Jusqu'à environ 15h, le magasin reste fermé.", TO_3PM),
    ("pt", "até cerca das 15h", TO_3PM),
    ("pt", "Até cerca das 15h a loja fica fechada.", TO_3PM),
    ("pt", "ATÉ PELO MENOS SEXTA-FEIRA", TO_FRI),
    ("it", "da circa mezzogiorno", ((2017, 6, 27, 12, 0), NOW)),
    ("nl", "tot uiterlijk vrijdag", TO_FRI),
    ("nl", "Tot uiterlijk vrijdag, zei ze.", TO_FRI),
    ("nl", "tot ongeveer\nvrijdag", TO_FRI),
    ("ru", "до примерно 15 часов", TO_3PM),
    ("ru", "До примерно 15 часов магазин закрыт.", TO_3PM),
    ("hu", "március végéig", TO_MARCH),
    ("hu", "MÁRCIUS VÉGÉIG", TO_MARCH),
    ("fi", "maaliskuun loppuun asti", TO_MARCH),
    ("fi", "MAALISKUUN LOPPUUN ASTI", TO_MARCH),
    ("nb", "til tidlig fredag", TO_FRI),
    # an "until" deadline that a clause follows
    ("nb", "Til fredag må vi være ferdige med rapporten", TO_FRI),
    ("nb", "TIL FREDAG MÅ VI VÆRE FERDIGE MED RAPPORTEN", TO_FRI),
    ("nb", "Til fredag\nmå vi være ferdige med rapporten", TO_FRI),
    ("nb", "Til mandag har vi ikke tid til noe annet.",
     (NOW, (2017, 7, 4, 0, 0))),
    ("sv", "Till måndag är butiken stängd på grund av renovering",
     (NOW, (2017, 7, 4, 0, 0))),
    ("da", "Til fredag skal vi være færdige med rapporten", TO_FRI),
    ("nn", "Til fredag må vi vere ferdige med rapporten", TO_FRI),
])
def test_absorbed_gap_keeps_range(lang, text, gold):
    assert _span(text, lang) == gold
