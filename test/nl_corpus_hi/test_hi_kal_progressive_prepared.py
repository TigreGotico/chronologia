"""कल before a present progressive, or in "के लिए" with getting ready, is tomorrow.

Kellogg, A Grammar of the Hindi Language (1876), p. 194, section 358c: "वह पढ़
रहा है" is "he is engaged in reading"; Greaves, Hindi Grammar (1921), p. 332,
section 300: "वह आ रहा है".  A planned event in that tense is ahead of the
speaker.  तैयार "ready" is attested in McGregor (1993), entry को; अभी "now" in
Gumperz and Misra (1963).  Anchor: Tuesday 2017-06-27, so tomorrow is
Wednesday 2017-06-28.  Day parts: morning [04:00, 12:00), afternoon [12:00,
16:00), evening [16:00, 20:00), night [20:00, 04:00) (CLDR 47, hi).
"""
from datetime import datetime, timedelta

import pytest

from ._corpus import parse


def span(text):
    s = parse(text)
    s = s.span if s else None
    return (s.start.datetime(), s.end.datetime()) if s else None


def day(d, h0=0, h1=24):
    base = datetime(2017, 6, d)
    return base + timedelta(hours=h0), base + timedelta(hours=h1)


@pytest.mark.parametrize("text,expected", [
    ("कल दोपहर को मेरी छोटी बहन अपनी पहली पेंटिंग प्रदर्शनी में भाग लेने जा रही है।",
     day(28, 12, 16)),
    ("कल दोपहर को मेरी बहन अपने नए घर में हम सबको खाने पर बुला रही है।",
     day(28, 12, 16)),
    ("मेरी दादी कल दोपहर को अपने बगीचे में नए गुलाब के पौधे लगाने की योजना बना रही हैं।",
     day(28, 12, 16)),
    ("कल सुबह मैं दिल्ली जा रहा हूँ।", day(28, 4, 12)),
    ("कल शाम वह हमारे घर आ रही है।", day(28, 16, 20)),
    ("कल रात हम फ़िल्म देख रहे हैं।", day(28, 20, 28)),
])
def test_kal_with_present_progressive_is_tomorrow(text, expected):
    assert span(text) == expected


@pytest.mark.parametrize("text", [
    "कल की बैठक के लिए मैंने सारी फ़ाइलें तैयार कर ली हैं, बस प्रस्तुति की आख़िरी स्लाइड बाक़ी है।",
    "कल की बैठक के लिए मैंने सारी फ़ाइलें तैयार कर ली हैं, बस प्रिंट निकालना बाकी है।",
    "माँ ने कल की दावत के लिए गाजर का हलवा बनाने की तैयारी अभी से शुरू कर दी है।",
    "मुझे कल की बैठक के लिए अभी तक कोई तैयारी करने का समय नहीं मिला है।",
    "मेरी दादी कल के मेले के लिए अभी से ढेर सारी मिठाइयाँ बनाने में जुटी हैं।",
])
def test_genitive_kal_for_an_event_being_prepared_is_tomorrow(text):
    assert span(text) == day(28)


@pytest.mark.parametrize("text,expected", [
    ("कल", None),
    ("कल गया था", day(26)),
    ("कल रात मैं देर से सोया।", day(27, 20, 28)),
    ("कल रात वह बहुत थक गया था।", day(26, 20, 28)),
    ("कल सुबह वह आया था।", day(26, 4, 12)),
    ("परसों", None),
    ("परसों मैं दिल्ली गया था।", None),
    ("आज शाम को हम मिलेंगे।", day(27, 16, 20)),
    ("आज शाम", day(27, 16, 20)),
    ("कल की दावत कैसी थी?", day(26)),
    ("कल वाली बैठक अच्छी थी।", day(26)),
    ("कल दोपहर को वह जाने वाला था।", day(26, 12, 16)),
    ("कल से बारिश हो रही है।", None),
    ("कल तक यह काम पूरा हो रहा है।", None),
    ("मैं रोज़ दफ़्तर जा रहा हूँ।", None),
    ("वह खाना बना रही है।", None),
    ("मुझे कल की बात के लिए माफ़ी चाहिए थी।", day(26)),
    ("दिल को कल नहीं पड़ रही थी।", None),
    ("कल की बैठक के लिए मैंने सारी फ़ाइलें तैयार कर ली थीं।", day(26)),
    ("कल-पुर्ज़े ठीक करने में समय लगता है।", None),
])
def test_other_readings_of_kal_are_unchanged(text, expected):
    assert span(text) == expected
