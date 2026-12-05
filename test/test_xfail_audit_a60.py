"""Strict xfails for the reader defects of the 0.60 audit (rows A60-010 to A60-029)."""
from datetime import date, datetime

import pytest

from chronologia import Reason, extract_timespan, extract_timespans

A13 = datetime(2017, 6, 27, 13, 4)
A09 = datetime(2017, 6, 27, 9, 4)
ALL = frozenset(Reason)


def _x(issue, cause):
    return pytest.mark.xfail(strict=True, raises=AssertionError,
                             reason=f"#{issue} {cause}")


def _clock(issue, cause, rows):
    return [pytest.param(t, lang, hm, marks=_x(issue, cause), id=f"{lang}-{t}")
            for t, lang, hm in rows]


CLOCK_ROWS = (
    _clock(1771, "de day period applied to the next hour", [
        ("um Viertel vor zwölf vormittags", "de", (11, 45)),
        ("um halb zwölf vormittags", "de", (11, 30)),
        ("um halb zwölf abends", "de", (23, 30)),
    ])
    + _clock(1773, "es '<h> cero <m>' not read", [
        ("a las tres cero cinco de la tarde", "es", (15, 5)),
    ])
    + _clock(1774, "ca noon word «migdia» not read", [
        ("a les una i deu del migdia", "ca", (13, 10)),
    ])
    + [pytest.param(t, lang, hm, id=f"{lang}-{t}") for t, lang, hm in [
        ("om drie uur dertig 's nachts", "nl", (3, 30)),
        ("om zeven uur vijf 's ochtends", "nl", (7, 5)),
        ("om tien uur dertig 's avonds", "nl", (22, 30)),
        ("a las once veinte de la noche", "es", (23, 20)),
        ("a las ocho veinte de la mañana", "es", (8, 20)),
        ("a les sis i deu de la tarda", "ca", (18, 10)),
        ("a les dues hores i cinquanta de la tarda", "ca", (14, 50)),
    ]]
    + _clock(1775, "minutes after a named hour lost", [
        ("à minuit cinq", "fr", (0, 5)),
        ("à midi vingt", "fr", (12, 20)),
        ("à midi quarante-cinq", "fr", (12, 45)),
        ("a mezzanotte e cinque", "it", (0, 5)),
        ("a mezzogiorno e venti", "it", (12, 20)),
    ])
)


@pytest.mark.parametrize("text,lang,hm", CLOCK_ROWS)
def test_spoken_clock_minutes_and_day_period(text, lang, hm):
    r = extract_timespan(text, lang, A09)
    assert r is not None
    start = r.span.start_datetime
    assert (start.hour, start.minute) == hm


@pytest.mark.parametrize("text,lang", [
    pytest.param(t, lang, marks=_x(1776, "glued digit opens a range"), id=f"{lang}-{t}")
    for t, lang in [("item3 to may 5", "en"), ("x2 hasta el 5 de mayo", "es"),
                    ("mp3 jusqu'au 5 mai", "fr")]
])
def test_glued_digit_opens_no_date_range(text, lang):
    r = extract_timespan(text, lang, A09)
    assert r.span.start_datetime == datetime(2018, 5, 5)
    assert r.span.end_datetime == datetime(2018, 5, 6)


@pytest.mark.parametrize("text", [
    pytest.param("from A4 to 5 pm", marks=_x(1776, "glued digit opens a range")),
])
def test_glued_digit_opens_no_clock_range(text):
    r = extract_timespan(text, "en", A09)
    assert r is None or r.span.start_datetime != datetime(2017, 6, 27, 16, 0)


@pytest.mark.parametrize("text,lang,end_hour", [
    pytest.param(t, lang, h, marks=_x(1777, "article-hour after a contracted opener dropped"),
                 id=f"{lang}-{t}")
    for t, lang, h in [("da uma às três", "pt", 15), ("dall'una alle tre", "it", 15),
                       ("d'una a dues", "ca", 14), ("d'una a doas", "oc", 14)]
])
def test_contracted_from_one_keeps_range_start(text, lang, end_hour):
    r = extract_timespan(text, lang, A09)
    assert r.span.start_datetime == datetime(2017, 6, 27, 13, 0)
    assert r.span.end_datetime.hour == end_hour


@pytest.mark.parametrize("text", [
    pytest.param("a day in may", marks=_x(1778, "indefinite 'a day' read as an offset")),
])
def test_indefinite_day_is_no_offset(text):
    r = extract_timespan(text, "en", A09)
    assert r is None or r.span.start_datetime.date() != date(2017, 6, 28)


@pytest.mark.parametrize("case", [
    pytest.param("reason", marks=_x(1779, "holiday date after place noun + link not marked")),
    pytest.param("refuse", marks=_x(1779, "holiday date after place noun + link not marked")),
    pytest.param("range", marks=_x(1779, "place range end reads '14' alone")),
    pytest.param("mentions", marks=_x(1779, "extract_timespans skips the place veto")),
])
def test_fr_place_name_dates(case):
    if case == "reason":
        r = extract_timespan("place du 14 juillet le 3 mai", "fr", A13)
        assert Reason.LOCATION_NAME in r.reasons
    elif case == "refuse":
        r = extract_timespan("place du 14 juillet le 3 mai", "fr", A13, refuse=ALL)
        assert r.span.start_datetime == datetime(2018, 5, 3)
    elif case == "range":
        r = extract_timespan("de la rue du 4 septembre à la place du 14 juillet", "fr", A13)
        assert r is None or r.span.end_datetime != datetime(2017, 9, 15)
    else:
        assert extract_timespans("J'habite rue du 14 juillet.", "fr", A13, refuse=ALL) == []


@pytest.mark.parametrize("text,lang", [
    pytest.param(t, lang, marks=_x(995, "extract_timespans skips the vetoes of extract_timespan"),
                 id=f"{lang}-{t}")
    for t, lang in [("the christmas spirit", "en"), ("ogni inverno", "it"),
                    ("o mar está calmo", "pt"), ("numa manhã de inverno", "pt"),
                    ("même en plein été", "fr"), ("one day of winter", "en")]
])
def test_timespans_refuse_matches_timespan(text, lang):
    assert extract_timespan(text, lang, A13, refuse=ALL) is None
    assert extract_timespans(text, lang, A13, refuse=ALL) == []


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#995 series reader splits the year from its date")
def test_timespans_keeps_year_with_date():
    ms = extract_timespans("Moro na avenida 25 de abril de 1974.", "pt", A13)
    assert [m.span.start_datetime for m in ms] == [datetime(1974, 4, 25)]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#995 mention text keeps the final full stop")
def test_mention_text_drops_final_full_stop():
    m = extract_timespans("Vou amanhã às 9.", "pt", A13)[0]
    assert (m.text, m.char_span) == ("amanhã às 9", (4, 15))
