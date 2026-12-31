"""Real sentences with a clock beside a word for a part of the day.

``real_clocks.tsv`` has sentences that people wrote, one per row, with their
source and licence in its first lines:

- ``time``: the clock that the speaker names.  It comes from the hour and the word
  in the text, never from a reading of this library: the first half of the day
  beside a word for the morning, the second half beside the evening, and rulings
  36 and 40 beside the night;
- ``word``: the word for the part of the day, as the text has it;
- ``issue``: the issue of a sentence that reads wrong.  It is a strict xfail, so
  the change that repairs the reading empties the cell.

A test of the date is not here, because the text alone does not always settle it.
"""
import csv
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.dayparts import DAY_PARTS
from chronologia.extract.loader import load_lang_spec
from chronologia.extract.timespan import LOCALE_DIR

URL = "https://github.com/TigreGotico/chronologia/issues/"
NOON = datetime(2017, 6, 27, 13, 4)
with open(Path(__file__).with_name("real_clocks.tsv"), encoding="utf-8", newline="") as f:
    ROWS = list(csv.DictReader((line for line in f if not line.startswith("#")),
                               delimiter="\t", quoting=csv.QUOTE_NONE))


def wrong(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}{issue}")


@pytest.mark.parametrize("row", [
    pytest.param(row, id=f"{row['lang']}-{row['text']}",
                 marks=[wrong(row["issue"])] if row["issue"] else [])
    for row in ROWS])
def test_a_real_sentence_keeps_its_clock_and_uses_the_part_of_the_day(row):
    found = extract_timespan(row["text"], row["lang"], NOON)
    assert found
    assert f"{found.span.start.datetime():%H:%M}" == row["time"]
    word = row["word"].casefold()
    assert found.remainder.casefold().count(word) < row["text"].casefold().count(word)


def test_each_row_has_its_source():
    """Both licences ask for the author, and MASSIVE names one for all its rows."""
    assert all(bool(row["sentence"]) == bool(row["author"]) for row in ROWS)
    assert all(row["word"].casefold() in row["text"].casefold() for row in ROWS)


#: the languages that say the part of the day before the clock
BEFORE = {"bn", "ja", "ko", "zh"}
#: (language, word) -> the issue of a word that stays beside a clock in digits
LEFT = {
    ("cy", "yb"): 2145, ("cy", "yh"): 2145, ("fil", "hatinggabi"): 2145,
    ("fil", "tanghali"): 2145, ("kab", "azal"): 2145,
}
#: no speaker says it beside a clock: "early", and plurals
UNSAID = {("da", "tidlig"), ("nb", "tidlig"), ("pt", "madrugadas"), ("pt", "manhãs")}


def spoken_hour(spec, word):
    """An hour of the twelve-hour clock inside the part of the day of the word."""
    if word not in spec.dayparts:
        return 8 if spec.meridiems[word] == 0 else 9
    part = DAY_PARTS[spec.dayparts[word]]
    start, end = part.start.hour, part.end.hour or 24
    return ((start + end + 24 * (end <= start)) // 2) % 12 or 12


def words():
    for lang in sorted({path.parent.name for path in Path(LOCALE_DIR).glob("*/lang.json")}):
        spec = load_lang_spec(lang)
        for word in sorted({*spec.dayparts, *spec.meridiems}):
            if (lang, word) not in UNSAID:
                yield lang, word, spoken_hour(spec, word)


@pytest.mark.parametrize("lang,word,hour", [
    pytest.param(*row, id=f"{row[0]}-{row[1]}",
                 marks=[wrong(LEFT[row[:2]])] if row[:2] in LEFT else [])
    for row in words()])
def test_no_part_of_the_day_stays_beside_a_clock(lang, word, hour):
    text = f"{word} {hour}:00" if lang in BEFORE else f"{hour}:00 {word}"
    found = extract_timespan(text, lang, NOON)
    assert found.span.start.datetime().minute == 0
    assert not set(word.split()) & set(found.remainder.split())
