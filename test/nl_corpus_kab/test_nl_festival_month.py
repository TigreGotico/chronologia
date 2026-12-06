# -*- coding: utf-8 -*-
"""Kabyle "tameɣra n Yennayer": a festival noun before a bare month names the
festival, not the month.

Source: Dallet, Dictionnaire kabyle-français (SELAF 1982) pp. 622-623, root
ƔR: "tameɣra (tm) ; timeɣriwin (tm) || Fête familiale", "tameɣra n ennbi, la
fête du Prophète"; the annexed state is "tmeɣra", "tmeɣriwin".

Gold is by hand from the anchor, Tuesday 2017-06-27 13:04: a month name alone
reads as the next such month, January 2018 (2018-01-01 to 2018-02-01); "ass
n Yennayer" and "deg 12 Yennayer" keep that reading, the 12th is 2018-01-12.
"""
import pytest

from ._corpus import parse, nomatch, span

FESTIVAL_ROWS = [
    "Ḥemmleɣ aṭas tafat n tmeɣriwin n Yennayer, mi ara d-mlilen akk wat wexxam ɣef seksu d tgeṛfa.",
    "Ḥemmleɣ aṭas tafat n tmeɣriwin n Yennayer, imi yal axxam yettfuḥ s wuccu d uẓawan n yimeqqranen.",
    "Ḥemmleɣ aṭas tafat n tmeɣra n Yennayer, imi yal tawacult tettheggi seksu s uksum d tlawin ttcennunt.",
    "Ḥemmleɣ aṭas tafat n tmeɣriwin n Yennayer, mi ara d-tejmeɛ twacult ɣef seksu s yikerri.",
    "tameɣra n Yennayer",
    "timeɣriwin n Yennayer",
]


@pytest.mark.parametrize("text", FESTIVAL_ROWS)
def test_festival_of_a_month_gives_no_date(text):
    nomatch(text)


KEEP = [
    ("Ass n Yennayer", "2018-01-01"),
    # a range endpoint keeps its month
    ("seg tmeɣra n Yennayer ar Furar", "2018-01-01"),
    ("ass n Yennayer", "2018-01-01"),
    ("deg 12 Yennayer", "2018-01-12"),
    ("tameɣra n 12 Yennayer", "2018-01-12"),
    ("Yennayer yusa", "2018-01-01"),
    ("deg Yennayer i d-yusa", "2018-01-01"),
    ("Tameɣra n yiḍelli tella tecbeḥ aṭas.", "2017-06-26"),
]


@pytest.mark.parametrize("text,day", KEEP)
def test_other_readings_stay(text, day):
    r = parse(text)
    assert r.span.start.isoformat()[:10] == day
