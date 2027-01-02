"""A rule reads the part of the day behind its clock as the clock alone reads it: "every
friday at 11 at night" is 23:00 (ruling 40 in ``docs/rulings.md``).
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

ANCHOR = datetime(2017, 6, 27, 3, 4)


def rule(text, lang):
    got = extract_recurrence(text, lang, ANCHOR)
    return got if got is None else (
        got[0].to_string().removeprefix("RRULE:"), got[1])


@pytest.mark.parametrize("text, lang, hour", [
    ("every day at 11 at night", "en", 23),
    ("at 8 o'clock at night every day", "en", 20),
    ("every day at 7 in the morning", "en", 7),
    ("jeden Tag um sieben Uhr am Abend", "de", 19),
    ("um 2 Uhr am Nachmittag jeden Tag", "de", 14),
    ("jeden Tag um 11 Uhr in der Nacht", "de", 23),
    ("elke dag om zeven uur in de avond", "nl", 19),
    ("elke dag om 7 uur in de ochtend", "nl", 7),
    ("om elf uur in de nacht elke dag", "nl", 23),
    ("hver dag klokken syv på kvelden", "nb", 19),
    ("cada dia a les 7 al vespre", "ca", 19),
    ("cada día ás sete pola noite", "gl", 19),
    ("todos los días a las 7 en la mañana", "es", 7),
    ("iga päev kell seitse õhtul", "et", 19),
])
def test_a_daily_rule(text, lang, hour):
    assert rule(text, lang) == (f"FREQ=DAILY;BYHOUR={hour}", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("every friday at 11 at night", "en", ("FREQ=WEEKLY;BYDAY=FR;BYHOUR=23", "")),
    ("every day at 8 in the morning and at 8 at night", "en",
     ("FREQ=DAILY;BYHOUR=8,20", "")),
    ("jeden Tag um 8 Uhr am Morgen und um 8 Uhr am Abend", "de",
     ("FREQ=DAILY;BYHOUR=8,20", "")),
    # MASSIVE 1.1, nl
    ("maak mij elke dag om zeven uur in de ochtend wakker", "nl",
     ("FREQ=DAILY;BYHOUR=7", "maak mij wakker")),
    ("ik zou graag elke zondag om elf uur in de ochtend naar de kerk willen gaan", "nl",
     ("FREQ=WEEKLY;BYDAY=SU;BYHOUR=11", "ik zou graag naar de kerk willen gaan")),
])
def test_the_part_of_the_day_is_not_left_over(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("every day at 7 night shift", "en", ("FREQ=DAILY;BYHOUR=7", "night shift")),
    ("every monday at 9 friday night", "en",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "friday night")),
    ("jeden Montag um 7 Uhr und am Abend Sport", "de",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=7", "und am Abend Sport")),
    ("jeden Tag um 7 Uhr Abendessen", "de", ("FREQ=DAILY;BYHOUR=7", "Abendessen")),
])
def test_the_part_of_the_day_of_other_words_stays(text, lang, expected):
    assert rule(text, lang) == expected
