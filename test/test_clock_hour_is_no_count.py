# -*- coding: utf-8 -*-
"""The hour of a clock is not part of the length that follows it.

Danish says "møde halv tre en halv time", a meeting at half past two that lasts
half an hour; Bokmål, Nynorsk, Swedish, Dutch, Finnish and Estonian say it with
an "and".  Anchor: Wednesday 2026-12-09 10:00.  Every expected value is the
clock that the words name and the length that the words name.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_event, extract_timespan
from chronologia.astrodate import AstroDate

ANCHOR = datetime(2026, 12, 9, 10, 0)
MINUTE = timedelta(minutes=1)


def _event(text, lang):
    event = extract_event(text, lang, ANCHOR)
    assert event is not None, f"{text!r} gives no event"
    return event.span.start, event.span.end


def _length(text, lang):
    res = extract_duration(text, lang)
    assert res is not None, f"{text!r} has no length"
    return res.duration


def _span(text, lang):
    res = extract_timespan(text, lang, ANCHOR)
    assert res is not None, f"{text!r} did not parse"
    return res[0].start, res[0].end


@pytest.mark.parametrize("text,lang,hour,minute", [
    ("møde klokken halv tre en halv time", "da", 14, 30),
    ("møde halv tre en halv time", "da", 14, 30),
    ("møde halv fem en halv time", "da", 16, 30),
    ("møde klokken kvart over fem en halv time", "da", 17, 15),
    ("møde klokken ti over fem en halv time", "da", 17, 10),
    ("møde ti i fem en halv time", "da", 16, 50),
    ("møde halv tre og en halv time", "da", 14, 30),
    ("møte klokka halv tre og en halv time pause", "nb", 14, 30),
    ("møte kvart på fem og en halv time", "nb", 16, 45),
    ("møte klokka ti over fem og en halv time", "nb", 17, 10),
    ("møte halv tre og ein halv time", "nn", 14, 30),
    ("möte klockan halv tre och en halv timme fika", "sv", 14, 30),
    ("möte tio över fem och en halv timme", "sv", 17, 10),
    ("vergadering half drie en een half uur pauze", "nl", 14, 30),
    ("vergadering kwart over twee en een half uur pauze", "nl", 14, 15),
    ("puoli kolme ja puoli tuntia", "fi", 14, 30),
    ("pool kolm ja pool tundi", "et", 14, 30),
    # "over" also means "more than"; after a clock word the clock wins
    ("møte klokka 10 over fem og en halv time", "nb", 17, 10),
    ("møde klokken 10 over fem en halv time", "da", 17, 10),
    ("møde klokken 10 over fem og en halv time", "da", 17, 10),
    ("möte klockan 10 över fem och en halv timme", "sv", 17, 10),
    ("vergadering om 10 over twee en een half uur", "nl", 14, 10),
    ("kokous kello 10 yli viisi ja puoli tuntia", "fi", 17, 10),
    ("kokous kello 10 vaille viisi ja puoli tuntia", "fi", 16, 50),
    # "i" can stand before a length, and no "and" joins the half
    ("møde klokken 10 i fem en halv time", "da", 16, 50),
    ("møde klokken ti i fem en halv time", "da", 16, 50),
    # no hour is above 24
    ("möte klockan 25 i fem och en halv timme", "sv", 16, 35),
    ("vergadering om 25 voor vijf en een half uur", "nl", 16, 35),
    ("møde klokken 28 i fem en halv time", "da", 16, 32),
    ("møde fem i to en halv time", "da", 13, 55),
])
def test_half_an_hour_after_a_clock(text, lang, hour, minute):
    start = AstroDate(2026, 12, 9, hour, minute)
    assert _event(text, lang) == (start, start + 30 * MINUTE)
    assert _length(text, lang) == 30 * MINUTE


@pytest.mark.parametrize("text,lang,hour,minutes", [
    ("möte klockan 10 i två och en halv timme", "sv", 10, 150),
    ("boka mötesrum klockan 13 i en och en halv timme", "sv", 13, 90),
    ("møde klokken 14 i to og en halv time", "da", 14, 150),
    ("tænd ovnen klokken 17 i en og en halv time", "da", 17, 90),
    ("møde klokken fem i to og en halv time", "da", 17, 150),
    ("møde klokken 14 i to en halv time", "da", 14, 150),
    ("vergadering om 10 voor twee en een half uur", "nl", 10, 150),
    ("møte klokka 10 på to og en halv time", "nb", 10, 150),
    ("møte klokka 10 på to og ein halv time", "nn", 10, 150),
    # after a comma or a full stop, "over" is "more than"
    ("konsert klockan 19, över två och en halv timme", "sv", 19, 150),
    ("koncert klokken 19, over to og en halv time", "da", 19, 150),
    ("konsert klokka 19, over to og en halv time", "nb", 19, 150),
    ("elokuva alkaa kello 18, yli kaksi ja puoli tuntia", "fi", 18, 150),
    ("Konsert klokka 19. Over to og en halv time.", "nb", 19, 150),
    ("Konsert klokka 19. Over to og ein halv time.", "nn", 19, 150),
    ("Koncert kl. 19. Over to og en halv time.", "da", 19, 150),
    ("Elokuva klo 18. Yli kaksi ja puoli tuntia.", "fi", 18, 150),
    ("Film algab kell 18. Läbi kaks ja pool tundi.", "et", 18, 150),
])
def test_a_direction_word_opens_a_length(text, lang, hour, minutes):
    """"At ten for two and a half hours": "i", "voor" and "på" are
    direction words of a clock and also stand before a length."""
    start = AstroDate(2026, 12, 9, hour, 0)
    assert _length(text, lang) == minutes * MINUTE
    assert _event(text, lang) == (start, start + minutes * MINUTE)


def test_24_after_a_clock_word_is_an_hour():
    start = AstroDate(2026, 12, 10, 0, 0)
    assert _event("møde klokken 24 i to en halv time", "da") == (
        start, start + 150 * MINUTE)


@pytest.mark.parametrize("text,lang,minutes", [
    # "from five to seven and a half hours" reads as its upper bound
    ("spavam od pet do sedam i pola sati", "hr", 450),
    ("put traje od deset do dvanaest i pola sati", "sr", 750),
    ("put traje između pet i sedam i pola sati", "sr", 450),
    ("spánek od pěti do sedmi a půl hodiny", "cs", 450),
    ("pět před dvěma a půl hodinami", "cs", 150),
    # a table for five, a temperature, a room and a group of five
    ("reserveer een tafel voor vijf voor twee en een half uur", "nl", 150),
    ("sätt värmen på tjugo i två och en halv timme", "sv", 150),
    ("book lokale ti i to og en halv time", "da", 150),
    ("vi var fem i to og en halv time", "da", 150),
    ("vi løp ti på to og en halv time", "nb", 150),
    ("vi sprang ti på to og ein halv time", "nn", 150),
    # a fraction of an hour
    ("il paese è a tre quarti di un'ora da Roma", "it", 45),
    ("a due terzi di un'ora", "it", 40),
    ("lo vilatge es a tres quarts d'una ora de Tolosa", "oc", 45),
    ("a quattro terzi di un'ora", "it", 80),
    ("il paese è a sei terzi di un'ora da Roma", "it", 120),
    ("a 5/4 di un'ora", "it", 75),
    ("a cinque quarti di un'ora", "it", 75),
    ("a 8/4 di un'ora", "it", 120),
    ("the town is at 5/4 of an hour from Rome", "en", 75),
    ("at 3/2 of an hour", "en", 90),
    ("at 1.5 of an hour", "en", 90),
    ("il paese è a 1,5 di un'ora da Roma", "it", 90),
    ("at 3/4 an hour", "en", 45),
    ("a quatre tèrces d'una ora", "oc", 80),
])
def test_a_length_with_no_clock(text, lang, minutes):
    assert _length(text, lang) == minutes * MINUTE
    assert extract_event(text, lang, ANCHOR) is None


@pytest.mark.parametrize("text,lang,minutes", [
    ("book mødelokale 10 i to en halv time", "da", 150),
    ("book mødelokale 28 i to en halv time", "da", 150),
    ("a otto quarti di un'ora", "it", 120),
])
def test_a_number_that_is_no_clock_hour(text, lang, minutes):
    assert _length(text, lang) == minutes * MINUTE


@pytest.mark.parametrize("text,lang", [
    ("klokken er fem en halv time", "da"),
    ("klokken er præcis fem en halv time", "da"),
    ("ti over fem en halv time", "da"),
    ("møde uge 51 en halv time", "da"),
])
def test_length_after_a_number_that_stands_alone(text, lang):
    assert _length(text, lang) == 30 * MINUTE


def test_length_after_a_year():
    text = "møde i 2027 en halv time"
    assert _length(text, "da") == 30 * MINUTE
    assert _span(text, "da") == (AstroDate(2027, 1, 1), AstroDate(2028, 1, 1))


def test_weekly_rule_keeps_the_clock_before_the_length():
    event = extract_event("hver mandag klokken halv fem en halv time", "da",
                          ANCHOR)
    assert (event.recurrence is not None
            and str(event.recurrence)
            == "FREQ=WEEKLY;BYDAY=MO;BYHOUR=4;BYMINUTE=30")


@pytest.mark.parametrize("text", [
    "לפני שתיים וחצי היום",
    "בעוד שתיים וחצי היום",
])
def test_he_today_is_no_unit_of_a_count(text):
    """"היום" is "today" and "the day".  A count of two and a half takes the
    plural "ימים", so the words before "היום" are the clock 2:30."""
    start, end = _span(text, "he")
    assert AstroDate(2026, 12, 9) <= start and end <= AstroDate(2026, 12, 10)


@pytest.mark.parametrize("text", [
    "לפני שתיים וחצי יום שני",
    "לפני שתיים וחצי, יום שני",
])
def test_he_monday_is_no_unit_of_a_count(text):
    """"יום שני" is Monday, and the Monday after the anchor is 2026-12-14."""
    start, end = _span(text, "he")
    assert AstroDate(2026, 12, 14) <= start and end <= AstroDate(2026, 12, 15)


def test_kab_today_is_no_unit_of_a_count():
    """"tlata d wezgen" is half past three and "ass-a" is today."""
    assert _span("tlata d wezgen ass-a", "kab")[0] == AstroDate(
        2026, 12, 9, 15, 30)
    start = _span("seg tlata d wezgen ass-a", "kab")[0]
    assert (start.day, start.hour % 12, start.minute) == (9, 3, 30)


@pytest.mark.parametrize("text,start,length", [
    ("møte klokka 17 et kvarter", (9, 17), 15 * MINUTE),
    ("møte klokka 1 et kvarter", (9, 13), 15 * MINUTE),
    ("møte klokka to i et kvarter", (9, 14), 15 * MINUTE),
    ("møte klokka tjue to i et kvarter", (9, 22), 15 * MINUTE),
    ("møte i morgen klokka 14 i et kvarter", (10, 14), 15 * MINUTE),
    ("møte klokka to i et minutt", (9, 14), MINUTE),
    ("møte klokka 17 et døgn", (9, 17), 24 * 60 * MINUTE),
])
def test_nb_article_starts_a_count_of_its_own(text, start, length):
    start = AstroDate(2026, 12, *start, 0)
    assert _length(text, "nb") == length
    assert _event(text, "nb") == (start, start + length)


@pytest.mark.parametrize("text,lang,start", [
    ("riunione alle cinque e mezza un'ora", "it", (9, 17, 30)),
    ("riunione alle dieci e un quarto un'ora", "it", (9, 10, 15)),
    ("riunione alle 17 di un'ora", "it", (9, 17, 0)),
    ("riunione alle 17, di un'ora", "it", (9, 17, 0)),
    pytest.param("riunione alle 17,30 di un'ora", "it", (9, 17, 30),
                 marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                         reason="chronologia#2028")),
    ("riunione alle cinque e mezza di un'ora", "it", (9, 17, 30)),
    ("gearkomste om 5 fan in oere", "fy", (9, 17, 0)),
    ("lunch at 12.30, an hour", "en", (9, 12, 30)),
    ("meeting at 5.30 an hour", "en", (10, 5, 30)),
])
def test_an_article_after_a_clock(text, lang, start):
    start = AstroDate(2026, 12, *start)
    assert _length(text, lang) == 60 * MINUTE
    assert _event(text, lang) == (start, start + 60 * MINUTE)


def test_a_clock_with_a_comma_is_no_count():
    assert _length("riunione alle 17,30 di un'ora", "it") == 60 * MINUTE


# -- What stays as it is ---------------------------------------------------

@pytest.mark.parametrize("text,lang", [
    ("om to en halv time", "da"),
    ("om 2 en halv time", "da"),
    ("om 2 og en halv time", "da"),
    ("om to og en halv time", "nb"),
    ("om två och en halv timme", "sv"),
    ("over twee en een half uur", "nl"),
    ("בעוד שתיים וחצי שעות", "he"),
    ("in two and a half hours", "en"),
])
def test_an_offset_counts_the_half(text, lang):
    assert _span(text, lang)[0] == AstroDate(2026, 12, 9, 12, 30)


@pytest.mark.parametrize("text,length", [
    ("two to two and a half hours", 150 * MINUTE),
    ("between two and two and a half hours", 150 * MINUTE),
    ("estimated at two and a half hours", 150 * MINUTE),
    ("he reached mile 20 after two and a half hours", 150 * MINUTE),
    ("in the fourth quarter after two and a half hours", 150 * MINUTE),
    ("three quarters of an hour", 45 * MINUTE),
    ("four quarters of an hour", 60 * MINUTE),
    ("15 of a minute", 15 * MINUTE),
    ("half of an hour", 30 * MINUTE),
    ("1.5 of an hour", 90 * MINUTE),
])
def test_en_lengths_keep_the_whole_count(text, length):
    assert _length(text, "en") == length


@pytest.mark.parametrize("text,lang,hours", [
    ("sätt värmen på 21 i två och en halv timme", "sv", 2.5),
    ("den första i två och en halv timme", "sv", 2.5),
    ("book mødelokale 4 i to en halv time", "da", 2.5),
    ("vi løp 20 på to og en halv time", "nb", 2.5),
    ("den første på to og en halv time", "nb", 2.5),
    ("klokka er to og en halv time foran i India", "nb", 2.5),
    ("zet de thermostaat op 20 over twee en een half uur", "nl", 2.5),
    ("bussi 12 yli kaksi ja puoli tuntia myöhässä", "fi", 2.5),
    ("bussi 10 yli kaksi ja puoli tuntia myöhässä", "fi", 2.5),
    ("bussi kaksitoista yli kaksi ja puoli tuntia myöhässä", "fi", 2.5),
    ("pociąg numer 5 za dwie i pół godziny", "pl", 2.5),
    ("quero um quarto para dois e meio dias", "pt", 60),
    ("alquilar un cuarto para tres y medio días", "es", 84),
    ("toplantı önümüzdeki hafta iki buçuk saat", "tr", 2.5),
    ("setiap minggu dua setengah jam olahraga", "id", 2.5),
    ("næste uge to en halv dag", "da", 60),
    ("hodina a půl dvě a půl hodiny", "cs", 4),
    ("hver uge 2 en halv time træning", "da", 2.5),
    ("book lokale tolv i to og en halv time", "da", 2.5),
    ("kamer tien over twee en een half uur", "nl", 2.5),
    ("spotkanie o 10 za dwie i pół godziny", "pl", 2.5),
    ("v pět po dvou a půl hodinách", "cs", 2.5),
    ("møde ti over to og en halv uge", "da", 420),
])
def test_a_length_after_a_direction_or_a_week_keeps_its_count(text, lang,
                                                              hours):
    """The direction words of a clock also mean "for", "in" and "more than",
    and a number before them can be a room, a train or a temperature."""
    assert _length(text, lang) == timedelta(hours=hours)


def test_nl_offset_after_a_number():
    text = "zet de thermostaat op 20 over twee en een half uur"
    assert _span(text, "nl")[0] == AstroDate(2026, 12, 9, 12, 30)


def test_he_after_a_clock_today_stays_on_today():
    start, end = _span("אחרי שתיים וחצי היום", "he")
    assert AstroDate(2026, 12, 9) <= start and end <= AstroDate(2026, 12, 10)


def test_abbreviated_clock_marker_keeps_the_hour():
    assert _span("møde kl. 14 og en halv time", "da")[0] == AstroDate(
        2026, 12, 9, 14, 0)

