"""The clock of a sentence does not take its hour from the word of another thing."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

NOW = datetime(2027, 9, 15, 9)     # a Wednesday


@pytest.mark.parametrize("lang, text, start", [
    # the reminder has its own time, and "tonight" is that of the party
    ("en", "remind me at 2 about the party tonight", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 2 about the party tomorrow night", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 11 about the party tonight", datetime(2027, 9, 15, 11)),
    ("de", "erinnere mich um 2 an die party heute abend", datetime(2027, 9, 15, 14)),
    ("es", "recuérdame a las 2 la fiesta de esta noche", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 8 to call mum tonight", datetime(2027, 9, 15, 20)),
    ("ro", "amintește-mi la 3 de petrecerea de diseară", datetime(2027, 9, 15, 15)),
    ("en", "meeting at 3, dinner at 8 pm", datetime(2027, 9, 15, 15)),
    ("sv", "tandläkare klockan 3, fest ikväll", datetime(2027, 9, 15, 15)),
    ("tr", "saat 3'te dişçi, bu akşam parti", datetime(2027, 9, 15, 15)),
    ("vi", "nha sĩ lúc 3 giờ, tiệc tối nay", datetime(2027, 9, 15, 15)),
    ("nl", "verplaats de vergadering van 10 uur naar vanavond", datetime(2027, 9, 15, 10)),
    # "dagen" is the day, and no form of "eftermiddagen"
    ("sv", "fredag klockan tolv på dagen lunch med anna", datetime(2027, 9, 17, 12)),
    ("sv", "fredag klockan tio på dagen", datetime(2027, 9, 17, 10)),
    # "middag" is noon and also dinner: 20:00 is no form of noon
    ("sv", "klockan 20 på fredag middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("sv", "fredag klockan 20 middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("nb", "middag på fredag klokken 18", datetime(2027, 9, 17, 18)),
    ("da", "klokken 18 på lørdag middag hos mormor", datetime(2027, 9, 18, 18)),
    # the noon is in the name of the thing: "öğle yemeği" is lunch
    ("tr", "yarın öğle yemeği saat 1'de", datetime(2027, 9, 16, 13)),
    ("en", "tomorrow noon and a meeting at 1", datetime(2027, 9, 16, 12)),
    ("nl", "morgen om drie uur in de middag", datetime(2027, 9, 16, 15)),
])
def test_the_clock_is_its_own(lang, text, start):
    assert extract_timespan(text, lang, NOW).span.start_datetime == start


def test_three_at_noon_is_no_clock():
    span = extract_timespan("friday at 3 at noon", "en", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2027, 9, 17), datetime(2027, 9, 18))
