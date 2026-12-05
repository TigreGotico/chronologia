"""Danish «middag» is the evening meal as well as 12:00.

With no time cue the word names the meal, and the text has no date. A
preposition of time («ved», «omkring») or a day word before it keeps 12:00.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2017, 6, 28, 9, 0)


@pytest.mark.parametrize("text", [
    "Hun lavede en lækker middag med laks og nye kartofler til sine gæster.",
    "Bedstemor insisterede på at lave middag til hele familien.",
    "Kokken serverede en overdådig middag med vildt og svampe fra skoven.",
    "Hos min farmor står der altid en lun middag med kartofler og brun sovs klar.",
])
def test_a_meal_is_no_date(text):
    assert extract_timespan(text, lang="da", anchor=ANCHOR) is None


@pytest.mark.parametrize("text,start", [
    ("middag", AstroDate(2017, 6, 28, 12, 0)),
    ("ved middag", AstroDate(2017, 6, 28, 12, 0)),
    ("omkring middag", AstroDate(2017, 6, 28, 12, 0)),
    ("hen ad middag", AstroDate(2017, 6, 28, 12, 0)),
    ("i morgen middag", AstroDate(2017, 6, 29, 12, 0)),
    ("i dag middag", AstroDate(2017, 6, 28, 12, 0)),
    ("i går middag", AstroDate(2017, 6, 27, 12, 0)),
    # 2017-06-28 is a Wednesday
    ("mandag middag", AstroDate(2017, 7, 3, 12, 0)),
    ("fredag ved middag", AstroDate(2017, 6, 30, 12, 0)),
    # 3 May is before the anchor, so it is the next one
    ("den 3. maj middag", AstroDate(2018, 5, 3, 12, 0)),
])
def test_a_time_cue_keeps_noon(text, start):
    got = extract_timespan(text, lang="da", anchor=ANCHOR)
    assert got is not None
    assert got.span.start == start


def test_a_clock_time_beside_the_meal_is_read():
    got = extract_timespan("vi spiser middag klokken 18", lang="da", anchor=ANCHOR)
    assert got.span.start == AstroDate(2017, 6, 28, 18, 0)
    assert got.remainder == "vi spiser middag"


def test_a_day_word_beside_the_meal_keeps_the_day():
    got = extract_timespan("hun lavede middag i går", lang="da", anchor=ANCHOR)
    assert got.span.start == AstroDate(2017, 6, 27, 0, 0)
    assert got.span.end == AstroDate(2017, 6, 28, 0, 0)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1787: «til» keeps the clock sense of «middag»")
def test_an_invitation_to_the_meal_is_no_date():
    text = "Vi inviterede de nye naboer til middag"
    assert extract_timespan(text, lang="da", anchor=ANCHOR) is None


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#1787: «dagens» is not read")
def test_the_meal_of_today_gives_the_day():
    got = extract_timespan("Jeg har glemt at købe ind til dagens middag",
                           lang="da", anchor=ANCHOR)
    assert got is not None
    assert got.span.start == AstroDate(2017, 6, 28)


# 2017-06-28 is a Wednesday. A weekday before a month word that also has a
# frequent other sense keeps the weekday: de "August" is a first name, ro
# "mai" is "more", uk "лютий" is "fierce".
@pytest.mark.parametrize("lang,text,day", [
    ("de", "Montag August ruft an", AstroDate(2017, 7, 3)),
    ("ro", "vineri mai multe", AstroDate(2017, 6, 30)),
    ("uk", "у понеділок лютий вітер", AstroDate(2017, 7, 3)),
])
def test_a_weekday_before_a_homograph_month_keeps_the_weekday(lang, text, day):
    got = extract_timespan(text, lang=lang, anchor=ANCHOR)
    assert got.span.start == day


@pytest.mark.parametrize("text", [
    "de grinede ad August",
    "alle lo ad Maj",
    "vi sad ved August",
    "det handler omkring Maj",
])
def test_a_landmark_cue_does_not_cue_a_month_that_is_a_name(text):
    assert extract_timespan(text, lang="da", anchor=ANCHOR) is None


def test_a_laugh_at_a_person_keeps_the_day_word():
    got = extract_timespan("hun smilede ad August i går", lang="da", anchor=ANCHOR)
    assert got.span.start == AstroDate(2017, 6, 27)


@pytest.mark.parametrize("text,start,end", [
    ("i aften ved middag", AstroDate(2017, 6, 28, 18), AstroDate(2017, 6, 29)),
    ("i aften omkring middag", AstroDate(2017, 6, 28, 18), AstroDate(2017, 6, 29)),
    # 2017-07-01 is the Saturday after the anchor
    ("lørdag aften ved middag", AstroDate(2017, 7, 1, 18), AstroDate(2017, 7, 2)),
    ("i morgen aften ved middag", AstroDate(2017, 6, 29, 18), AstroDate(2017, 6, 30)),
])
def test_a_day_part_before_the_cue_keeps_its_own_reading(text, start, end):
    got = extract_timespan(text, lang="da", anchor=ANCHOR)
    assert (got.span.start, got.span.end) == (start, end)
