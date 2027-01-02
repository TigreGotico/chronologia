"""Clock words of the locales: minus, half, and the words for a part of the day."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

DAY = datetime(2026, 6, 10)


@pytest.mark.parametrize("anchor_hour", [1, 9, 14, 22])
@pytest.mark.parametrize("lang, text, start", [
    ("bg", "утре в три без петнайсет следобед", "14:45"),
    ("bg", "утре в осем без пет вечерта", "19:55"),
    ("bg", "утре в един без петнайсет следобед", "12:45"),
    ("mwr", "आज दिनूगै साढे आठ वज्या", "08:30"),
    ("mwr", "आज दिनूगै साढा आठ वज्या", "08:30"),
    ("az", "sabah axşam saat səkkizin yarısına", "19:30"),
    ("az", "sabah axşamüstü saat beşdə", "17:00"),
    ("hi", "आज तड़के सवा तीन बजे", "03:15"),
    ("sr", "danas u tri po podne", "15:00"),
    ("sr", "данас у три по подне", "15:00"),
    ("sr", "danas po podne od tri do šest sati", "15:00"),
    ("fy", "hjoed om kertier oer trije yn 'e middei", "15:15")])
def test_clock(lang, text, start, anchor_hour):
    span = extract_timespan(text, lang, DAY.replace(hour=anchor_hour)).span
    assert f"{span.start.hour:02}:{span.start.minute:02}" == start


@pytest.mark.parametrize("lang, text, start", [
    ("bg", "седем без двайсет", "06:40"),
    ("az", "saat dördün yarısına", "03:30"),
    ("mt", "fis-sagħtejn u nofs", "02:30"),
    ("mt", "is-sagħtejn u ħamsa", "02:05"),
    ("mt", "fis-sagħtejn nieqes kwart", "01:45")])
def test_clock_with_no_part_of_the_day(lang, text, start):
    span = extract_timespan(text, lang, DAY).span
    assert f"{span.start.hour:02}:{span.start.minute:02}" == start


def test_the_maltese_dual_with_no_article_is_a_length():
    span = extract_timespan("sagħtejn ilu", "mt", DAY.replace(hour=14)).span
    assert span.start.hour == 12


@pytest.mark.parametrize("lang, text", [
    ("fy", "de hiele middei"), ("fy", "yn 'e middei"), ("sr", "po podne")])
def test_the_afternoon_is_a_band(lang, text):
    span = extract_timespan(text, lang, DAY).span
    assert (span.start.hour, span.end.hour) == (12, 18)


def test_noon_stays_a_point():
    for lang, text in (("fy", "middei"), ("sr", "u podne")):
        assert extract_timespan(text, lang, DAY).span.width.total_seconds() == 60


def test_french_pour_leads_the_day_that_a_thing_is_planned_for():
    span = extract_timespan("envoie les factures pour le mois dernier vendredi à 9h",
                            "fr", DAY).span
    assert (span.start.month, span.start.day, span.start.hour) == (6, 12, 9)


@pytest.mark.parametrize("anchor_hour", [1, 9, 14])
@pytest.mark.parametrize("lang, text", [
    ("ro", "diseară la 9"), ("ro", "deseară la 9"), ("ro", "astă-seară la 9"),
    ("ro", "ne vedem la 9 la cinema diseară"), ("fi", "tänä iltana kello 9"),
    ("fi", "nähdään kello 9 elokuvissa tänä iltana")])
def test_this_evening_holds_its_clock(lang, text, anchor_hour):
    span = extract_timespan(text, lang, DAY.replace(hour=anchor_hour)).span
    assert (span.start.day, span.start.hour) == (10, 21)


@pytest.mark.parametrize("lang, text", [("ro", "ne vedem diseară"),
                                        ("fi", "nähdään tänä iltana")])
def test_this_evening_alone_is_a_band(lang, text):
    span = extract_timespan(text, lang, DAY.replace(hour=14)).span
    assert (span.start.day, span.start.hour) == (10, 18)


def test_catalan_excepte_leaves_out_the_numbered_day_behind_it():
    result = extract_timespan("excepte el 24 a les 9", "ca", DAY)
    assert result.span.start.day == 10
    assert result.remainder == "excepte el 24"
