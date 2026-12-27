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


@pytest.mark.parametrize("text, lang, expected", [
    # "every day except Sunday": the excepted day is no rule of its own
    ("täglich außer montags", "de", ("FREQ=DAILY", "außer montags")),
    ("täglich außer sonntags um 9 Uhr", "de", ("FREQ=DAILY;BYHOUR=9", "außer sonntags")),
    ("Der Zug verkehrt täglich außer sonntags.", "de", ("FREQ=DAILY", "Der Zug verkehrt außer sonntags")),
    ("Das Museum ist täglich geöffnet, außer montags", "de", ("FREQ=DAILY", "Das Museum ist geöffnet, außer montags")),
    ("päivittäin paitsi sunnuntaisin", "fi", ("FREQ=DAILY", "paitsi sunnuntaisin")),
    ("naponta, kivéve vasárnaponként", "hu", ("FREQ=DAILY", "kivéve vasárnaponként")),
    ("täglich außer an Wochenenden", "de", ("FREQ=DAILY", "außer an Wochenenden")),
    ("täglich außer mittwochs und samstags um 7", "de", ("FREQ=DAILY;BYHOUR=7", "außer mittwochs und samstags")),
    ("erinnere mich täglich außer sonntags um 8 Uhr an die Tabletten", "de",
     ("FREQ=DAILY;BYHOUR=8", "erinnere mich außer sonntags an die Tabletten")),
    ("naponta, kivéve hétvégenként", "hu", ("FREQ=DAILY", "kivéve hétvégenként")),
    ("ежедневно, кроме воскресенья", "ru", ("FREQ=DAILY", "кроме воскресенья")),
    ("щодня, крім неділі", "uk", ("FREQ=DAILY", "крім неділі")),
    ("щодня, крім щонеділі", "uk", ("FREQ=DAILY", "крім щонеділі")),
    # "also on Sundays" adds nothing to a daily rule
    ("täglich, auch sonntags", "de", ("FREQ=DAILY", "auch sonntags")),
    ("päivittäin, myös sunnuntaisin", "fi", ("FREQ=DAILY", "myös sunnuntaisin")),
    ("naponta, vasárnaponként is", "hu", ("FREQ=DAILY", "vasárnaponként is")),
    # a closed or negated group of days is no rule of its own
    ("täglich, an Wochenenden geschlossen", "de", ("FREQ=DAILY", "an Wochenenden geschlossen")),
    ("täglich an Wochenenden nicht", "de", ("FREQ=DAILY", "an Wochenenden nicht")),
    ("täglich werktags nicht", "de", ("FREQ=DAILY", "werktags nicht")),
    ("naponta, hétvégenként nem", "hu", ("FREQ=DAILY", "hétvégenként nem")),
    ("naponta, hétvégenként zárva", "hu", ("FREQ=DAILY", "hétvégenként zárva")),
    ("päivittäin, viikonloppuisin suljettu", "fi", ("FREQ=DAILY", "viikonloppuisin suljettu")),
    ("ежедневно, по выходным не работает", "ru", ("FREQ=DAILY", "по выходным не работает")),
    ("щодня, по вихідних зачинено", "uk", ("FREQ=DAILY", "по вихідних зачинено")),
    ("штодня, па выхадных не працуе", "be", ("FREQ=DAILY", "па выхадных не працуе")),
    # the second of two rules stays in the remainder
    ("täglich um 9 Uhr, sonntags um 10 Uhr", "de", ("FREQ=DAILY;BYHOUR=9", "sonntags um 10 Uhr")),
    ("täglich sonntags nicht", "de", ("FREQ=DAILY", "sonntags nicht")),
    ("täglich um 9 Uhr, werktags um 8 Uhr", "de", ("FREQ=DAILY;BYHOUR=9", "werktags um 8 Uhr")),
    ("täglich außer werktags", "de", ("FREQ=DAILY", "außer werktags")),
    ("täglich, außer werktags, um 9 Uhr", "de", ("FREQ=DAILY;BYHOUR=9", "außer werktags")),
    ("täglich, auch an Wochenenden", "de", ("FREQ=DAILY", "auch an Wochenenden")),
    ("täglich, montags geschlossen", "de", ("FREQ=DAILY", "montags geschlossen")),
    ("päivittäin kello 9, viikonloppuisin kello 10", "fi", ("FREQ=DAILY;BYHOUR=9", "viikonloppuisin kello 10")),
    ("щодня о 9 ранку, щонеділі о 10 ранку", "uk", ("FREQ=DAILY;BYHOUR=9", "щонеділі о 10 ранку")),
    ("ежемесячно по вторникам", "ru", ("FREQ=MONTHLY", "по вторникам")),
    ("havonta egyszer hétfőnként", "hu", ("FREQ=MONTHLY", "egyszer hétfőnként")),
    ("monatlich montags", "de", ("FREQ=MONTHLY", "montags")),
    ("jährlich montags", "de", ("FREQ=YEARLY", "montags")),
    ("kuukausittain maanantaisin", "fi", ("FREQ=MONTHLY", "maanantaisin")),
    ("zweiwöchentlich dienstags um 9 Uhr", "de", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;BYHOUR=9", "")),
    ("vierzehntäglich dienstags", "de", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    ("kéthetente keddenként", "hu", ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")),
    # the working days or the weekend right beside "daily" narrow it
    ("ежедневно, по выходным в 10", "ru", (WEEKEND + ";BYHOUR=10", "ежедневно")),
    ("щодня, по вихідних о 10", "uk", (WEEKEND + ";BYHOUR=10", "щодня")),
    ("päivittäin, viikonloppuisin kello 10", "fi", (WEEKEND + ";BYHOUR=10", "päivittäin")),
    ("täglich montags bis freitags um 9 Uhr", "de", (WORK + ";BYHOUR=9", "täglich")),
    ("täglich werktags um 9 Uhr", "de", (WORK + ";BYHOUR=9", "täglich")),
    ("ежедневно по будням", "ru", (WORK, "ежедневно")),
    ("ежедневно в 9 утра по будням", "ru", (WORK + ";BYHOUR=9", "ежедневно")),
    ("щоденно по буднях", "uk", (WORK, "щоденно")),
    ("ежедневно, по будням в 9", "ru", (WORK + ";BYHOUR=9", "ежедневно")),
    ("щодня, по буднях о 9", "uk", (WORK + ";BYHOUR=9", "щодня")),
    ("täglich, werktags um 9 Uhr", "de", (WORK + ";BYHOUR=9", "täglich")),
    ("päivittäin, arkisin kello 9", "fi", (WORK + ";BYHOUR=9", "päivittäin")),
])
def test_a_daily_or_monthly_word_beside_the_day(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang", [
    ("Geöffnet außer samstags und sonntags", "de"), ("nicht montags", "de"),
    ("kivéve vasárnaponként", "hu"), ("paitsi sunnuntaisin", "fi"),
    ("välja arvatud pühapäeviti", "et"),
    # a count per month or year is not every week
    ("einmal im Monat montags", "de"), ("zweimal im Jahr montags", "de"),
    ("einmal pro Monat dienstags um 9 Uhr", "de"), ("einmal in zwei Wochen dienstags", "de"),
    ("halbjährlich montags", "de"), ("negyedévente hétfőnként", "hu"),
    ("háromhetente keddenként", "hu"), ("puolivuosittain maanantaisin", "fi"),
    ("kerran kuussa maanantaisin", "fi"), ("kaksi kertaa vuodessa maanantaisin", "fi"),
    ("egy hónapban kétszer hétfőnként", "hu"),
    ("kord kuus esmaspäeviti", "et"), ("kaks korda aastas esmaspäeviti", "et"),
    ("раз в месяц по понедельникам", "ru"), ("два раза в год по понедельникам в 9 утра", "ru"),
    ("раз на місяць щопонеділка", "uk"), ("раз на місяць по понеділках", "uk"),
    ("двічі на рік по буднях", "uk"),
    ("раз у месяц па панядзелках", "be"), ("раз у год штопанядзелак", "be"),
    ("kahden viikon välein tiistaisin", "fi"), ("üle nädala teisipäeviti", "et"),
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


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2211")
@pytest.mark.parametrize("text, expected", [
    ("jeden Dienstag von 8 bis 12 Uhr und von 14 bis 18 Uhr",
     ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=8", "und von 14 bis 18 Uhr")),
    ("montags von 8 bis 12 Uhr und von 16 bis 18 Uhr",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=8", "und von 16 bis 18 Uhr")),
])
def test_a_second_time_window_ends_no_rule(text, expected):
    assert rule(text, "de") == expected


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2215")
@pytest.mark.parametrize("text, lang, expected", [
    ("ежедневно, по воскресеньям в 10", "ru", ("FREQ=DAILY", "по воскресеньям в 10")),
    ("jeden Tag, sonntags um 10 Uhr", "de", ("FREQ=DAILY", "sonntags um 10 Uhr")),
])
def test_a_weekday_with_its_own_clock_beside_a_daily_rule(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.xfail(strict=True, reason="https://github.com/TigreGotico/chronologia/issues/2216")
def test_a_number_joined_to_the_daily_word():
    assert rule("14-täglich dienstags", "de") == ("FREQ=WEEKLY;INTERVAL=2;BYDAY=TU", "")
