"""A weekday or month after a proper-noun cue reads with ``PROPER_NAME``, and
a holiday in a clause of custom reads with ``HABITUAL``.  ``refuse`` of the
reason gives ``None`` again.

The anchor is Tuesday 2017-06-27.  The next Sunday is 2017-07-02, the next
Monday 2017-07-03 and the next Friday 2017-06-30; July is 2017-07-01 to
2017-08-01; Christmas Eve is 2017-12-24 and Christmas Day 2017-12-25.  The
factors are those of the design table: 0.3 for a proper name and 0.4 for a
custom.
"""
from datetime import datetime

import pytest

from chronologia import (Reason, extract_candidates, extract_timespan,
                         extract_timespans)
from chronologia.extract import timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
ALL = frozenset(Reason)

FLAGGED = [
    ("es", "Mi primo Julio vino.", (2017, 7, 1), Reason.PROPER_NAME, 0.3),
    ("es", "Hablé con don Domingo.", (2017, 7, 2), Reason.PROPER_NAME, 0.3),
    ("es", "A mi tía Lunes la veo.", (2017, 7, 3), Reason.PROPER_NAME, 0.3),
    ("es", "Señor Lunes llegó.", (2017, 7, 3), Reason.PROPER_NAME, 0.3),
    ("pt", "O bacalhau nunca falta na consoada.", (2017, 12, 24),
     Reason.HABITUAL, 0.4),
    ("pt", "Sempre comemos peru no Natal.", (2017, 12, 25),
     Reason.HABITUAL, 0.4),
    ("pt", "Nunca passo no Natal sozinho.", (2017, 12, 25),
     Reason.HABITUAL, 0.4),
]


def day(span):
    s = span.start
    return s.year, s.month, s.day


def test_rule_table():
    assert [r for _, r in timespan._REASON_RULES] == [Reason.HABITUAL,
                                                      Reason.HABITUAL,
                                                      Reason.HABITUAL,
                                                      Reason.PROPER_NAME,
                                                      Reason.PROPER_NAME]


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_default_call_reads_the_date_with_the_reason(lang, text, expected,
                                                     reason, factor):
    got = extract_timespan(text, lang, ANCHOR)
    assert day(got.span) == expected
    assert got.reasons == {reason}


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_reason_scales_the_unflagged_score(lang, text, expected, reason,
                                           factor, monkeypatch):
    flagged = extract_candidates(text, lang, ANCHOR)[0]
    monkeypatch.setattr(timespan, "_REASON_RULES", ())
    plain = extract_candidates(text, lang, ANCHOR)[0]
    assert plain.reasons == frozenset()
    assert day(plain.span) == day(flagged.span) == expected
    assert flagged.confidence == pytest.approx(plain.confidence * factor,
                                               abs=1e-3)


@pytest.mark.parametrize("lang,text,expected,reason,factor", FLAGGED)
def test_refused_reason_reads_nothing(lang, text, expected, reason, factor):
    assert extract_timespan(text, lang, ANCHOR, refuse={reason}) is None
    assert extract_timespans(text, lang, ANCHOR, refuse=ALL) == []
    assert extract_candidates(text, lang, ANCHOR, refuse=ALL) == []


def test_range_from_a_name_carries_proper_name():
    text = "don Domingo hasta el viernes"
    got = extract_timespan(text, "es", ANCHOR)
    assert (day(got.span), got.span.end.day) == ((2017, 7, 2), 8)
    assert got.reasons == {Reason.PROPER_NAME}
    refused = extract_timespan(text, "es", ANCHOR, refuse=ALL)
    assert day(refused.span) == (2017, 6, 30)
    assert refused.reasons == frozenset()
    assert refused.remainder == "don Domingo hasta"


def test_holiday_and_part_of_day_carry_habitual():
    text = "Nunca trabalho na consoada à noite."
    got = extract_timespan(text, "pt", ANCHOR)
    assert (day(got.span), got.span.start.hour) == ((2017, 12, 24), 19)
    assert got.reasons == {Reason.HABITUAL}
    # the part of the day alone is tonight
    refused = extract_timespan(text, "pt", ANCHOR, refuse=ALL)
    assert (day(refused.span), refused.span.start.hour) == ((2017, 6, 27), 19)
    assert "consoada" in refused.remainder
    # the unflagged reading scores 0.8375; HABITUAL applies 0.4 once
    assert extract_candidates(text, "pt", ANCHOR)[0].confidence == (
        pytest.approx(0.8375 * 0.4, abs=1e-3))


def names_october(tokens, match, spec):
    return "outubro" in {t.text for t in tokens[match.span[0]:match.span[1]]}


def test_lowest_factor_of_two_reasons_wins(monkeypatch):
    text = "Moro na avenida 5 de outubro."
    monkeypatch.setattr(timespan, "_REASON_RULES", ())
    place = extract_candidates(text, "pt", ANCHOR)[0]
    assert place.reasons == {Reason.LOCATION_NAME}
    monkeypatch.setattr(timespan, "_REASON_RULES",
                        ((names_october, Reason.HABITUAL),))
    both = extract_candidates(text, "pt", ANCHOR)[0]
    assert both.reasons == {Reason.LOCATION_NAME, Reason.HABITUAL}
    # LOCATION_NAME (0.3) is lower than HABITUAL (0.4): the score stays
    assert both.confidence == place.confidence
    monkeypatch.setattr(timespan, "_REASON_RULES", ())


# A reading with reasons yields to a plain reading of other words; it stays
# when no such reading exists or when the plain reading shares its words.
# Tomorrow is 2017-06-28 and yesterday 2017-06-26.  A range ends on the day
# after its last day: "hasta el viernes" from Sunday 2 July ends after Friday
# 7 July, "a Lunes" from 3 August after Monday 7 August, "até ao ano novo"
# after 1 January 2018.
YIELD = [
    # flagged words first, plain date later
    ("es", "Mi primo Julio llega el 3 de agosto.", (2017, 8, 3), None, set()),
    ("es", "Don Domingo vuelve el viernes.", (2017, 6, 30), None, set()),
    ("pt", "Nunca falta bacalhau no Natal e parto amanhã.", (2017, 6, 28),
     None, set()),
    ("pt", "Na consoada sempre comemos polvo, e amanhã vou à praça.",
     (2017, 6, 28), None, set()),
    ("pt", "Moro na avenida 5 de outubro e chego amanhã.", (2017, 6, 28),
     None, set()),
    ("es", "Vivo en la calle 12 de octubre y llego mañana.", (2017, 6, 28),
     None, set()),
    # two weak readings with other reasons, then a plain date
    ("es", "Don Domingo vive en la calle 2 de mayo y llega mañana.",
     (2017, 6, 28), None, set()),
    ("es", "Vivo en la calle 2 de mayo, don Domingo llega mañana.",
     (2017, 6, 28), None, set()),
    ("es", "Don Domingo y doña Abril viven en el barrio 9 de julio; vuelven "
     "el 3 de agosto.", (2017, 8, 3), None, set()),
    ("es", "Mi primo Julio vive en la calle 12 de octubre y llega el viernes.",
     (2017, 6, 30), None, set()),
    # plain date first, flagged words later
    ("es", "El 5 de agosto viene mi primo Julio.", (2017, 8, 5), None, set()),
    ("es", "Mañana llega don Domingo.", (2017, 6, 28), None, set()),
    ("pt", "Amanhã digo-te: sempre comemos peru no Natal.", (2017, 6, 28),
     None, set()),
    ("pt", "Ontem disseste que nunca passas no Natal sozinho.", (2017, 6, 26),
     None, set()),
    ("pt", "Amanhã vou à avenida 5 de outubro.", (2017, 6, 28), None, set()),
    ("es", "Mañana vamos a la plaza 3 de mayo.", (2017, 6, 28), None, set()),
    # flagged words alone
    ("es", "Hablé con don Domingo.", (2017, 7, 2), None, {Reason.PROPER_NAME}),
    ("pt", "Sempre comemos peru no Natal.", (2017, 12, 25), None,
     {Reason.HABITUAL}),
    ("pt", "Moro na avenida 5 de outubro.", (2017, 10, 5), None,
     {Reason.LOCATION_NAME}),
    ("es", "Vivo en la calle 12 de octubre.", (2017, 10, 12), None,
     {Reason.LOCATION_NAME}),
    # flagged words in a range with a plain endpoint
    ("es", "don Domingo hasta el viernes", (2017, 7, 2), (2017, 7, 8),
     {Reason.PROPER_NAME}),
    ("es", "Del 3 de agosto a mi tía Lunes.", (2017, 8, 3), (2017, 8, 8),
     {Reason.PROPER_NAME}),
    ("pt", "Nunca trabalho no natal até ao ano novo.", (2017, 12, 25),
     (2018, 1, 2), {Reason.HABITUAL}),
    ("es", "desde la calle 2 de mayo hasta el 5 de junio", (2018, 5, 2),
     (2018, 6, 6), {Reason.LOCATION_NAME}),
]


@pytest.mark.parametrize("lang,text,start,end,reasons", YIELD)
def test_flagged_reading_yields_to_a_plain_reading_of_other_words(
        lang, text, start, end, reasons):
    got = extract_timespan(text, lang, ANCHOR)
    assert day(got.span) == start
    if end is not None:
        e = got.span.end
        assert (e.year, e.month, e.day) == end
    assert got.reasons == reasons


TOP = [
    ("es", "Mi primo Julio llega el 3 de agosto.", (2017, 8, 3), set()),
    ("es", "Mi primo Julio vino ayer y se va el domingo.", (2017, 6, 26),
     set()),
    ("es", "Fray Mayo va a la estadio 2 de mayo de 1808.", (2018, 5, 1),
     {Reason.PROPER_NAME}),
    ("pt", "Nunca falta bacalhau no Natal e parto amanhã.", (2017, 6, 28),
     set()),
    ("pt", "Moro na avenida 5 de outubro e chego amanhã.", (2017, 6, 28),
     set()),
    # the endpoint "el 5 de junio" shares the words of the range
    ("es", "desde la calle 2 de mayo hasta el 5 de junio", (2018, 5, 2),
     {Reason.LOCATION_NAME}),
]


@pytest.mark.parametrize("lang,text,start,reasons", TOP)
def test_top_candidate_is_the_extract_timespan_reading(lang, text, start,
                                                       reasons):
    cands = extract_candidates(text, lang, ANCHOR)
    assert day(cands[0].span) == start
    assert cands[0].reasons == reasons
    assert cands[0].span == extract_timespan(text, lang, ANCHOR).span
    # the weak reading keeps a place after the plain one
    if not reasons:
        assert any(c.reasons for c in cands[1:])


def test_mention_carries_the_reason_of_its_reading():
    first, second = extract_timespans("Don Domingo vuelve el viernes.", "es",
                                      ANCHOR)
    assert (day(first.span), first.reasons) == ((2017, 7, 2),
                                                {Reason.PROPER_NAME})
    assert (day(second.span), second.reasons) == ((2017, 6, 30), frozenset())


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1763 the first candidate misses the joined reading")
@pytest.mark.parametrize("text", [
    "Mi tía Lunes llega el domingo a las 8.",
    "Visité a don Domingo el sábado por la tarde.",
])
def test_first_candidate_is_the_joined_reading(text):
    got = extract_timespan(text, "es", ANCHOR)
    assert extract_candidates(text, "es", ANCHOR)[0].span == got.span


def unflagged_top(text, lang, monkeypatch, index=0):
    monkeypatch.setattr(timespan, "_REASON_RULES", ())
    score = extract_candidates(text, lang, ANCHOR)[index].confidence
    monkeypatch.undo()
    return score


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1766 a flagged range or composed candidate does "
                          "not take the factor once")
@pytest.mark.parametrize("text,index", [
    # the range, first in the list
    ("don Domingo hasta el viernes", 0),
    # the composed "3 de agosto" that the range is built from
    ("Del 3 de agosto a mi tía Lunes.", 1),
])
def test_flagged_candidate_takes_the_factor_once(text, index, monkeypatch):
    plain = unflagged_top(text, "es", monkeypatch, index)
    got = extract_candidates(text, "es", ANCHOR)[index]
    assert got.reasons == {Reason.PROPER_NAME}
    assert got.confidence == pytest.approx(plain * 0.3, abs=1e-3)
