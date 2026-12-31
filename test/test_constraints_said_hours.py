"""The hours that people say with a word for a part of the day.

``clock_table.tsv`` gives the sentences, and its own ``expected`` gives the time
that the rulings ask for.  The table of hours has no anchor, so the next
occurrence (ruling C) is left out of the comparison: the time is on the named
day, or on the day of the anchor.
"""
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache

import pytest

from chronologia.extract.constraints.facts import _part_of_day, said_hours
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.pipeline import prematch_tokens
from test_clock_table import HOURS, ROWS, UNSAID, expected, open_hours

spec_of = lru_cache(maxsize=None)(load_lang_spec)
LANGS = sorted({row["lang"] for row in ROWS})


def part_word(row):
    """The word for the part of the day, as the vocabulary spells it."""
    spec = spec_of(row["lang"])
    words = {t.text for t in prematch_tokens(row["text"].format(h=3), spec)
             if t.text in spec.meridiems or t.text in spec.dayparts}
    if len(words) > 1:
        words -= set(spec.named_days)       # es "mañana" is tomorrow too
    word, = words
    return word


def on_the_clock(day, said):
    """The time when the word belongs to the clock: only midnight ends the day."""
    hour, offset = said
    return day + timedelta(hours=hour, days=0 if hour else offset)


def compare(row):
    """``(outcome, hour, got, want)`` for each hour of the row: ``agree`` or
    ``differ`` for an hour with a ruling, ``open`` or ``moved`` for one with none."""
    anchor = datetime.fromisoformat(row["anchor"])
    day = anchor.replace(hour=0, minute=0) + timedelta(days=int(row["day"] or 0))
    word = part_word(row)
    table = said_hours(spec_of(row["lang"]), word)
    unsaid = UNSAID.get(row["lang"], ()) if row["part"] == "night" else ()
    still_open = open_hours(row)
    for hour in HOURS[row["part"]]:
        said = table[hour]
        if hour in still_open:
            # the reading of an open hour does not change without a ruling
            want, _, left = still_open[hour].partition("~")
            if word.replace(" ", "_") in left.lower():
                yield "open", hour, said, "the reader leaves the word unread"
                continue
            want = None if want == "none" else int(want.split("T")[1][:2])
            got = said and said[0]
            yield "open" if got == want else "moved", hour, got, want
            continue
        want = None if hour in unsaid else expected(
            hour, row["part"], row["day"] or "0", anchor)
        got = said and on_the_clock(day, said)
        yield "agree" if got == want else "differ", hour, got, want


#: evening words that no list of the locale names as an evening, so twelve stays
#: noon (issue 2108, the same hours are in the ``wrong`` column)
NO_EVENING_MARK = {("be", "вечара", 12), ("oc", "ser", 12)}

#: open hours that the reader reads in two ways, by the phrase around the word or
#: by the order of the words.  One table for each word holds one of them, and these
#: are the hours where the phrase has the other: ``(language, word, phrase)``
READ_IN_TWO_WAYS = {
    **{("el", "το βράδυ", phrase): (4, 5) for phrase in (
        "στις {h} το βράδυ", "αύριο στις {h} το βράδυ", "στις {h} το βράδυ αύριο",
        "την παρασκευή στις {h} το βράδυ", "στις {h} το βράδυ την παρασκευή")},
    **{("es", "noche", phrase): (4, 5) for phrase in (
        "a las {h} horas por la noche", "mañana a las {h} horas por la noche",
        "el viernes a las {h} horas por la noche")},
    **{("fr", "nuit", phrase): (6, 7, 8) for phrase in (
        "à {h}h de la nuit", "demain à {h}h de la nuit", "vendredi à {h}h de la nuit")},
    **{("ko", "밤", phrase): (3, 4, 5) for phrase in ("내일 밤 {h}시", "금요일 밤 {h}시")},
}


@pytest.mark.parametrize("lang", LANGS)
def test_the_hours_follow_the_rulings(lang):
    rows = [row for row in ROWS if row["lang"] == lang]
    found = [(cell[0], (lang, part_word(row), cell[1]), row["text"], *cell[2:])
             for row in rows for cell in compare(row)]
    assert len(found) == sum(len(HOURS[row["part"]]) for row in rows)
    assert {cell[1] for cell in found if cell[0] == "differ"} == {
        known for known in NO_EVENING_MARK if known[0] == lang}
    moved = {(word, text, hour) for outcome, (_, word, hour), text, *_ in found
             if outcome == "moved"}
    assert moved == {(word, text, hour) for (known, word, text), hours in
                     READ_IN_TWO_WAYS.items() if known == lang for hour in hours}


@pytest.mark.parametrize("lang,word,hour,said", [
    # ruling 40: the small hours and midnight follow the evening of the day that
    # the night names, "at 2 friday night" is Saturday 02:00
    ("en", "night", 2, (2, 1)),
    ("en", "tonight", 2, (2, 1)),
    ("de", "nacht", 2, (2, 1)),
    ("pt", "noite", 2, (2, 1)),
    ("ru", "ночью", 2, (2, 1)),
    ("en", "night", 12, (0, 1)),
    ("en", "evening", 12, (0, 1)),
    ("de", "abend", 12, (0, 1)),
    ("ru", "вечера", 12, (0, 1)),
    # rulings 8, 36 and 40: 9 to 11 are in the evening of that day
    ("en", "night", 9, (21, 0)),
    ("de", "nachts", 11, (23, 0)),
    ("de", "nacht", 11, (23, 0)),
    ("ru", "ночи", 11, (23, 0)),
    ("ru", "ночью", 11, (23, 0)),
    # ruling 40: eight at night is the evening where the word names it too
    ("en", "night", 8, (20, 0)),
    ("pt", "noite", 8, (20, 0)),
    # ruling 40: an evening holds no small hour
    ("en", "evening", 2, (14, 0)),
    ("en", "evening", 10, (22, 0)),
    # ruling 40: a word for the small hours names the hours that start a day
    ("pt", "madrugada", 12, (0, 0)),
    ("pt", "madrugada", 3, (3, 0)),
    ("pt", "madrugadas", 3, (3, 0)),
    ("pt", "madrugadas", 9, (9, 0)),
    ("pt", "madrugadas", 12, (0, 0)),
    # ruling 40: an afternoon word keeps noon
    ("en", "afternoon", 12, (12, 0)),
    ("pt", "tarde", 12, (12, 0)),
    ("pt", "tarde", 3, (15, 0)),
    ("de", "nachmittags", 4, (16, 0)),
    ("ru", "дня", 2, (14, 0)),
    # ruling 27: a morning word keeps the first half of the day
    ("en", "morning", 8, (8, 0)),
    ("de", "morgens", 5, (5, 0)),
    ("ru", "утра", 7, (7, 0)),
    # ruling 40: six to ten are hours of the morning and the evening in Danish
    ("da", "natten", 8, None),
    ("da", "natten", 11, (23, 0)),
    # ruling 40: 4 and 5 are small hours also where the band ends at 04:00
    ("hr", "noću", 5, (5, 1)),
    ("ko", "밤", 3, (3, 1)),
    # a noon word sets the half of twelve only
    ("de", "mittags", 12, (12, 0)),
    ("de", "mittags", 1, None),
    # the PM marker of Arabic: twelve beside it is noon
    ("ar", "مساءً", 12, (12, 0)),
])
def test_an_hour_beside_a_word(lang, word, hour, said):
    assert said_hours(spec_of(lang), word)[hour] == said


@pytest.mark.parametrize("lang,word,of_the_day,of_the_clock", [
    # as the reader: "friday morning at 12" is noon, "friday at 12 in the morning"
    # is midnight; no ruling covers the two
    ("en", "morning", (12, 0), (0, 0)),
    ("de", "früh", (12, 0), (0, 0)),
    ("pt", "manhã", (12, 0), (0, 0)),
    # ruling 40: a word for the small hours starts the day in both
    ("pt", "madrugada", (0, 0), (0, 0)),
    # a night ends it in both, and an afternoon keeps noon
    ("en", "night", (0, 1), (0, 1)),
    ("pt", "tarde", (12, 0), (12, 0)),
])
def test_twelve_beside_a_word_of_the_day_and_of_the_clock(lang, word, of_the_day,
                                                          of_the_clock):
    part = _part_of_day(spec_of(lang), word, None, 0)
    assert part.hours[12] == of_the_day
    assert part.on_the_date().hours[12] == of_the_clock


def test_the_table_has_each_hour_and_is_built_once():
    spec = spec_of("en")
    table = said_hours(spec, "night")
    assert sorted(table) == list(range(24))
    assert said_hours(spec, "night") is table


@pytest.mark.parametrize("lang,word,agree,refuse", [
    # ruling 20: a night word refuses 13 to 17 only
    ("en", "night", [0, 18, 21, 23], [13, 15, 17]),
    ("de", "nachts", [0, 18, 20, 23], [13, 15, 17]),
    ("de", "nacht", [0, 18, 20, 23], [13, 15, 17]),
    ("ru", "ночи", [0, 18, 23], [13, 15, 17]),
    ("ru", "ночью", [0, 18, 23], [13, 15, 17]),
    ("pt", "noite", [0, 18, 23], [13, 15, 17]),
    # ruling 20: a morning word refuses each hour from 13
    ("pt", "manhã", [0], [13, 15, 23]),
    ("en", "morning", [0], [13, 15, 23]),
    ("pt", "madrugada", [0], [13, 23]),
    # ruling 20: a word of the second half refuses midnight
    ("pt", "tarde", [13, 15, 18], [0, 19, 22]),
    ("en", "evening", [18, 21, 22, 23], [0]),
    ("de", "abends", [18, 23], [0]),
    ("ru", "вечера", [18, 23], [0]),
    ("ko", "오후", [13, 19], [0]),
    # words that only the part of the day names, or whose band goes past noon
    ("bg", "вечер", [13, 18, 23], [0]),
    ("bg", "сутрин", [0, 13], [14, 23]),
])
def test_a_24_hour_clock_beside_a_word(lang, word, agree, refuse):
    table = said_hours(spec_of(lang), word)
    night = word in ("night", "nachts", "nacht", "ночи", "ночью", "noite")
    assert {hour: table[hour] for hour in agree + refuse} == {
        **{hour: (hour, int(night and hour == 0)) for hour in agree},
        **dict.fromkeys(refuse)}


if __name__ == "__main__":
    outcomes = "agree", "open", "moved", "differ"
    print("lang | rows |", *outcomes, "| hours |", *outcomes)
    for lang in LANGS:
        found = [[cell[0] for cell in compare(row)]
                 for row in ROWS if row["lang"] == lang]
        # a row counts as its worst hour
        rows = Counter(max(cells, key=outcomes.index) for cells in found)
        hours = Counter(cell for cells in found for cell in cells)
        print(lang, *(part for count in (rows, hours) for part in (
            count.total(), " ".join(str(count[o]) for o in outcomes))), sep=" | ")
