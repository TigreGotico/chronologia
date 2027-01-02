"""explain() names each time of a text that the reading does not use, and why."""
from datetime import datetime

import pytest

from chronologia.extract import explain, load_lang_spec

TUESDAY = datetime(2017, 6, 27, 13, 4)


@pytest.mark.parametrize("lang, text, expected", [
    ("en", "friday at 9", []),
    ("en", "nothing here", []),
    ("en", "dentist at 3, tonight we party", [("tonight", "in another clause")]),
    ("en", "monday. we eat at 8", [("at 8", "in another sentence")]),
    ("nl", "morgen een vergadering van 2 uur om 9 uur",
     [("2 uur", "a count or a length, and no hour")]),
    ("en", "1500 on friday", [("1500", "no year of the weekday beside it")]),
    ("fr", "à midi chaque jour cette semaine",
     [("jour cette", "says how often, and the clock gives the time")]),
    ("en", "friday in a week, october 30", [
        ("friday", "the written date is on another weekday"),
        ("in a week", "does not agree with the day or the clock beside it")]),
    ("en", "the meeting is on friday at 9 and the party on saturday at 8",
     [("saturday", "another clock"), ("at 8", "another clock")]),
    ("fr", "réunion de midi à 14h demain",
     [("à 14:00", "the end of a range that starts at the clock in front")]),
    ("ru", "Сегодня понедельник. Встреча состоится в среду.",
     [("сегодня", "in another sentence"), ("понедельник", "in another sentence")]),
])
def test_what_the_reading_leaves_out(lang, text, expected):
    trace = explain(text, load_lang_spec(lang), TUESDAY)
    assert [(" ".join(token.text for token in trace.tokens[slice(*left.match.span)]), left.reason)
            for left in trace.left_out] == expected


def test_the_report_has_a_line_for_it():
    report = explain("1500 on friday", load_lang_spec("en"), TUESDAY).report()
    assert "left out  year_ref span=(0, 1): no year of the weekday beside it" in report
