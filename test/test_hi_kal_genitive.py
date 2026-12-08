"""hi «कल के/की» in a clause that names an event still to come (#1843).

Work in the present "for" a genitive कल, or a purpose clause that guards
against it, places कल on tomorrow.
Expected dates are worked out by hand from the anchor, Tuesday 2017-06-27.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
TODAY, TOMORROW, YESTERDAY = "2017-06-27", "2017-06-28", "2017-06-26"

CHANGED = [
    ("hi", "कल की बारिश से बचने के लिए हम छाते ढूँढ रहे हैं।", TOMORROW),
    ("hi", "कल की लू से बचाने के लिए माली पौधों पर जाली डाल रहा है।", TOMORROW),
    ("hi", "कल की भीड़ से बचने के लिए हम जल्दी निकल रहे हैं।", TOMORROW),
    ("hi", "कल के मेले के लिए दादी मिठाइयाँ बनाने में जुटी हैं।", TOMORROW),
    ("hi", "माँ कल की पूजा के लिए घर सजाने में जुटी हैं।", TOMORROW),
    ("hi", "बच्चे कल की परीक्षा के लिए पढ़ाई में जुटे हैं।", TOMORROW),
    ("hi", "किसान फसल को कल की ओलावृष्टि से बचाने के लिए ढक रहे हैं।", TOMORROW),
    ("hi", "पिताजी कल की यात्रा के लिए सामान बाँधने में जुटे हैं।", TOMORROW),
    ("hi", "कल के उत्सव के लिए पूरा मोहल्ला सफ़ाई में जुटा है।", TOMORROW),
    ("hi", "कल की आँधी से बचने के लिए मछुआरे नावें किनारे ला रहे हैं।", TOMORROW),
]

UNCHANGED = [
    ("hi", "कल की बारिश से बचने के लिए हम एक दुकान में रुके।", None),
    ("hi", "कल की भीड़ से बचने के लिए हम पिछले दरवाज़े से निकले।", None),
    ("hi", "कल की धूप से बचने के लिए मैंने टोपी पहनी।", None),
    ("hi", "कल की ठंड से बचने के लिए उसने दो कंबल ओढ़े, फिर भी काँपता रहा।", None),
    ("hi", "कल की बारिश से बचने के लिए हम पेड़ के नीचे खड़े हुए।", None),
    ("hi", "कल की धूप से बचने के लिए वे छाँव में लेट गए।", None),
    ("hi", "कल की आँधी से बचाने के लिए किसान ने फसल ढक दी।", None),
    ("hi", "कल की बारिश से बचने के लिए हमने छाते खरीद लिए।", None),
    ("hi", "कल की ठंड से बचाने के लिए माँ ने बच्चों के स्वेटर निकाल दिए।", None),
    ("hi", "कल की धूप से बचने के लिए हमने छाते खरीदे हैं।", None),
    ("hi", "कल के मेले के लिए दादी ने मिठाइयाँ बनाई थीं।", YESTERDAY),
    ("hi", "कल के मेले में दादी जुटी थीं।", YESTERDAY),
    ("hi", "कल की धूप से बचने के लिए हमने छाते खरीदे थे।", YESTERDAY),
    ("hi", "कल की दावत कैसी थी?", YESTERDAY),
    ("hi", "कल की दावत में आना ज़रूर।", TOMORROW),
    ("hi", "मज़दूर मशीन के कल-पुर्ज़े बचाने में जुटे हैं।", None),
    ("hi", "वह अभी काम में जुटी है।", None),
    ("hi", "धूप से बचने के लिए टोपी पहनो।", None),
    ("hi", "कल की धूप में पौधे झुलस गए थे।", YESTERDAY),
    ("hi", "कल की परीक्षा के लिए बच्चे तैयारी कर रहे हैं।", TOMORROW),
    ("hi", "कल के मेले के लिए दादी मिठाइयाँ बना रही थीं।", YESTERDAY),
    ("hi", "कल की बारिश से फसल बच गई थी।", YESTERDAY),
    ("hi", "कल की धूप से बचाने के लिए जाली डाली थी, पर पौधे सूख गए।", YESTERDAY),
    ("hi", "कल जो हुआ उससे बचने के लिए वह चुप है।", None),
    ("hi", "आज की धूप से बचने के लिए छाता लो।", TODAY),
]


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=frozenset(Reason))
    return got and got.span.start.isoformat()[:10]


@pytest.mark.parametrize("lang, text, date", CHANGED + UNCHANGED)
def test_day(lang, text, date):
    assert read(text, lang) == date
