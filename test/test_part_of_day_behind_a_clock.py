"""A part of the day further on in the clause names the half of the day of the
clock before it: "see you at 8 in the cinema tonight" is 20:00.

Anchors are Monday 1 June 2026 at 07:00, 09:00, 14:00 and 22:00.  Tuesday is
the 2nd and Friday the 5th.  "tonight" is the evening of the 1st at each
anchor.  Issue: https://github.com/TigreGotico/chronologia/issues/2391
"""
import csv
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from chronologia import extract_timespan
from chronologia.extract.loader import LOCALE_DIR, load_lang_spec

HOURS = pytest.mark.parametrize("anchor", [7, 9, 14, 22])


def _read(lang, text, anchor):
    got = extract_timespan(text, lang, datetime(2026, 6, 1, anchor))
    return got and (got.span.start.datetime(), got.span.end.datetime(),
                    got.remainder)


def _minute(day, hour, minute=0):
    start = datetime(2026, 6, day, hour, minute)
    return start, start + timedelta(minutes=1)


# lang, text, day, hour, minute, remainder
TODAY = [
    ("en", "see you at 8 in the cinema tonight", 20, 0, "see you in the cinema"),
    ("en", "see you at 9 in the cinema tonight", 21, 0, "see you in the cinema"),
    ("en", "see you at 11 in the cinema tonight", 23, 0, "see you in the cinema"),
    ("en", "see you at 8:30 in the cinema tonight", 20, 30, "see you in the cinema"),
    ("en", "see you at 9 at his place this evening", 21, 0, "see you at his place"),
    ("en", "dinner at 8 with anna tonight", 20, 0, "dinner with anna"),
    ("en", "meet me at 4 in the park this afternoon", 16, 0, "meet me in the park"),
    ("en", "meet me at 9 in the park this morning", 9, 0, "meet me in the park"),
    ("en", "let's move the team huddle to five o'clock this afternoon so everyone can make it",
     17, 0, "let's move the team huddle to so everyone can make it"),
    ("en", "eight o'clock this evening", 20, 0, ""),
    ("en", "at 8 at the park hotel in york tonight", 20, 0, "at the park hotel in york"),
    ("de", "wir sehen uns um 8 im kino heute abend", 20, 0, "wir sehen uns im kino"),
    ("de", "wir sehen uns um 9 uhr im kino heute abend", 21, 0, "wir sehen uns im kino"),
    ("de", "treffen um 4 im park heute nachmittag", 16, 0, "treffen im park"),
    ("de", "wir essen um 9 bei der arbeit heute abend", 21, 0, "wir essen bei der arbeit"),
    ("fr", "on mange à 9 heures dans un restaurant ce soir", 21, 0,
     "on mange dans un restaurant"),
    ("sv", "vi äter klockan 9 på en restaurang ikväll", 21, 0, "vi äter på en restaurang"),
    ("nl", "we eten om 9 uur met zijn broer vanavond", 21, 0, "we eten met zijn broer"),
    ("it", "ceniamo alle 9 da un amico stasera", 21, 0, "ceniamo da un amico"),
    ("tr", "toplantı saat 9'da bu akşam", 21, 0, "toplantı"),
    ("hu", "találkozunk 9 órakor ma este", 21, 0, "találkozunk"),
    ("tr", "saat 9'da bu akşam buluşalım", 21, 0, "buluşalım"),
    ("tr", "saat 9'da bu akşam, sonra gideriz", 21, 0, "sonra gideriz"),
    ("hu", "9 órakor ma este találkozunk", 21, 0, "találkozunk"),
    ("fr", "on se voit à 8 heures au cinéma ce soir", 20, 0, "on se voit au cinéma"),
    ("es", "nos vemos a las 8 en el cine esta noche", 20, 0, "nos vemos en el cine"),
    ("es", "quedamos a las tres de esta tarde", 15, 0, "quedamos"),
    ("it", "cena alle 8 con anna stasera", 20, 0, "cena con anna"),
    ("nl", "we zien elkaar om 8 uur in de bioscoop vanavond", 20, 0, "we zien elkaar in de bioscoop"),
    ("sv", "vi ses klockan 8 på bion ikväll", 20, 0, "vi ses på bion"),
    ("pl", "widzimy się o 8 w kinie dziś wieczorem", 20, 0, "widzimy się w kinie"),
    ("ru", "встречаемся в 8 в кино сегодня вечером", 20, 0, "встречаемся в кино"),
    ("uk", "зустрічаємося о 8 в кіно сьогодні ввечері", 20, 0, "зустрічаємося в кіно"),
    ("cs", "sejdeme se v 9 v kině dnes večer", 21, 0, "sejdeme se v kině"),
    ("sk", "stretneme sa o 8 v kine dnes večer", 20, 0, "stretneme sa v kine"),
    ("bg", "ще се видим в седем часа тази вечер пред театъра", 19, 0, "ще се видим пред театъра"),
    ("ca", "ens veiem a les 8 al cinema aquesta nit", 20, 0, "ens veiem al cinema"),
    ("gl", "vémonos ás 8 no cine esta noite", 20, 0, "vémonos no cine"),
]


@HOURS
@pytest.mark.parametrize("lang,text,hour,minute,rest", TODAY)
def test_a_part_of_today_behind_the_clock(lang, text, hour, minute, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(1, hour, minute), rest)


@HOURS
@pytest.mark.parametrize("lang,text,hour,minute,rest", [
    ("en", "book a table at 8 for two people tonight", 20, 0, "book a table for two people"),
    ("de", "reservier einen tisch um 8 für zwei personen heute abend", 20, 0,
     "reservier einen tisch für zwei personen"),
    ("pt", "lembra-me às 9 de ligar à mãe esta noite", 21, 0, "lembra-me de ligar à mãe"),
    ("nl", "herinner me om 9 uur om mama te bellen vanavond", 21, 0, "herinner me om mama te bellen"),
    ("eu", "8etan zineman gaur gauean", 20, 0, "zineman"),
    ("fr", "réserve une table à 8 heures pour deux personnes ce soir", 20, 0,
     "réserve une table pour deux personnes"),
    *(pytest.param(*row, marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2414")) for row in [
    ("de", "erinnere mich um 11 an die wäsche heute abend", 23, 0, "erinnere mich an die wäsche"),
    ("fr", "rappelle-moi à 9 heures d'appeler maman ce soir", 21, 0, "rappelle-moi d'appeler maman"),
    ("es", "recuérdame a las 9 llamar a mamá esta noche", 21, 0, "recuérdame llamar a mamá"),
    ("nl", "reserveer een tafel om 8 uur voor twee vanavond", 20, 0, "reserveer een tafel voor twee"),
    ("hu", "találkozunk 8-kor a moziban ma este", 20, 0, "találkozunk a moziban"),
    ("tr", "saat 8'de sinemada görüşürüz bu akşam", 20, 0, "sinemada görüşürüz"),
    ("it", "ricordami alle 9 di prendere le pillole stasera", 21, 0,
     "ricordami di prendere le pillole"),
    ("en", "set a reminder at 8 to call mum tonight", 20, 0,
     "set a reminder to call mum"),
    ("en", "book a taxi at 10 to the airport tonight", 22, 0,
     "book a taxi to the airport"),
    ("nb", "vi ses klokka 8 på kinoen i kveld", 20, 0, "vi ses på kinoen"),
])])
def test_an_evening_behind_an_unlisted_word(lang, text, hour, minute, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(1, hour, minute), rest)


@HOURS
@pytest.mark.parametrize("lang,text,rest", [
    ("fi", "nähdään kello 8 elokuvissa illalla", "nähdään elokuvissa"),
    ("et", "kohtume kell 8 kinos õhtul", "kohtume kinos"),
])
def test_an_evening_with_no_word_for_today_is_the_next_one(lang, text, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(1 if anchor < 20 else 2, 20), rest)


def _table(name):
    with open(Path(__file__).with_name(name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader((line for line in f if not line.startswith("#")),
                                   delimiter="\t", quoting=csv.QUOTE_NONE))


PLACES = _table("place_leads.tsv")


@pytest.mark.parametrize("row", [
    pytest.param(row, id=f"{row['lang']}-{row['word']}") for row in PLACES])
def test_a_phrase_of_place_or_company_stands_between(row):
    start = datetime(2026, 6, 1, int(row["hour"]))
    assert _read(row["lang"], row["text"], 14)[:2] == (
        start, start + timedelta(minutes=1))


@pytest.mark.parametrize("lang", sorted(
    path.parent.name for path in Path(LOCALE_DIR).glob("*/clause_place_lead.voc")))
def test_each_word_of_place_has_a_sentence(lang):
    spec = load_lang_spec(lang)
    assert spec.place_leads | spec.place_phrases == {
        row["word"] for row in PLACES if row["lang"] == lang}


def _wrong(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=issue)


@pytest.mark.parametrize("row", [
    pytest.param(row, id=f"{row['lang']}-{row['text']}",
                 marks=_wrong(row["issue"]) if row["issue"] else ())
    for row in _table("clock_apart_from_part_of_day.tsv")])
def test_the_clock_keeps_its_hour(row):
    hour, minute = map(int, row["time"].split(":"))
    for anchor in (7, 9, 14, 22):
        start = _read(row["lang"], row["text"], anchor)[0]
        assert (start.hour, start.minute) == (hour, minute)
        if row["day"] == "next":
            assert start.day == (1 if (hour, minute) >= (anchor, 0) else 2)
        elif row["day"] != "-":
            assert start.day == int(row["day"])


@pytest.mark.parametrize("lang,text,day,hours", [
    ("en", "at 9 London time in the pub tonight", 1, 1),
    ("en", "see you at 9 New York time in the pub on friday evening", 5, -4),
    ("bg", "в 9 лондонско време тази вечер", 1, 1),
    ("bg", "в 9 часа лондонско време тази вечер", 1, 1),
])
def test_the_clock_keeps_the_zone_of_its_city(lang, text, day, hours):
    start = extract_timespan(text, lang, datetime(2026, 6, 1, 14)).span.start
    assert start.replace(tzinfo=None) == datetime(2026, 6, day, 21)
    assert start.utcoffset() == timedelta(hours=hours)


def test_a_word_of_place_can_end_a_part_of_the_text():
    # the range reader hands "night until 9:00 on" over without its day
    got = extract_timespan("from 2 at night until 9:00 on christmas", "en",
                           datetime(2026, 6, 1, 14))
    assert got.span.start_datetime == datetime(2026, 12, 25, 2)


@HOURS
@pytest.mark.parametrize("lang,text,day,hour,rest", [
    ("en", "see you at 8 in the cinema tomorrow night", 2, 20, "see you in the cinema"),
    ("en", "see you at 11 in the cinema tomorrow night", 2, 23, "see you in the cinema"),
    ("en", "at 8 tomorrow night", 2, 20, ""),
    ("en", "at 10 on friday evening", 5, 22, ""),
    ("en", "we meet at 9 in the pub on friday evening", 5, 21, "we meet in the pub"),
    ("en", "we meet at 8 in the pub friday night", 5, 20, "we meet in the pub"),
    ("de", "wir sehen uns um 8 im kino morgen abend", 2, 20, "wir sehen uns im kino"),
    ("fr", "on se voit à 8 heures au cinéma demain soir", 2, 20, "on se voit au cinéma"),
    ("es", "nos vemos a las 8 en el cine mañana por la noche", 2, 20, "nos vemos en el cine"),
    ("en", "see you at 3 in the club tonight", 2, 3, "see you in the club"),
    ("en", "see you at 12 in the club tonight", 2, 0, "see you in the club"),
])
def test_a_part_of_another_day_behind_the_clock(lang, text, day, hour, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(day, hour), rest)


@pytest.mark.parametrize("anchor,day", [(7, 1), (9, 1), (14, 1), (22, 2)])
@pytest.mark.parametrize("lang,text,rest", [
    ("en", "see you at 8 in the cinema in the evening", "see you in the cinema"),
    ("en", "every day at 8 in the park in the evening", "every day in the park"),
    ("hr", "vidimo se u 8 u kinu navečer", "vidimo se u kinu"),
])
def test_a_plain_evening_is_the_next_one(lang, text, rest, anchor, day):
    assert _read(lang, text, anchor) == (*_minute(day, 20), rest)


@HOURS
@pytest.mark.parametrize("lang,text,hour,rest", [
    ("en", "remind me at 8 to call mum tonight", 20, "remind me to call mum"),
    ("en", "remind me at 9 to take the bins out tonight", 21,
     "remind me to take the bins out"),
    ("en", "remind me at 11 to lock the door this evening", 23, "remind me to lock the door"),
])
def test_the_word_before_a_verb_is_no_range(lang, text, hour, rest, anchor):
    assert _read(lang, text, anchor) == (*_minute(1, hour), rest)


# a collective numeral counts people: "a table for two in the evening"
@pytest.mark.parametrize("lang,text,end,rest", [
    ("hr", "stol za dvoje navečer", 21, "stol za dvoje"),
    ("sr", "сто за двоје увече", 21, "сто за двоје"),
    ("bg", "маса за двама тази вечер", 22, "маса за двама"),
])
def test_a_number_of_people_is_no_hour(lang, text, end, rest):
    assert _read(lang, text, 9) == (
        datetime(2026, 6, 1, 18), datetime(2026, 6, 1, end), rest)


@HOURS
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2483")
@pytest.mark.parametrize("text,hour", [
    ("напомни ми в 8 да се обадя на мама тази вечер", 20),
    ("напомнете ни в 9 да изключим фурната тази вечер", 21),
])
def test_a_request_in_bulgarian(text, hour, anchor):
    assert _read("bg", text, anchor)[:2] == _minute(1, hour)


@HOURS
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2484")
@pytest.mark.parametrize("text", [
    "remind me at 8 to take the pill without tonight",
    "remind me at 8 to take the pill besides tonight",
    "remind me at 8 to skip tonight",
])
def test_an_excluded_evening_with_no_word_of_the_lists(text, anchor):
    assert _read("en", text, anchor)[0] == datetime(2026, 6, 1 if anchor < 8 else 2, 8)


@HOURS
def test_an_excluded_evening(anchor):
    assert _read("en", "remind me at 8 to take the pill unless it is tonight", anchor)[0] == (
        datetime(2026, 6, 1 if anchor < 8 else 2, 8))


def test_a_request_names_no_morning_that_is_over():
    assert _read("en", "remind me at 9 to email the notes from this morning", 14)[:2] == (
        *_minute(2, 9),)


@HOURS
@pytest.mark.parametrize("lang,text,hour", [
    ("bg", "напомни ми в 8 за концерта тази вечер", 8),
    ("bg", "напомни ми в 8 да купя вино за тази вечер", 8),
    ("bg", "напомни ми в 8 да изляза преди тази вечер", 8),
    ("bg", "напомни ми в 8 да взема лекарството освен тази вечер", 8),
    ("bg", "напомни ми в 8 да изпратя писмото вместо тази вечер", 8),
    ("bg", "напомни ми в 8 да говоря с ана относно тази вечер", 8),
    ("bg", "напомни ми в 8 да се обадя без тази вечер", 8),
    ("bg", "напомни ми в 8 да взема лекарството но не тази вечер", 8),
    ("bg", "напомни ми в 8 да взема лекарството не тази вечер", 8),
    ("bg", "напомни ми в 8 да говоря с ана по повод тази вечер", 8),
    ("bg", "напомни ми в 8 да се обадя заради тази вечер", 8),
    ("bg", "напомни ми в 8 да се обадя с изключение на тази вечер", 8),
    pytest.param("hr", "podsjeti me u 8 da kupim vino za navečer", 8, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason="https://github.com/TigreGotico/chronologia/issues/2670")),
])
def test_the_evening_of_a_thing_in_another_language(lang, text, hour, anchor):
    start = datetime(2026, 6, 1 if hour >= anchor else 2, hour)
    assert _read(lang, text, anchor)[0] == start


@HOURS
@pytest.mark.parametrize("text,hour", [
    ("remind me at 8 to buy wine for tonight", 8),
    ("remind me at 9 to buy tickets for the game tonight", 9),
    ("remind me at 10 to book the hotel for friday night", 10),
    ("remind me at 10 to call the restaurant about tomorrow evening", 10),
    ("remind me at 9 to iron my shirt for friday", 9),
    ("remind me at 8 to email anna regarding tonight", 8),
    ("remind me at 8 to email anna concerning tonight", 8),
    ("remind me at 8 to do it no later than tonight", 8),
    ("remind me at 8 to take the pill except tonight", 8),
    ("remind me at 8 to take the pill excluding tonight", 8),
    ("remind me at 8 to take the pill but not tonight", 8),
    ("remind me at 8 to take the pill any day other than tonight", 8),
    ("remind me at 8 to take the pill instead of tonight", 8),
    ("remind me at 8 to take the pill with the exception of tonight", 8),
    ("remind me at 8 to take the pill apart from tonight", 8),
    ("wake me at 8 to pack for the trip tonight", 8),
    ("wake me at 7 to get ready for the party tonight", 7),
])
def test_the_evening_of_a_thing_in_a_request(text, hour, anchor):
    start = datetime(2026, 6, 1 if hour >= anchor else 2, hour)
    assert _read("en", text, anchor)[0] == start


def _bare_clock(hour, anchor):
    """Ruling 17: the next of the two readings of a clock with no day."""
    return datetime(2026, 6, 1) + timedelta(
        hours=next(h for h in (hour, hour + 12, hour + 24) if h >= anchor))


# the evening belongs to the thing, so the clock of the reminder is a bare one
@HOURS
@pytest.mark.parametrize("text,hour", [
    ("remind me at 9 to call anna before the party tonight", 9),
    ("remind me at 8 to wait until late this evening", 8),
    ("remind me at 8 to take the pill unless i am out tonight", 8),
])
def test_the_evening_of_a_thing_leaves_a_bare_clock(text, hour, anchor):
    assert _read("en", text, anchor)[0] == _bare_clock(hour, anchor)


# read as the clock of the evening: right only where that is the next reading
@pytest.mark.parametrize("text,hour,anchor", [
    pytest.param(text, hour, anchor, marks=(
        () if _bare_clock(hour, anchor) == datetime(2026, 6, 1, hour + 12)
        else _wrong("https://github.com/TigreGotico/chronologia/issues/2678")))
    for text, hour in [
        ("remind me at 10 to cancel the dinner tonight", 10),
        ("remind me at 9 to buy tickets to the game tonight", 9),
        ("remind me at 8 to email everyone we meet tonight", 8),
        ("remind me at 8 to iron the dress i wear tonight", 8)]
    for anchor in (7, 9, 14, 22)])
def test_the_evening_of_a_thing_without_a_mark(text, hour, anchor):
    assert _read("en", text, anchor)[0] == _bare_clock(hour, anchor)


# a second time in the sentence, a word before the end or no hour: the range of
# the plain "to" stays
@pytest.mark.parametrize("text,start,end", [
    ("remind me at 9 to about 5 pm", "06-01 09:00", "06-01 17:01"),
    ("remind me tomorrow to end of day friday", "06-02 00:00", "06-06 00:00"),
    ("remind me monday to friday", "06-01 00:00", "06-06 00:00"),
    ("remind me at 8 to 9 to call mum", "06-01 08:00", "06-01 09:01"),
])
def test_another_time_behind_a_request_keeps_the_range(text, start, end):
    assert [f"{t:%m-%d %H:%M}" for t in _read("en", text, 7)[:2]] == [start, end]


# Monday is 1 June.  A range of days ends with its last day, one of clocks with
# its last minute.
@pytest.mark.parametrize("start,end,texts", [
    ("06-01 00:00", "06-06 00:00", [
        "monday to friday", "monday to and including friday",
        "from monday to the following friday", "monday to the following friday",
        "monday to this friday", "monday to eod friday",
        "monday to close of business friday", "monday to end of day friday",
        "monday to cob friday", "monday to friday inclusive",
        "monday through to friday", "monday all the way to friday",
        "monday to possibly friday", "holiday monday to our return on friday",
        "i am away monday to close of business friday",
        "closed monday to eod friday", "from monday to eod friday",
        "monday until the following friday", "monday through the following friday"]),
    ("06-01 00:00", "06-11 00:00", [
        "june 1 to june 10", "june 1 to say june 10", "june 1 to maybe june 10",
        "june 1 to not later than june 10", "june 1 to and including june 10",
        "june 1 to probably june 10", "june 1 to our wedding on june 10",
        "june 1 to my birthday on june 10",
        "valid june 1 to expire june 10", "sale runs june 1 to closing time june 10",
        "from june 1 to our wedding on june 10"]),
    ("06-01 00:00", "06-08 00:00", ["june 1 to sunday june 7"]),
    ("06-01 00:00", "06-25 00:00", ["june 1 to st john's day june 24"]),
    ("06-01 00:00", "08-01 00:00", [
        "june 1 to the end of july", "june 1 to end of july"]),
    ("06-01 00:00", "07-06 00:00", ["june 1 to my mum's birthday july 5"]),
    ("06-02 00:00", "06-06 00:00", [
        "i am off tomorrow to end of day friday", "i am off tomorrow to eod friday"]),
    ("06-05 00:00", "07-06 00:00", [
        "june 5 to our anniversary july 5", "june 5 to school holidays july 5"]),
    ("06-05 00:00", "11-04 00:00", ["june 5 to election day november 3"]),
    ("06-01 09:00", "06-01 17:01", [
        "9 to about 5 pm", "9 to roughly 5 pm", "9 to say 5 pm", "9 to almost 5 pm",
        "9 to exactly 5 pm", "9 to after 5 pm", "9 to just after 5 pm",
        "9 to past 5 pm", "9 to no later than 5 pm", "9 to sometime around 5 pm",
        "9 to as late as 5 pm", "9 to a maximum of 5 pm", "9 am to almost 5 pm",
        "9 am to well past 5 pm", "from 9 to exactly 5 pm"]),
])
def test_a_word_behind_to_keeps_the_range(start, end, texts):
    for text in texts:
        assert [f"{t:%m-%d %H:%M}" for t in _read("en", text, 7)[:2]] == [start, end], text


# the part of the day belongs to another clause, to a noun or to another hour
@pytest.mark.parametrize("lang,text,anchor,day,hour", [
    ("en", "wake me at 8 and we leave tonight", 14, 2, 8),
    ("en", "at 8 i call you, tonight i cook", 14, 2, 8),
    ("en", "i get up at 7 because i work tonight", 14, 2, 7),
    ("en", "he said at 9 that he leaves tonight", 7, 1, 9),
    ("en", "see you at 8 am in the cinema tonight", 14, 2, 8),
    ("en", "maria fixed the faucet at 9 am, so the morning coffee tasted sweeter", 14, 2, 9),
    ("en", "at 15:30 we talk about the party tonight", 9, 1, 15),
    ("en", "remind me at 9, i cook tonight", 7, 1, 9),
    ("en", "call me at 7 tomorrow tonight i'm busy", 9, 2, 7),
    ("fr", "réunion à 9 heures, pense aux maquettes avant de partir ce soir", 7, 1, 9),
    ("fr", "le facteur repasse à quinze heures pour le colis ce matin", 9, 1, 15),
])
def test_a_part_of_the_day_of_something_else(lang, text, anchor, day, hour):
    start = _read(lang, text, anchor)[0]
    assert (start.day, start.hour) == (day, hour)
