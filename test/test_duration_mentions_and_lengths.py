"""Lengths and their character spans.  Every expected value is hand arithmetic
on the text, or calendar days counted from the anchor.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_duration, extract_durations, extract_timespan

A = datetime(2017, 6, 27, 13, 4)


def _seconds(text, lang):
    got = extract_duration(text, lang, anchor=A)
    return None if got is None else got.duration.total_seconds()


def _century(years):
    return (A.replace(year=A.year + years) - A).total_seconds()


@pytest.mark.parametrize("lang,text,years", [
    ("da", "1 århundrede", 100), ("da", "1 årtusinde", 1000),
    ("gl", "1 século", 100), ("gl", "1 milenio", 1000),
    ("es", "1 siglo", 100), ("es", "5 siglos", 500),
    ("es", "1 milenio", 1000), ("es", "5 milenios", 5000),
    ("pt", "1 milénio", 1000), ("en", "2 centuries", 200),
    ("en", "a century", 100), ("de", "2 Jahrhunderte", 200),
])
def test_century_and_millennium_1203(lang, text, years):
    assert _seconds(text, lang) == _century(years)


@pytest.mark.parametrize("lang,text", [
    ("ru", "20 век"), ("es", "siglo 21"), ("es", "el siglo"),
    ("en", "the 21st century"), ("en", "21 century"), ("en", "the century"),
])
def test_an_ordinal_century_is_no_length(lang, text):
    assert _seconds(text, lang) is None


@pytest.mark.parametrize("lang,text,seconds", [
    ("az", "1.5 saat", 5400), ("es", "7.5 segundos", 7.5),
    ("fa", "7.5 ثانیه", 7.5), ("gl", "1.5 horas", 5400),
    ("pt", "2.5 horas", 9000), ("pt", "0.1 segundo", 0.1),
    ("de", "weck mich in 3 wochen, 497 tagen und 391.6 sekunden",
     3 * 604800 + 497 * 86400 + 391.6),
    # three digits after the dot group thousands
    ("pt", "1.500 segundos", 1500),
])
def test_decimal_point_1204(lang, text, seconds):
    assert _seconds(text, lang) == pytest.approx(seconds)


@pytest.mark.parametrize("lang,text,seconds", [
    ("da", "ni og fyrre sekunder", 49),
    ("kab", "mraw d yiwen n tesdidin", 660),
    ("kab", "mraw d sin n tesdidin", 720),
    ("kab", "ɛecrin d yiwen n tesdidin", 1260),
    ("kab", "tlatin tasint", 30),
    ("sv", "starta en 9 minuters timer", 540),
    ("et", "poolteist tundi", 5400),
    ("hu", "hét perc", 420),
])
def test_compounds_and_unit_words_1210_1211(lang, text, seconds):
    assert _seconds(text, lang) == seconds


@pytest.mark.parametrize("lang,text", [
    # the minutes of a clock time
    ("da", "fem minutter over fem"), ("nb", "fem minutter over fem"),
    ("en", "five minutes past five"), ("nl", "een kwartier over vijf"),
    # rates and lengths from an anchor
    ("en", "two days a year"), ("de", "zwei Tage im Jahr"),
    ("de", "drei Tage pro Monat"), ("de", "zwei Stunden am Tag"),
    ("en", "every year for three days"), ("en", "a week from this month"),
    ("en", "2 hours a day"), ("en", "an hour a week"),
    ("en", "three times a week"),
    # day words
    ("en", "at 9 the day before last"), ("en", "the day after next 3 pm"),
    ("en", "the day after tomorrow"),
    ("en", "the day before yesterday at 9"),
])
def test_names_no_length_1913_1533_1326(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("text,seconds", [
    ("a day", 86400), ("1 hour and a day", 90000), ("half the day", 43200),
    ("two days, a week at most", 2 * 86400 + 7 * 86400),
    ("10 minutes to 2 hours", 7200),
])
def test_neighbours_of_the_refusals_stay_lengths(text, seconds):
    assert _seconds(text, "en") == seconds


@pytest.mark.parametrize("text,seconds", [
    ("0030 minutes", 1800), ("for 0045 minutes", 2700),
    ("wait 0010 minutes", 600), ("in 0005 hours", 18000),
])
def test_leading_zero_before_a_unit_is_a_count_1331(text, seconds):
    assert _seconds(text, "en") == seconds
    if not text.startswith("in "):
        assert extract_timespan(text, "en", A) is None


@pytest.mark.parametrize("text", ["0030 hours", "meet me at 0030 hours"])
def test_leading_zero_hours_stay_a_clock(text):
    assert extract_duration(text, "en") is None
    assert extract_timespan(text, "en", A).span.start.hour == 0


@pytest.mark.parametrize("lang,text", [("nl", "-1 uur"), ("en", "-2 days")])
def test_a_negative_count_names_nothing_1202(lang, text):
    assert extract_timespan(text, lang, A) is None
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("lang,text,expected", [
    ("en", "set a timer for two hours and thirty minutes",
     [("two hours and thirty minutes", 9000)]),
    ("en", "boil for 5 minutes then rest 10 minutes",
     [("5 minutes", 300), ("10 minutes", 600)]),
    ("en", "5 minutes and 10 minutes",
     [("5 minutes", 300), ("10 minutes", 600)]),
    ("en", "2 hours, 30 minutes", [("2 hours, 30 minutes", 9000)]),
    ("en", "3 to 5 days", [("3 to 5 days", 432000)]),
    ("en", "wait an hour and a half", [("an hour and a half", 5400)]),
    ("fr", "minuteur d'une heure", [("une heure", 3600)]),
    ("en", "no length here", []),
])
def test_mentions_998_1887(lang, text, expected):
    got = extract_durations(text, lang)
    assert [(m.text, m.duration.total_seconds()) for m in got] == expected
    for m in got:
        assert m.char_span == (text.index(m.text),
                               text.index(m.text) + len(m.text))


@pytest.mark.parametrize("lang,text,spans,remainder", [
    ("en", "boil it 5 minutes 5 times", ["5 minutes"], "boil it 5 times"),
    ("pt", "mexe 5 minutos 5 vezes", ["5 minutos"], "mexe 5 vezes"),
    ("fr", "minuteur d'une heure", ["d'une heure"], "minuteur"),
    ("ca", "temporitzador d'una hora", ["d'una hora"], "temporitzador"),
    ("en", "set a timer for two hours", ["for two hours"], "set a timer"),
])
def test_result_spans_1242(lang, text, spans, remainder):
    got = extract_duration(text, lang)
    assert [text[a:b] for a, b in got.spans] == spans
    assert got.remainder == remainder
    duration, rest = got
    assert (duration, rest) == (got.duration, remainder)
    assert isinstance(duration, timedelta)


@pytest.mark.parametrize("lang,text,seconds", [
    ("en", "it takes 20 minutes to 2 cities", 1200),
    ("es", "10 minutos para 2 personas", 600),
    ("de", "3 Tage im Jahr 2020", 3 * 86400),
])
def test_near_misses_of_the_clock_and_rate_rules_stay_lengths(lang, text, seconds):
    assert _seconds(text, lang) == seconds


@pytest.mark.parametrize("lang,text", [
    ("en", "-1 hour and 30 minutes"), ("en", "a century egg"),
    ("en", "he scored a century"), ("en", "the half century mark"),
    ("es", "un siglo de oro"), ("da", "et århundrede gammelt hus"),
    ("en", "five minutes past five in the evening"),
    ("en", "flight 0012 days"),
])
def test_near_misses_of_the_sign_and_article_rules_name_no_length(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("lang,text", [
    ("en", "a century"), ("en", "a century ago"), ("en", "for a century"),
    ("en", "in a century"), ("en", "half a century"), ("es", "hace un siglo"),
    ("de", "seit einem Jahrhundert"), ("es", "dentro de un siglo"),
    ("gl", "hai un século"), ("pt", "há um século"),
])
def test_a_marked_or_lone_article_century_is_a_length(lang, text):
    assert extract_duration(text, lang, anchor=A) is not None


@pytest.mark.parametrize("text,seconds", [
    ("the hour after lunch", 3600), ("the week after next", 7 * 86400),
])
def test_only_a_day_word_drops_a_definite_length(text, seconds):
    assert _seconds(text, "en") == seconds


def _mentions(text, lang):
    return [m.duration.total_seconds()
            for m in extract_durations(text, lang, anchor=A)]


@pytest.mark.parametrize("text,seconds", [
    ("exercise three times per week for 30 minutes", [1800]),
    ("walk 3 times per week for 2 hours", [7200]),
    ("meditate for 10 minutes twice per day", [600]),
    ("set a timer for 5 minutes, twice per day", [300]),
    ("I sleep 8 hours, 3 times per week", [28800]),
    ("remind me in 20 minutes to take my pill twice per day", [1200]),
    ("exercise 3 times a week for 30 minutes", [1800]),
    ("exercise 3 times a month for 30 minutes", [1800]),
    ("twice a day 30 minutes", [1800]),
    ("20 minutes a week, then 3 hours", [10800]),
    ("I work 8 hours a day for 5 days", [432000]),
])
def test_a_rate_drops_only_its_own_length(text, seconds):
    assert _mentions(text, "en") == seconds
    assert _seconds(text, "en") == sum(seconds)


@pytest.mark.parametrize("lang,text,seconds", [
    ("de", "drei Tage im Monat Mai", 3 * 86400),
    ("de", "zwei Stunden am Tag der Abreise", 7200),
    ("de", "10 Minuten am Tag nach der Operation", 600),
    ("de", "ich habe 3 Stunden am Tag vor Weihnachten gebraucht", 10800),
    ("de", "zwei Wochen im Jahr davor", 14 * 86400),
    ("es", "esperé 2 horas al día siguiente", 7200),
    ("es", "2 días al mes siguiente", 2 * 86400),
    ("pt", "2 horas por dia da viagem", 7200),
    ("gl", "2 horas por día seguinte", 7200),
    ("ca", "2 hores al dia següent", 7200),
    ("fr", "2 heures par jour du départ", 7200),
    ("fr", "3 jours par mois de mai", 3 * 86400),
    ("it", "2 ore al giorno della partenza", 7200),
    ("nl", "2 uur per dag na het eten", 7200),
    ("da", "2 timer om dagen efter", 7200),
    ("nb", "2 timer om dagen etter", 7200),
    ("sv", "2 timmar om dagen innan", 7200),
    ("ca", "porta 2 hores al sol", 7200),
    ("da", "2 timer om natten", 7200),
])
def test_a_dated_period_is_no_rate(lang, text, seconds):
    assert _seconds(text, lang) == seconds


@pytest.mark.parametrize("lang,text", [
    ("de", "drei Tage im Monat"), ("es", "2 horas al día de ejercicio"),
    ("ca", "2 hores al dia"), ("da", "2 timer om dagen"),
    ("nb", "2 timer om dagen"), ("sv", "2 timmar om dagen"),
])
def test_rates_name_no_length(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("lang,text,years", [
    ("en", "a century and a half", 150),
    ("en", "for a century and a half", 150),
    ("en", "a millennium and a half", 1500),
    ("es", "durante un siglo y medio", 150),
    ("fr", "pendant un siècle et demi", 150),
    ("it", "per un secolo e mezzo", 150),
    ("pt", "há um século e meio", 150),
    ("nl", "anderhalve eeuw", 150),
    ("da", "halvandet århundrede", 150),
    ("en", "two millennia", 2000),
    ("en", "2 millennia", 2000),
    ("en", "two and a half millennia", 2500),
])
def test_fractions_and_plurals_of_the_century(lang, text, years):
    months = years * 12
    end = A.replace(year=A.year + months // 12)
    assert _seconds(text, lang) == (end - A).total_seconds()


@pytest.mark.parametrize("text,seconds", [
    ("twee en twintig uur", 22 * 3600), ("twee en twintig dagen", 22 * 86400),
])
def test_a_spaced_dutch_compound(text, seconds):
    assert _seconds(text, "nl") == seconds


def test_spans_survive_replace_and_make():
    got = extract_duration("wait 5 minutes", "en")
    assert got._replace(remainder="x").spans == got.spans != ()
    assert type(got)._make(tuple(got)).spans == ()


@pytest.mark.parametrize("lang,text,years", [
    ("fi", "2 vuosisataa", 200), ("hu", "2 évszázad", 200),
    ("tr", "2 yüzyıl", 200), ("id", "5 abad", 500),
])
def test_a_counted_singular_century_is_a_length(lang, text, years):
    assert _seconds(text, lang) == _century(years)


@pytest.mark.parametrize("lang,text", [
    ("tr", "21. yüzyıl"), ("az", "21. əsr"), ("id", "21. abad"),
    ("es", "20 siglo"), ("en", "20 century"),
])
def test_a_pointed_or_singular_ordinal_century(lang, text):
    assert extract_duration(text, lang, anchor=A) is None
