"""A spoken hour, a spoken minute and a day period read as one clock time.

Expected times are by hand: the day period picks the half of the day of the
spoken hour (afternoon and evening words add twelve hours to 1 to 11).
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2026, 6, 1)  # a Monday, 00:00

READS = {
    "en": [
        ("three twenty in the afternoon", (15, 20)),
        ("at three twenty in the afternoon", (15, 20)),
        ("ten thirty in the morning", (10, 30)),
        ("seven forty-five in the evening", (19, 45)),
        ("six fifty in the morning", (6, 50)),
        ("nine twenty-five in the morning", (9, 25)),
        ("four ten in the afternoon", (16, 10)),
        ("two thirty-five in the afternoon", (14, 35)),
        ("eight twelve in the evening", (20, 12)),
        ("at nine forty in the evening", (21, 40)),
        ("nineteen twenty in the evening", (19, 20)),
        ("tomorrow three twenty in the afternoon", (15, 20)),
        ("three twenty pm", (15, 20)),
    ],
    "da": [
        ("tre tyve om eftermiddagen", (15, 20)),
        ("klokken tre tyve om eftermiddagen", (15, 20)),
        ("ti tredive om formiddagen", (10, 30)),
        ("syv femogfyrre om aftenen", (19, 45)),
        ("seks halvtreds om morgenen", (6, 50)),
        ("ni femogtyve om formiddagen", (9, 25)),
        ("fire ti om eftermiddagen", (16, 10)),
        ("to femogtredive om eftermiddagen", (14, 35)),
        ("otte tolv om aftenen", (20, 12)),
        ("klokken ni fyrre om aftenen", (21, 40)),
        ("fem tyve om morgenen", (5, 20)),
        ("i morgen tre tyve om eftermiddagen", (15, 20)),
    ],
    "es": [
        ("las tres veinte de la tarde", (15, 20)),
        ("a las tres veinte de la tarde", (15, 20)),
        ("las diez treinta de la mañana", (10, 30)),
        ("las siete cuarenta y cinco de la tarde", (19, 45)),
        ("las seis cincuenta de la mañana", (6, 50)),
        ("las nueve veinticinco de la mañana", (9, 25)),
        ("las cuatro diez de la tarde", (16, 10)),
        ("las dos treinta y cinco de la tarde", (14, 35)),
        ("las ocho doce de la noche", (20, 12)),
        ("a las nueve cuarenta de la noche", (21, 40)),
        ("las cinco veinte de la mañana", (5, 20)),
        ("a las once veinte de la noche", (23, 20)),
        ("a las ocho veinte de la mañana", (8, 20)),
    ],
    "nl": [
        ("om drie uur dertig 's nachts", (3, 30)),
        ("drie uur twintig 's middags", (15, 20)),
        ("om tien uur dertig 's ochtends", (10, 30)),
        ("zeven uur vijfenveertig 's avonds", (19, 45)),
        ("zes uur vijftig 's ochtends", (6, 50)),
        ("negen uur vijfentwintig 's ochtends", (9, 25)),
        ("vier uur tien 's middags", (16, 10)),
        ("twee uur vijfendertig 's middags", (14, 35)),
        ("acht uur twaalf 's avonds", (20, 12)),
        ("om negen uur veertig 's avonds", (21, 40)),
        ("om zeven uur vijf 's ochtends", (7, 5)),
        ("om tien uur dertig 's avonds", (22, 30)),
    ],
    "ca": [
        ("a les sis i deu de la tarda", (18, 10)),
        ("les tres i vint de la tarda", (15, 20)),
        ("a les deu i trenta del matí", (10, 30)),
        ("les set i quaranta-cinc del vespre", (19, 45)),
        ("les sis i cinquanta del matí", (6, 50)),
        ("les nou i vint-i-cinc del matí", (9, 25)),
        ("les quatre i deu de la tarda", (16, 10)),
        ("a les cinc i vint de la tarda", (17, 20)),
        ("les vuit i dotze del vespre", (20, 12)),
        ("les dues i trenta-cinc de la tarda", (14, 35)),
        ("a les nou i quaranta del vespre", (21, 40)),
        ("a les dues hores i cinquanta de la tarda", (14, 50)),
    ],
}


@pytest.mark.parametrize("lang,text,hm", [
    pytest.param(lang, t, hm, id=f"{lang}-{t}")
    for lang, rows in READS.items() for t, hm in rows])
def test_hour_minute_period_reads(lang, text, hm):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None
    start = r.span.start_datetime
    assert (start.hour, start.minute) == hm


# Rulings of the CK0 lane: no reading.
@pytest.mark.parametrize("lang,text", [
    ("en", "call me three twenty in the afternoon"),
    ("en", "three to twenty in the afternoon"),
    ("en", "nineteen twenty in the morning"),
    ("en", "room three twenty in the afternoon is free"),
    ("en", "he scored three, twenty pm"),
])
def test_ruled_no_reading(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


# A number pair that is not a clock. The second column is the false clock;
# the sentence must not read it in either half of the day.
NOT_CLOCKS = [
    ("en", "he paid with three twenty-dollar bills in the morning", (3, 20)),
    ("en", "read page three twenty in the evening edition", (3, 20)),
    ("en", "he scored three, twenty in the afternoon game", (3, 20)),
    ("en", "we sold three twenty-packs in the afternoon", (3, 20)),
    ("en", "chapter three twenty minutes in the evening", (3, 20)),
    ("en", "three twenty-somethings arrived in the morning", (3, 20)),
    ("en", "room three twenty in the afternoon is free", (3, 20)),
    ("en", "flight three twenty in the evening was late", (3, 20)),
    ("en", "route three fifteen in the morning was closed", (3, 15)),
    ("en", "she turned three, twenty friends came in the afternoon", (3, 20)),
    ("en", "bus number nine forty-five in the morning", (9, 45)),
    ("en", "three twenty kilo bags in the morning", (3, 20)),
    ("en", "the score was two, ten in the afternoon session", (2, 10)),
    ("es", "compré tres veinte euros de la tarde anterior", (3, 20)),
    ("es", "el autobús tres veinte de la mañana iba lleno", (3, 20)),
    ("es", "tengo tres veinte años de la tarde", (3, 20)),
    ("es", "vinieron tres, veinte se fueron por la tarde", (3, 20)),
    ("es", "la habitación tres veinte de la tarde está libre", (3, 20)),
    ("es", "el vuelo dos quince de la mañana se retrasó", (2, 15)),
    ("es", "el capítulo tres veinte de la noche", (3, 20)),
    ("es", "tres veinte personas por la tarde", (3, 20)),
    ("da", "bus tre tyve om eftermiddagen var forsinket", (3, 20)),
    ("da", "værelse tre tyve om aftenen er ledigt", (3, 20)),
    ("da", "tre, tyve kom om eftermiddagen", (3, 20)),
    ("da", "side tre tyve om morgenen", (3, 20)),
    ("da", "vi købte tre tyve kroners frimærker om morgenen", (3, 20)),
    ("da", "rute ni femten om formiddagen", (9, 15)),
    ("nl", "kamer drie twintig 's middags is vrij", (3, 20)),
    ("nl", "bus drie twintig 's ochtends was vol", (3, 20)),
    ("nl", "drie, twintig kwamen 's avonds", (3, 20)),
    ("nl", "pagina drie twintig 's avonds", (3, 20)),
    ("nl", "lijn negen vijftien 's ochtends reed niet", (9, 15)),
    ("nl", "drie twintig euro 's middags", (3, 20)),
    ("de", "Zimmer drei zwanzig nachmittags ist frei", (3, 20)),
    ("de", "Bus drei zwanzig morgens war voll", (3, 20)),
    ("de", "drei, zwanzig kamen abends", (3, 20)),
    ("de", "Seite drei zwanzig abends", (3, 20)),
    ("de", "Linie neun fünfzehn morgens fiel aus", (9, 15)),
    ("de", "drei zwanzig Euro nachmittags", (3, 20)),
]


@pytest.mark.parametrize("lang,text,hm", [
    pytest.param(lang, t, hm, id=f"{lang}-{t}") for lang, t, hm in NOT_CLOCKS])
def test_number_pair_is_no_clock(lang, text, hm):
    r = extract_timespan(text, lang, ANCHOR)
    if r is None:
        return
    start = r.span.start_datetime
    assert (start.hour % 12, start.minute) != (hm[0] % 12, hm[1])


# Readings that stay. None means no reading. "at three, twenty people came"
# reads only "at three": the comma ends the clock.
KEEPS = [
    ("en", "at three, twenty people came", (6, 1, 3, 0)),
    ("en", "three to twenty in the afternoon", None),
    ("en", "from three to five in the afternoon", (6, 1, 15, 0)),
    ("en", "three thirty", None),
    ("en", "at three thirty", (6, 1, 3, 30)),
    ("en", "three hours twenty minutes", None),
    ("en", "for three twenty-minute sessions", None),
    ("en", "quarter to four in the afternoon", (6, 1, 15, 45)),
    ("en", "half past eight in the morning", (6, 1, 8, 30)),
    ("en", "3:20 in the afternoon", (6, 1, 15, 20)),
    ("en", "three pm", (6, 1, 15, 0)),
    ("en", "at three in the afternoon", (6, 1, 15, 0)),
    ("en", "twenty past three in the afternoon", (6, 1, 15, 20)),
    ("en", "from three thirty to five in the afternoon", (6, 1, 15, 30)),
    ("en", "twenty to five in the afternoon", (6, 1, 16, 40)),
    ("en", "meet me at eight tomorrow morning", (6, 2, 8, 0)),
    ("en", "in the afternoon at three twenty", (6, 1, 15, 20)),
    # the year 1920
    ("en", "1920 in the evening", (1, 1, 0, 0)),
    ("en", "three twenty", None),
    ("en", "between two and four in the afternoon", (6, 1, 14, 0)),
    # one number, no pair: "eleven in the evening" stays a clock
    ("en", "gate eleven in the evening is closed", (6, 1, 23, 0)),
    ("es", "las tres y veinte de la tarde", (6, 1, 15, 20)),
    ("es", "de tres a cinco de la tarde", (6, 1, 15, 0)),
    ("es", "a las tres de la tarde", (6, 1, 15, 0)),
    ("es", "las cinco menos veinte de la tarde", (6, 1, 16, 40)),
    ("es", "durante tres horas veinte minutos", None),
    ("es", "las tres y media de la madrugada", (6, 1, 3, 30)),
    ("da", "kvart over tre om eftermiddagen", (6, 1, 15, 15)),
    ("da", "fra tre til fem om eftermiddagen", (6, 1, 15, 0)),
    ("da", "halv ni om morgenen", (6, 1, 8, 30)),
    ("da", "klokken tre om eftermiddagen", (6, 1, 15, 0)),
    ("da", "tre timer og tyve minutter", None),
    ("nl", "om drie uur 's middags", (6, 1, 15, 0)),
    ("nl", "van drie tot vijf 's middags", None),
    ("nl", "tien voor half vier 's middags", (6, 1, 15, 20)),
    ("nl", "kwart over drie 's middags", (6, 1, 15, 15)),
    ("nl", "drie uur en twintig minuten", None),
    ("de", "um drei Uhr zwanzig nachmittags", (6, 1, 15, 20)),
    ("de", "von drei bis fünf Uhr nachmittags", (6, 1, 15, 0)),
    ("de", "Viertel nach drei nachmittags", (6, 1, 15, 15)),
    ("de", "drei Stunden zwanzig Minuten", None),
    # a minute with its unit after a comma still reads
    ("de", "um 15 Uhr, 20 Minuten", (6, 1, 15, 20)),
    ("de", "um 3 Uhr, 20 Minuten", (6, 1, 3, 20)),
    ("de", "3 Uhr, 20 Minuten", (6, 1, 3, 20)),
    ("de", "es ist 3 Uhr, 20 Minuten", (6, 1, 3, 20)),
    ("de", "drei Uhr, zwanzig Minuten", (6, 1, 3, 20)),
    ("fr", "à 3 heures, 20 minutes", (6, 1, 3, 20)),
    ("fr", "à trois heures, vingt minutes", (6, 1, 3, 20)),
    # punctuation right after the hour: "at 3" only, "20 pm" stays over
    ("en", "at 3, 20 pm", (6, 1, 3, 0)),
    ("en", "at 3 – 20 pm", (6, 1, 3, 0)),
]


@pytest.mark.parametrize("lang,text,want", [
    pytest.param(lang, t, w, id=f"{lang}-{t}") for lang, t, w in KEEPS])
def test_reading_stays(lang, text, want):
    r = extract_timespan(text, lang, ANCHOR)
    if want is None:
        assert r is None
        return
    assert r is not None
    s = r.span.start_datetime
    assert (s.month, s.day, s.hour, s.minute) == want


# A connector before the hour keeps the clock: (start, end) of the span,
# by hand. "by", "around" and "the meeting is" read the instant; "before"
# and "until" read up to the end of the named minute.
LEADS = [
    ("en", "by three thirty pm", (15, 30), (15, 31)),
    ("en", "around seven thirty pm", (19, 30), (19, 31)),
    ("en", "before eight fifteen am", (0, 0), (8, 16)),
    ("en", "by eleven fifteen tonight", (23, 15), (23, 16)),
    ("en", "the meeting is three thirty pm", (15, 30), (15, 31)),
    ("en", "by three thirty in the afternoon", (15, 30), (15, 31)),
    ("en", "around seven thirty in the evening", (19, 30), (19, 31)),
    ("en", "until six forty five in the evening", (0, 0), (18, 46)),
    ("en", "room three twenty pm is free", (15, 20), (15, 21)),
    ("da", "indtil tre tyve om eftermiddagen", (0, 0), (15, 21)),
    ("da", "før tre tyve om eftermiddagen", (0, 0), (15, 21)),
    ("es", "hasta las tres veinte de la tarde", (0, 0), (15, 21)),
    ("es", "antes de las tres veinte de la tarde", (0, 0), (15, 21)),
    ("nl", "tot drie uur twintig 's middags", (0, 0), (15, 21)),
    ("ca", "fins a les sis i deu de la tarda", (0, 0), (18, 11)),
]


@pytest.mark.parametrize("lang,text,start,end", [
    pytest.param(*row, id=f"{row[0]}-{row[1]}") for row in LEADS])
def test_connector_before_hour_keeps_clock(lang, text, start, end):
    r = extract_timespan(text, lang, ANCHOR)
    assert r is not None
    s, e = r.span.start_datetime, r.span.end_datetime
    assert ((s.hour, s.minute), (e.hour, e.minute)) == (start, end)


def test_noun_before_hour_word_order_reads_no_minute():
    # nl: the lead order needs a clock lead; "kamer" is a noun.
    r = extract_timespan("kamer drie uur twintig 's middags", "nl", ANCHOR)
    assert r is None or r.span.start_datetime.minute != 20


@pytest.mark.parametrize("lang,text", [
    ("en", "the first twenty in the afternoon were busy"),
    ("en", "the third twenty in the afternoon"),
    ("es", "los primeros veinte de la tarde"),
    ("da", "de første tyve om eftermiddagen"),
    ("nl", "de eerste twintig 's middags"),
    ("ca", "els primers vint de la tarda"),
    ("en", "three twenty-third in the afternoon"),
    ("en", "three 20th in the afternoon"),
    ("da", "tre tyvende om eftermiddagen"),
    ("es", "tres vigésimo de la tarde"),
])
def test_an_ordinal_is_no_hour_and_no_minute(lang, text):
    assert extract_timespan(text, lang, ANCHOR) is None


@pytest.mark.parametrize("lang,text", [
    ("en", "the second ten in the morning"),
    ("en", "the third ten in the morning"),
    ("es", "el segundo diez de la mañana"),
])
def test_an_ordinal_before_an_hour_keeps_the_hour(lang, text):
    r = extract_timespan(text, lang, ANCHOR)
    assert (r.span.start.hour, r.span.start.minute) == (10, 0)
