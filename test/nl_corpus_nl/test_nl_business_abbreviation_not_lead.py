"""An abbreviation or a concessive word before "een werkdag" is no lead.

Only ``marker_business_lead.voc`` entries of more than one token count as a
lead, so "o.a. een werkdag" ("among others a working day") names no date.
"""
import pytest

from ._corpus import nomatch


@pytest.mark.parametrize("text", [
    "Je verliest o.a. een werkdag.",
    "De staking treft o.a. een werkdag.",
    "Ook al een werkdag kwijt aan dat formulier.",
])
def test_bare_article_business_day_is_no_date(text):
    nomatch(text)
