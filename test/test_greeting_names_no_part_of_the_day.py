"""The words of a greeting (marker_greeting.voc) name no part of the day."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.extract.timespan import LOCALE_DIR

ANCHOR = datetime(2017, 6, 27, 13, 4)
GREETINGS = [(p.parent.name, line) for p in sorted(Path(LOCALE_DIR).glob("*/marker_greeting.voc"))
             for line in p.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]


@pytest.mark.parametrize("lang,text", GREETINGS)
def test_a_greeting_alone_is_no_date(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


# "tomorrow at 9" is 09:00 (ruling 17), also after a greeting for the evening
@pytest.mark.parametrize("lang,text,remainder", [
    ("en", "good night, tomorrow at 9", "good night"),
    ("en", "good night tomorrow at 9", "good night"),
    ("en", "good evening, wake me tomorrow at 9", "good evening, wake me"),
    ("en", "tomorrow at 9, good night", "good night"),
    ("ca", "bona nit, demà a les 9", "bona nit"),
    ("ca", "bon vespre, demà a les 9", "bon vespre"),
    ("pl", "dobrej nocy, jutro o 9", "dobrej nocy"),
    ("de", "guten Abend, morgen um 9", "guten Abend"),
    ("it", "buona sera, domani alle 9", "buona sera"),
    ("fr", "bon après-midi, demain à 9h", "bon après-midi"),
    ("sv", "god kväll, i morgon klockan 9", "god kväll"),
    ("da", "god aften, i morgen klokken 9", "god aften"),
    ("mk", "добра вечер, утре во 9", "добра вечер"),
    ("el", "καλή νύχτα, αύριο στις 9", "καλή νύχτα"),
    ("de", "schönen Abend, morgen um 9", "schönen Abend"),
    ("nl", "goede avond, morgen om 9", "goede avond"),
    ("ko", "좋은 밤, 내일 9시", "좋은 밤"),
])
def test_a_greeting_leaves_the_clock_alone(lang, text, remainder):
    found = extract_timespan(text, lang, ANCHOR)
    start = datetime(2017, 6, 28, 9)
    assert (found.span.start.datetime(), found.span.end.datetime()) == (start, start + timedelta(minutes=1))
    assert found.remainder == remainder


# A lone nine takes its next twelve-hour reading (ruling 17), as with no greeting.
@pytest.mark.parametrize("anchor,start", [
    (datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27, 21)),
    (datetime(2017, 6, 27, 22, 4), datetime(2017, 6, 28, 9)),
])
@pytest.mark.parametrize("lang,greeting,rest", [
    ("en", "good night", "wake me at 9"),
    ("it", "buona notte", "svegliami alle 9"),
    ("sv", "god natt", "väck mig klockan 9"),
    ("da", "god nat", "væk mig klokken 9"),
    ("nb", "god natt", "vekk meg klokka 9"),
    ("ca", "bona nit", "desperta'm a les 9"),
    ("pl", "dobrej nocy", "obudź mnie o 9"),
])
def test_a_greeting_leaves_a_lone_hour_its_next_reading(lang, greeting, rest, anchor, start):
    assert extract_timespan(rest, lang, anchor).span.start.datetime() == start
    found = extract_timespan(f"{greeting}, {rest}", lang, anchor)
    assert found.span.start.datetime() == start
    assert found.remainder.startswith(greeting)


def test_de_guten_morgen_is_not_tomorrow():
    found = extract_timespan("guten Morgen, um 15:30 zum Arzt", "de", ANCHOR)
    assert found.span.start.datetime() == datetime(2017, 6, 27, 15, 30)


# At the end of the text, directly behind a reading, the phrase greets too.
@pytest.mark.parametrize("anchor,start", [
    (datetime(2017, 6, 27, 13, 4), datetime(2017, 6, 27, 21)),
    (datetime(2017, 6, 27, 22, 4), datetime(2017, 6, 28, 9)),
])
def test_a_greeting_behind_a_clock_leaves_it_alone(anchor, start):
    for text in ("wake me at 9 good night", "wake me at 9 good night, thanks"):
        found = extract_timespan(text, "en", anchor)
        assert found.span.start.datetime() == start
        assert "good night" in found.remainder


# In the middle of a clause the phrase is a night with an adjective.  The word
# before it has no part in the rule: an article can be read as the number one.
@pytest.mark.parametrize("lang,text,start", [
    ("en", "have a good night at 9", datetime(2017, 6, 27, 21)),
    ("en", "at 9 tonight, good company", datetime(2017, 6, 27, 21)),
    ("en", "a good evening at 8", datetime(2017, 6, 27, 20)),
    ("en", "no good night at 9", datetime(2017, 6, 27, 21)),
    ("en", "play good morning song at 7", datetime(2017, 6, 28, 7)),
    ("en", "it was a really good night last friday", datetime(2017, 6, 23, 21)),
    ("en", "had good night on friday", datetime(2017, 6, 30, 21)),
    ("en", "remind me tomorrow at 9 good evening to call mom", datetime(2017, 6, 28, 9)),
    ("ca", "una bona nit a les 9", datetime(2017, 6, 27, 21)),
    ("de", "es war eine gute Nacht am Freitag", datetime(2017, 6, 30)),
    ("de", "sag guten Morgen um 8", datetime(2017, 6, 28, 8)),
    ("sv", "en god kväll klockan 8", datetime(2017, 6, 27, 20)),
    ("nb", "en god kveld klokka 8", datetime(2017, 6, 27, 20)),
    ("da", "vi havde en rigtig god aften i går", datetime(2017, 6, 26, 18)),
    ("ro", "o noapte bună la 9", datetime(2017, 6, 27, 21)),
    ("el", "ένα καλό βράδυ στις 8", datetime(2017, 6, 27, 20)),
    ("cs", "byl to dobrý večer v pátek v 8", datetime(2017, 6, 30, 20)),
    ("fr", "réveille-moi de bon matin", datetime(2017, 6, 27, 4)),
    ("fr", "de bon matin", datetime(2017, 6, 27, 4)),
])
def test_a_night_with_an_adjective_keeps_its_band(lang, text, start):
    assert extract_timespan(text, lang, ANCHOR).span.start.datetime() == start
