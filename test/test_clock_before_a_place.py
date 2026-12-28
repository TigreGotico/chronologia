"""A day or a part of the day and a clock further on are one time, also when a
place, the company or a zone follows the clock (#2359).

Anchor Monday 1 June 2026, 09:00.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan


@pytest.mark.parametrize("lang,text,day,hour,rest", [
    ("sr", "večeras imamo sastanak u deset sati uveče po londonskom vremenu",
     1, 22, "imamo sastanak po londonskom vremenu"),
    ("sr", "uveče imamo sastanak u deset sati uveče po londonskom vremenu",
     1, 22, "imamo sastanak po londonskom vremenu"),
    ("sr", "sutra imamo sastanak u devet sati u kancelariji",
     2, 9, "imamo sastanak u kancelariji"),
    ("sr", "сутра имамо састанак у девет сати са инвеститорима",
     2, 9, "имамо састанак са инвеститорима"),
    ("sr", "uveče se vraćam u deset sati po decu", 1, 22, "se vraćam po decu"),
    ("hr", "sutra navečer imamo sastanak u devet sati navečer po londonskom "
           "vremenu", 2, 21, "imamo sastanak po londonskom vremenu"),
    ("hr", "sutra imamo sastanak u devet sati u uredu",
     2, 9, "imamo sastanak u uredu"),
    ("hr", "sutra idemo na izlet u devet sati s bakom",
     2, 9, "idemo na izlet s bakom"),
    ("hr", "večeras se nalazimo u devet sati ispred kina",
     1, 21, "se nalazimo ispred kina"),
    ("bg", "тази вечер имаме среща в девет часа вечерта по лондонско време",
     1, 21, "имаме среща по лондонско време"),
    ("bg", "утре имаме среща в девет часа в офиса",
     2, 9, "имаме среща в офиса"),
    ("bg", "довечера се виждаме в девет часа пред киното",
     1, 21, "се виждаме пред киното"),
    ("cs", "dnes večer se sejdeme v devět hodin před kinem",
     1, 21, "se sejdeme před kinem"),
    ("cs", "zítra máme schůzku v devět hodin s klientem",
     2, 9, "máme schůzku s klientem"),
    ("cs", "dnes večer jdeme v devět hodin do kina", 1, 21, "jdeme do kina"),
])
def test_the_clock_is_on_the_day_in_front(lang, text, day, hour, rest):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    start = datetime(2026, 6, day, hour)
    assert (got.span.start_datetime, got.span.end_datetime, got.remainder) == (
        start, start + timedelta(minutes=1), rest)


@pytest.mark.xfail(strict=True, reason="#2359: no preposition before the zone")
@pytest.mark.parametrize("lang,text,hour", [
    ("cs", "dnes večer máme schůzku v deset hodin večer londýnského času", 22),
    ("bg", "тази вечер имаме среща в девет часа вечерта лондонско време", 21),
])
def test_a_zone_with_no_preposition(lang, text, hour):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert got.span.start_datetime == datetime(2026, 6, 1, hour)
