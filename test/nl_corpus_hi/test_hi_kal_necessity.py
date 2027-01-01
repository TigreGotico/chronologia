"""कल before an obligation is tomorrow; before चाहिए था it is yesterday.

Kellogg, Grammar of the Hindi Language (1876), p. 284, section 540(2): "कल
हमें तुम्हें यमदग्नि के यहाँ जाना है", "to-morrow you and we have to go".
Greaves, Hindi Grammar (1921), section 219: infinitive and है or हैं.
Gumperz and Misra (1963, ERIC ED015469): चाहिए is non-past; "kal udhar jaanaa
caahiyee thaa" is "(we) should have gone there".  Anchor: Tuesday 2017-06-27,
so tomorrow is Wednesday 2017-06-28 and yesterday is Monday 2017-06-26.
"""
from datetime import datetime

import pytest

from ._corpus import parse

TOMORROW = (datetime(2017, 6, 28), datetime(2017, 6, 29))
YESTERDAY = (datetime(2017, 6, 26), datetime(2017, 6, 27))
AFTERNOON = (datetime(2017, 6, 28, 12), datetime(2017, 6, 28, 16))


def span(text):
    s = parse(text)
    s = s.span if s else None
    return (s.start.datetime(), s.end.datetime()) if s else None


@pytest.mark.parametrize("text,expected", [
    ("मुझे कल की बैठक के लिए अभी कुछ ज़रूरी काग़ज़ तैयार करने हैं।", TOMORROW),
    ("कल हमें दिल्ली जाना है।", TOMORROW),
    ("कल हमें तुम्हें यमदग्नि के यहाँ जाना है।", TOMORROW),
    ("हमें कल पानी भरना है।", TOMORROW),
    ("कल उसे माँ को फ़ोन करना है।", TOMORROW),
    ("माली ने सलाह दी है कि कल की बारिश से पहले गुलाब के पौधों की छँटाई कर लेनी चाहिए।", TOMORROW),
    ("बगीचे में कल की बारिश से पहले ही हमें टमाटर के नए पौधे लगा देने चाहिए।", TOMORROW),
    ("कल की बैठक में हमें नए पुस्तकालय के बारे में अपनी राय खुलकर रखनी चाहिए।", TOMORROW),
    ("कल दोपहर हमें जाना चाहिए।", AFTERNOON),
    ("कल मुझे एक किताब चाहिए।", TOMORROW),
    ("कल दोपहर हमें बाज़ार जाना है।", AFTERNOON),
])
def test_kal_before_obligation_is_tomorrow(text, expected):
    assert span(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("कल हमें वहाँ जाना चाहिए था।", YESTERDAY),
    ("कल उधर जाना चाहिए था।", YESTERDAY),
    ("कल मुझे एक किताब चाहिए थी।", YESTERDAY),
])
def test_kal_before_chahiye_tha_is_yesterday(text, expected):
    assert span(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("कल खाना अच्छा है।", None),
    ("कल का खाना है।", None),
    ("कल खाना है।", None),
    ("कल पीना है।", None),
    ("कल मैंने खाना खाया।", None),
    ("कल मुझे खाना मिला है।", None),
    ("दिल को कल नहीं पड़ रही थी।", None),
    ("कल वह गया था।", YESTERDAY),
    ("कल वाली बैठक अच्छी थी।", YESTERDAY),
    ("कल हमें जाना था।", YESTERDAY),
    ("कल वह आने वाला था।", YESTERDAY),
    ("कल उसने कहा था कि हमें जाना चाहिए।", YESTERDAY),
])
def test_kal_without_a_necessity_cue_is_unchanged(text, expected):
    assert span(text) == expected


NIGHT = (datetime(2017, 6, 27, 20), datetime(2017, 6, 28, 4))
# the morning of the anchor has ended at 13:04
MORNING = (datetime(2017, 6, 28, 4), datetime(2017, 6, 28, 12))


@pytest.mark.parametrize("text,expected", [
    ("कल उसने बताया कि मुझे जाना है।", None),
    ("कल मैंने कहा कि हमें नहीं जाना चाहिए।", None),
    ("कल माँ ने कहा कि मुझे पढ़ना चाहिए।", None),
    ("कल उसने मुझे बताया कि उसे दिल्ली जाना है।", None),
    ("कल रात मुझे नींद नहीं आई, मुझे आराम करना चाहिए।", NIGHT),
    ("कल पिताजी ने कहा कि हमें सुबह जल्दी उठना है।", MORNING),
    ("कल शिक्षक ने बताया कि बच्चों को पाठ याद करने हैं।", None),
    ("कल उन्होंने कहा कि हमें समय पर पहुँचना चाहिए।", None),
    ("कल तुमने कहा था कि मुझे जाना है।", YESTERDAY),
    ("कल मुझे बुखार था, मुझे दवा लेनी चाहिए।", YESTERDAY),
    ("कल वह नहीं आया, हमें उसे फ़ोन करना है।", None),
    ("कल मैंने फ़ोन किया, अब हमें जाना है।", None),
    ("कल डॉक्टर ने कहा, मुझे आराम करना चाहिए।", None),
    ("कल उसने मुझे फ़ोन किया। मुझे उसे जवाब देना है।", None),
    ("कल सुबह माँ ने मुझसे कहा कि बाज़ार जाना चाहिए।", MORNING),
])
def test_kal_necessity_stays_in_its_clause(text, expected):
    assert span(text) == expected


@pytest.mark.parametrize("text", [
    "माँ ने कहा कि कल हमें बाज़ार जाना है।",
    "उसने बताया कि कल मुझे दिल्ली जाना है।",
    "मैंने कहा कि कल हमें जाना चाहिए।",
])
def test_kal_after_the_reporting_clause_is_tomorrow(text):
    assert span(text) == TOMORROW
