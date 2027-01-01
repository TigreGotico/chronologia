"""Which ``clause_*.voc`` files give words to the Slavic number layer.

It reads every ``.voc`` file of a locale but the ones that it names, and a word of that set
behind an ordinal keeps the ordinal a number: "в третью или пятую школу" must not be 03:00.
``READ`` records the files that it reads.  A file outside ``READ`` fails here until the
layer names it, or until its words are shown to belong behind an hour or a day."""
import pytest

from chronologia.extract.numlayer import _LOCALE_DIR, locale_words
from chronologia.extract.numlayer_slavic import _vocabulary

LANGS = ("be", "bg", "cs", "hr", "pl", "ru", "sk", "sl", "uk")
READ = {
    "clause_clock_follow", "clause_counted_meridiem", "clause_counted_meridiem_hour",
    "clause_day_number_tail", "clause_hour_ending", "clause_hour_ordinal_ending",
    "clause_lead_hour_ending", "clause_not_hour", "clause_not_lone_hour",
    "clause_place_lead", "clause_place_phrase", "clause_ring_once", "clause_unread_day",
    "clause_zone_word"}


@pytest.mark.parametrize("lang", LANGS)
def test_no_other_clause_file_gives_a_word(lang):
    others = {path.stem for path in (_LOCALE_DIR / lang).glob("clause_*.voc")} - READ
    elsewhere = locale_words(lang, "", without=tuple(f"{name}." for name in others))
    given = {name: sorted((locale_words(lang, f"{name}.") - elsewhere) & _vocabulary(lang))
             for name in sorted(others)}
    assert {name: words for name, words in given.items() if words} == {}
