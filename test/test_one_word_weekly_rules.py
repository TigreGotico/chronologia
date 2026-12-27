"""German, Hungarian, Finnish and Estonian weekly rules with no "every" word.

de "montags", hu "hétfőnként", fi "maanantaisin" and et "esmaspäeviti" are the
dictionary adverbs of "each Monday".  The weekday in the singular ("am Montag",
"hétfőn", "maanantaina", "esmaspäeval") is one day and names no rule.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence, extract_timespan

# a Tuesday
ANCHOR = datetime(2017, 6, 27, 13, 4)
DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
WORK = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
WEEKEND = "FREQ=WEEKLY;BYDAY=SA,SU"

WEEK = {
    "de": "montags dienstags mittwochs donnerstags freitags samstags sonntags",
    "hu": "hétfőnként keddenként szerdánként csütörtökönként péntekenként szombatonként vasárnaponként",
    "fi": "maanantaisin tiistaisin keskiviikkoisin torstaisin perjantaisin lauantaisin sunnuntaisin",
    "et": "esmaspäeviti teisipäeviti kolmapäeviti neljapäeviti reedeti laupäeviti pühapäeviti",
}
NINE = {"de": "um 9 Uhr", "hu": "9 órakor", "fi": "kello 9", "et": "kell 9"}


def rule(text, lang):
    found = extract_recurrence(text, lang, ANCHOR)
    return found and (found[0].to_string(), found[1])


@pytest.mark.parametrize("lang, word, day", [
    (lang, word, day) for lang, words in WEEK.items()
    for word, day in zip(words.split(), DAYS)])
def test_each_day_with_a_clock_on_either_side(lang, word, day):
    weekly = f"FREQ=WEEKLY;BYDAY={day}"
    assert rule(word, lang) == (weekly, "")
    assert rule(f"{word} {NINE[lang]}", lang) == (weekly + ";BYHOUR=9", "")
    assert rule(f"{NINE[lang]} {word}", lang) == (weekly + ";BYHOUR=9", "")


@pytest.mark.parametrize("text, lang, expected", [
    ("Der Müll wird montags abgeholt.", "de", ("FREQ=WEEKLY;BYDAY=MO", "Der Müll wird abgeholt")),
    ("Montags und donnerstags um 18 Uhr Training", "de", ("FREQ=WEEKLY;BYDAY=MO,TH;BYHOUR=18", "Training")),
    ("montags bis freitags um 9 Uhr", "de", (WORK + ";BYHOUR=9", "")),
    ("montags geschlossen", "de", ("FREQ=WEEKLY;BYDAY=MO", "geschlossen")),
    ("in den nächsten Wochen montags", "de", ("FREQ=WEEKLY;BYDAY=MO", "in den nächsten Wochen")),
    ("sonnabends", "de", ("FREQ=WEEKLY;BYDAY=SA", "")),
    ("Weck mich werktags um 6:30", "de", (WORK + ";BYHOUR=6;BYMINUTE=30", "Weck mich")),
    ("an Wochentagen", "de", (WORK, "")),
    ("an Wochenenden um 10 Uhr", "de", (WEEKEND + ";BYHOUR=10", "")),
    ("alle zwei Wochen dienstags", "de", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("wöchentlich um 9 Uhr montags", "de", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "")),
    ("jede Woche mittwochs um 9 Uhr", "de", ("FREQ=WEEKLY;BYDAY=WE;BYHOUR=9", "")),
    ("joka viikko maanantaisin", "fi", ("FREQ=WEEKLY;BYDAY=MO", "")),
    ("Hétfőnként takarítunk.", "hu", ("FREQ=WEEKLY;BYDAY=MO", "takarítunk")),
    ("keddenként és csütörtökönként 18 órakor", "hu", ("FREQ=WEEKLY;BYDAY=TU,TH;BYHOUR=18", "")),
    ("hétköznapokon reggel 7-kor", "hu", (WORK + ";BYHOUR=7", "")),
    ("minden hétvégén", "hu", (WEEKEND, "")),
    ("tiistaisin ja torstaisin kello 18", "fi", ("FREQ=WEEKLY;BYDAY=TU,TH;BYHOUR=18", "")),
    ("Herätä minut arkisin kello 6.30", "fi", (WORK + ";BYHOUR=6;BYMINUTE=30", "Herätä minut")),
    ("viikonloppuisin", "fi", (WEEKEND, "")),
    ("Trenn on esmaspäeviti.", "et", ("FREQ=WEEKLY;BYDAY=MO", "Trenn on")),
    ("teisipäeviti ja neljapäeviti kell 18", "et", ("FREQ=WEEKLY;BYDAY=TU,TH;BYHOUR=18", "")),
    ("neljapäevadel", "et", ("FREQ=WEEKLY;BYDAY=TH", "")),
    ("igal tööpäeval kell 7", "et", (WORK + ";BYHOUR=7", "")),
    ("nädalavahetustel kell 10", "et", (WEEKEND + ";BYHOUR=10", "")),
])
def test_a_rule_in_a_sentence(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang", [
    ("Montag", "de"), ("am Montag um 8 Uhr", "de"), ("am Wochenende", "de"),
    ("bis zum Ablauf des nächsten Werktags", "de"), ("innerhalb eines Werktags", "de"),
    ("im Laufe des Montags", "de"), ("am Abend des kommenden Dienstags", "de"),
    ("Ende nächsten Montags", "de"), ("der Montagskurs", "de"),
    ("a következő munkanapokon", "hu"),
    ("maanantain kokous", "fi"), ("maanantaihin asti", "fi"), ("esmaspäevani", "et"),
    ("hétfőn 8 órakor", "hu"), ("Ma hétköznap van.", "hu"), ("hétvégén", "hu"),
    ("maanantaina kello 8", "fi"), ("viikonloppuna", "fi"),
    ("esmaspäeval kell 8", "et"), ("nädalavahetusel", "et"),
])
def test_one_day_names_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.parametrize("text, lang", [
    ("am Montag um 8 Uhr", "de"), ("hétfőn 8 órakor", "hu"),
    ("maanantaina kello 8", "fi"), ("esmaspäeval kell 8", "et"),
])
def test_the_one_day_still_reads_as_a_date(text, lang):
    found = extract_timespan(text, lang, ANCHOR)
    assert (found.span.start, found.remainder) == (datetime(2017, 7, 3, 8), "")
