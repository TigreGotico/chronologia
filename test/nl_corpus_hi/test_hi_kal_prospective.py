"""कल before an "about to" construction or the future होंगी is tomorrow.

McGregor, Oxford Hindi-English Dictionary (1993), p. 915, entry -वाला: "मैं
जानेवाला हूँ" is "I am about to go".  Guru, Hindi Vyakaran (1927) attests the
feminine plural future होंगी.  Anchor: Tuesday 2017-06-27, so tomorrow is
Wednesday 2017-06-28.  The afternoon band is [12:00, 16:00) (CLDR 47, hi).
"""
from datetime import datetime

import pytest

from ._corpus import parse

AFTERNOON = (datetime(2017, 6, 28, 12), datetime(2017, 6, 28, 16))
WEDNESDAY = (datetime(2017, 6, 28), datetime(2017, 6, 29))


def span(text):
    s = parse(text)
    s = s.span if s else None
    return (s.start.datetime(), s.end.datetime()) if s else None


@pytest.mark.parametrize("text", [
    "हमारी दादी कल दोपहर बगीचे में नए गुलाब के पौधे लगाने वाली हैं।",
    "कल दोपहर को मेरी दादी अपने बगीचे में नए गुलाब के पौधे लगाने वाली हैं।",
    "कल दोपहर को मेरी दादी हमारे लिए अपने हाथों से गरमागरम आलू के पराठे बनाने वाली हैं।",
    "कल दोपहर को हमारी दादी अपने बगीचे में नए गुलाब के पौधे लगाने वाली हैं।",
    "कल दोपहर को मेरी दादी हमें अपने बगीचे के ताज़े आमों से बना अचार चखाने वाली हैं।",
    "वह कल दोपहर आने वाला है।",
    "मैं कल दोपहर जानेवाला हूँ।",
])
def test_kal_daypart_before_about_to_is_tomorrow_afternoon(text):
    assert span(text) == AFTERNOON


@pytest.mark.parametrize("text", [
    "माँ ने कहा है कि कल की दावत के लिए हमें बाज़ार से ताज़ी सब्ज़ियाँ लानी होंगी।",
    "कल की दावत के लिए तैयारियाँ करनी होंगी।",
])
def test_kal_before_future_hongi_is_tomorrow(text):
    assert span(text) == WEDNESDAY


YESTERDAY_AFTERNOON = (datetime(2017, 6, 26, 12), datetime(2017, 6, 26, 16))


@pytest.mark.parametrize("text,expected", [
    ("कल दोपहर को वह जाने वाला था।", YESTERDAY_AFTERNOON),
    ("कल वाली बैठक अच्छी थी।", (datetime(2017, 6, 26), datetime(2017, 6, 27))),
    ("कल दोपहर हम गए थे।", YESTERDAY_AFTERNOON),
])
def test_past_senses_keep_yesterday(text, expected):
    assert span(text) == expected
