"""``moment``: the one instant of a span. Every expected value is worked out by
hand from the hours of the bands (CLDR 47, and the English set of the module)
and rulings 10 and 10a."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from chronologia import (AstroDate, DateSpan, daypart_span, equinox,
                         extract_event, extract_timespan, extract_timespans,
                         moment)

HOURS = (3, 9, 14, 19, 23)
#: Wednesday 11 March 2026 at five hours
ANCHORS = [datetime(2026, 3, 11, hour) for hour in HOURS]

#: The middle of each band.
MIDDLES = {
    "en": {"morning": (9, 0), "afternoon": (15, 0), "evening": (19, 30),
           "night": (22, 30)},
    "de": {"nacht": (2, 30), "morgen": (7, 30), "vormittag": (11, 0),
           "mittag": (12, 30), "nachmittag": (15, 30), "abend": (21, 0)},
    "fr": {"nuit": (2, 0), "matin": (8, 0), "apres_midi": (15, 0),
           "soir": (21, 0)},
    "es": {"madrugada": (3, 0), "manana": (9, 0), "tarde": (16, 0),
           "noche": (22, 0)},
    "pt": {"madrugada": (3, 0), "manha": (9, 0), "tarde": (15, 30),
           "noite": (21, 30)},
    "it": {"notte": (3, 0), "mattina": (9, 0), "pomeriggio": (15, 0),
           "sera": (21, 0)},
    "nl": {"nacht": (3, 0), "ochtend": (9, 0), "middag": (15, 0),
           "avond": (21, 0)},
}


def _said(text, lang, anchor):
    return moment(extract_timespan(text, lang, anchor).span, anchor)


@pytest.mark.parametrize("lang, name, clock", [
    (lang, name, clock) for lang, parts in MIDDLES.items()
    for name, clock in parts.items()])
def test_each_part_of_another_day_gives_its_middle(lang, name, clock):
    span = daypart_span(date(2026, 3, 12), name, lang)
    for anchor in ANCHORS:
        assert moment(span, anchor) == datetime(2026, 3, 12, *clock)


@pytest.mark.parametrize("lang, text, clock", [
    ("en", "tomorrow morning", (9, 0)), ("en", "tomorrow evening", (19, 30)),
    ("en", "tomorrow night", (22, 30)), ("de", "morgen abend", (21, 0)),
    ("de", "morgen vormittag", (11, 0)), ("fr", "demain matin", (8, 0)),
    ("fr", "demain après-midi", (15, 0)), ("es", "mañana por la tarde", (16, 0)),
    ("es", "mañana por la noche", (22, 0)), ("pt", "amanhã à tarde", (15, 30)),
    ("pt", "amanhã de manhã", (9, 0)), ("it", "domani sera", (21, 0)),
    ("it", "domani mattina", (9, 0)), ("nl", "morgenochtend", (9, 0)),
    ("nl", "morgenavond", (21, 0))])
def test_a_phrase_about_tomorrow(lang, text, clock):
    for anchor in ANCHORS:
        assert _said(text, lang, anchor) == datetime(2026, 3, 12, *clock)


@pytest.mark.parametrize("lang, text, clock", [
    ("en", "tonight", (22, 30)), ("de", "heute abend", (21, 0)),
    ("fr", "ce soir", (21, 0)), ("es", "esta noche", (22, 0)),
    ("pt", "hoje à noite", (21, 30)), ("it", "stasera", (21, 0)),
    ("nl", "vanavond", (21, 0))])
def test_tonight_is_never_before_the_anchor(lang, text, clock):
    for anchor in ANCHORS[:4]:
        assert _said(text, lang, anchor) == datetime(2026, 3, 11, *clock)
    assert _said(text, lang, ANCHORS[4]) == ANCHORS[4]


def test_a_band_that_is_over_stays_in_the_past():
    for hour in (3, 8, 14, 19, 23):
        anchor = datetime(2026, 3, 11, hour)
        assert _said("this morning", "en", anchor) == datetime(2026, 3, 11, 9)
    assert (_said("this morning", "en", datetime(2026, 3, 11, 11))
            == datetime(2026, 3, 11, 11))


@pytest.mark.parametrize("lang, noon, midnight, noon_tomorrow", [
    ("en", "at noon", "at midnight", "tomorrow at noon"),
    ("fr", "à midi", "à minuit", "demain à midi"),
    ("es", "al mediodía", "a medianoche", "mañana al mediodía"),
    ("pt", "ao meio-dia", "à meia-noite", "amanhã ao meio-dia"),
    ("it", "a mezzogiorno", "a mezzanotte", "domani a mezzogiorno")])
def test_noon_and_midnight_are_themselves(lang, noon, midnight, noon_tomorrow):
    anchor = datetime(2026, 3, 11, 9)
    assert _said(noon, lang, anchor) == datetime(2026, 3, 11, 12)
    assert _said(midnight, lang, anchor) == datetime(2026, 3, 12)
    assert _said(noon_tomorrow, lang, anchor) == datetime(2026, 3, 12, 12)


def test_the_one_minute_rows_of_the_table_are_themselves():
    for name, hour in (("noon", 12), ("midnight", 0)):
        assert (moment(daypart_span(date(2026, 3, 12), name), ANCHORS[0])
                == datetime(2026, 3, 12, hour))


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "tomorrow", datetime(2026, 3, 12)),
    ("en", "tomorrow at 5 pm", datetime(2026, 3, 12, 17)),
    ("en", "friday", datetime(2026, 3, 13)),
    ("en", "next week", datetime(2026, 3, 16)),
    ("en", "monday morning to wednesday morning", datetime(2026, 3, 16, 6)),
    ("en", "from 6 am to 12 tomorrow", datetime(2026, 3, 12, 6)),
    ("en", "from 9 pm to 6 am", datetime(2026, 3, 11, 21)),
    ("de", "morgen von 5 bis 10 Uhr", datetime(2026, 3, 12, 5)),
    ("pt", "amanhã das 6h às 12h", datetime(2026, 3, 12, 6)),
    ("fr", "demain de 4h à 12h", datetime(2026, 3, 12, 4))])
def test_every_other_span_gives_its_start(lang, text, expected):
    assert _said(text, lang, datetime(2026, 3, 11, 9)) == expected


#: Each length ends on the hour where a part of the day ends in that language.
LENGTHS = [
    ("en", "meeting tomorrow at 6 pm for 3 hours", 18),
    ("en", "tomorrow at noon for six hours", 12),
    ("en", "remind me tomorrow at 9 pm for 9 hours", 21),
    ("de", "Termin morgen um 10 Uhr für zwei Stunden", 10),
    ("de", "morgen um 12 Uhr für eine Stunde", 12),
    ("fr", "demain à 18h pendant 6 heures", 18),
    ("it", "domani alle 12 per sei ore", 12),
    ("pt", "reunião amanhã às 12h durante 7 horas", 12),
    ("es", "reunión mañana a las 12 durante 8 horas", 12)]


@pytest.mark.parametrize("lang, text, hour", LENGTHS)
def test_a_clock_time_with_a_length_gives_the_clock_time(lang, text, hour):
    for anchor in ANCHORS:
        assert _said(text, lang, anchor) == datetime(2026, 3, 12, hour)
        event = extract_event(text, lang, anchor)
        assert moment(event.span, anchor) == datetime(2026, 3, 12, hour)


def test_until_gives_the_anchor_and_the_mention_gives_the_day():
    anchor = datetime(2026, 3, 11, 9)
    for text, named in (("until friday", datetime(2026, 3, 13)),
                        ("until tonight", datetime(2026, 3, 11, 22, 30))):
        assert _said(text, "en", anchor) == anchor
        mention, = extract_timespans(text, "en", anchor)
        assert moment(mention.span, anchor) == named


def test_a_hand_built_stretch_gives_its_start():
    span = DateSpan(AstroDate(2026, 3, 12, 6), AstroDate(2026, 3, 12, 12))
    assert moment(span, ANCHORS[0]) == datetime(2026, 3, 12, 6)


def test_a_day_part_span_is_reconstructed():
    for name in ("morning", "night", "noon"):
        assert daypart_span(date(2026, 3, 12), name).basis == "reconstructed"


def test_an_equinox_gives_its_computed_instant():
    # Meeus, table 27.A: the March equinox of 2026 is on 20 March, 14:46 UTC
    instant = moment(equinox(2026, "march"), ANCHORS[0])
    assert abs(instant - datetime(2026, 3, 20, 14, 46)) < timedelta(minutes=2)


def test_a_night_when_the_clock_changes():
    lisbon = ZoneInfo("Europe/Lisbon")
    # 29 March 2026 has no 01:00 to 02:00; 25 October 2026 has it twice
    for day, hour, expected in (
            (datetime(2026, 3, 28), 10, datetime(2026, 3, 28, 22, 30)),
            (datetime(2026, 3, 28), 23, datetime(2026, 3, 28, 23)),
            (datetime(2026, 10, 24), 10, datetime(2026, 10, 24, 22, 30)),
            (datetime(2026, 10, 24), 23, datetime(2026, 10, 24, 23))):
        assert _said("tonight", "en", day.replace(hour=hour, tzinfo=lisbon)) == expected
    # the wall clock counts, not the elapsed time of 5 or 7 hours
    for day in (date(2026, 3, 29), date(2026, 10, 25)):
        span = daypart_span(day, "madrugada", "pt", zone=lisbon)
        anchor = datetime(2026, 3, 1, tzinfo=lisbon)
        assert moment(span, anchor) == datetime(day.year, day.month, day.day, 3)


def test_the_limits_of_datetime():
    anchor = datetime(2026, 3, 11, 9)
    assert _said("44 BC", "en", anchor) is None
    assert moment(daypart_span(AstroDate(-43, 3, 15), "morning"), anchor) is None
    assert (moment(daypart_span(date(9999, 12, 31), "night"), anchor)
            == datetime(9999, 12, 31, 21))
