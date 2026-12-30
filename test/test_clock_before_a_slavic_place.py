"""A clock between a day and a phrase of place or company in hr, sr, cs and bg.

Every expected instant is worked out by hand.  The anchor day is Monday 1 June
2026, so tomorrow is 2 June, Wednesday is 3 June and Friday is 5 June.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHORS = pytest.mark.parametrize("hour", [9, 14, 22])


def _minute(day, hour, minute=0):
    start = datetime(2026, 6, day, hour, minute)
    return start, start + timedelta(minutes=1)


def _extent(span):
    return span.start.datetime(), span.end.datetime()


@ANCHORS
@pytest.mark.parametrize("lang,text,at,rest", [
    ("hr", "sutra imamo sastanak u devet sati u uredu", (2, 9), "imamo sastanak u uredu"),
    ("hr", "u petak gledamo film u 20 sati u kinu", (5, 20), "gledamo film u kinu"),
    ("hr", "sutra imam sastanak u 8 s Anom", (2, 8), "imam sastanak s Anom"),
    ("hr", "sutra imam sastanak u 15 sati sa šefom", (2, 15), "imam sastanak sa šefom"),
    ("hr", "sutra imamo večeru u 20 sati kod Ane", (2, 20), "imamo večeru kod Ane"),
    ("hr", "5. lipnja se vidimo u 18:30 ispred kina", (5, 18, 30), "se vidimo ispred kina"),
    ("hr", "sutra se vidimo u petnaest do 9 u kinu", (2, 8, 45), "se vidimo u kinu"),
    ("hr", "sutra se vidimo u podne u uredu", (2, 12), "se vidimo u uredu"),
    ("hr", "sutra se vidimo u 20 u kinu navečer", (2, 20), "se vidimo u kinu navečer"),
    ("hr", "sutra se vidimo u 8 navečer u kinu", (2, 20), "se vidimo u kinu"),
    ("hr", "u srijedu navečer imamo sastanak u 18:30 sa šefom", (3, 18, 30), None),
    ("sr", "sutra imamo sastanak u devet sati u kancelariji", (2, 9),
     "imamo sastanak u kancelariji"),
    ("sr", "сутра имамо састанак у 9 сати у канцеларији", (2, 9),
     "имамо састанак у канцеларији"),
    ("sr", "сутра имам састанак у 15 сати са шефом", (2, 15), "имам састанак са шефом"),
    ("sr", "сутра имамо вечеру у 20 сати код Ане", (2, 20), "имамо вечеру код Ане"),
    ("cs", "zítra máme schůzku v 9 hodin v kanceláři", (2, 9), "máme schůzku v kanceláři"),
    ("cs", "zítra máme zkoušku v 9 hodin ve škole", (2, 9), "máme zkoušku ve škole"),
    ("cs", "zítra máme večeři ve 20 hodin u Jany", (2, 20), "máme večeři u Jany"),
    ("cs", "dne 2. června máme schůzku v 9 v kanceláři", (2, 9), None),
    ("cs", "v pátek mám schůzku v 15 hodin s Janou", (5, 15), "mám schůzku s Janou"),
    ("bg", "утре имаме среща в 9 часа в офиса", (2, 9), "имаме среща в офиса"),
    ("bg", "утре имам среща в 15 часа със шефа", (2, 15), "имам среща със шефа"),
    ("bg", "утре пристигаме в 20 часа във Варна", (2, 20), "пристигаме във Варна"),
    ("bg", "5 юни имам среща в 18:30 с Ани", (5, 18, 30), "имам среща с Ани"),
    ("bg", "утре имаме вечеря в 20 часа при Ани", (2, 20), "имаме вечеря при Ани"),
    ("bg", "утре имаме обяд в 12 в ресторанта", (2, 12), "имаме обяд в ресторанта"),
    # a morning word names no time after noon
    ("hr", "sutra se vidimo u 8 u kinu ujutro", (2, 8), None),
    ("cs", "zítra máme schůzku v 8 v kanceláři ráno", (2, 8), None),
    ("bg", "утре имам среща в 8 в офиса сутринта", (2, 8), None),
    ("hr", "sutra ujutro imamo sastanak u 8 u školi", (2, 8), None),
    ("cs", "zítra ráno máme schůzku v 8 ve škole", (2, 8), None),
])
def test_the_clock_takes_the_day_in_front_of_the_place(lang, text, at, rest, hour):
    anchor = datetime(2026, 6, 1, hour)
    found = extract_timespan(text, lang, anchor)
    assert _extent(found.span) == _minute(*at)
    assert rest is None or found.remainder == rest
    assert _extent(extract_event(text, lang, anchor).span) == _minute(*at)
    assert _extent(extract_candidates(text, lang, anchor)[0].span) == _minute(*at)
    assert _minute(*at) in [_extent(m.span) for m in extract_timespans(text, lang, anchor)]


#: A bare hour, and a time after noon in the same text: in front of the clock
#: or behind its place.  The second member is the morning hour that is wrong.
AFTERNOONS = [
    # in front
    ("hr", "sutra poslijepodne imamo sastanak u 3 u školi", (2, 3)),
    ("hr", "u petak poslijepodne imam frizera u 5 kod Ane", (5, 5)),
    ("hr", "sutra poslijepodne dolaze gosti u 6 kod nas", (2, 6)),
    ("hr", "sutra u večernjim satima imamo sastanak u 8 u školi", (2, 8)),
    ("hr", "sutra u popodnevnim satima imamo sastanak u 5 u školi", (2, 5)),
    ("hr", "sutra u predvečerje imamo sastanak u 8 u školi", (2, 8)),
    ("hr", "sutra poslije ručka imam zubara u 3 u gradu", (2, 3)),
    ("hr", "sutra je večera u 8 kod Ane", (2, 8)),
    ("sr", "sutra u večernjim satima imamo sastanak u 8 u školi", (2, 8)),
    ("sr", "sutra u veče imamo sastanak u 8 u školi", (2, 8)),
    ("sr", "сутра у вече имамо састанак у 8 у школи", (2, 8)),
    ("sr", "sutra je večera u 8 kod Ane", (2, 8)),
    ("sr", "sutra navečer imamo sastanak u devet u uredu", (2, 9)),
    ("sr", "sutra posle ručka imam zubara u 3 u gradu", (2, 3)),
    ("cs", "zítra ve večerních hodinách máme schůzku v 8 ve škole", (2, 8)),
    ("cs", "zítra v noci přistáváme v 11 v Praze", (2, 11)),
    ("cs", "zítra máme večerní schůzku v 8 ve škole", (2, 8)),
    ("cs", "zítra po obědě mám zubaře ve 3 ve městě", (2, 3)),
    ("bg", "утре във вечерните часове имаме среща в 8 в училището", (2, 8)),
    ("bg", "утре при залез имаме среща в 8 в училището", (2, 8)),
    ("bg", "утре в следобеда имаме среща в 5 в училището", (2, 5)),
    ("bg", "утре през нощта кацаме в 11 в София", (2, 11)),
    ("bg", "утре имаме вечерна среща в 8 в училището", (2, 8)),
    ("bg", "утре след обяд имам зъболекар в 3 в града", (2, 3)),
    ("hr", "navečer 5. lipnja imamo sastanak u 8 u školi", (5, 8)),
    ("cs", "večer 5. června máme schůzku v 8 ve škole", (5, 8)),
    ("bg", "вечерта на 5 юни имаме среща в 8 в училището", (5, 8)),
    # behind the place
    ("hr", "sutra se vidimo u 8 u kinu navečer", (2, 8)),
    ("hr", "sutra se vidimo u 8 u kinu predvečer", (2, 8)),
    ("hr", "sutra se vidimo u 8:30 u kinu navečer", (2, 8, 30)),
    ("hr", "sutra se vidimo u pola 9 u kinu navečer", (2, 8, 30)),
    ("hr", "sutra se vidimo u osam sati u kinu navečer", (2, 8)),
    ("hr", "sutra imamo večeru u 8 kod bake navečer", (2, 8)),
    ("hr", "sutra dolazim u 3 kod tebe popodne", (2, 3)),
    ("hr", "sutra imam frizera u 4 u gradu poslijepodne", (2, 4)),
    ("hr", "sutra imam zubara u 3 u gradu poslije ručka", (2, 3)),
    ("hr", "sutra igramo u 8 u dvorani u utorak navečer", (2, 8)),
    ("sr", "у суботу играмо у 9 у сали увече", (6, 9)),
    ("sr", "sutra imam roditeljski u 3 u školi poslepodne", (2, 3)),
    ("sr", "sutra dolazi majstor u 4 u stan poslepodne", (2, 4)),
    ("sr", "u petak imamo sastanak u 5 u kancelariji poslepodne", (5, 5)),
    ("cs", "zítra se vidíme v 8 v kině večer", (2, 8)),
    ("cs", "zítra se sejdeme v 6 u kina navečer", (2, 6)),
    ("cs", "zítra máme schůzku ve 4 v kanceláři odpoledne", (2, 4)),
    ("cs", "zítra mám zubaře ve 3 ve městě po obědě", (2, 3)),
    ("bg", "утре се виждаме в 8 в киното вечерта", (2, 8)),
    ("bg", "утре имам среща в 4 в офиса следобед", (2, 4)),
    ("bg", "утре имаме среща в 5 в офиса следобяд", (2, 5)),
    ("bg", "утре се виждаме в 7 в киното надвечер", (2, 7)),
    # a form that is no part of the day to the reader
    ("hr", "sutra krećemo u 8 s večeri", (2, 8)),
    ("sr", "sutra krećemo u 8 s večeri", (2, 8)),
    ("cs", "zítra máme koncert v 8 hodin u večeře", (2, 8)),
    ("hr", "sutra krećemo u 6 u sumrak", (2, 6)),
    ("sr", "sutra krećemo u 6 u sumrak", (2, 6)),
    ("cs", "zítra jedeme ve 3 ve dne", (2, 3)),
    ("bg", "утре заминаваме в 3 с влака през деня", (2, 3)),
    ("sr", "sutra imamo koncert u 8 sati u večer", (2, 8)),
    ("bg", "утре имаме концерт в 8 часа в привечер", (2, 8)),
    ("hr", "sutra imamo koncert u 8 u kasnim večernjim satima", (2, 8)),
    ("sr", "сутра имамо концерт у 8 у касним вечерњим сатима", (2, 8)),
    ("cs", "zítra máme koncert v 8 v pozdních večerních hodinách", (2, 8)),
    ("bg", "утре имаме концерт в 8 в късните вечерни часове", (2, 8)),
    ("hr", "sutra letimo u 11 u kasnu noć", (2, 11)),
]


@ANCHORS
@pytest.mark.parametrize("lang,text,morning", AFTERNOONS)
def test_a_time_after_noon_gives_no_morning_hour(lang, text, morning, hour):
    anchor = datetime(2026, 6, 1, hour)
    wrong = _minute(*morning)[0]
    for reader in (extract_timespan, extract_event):
        found = reader(text, lang, anchor)
        assert found is None or _extent(found.span)[0] != wrong
    if extract_timespan(text, lang, anchor):
        assert _extent(extract_candidates(text, lang, anchor)[0].span)[0] != wrong
    # at 22:00 the next 8 o'clock of a clock with no day is that morning
    if hour < 22:
        assert wrong not in [_extent(m.span)[0] for m in extract_timespans(text, lang, anchor)]


@ANCHORS
@pytest.mark.parametrize("lang,text", [
    ("cs", "zítra se večer sejdeme v 8 v kině"),
    ("cs", "zítra máme večer schůzku v 8 ve škole"),
    ("hr", "sutra kasno navečer imamo sastanak u 8 u školi"),
    ("bg", "утре късно вечерта имаме среща в 8 в училището"),
])
def test_an_evening_apart_from_its_day_is_not_tonight(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert extract_timespan(text, lang, anchor) is None
    assert extract_event(text, lang, anchor) is None


@ANCHORS
@pytest.mark.parametrize("lang,text,at", [
    ("cs", "zítra se sejdeme navečer v 7 u kina", (2, 19)),
    ("cs", "zítra se sejdeme večer v 7 u kina", (2, 19)),
    ("hr", "sutra se nalazimo navečer u 8 kod kina", (2, 20)),
    ("hr", "sutra se nalazimo u večer u 8 kod kina", (2, 20)),
    ("hr", "sutra imamo navečer sastanak u 8 u školi", (2, 20)),
    ("sr", "sutra se nalazimo uveče u 8 kod bioskopa", (2, 20)),
    ("sr", "sutra se nalazimo poslepodne u 4 kod bioskopa", (2, 16)),
    ("sr", "сутра се налазимо увече у 8 код биоскопа", (2, 20)),
    ("bg", "утре се срещаме вечерта в 8 в киното", (2, 20)),
    ("bg", "в петък се срещаме следобед в 4 в офиса", (5, 16)),
])
def test_an_evening_and_its_clock_in_front_of_the_place(lang, text, at, hour):
    anchor = datetime(2026, 6, 1, hour)
    assert _extent(extract_timespan(text, lang, anchor).span) == _minute(*at)
    assert _extent(extract_event(text, lang, anchor).span) == _minute(*at)
    assert _extent(extract_candidates(text, lang, anchor)[0].span) == _minute(*at)
    assert [_extent(m.span) for m in extract_timespans(text, lang, anchor)] == [_minute(*at)]


@pytest.mark.parametrize("lang,text,hour", [
    ("hr", "svaki petak imamo trening u 9 u dvorani", 9),
    ("cs", "každý pátek máme trénink v 9 v hale", 9),
])
def test_a_recurrence(lang, text, hour):
    rule, _ = extract_recurrence(text, lang, datetime(2026, 6, 1, 9))
    assert rule.to_string() == f"FREQ=WEEKLY;BYDAY=FR;BYHOUR={hour}"


@pytest.mark.parametrize("lang,text", [
    ("hr", "sutra pomakni sastanak u 8 na 9"),
    ("sr", "сутра помери састанак у 8 на 9"),
    ("cs", "zítra přesuň schůzku v 8 na 9"),
    ("hr", "sutra pomakni sastanak u 8 sati za sat vremena"),
    ("sr", "sutra imamo sastanak u 3 sata po podne"),
    ("cs", "včera říkal v 8 se sejdeme"),
    ("cs", "zítra přijedeme v 11 před půlnocí"),
])
def test_a_word_that_does_not_open_a_place(lang, text):
    """"move it to 9", "by an hour", "in the afternoon", "we meet", "before midnight" """
    found = extract_timespan(text, lang, datetime(2026, 6, 1, 9))
    assert _extent(found.span)[1] - _extent(found.span)[0] == timedelta(days=1)
