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
    # rates
    ("en", "two days a year"),
    ("de", "drei Tage pro Monat"),
    ("en", "2 hours a day"), ("en", "an hour a week"),
    ("en", "three times a week"),
    # day words
    ("en", "at 9 the day before last"), ("en", "the day after next 3 pm"),
    ("en", "the day after tomorrow"),
    ("en", "the day before yesterday at 9"),
])
def test_names_no_length_1533_1326(lang, text):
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
def test_near_misses_of_the_rate_rules_stay_lengths(lang, text, seconds):
    assert _seconds(text, lang) == seconds


@pytest.mark.parametrize("lang,text", [
    ("en", "-1 hour and 30 minutes"), ("en", "a century egg"),
    ("en", "he scored a century"), ("en", "the half century mark"),
    ("es", "un siglo de oro"), ("da", "et århundrede gammelt hus"),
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


# "im" also means "in the", and "every" also opens a schedule: neither makes a
# rate, so these two rows of #1533 read a length.
@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1533")
@pytest.mark.parametrize("lang,text", [
    ("de", "zwei Tage im Jahr"), ("en", "every year for three days"),
])
def test_rate_phrases_1533_still_read(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("text,seconds", [
    ("exercise three times per week for 30 minutes", [1800]),
    ("meditate for 10 minutes twice per day", [600]),
    ("I sleep 8 hours, 3 times per week", [28800]),
    ("exercise 3 times a month for 30 minutes", [1800]),
    ("twice a day 30 minutes", [1800]),
    ("20 minutes a week, then 3 hours", [10800]),
    ("every month for 30 minutes", [1800]),
])
def test_a_rate_drops_only_its_own_length(text, seconds):
    assert _mentions(text, "en") == seconds
    assert _seconds(text, "en") == sum(seconds)


@pytest.mark.parametrize("lang,text", [
    ("en", "1 hour a day 5 days a week"),
    ("nl", "2 uur per dag voor school"),
    ("de", "30 Minuten pro Tag nach dem Essen"),
    ("fr", "2 heures par jour avant le dîner"),
])
def test_nothing_after_the_period_dates_a_rate(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("lang,text,seconds", [
    ("de", "zwei Stunden am Tag vorher", 7200),
    ("es", "2 horas al día posterior", 7200),
    ("ca", "2 hores al dia", 7200),
    ("it", "2 ore al giorno", 7200),
    ("da", "2 timer om dagen", 7200),
    ("sv", "3 dagar i veckan som gick", 3 * 86400),
])
def test_a_word_that_also_means_on_the_makes_no_rate(lang, text, seconds):
    assert _seconds(text, lang) == seconds


@pytest.mark.parametrize("lang,text,years", [
    ("en", "a century and a half", 150),
    ("en", "a millennium and a half", 1500),
    ("es", "durante un siglo y medio", 150),
    ("fr", "pendant un siècle et demi", 150),
    ("it", "per un secolo e mezzo", 150),
    ("nl", "anderhalve eeuw", 150),
    ("da", "halvandet århundrede", 150),
    ("en", "2 millennia", 2000),
    ("en", "two and a half millennia", 2500),
    ("ru", "5 веков", 500),
    ("es", "19 siglos", 1900),
])
def test_counted_centuries(lang, text, years):
    assert _seconds(text, lang) == _century(years)


@pytest.mark.parametrize("text,seconds", [
    ("twee en twintig uur", 22 * 3600), ("twee en twintig dagen", 22 * 86400),
])
def test_a_spaced_dutch_compound(text, seconds):
    assert _seconds(text, "nl") == seconds


def test_spans_survive_replace_and_make():
    got = extract_duration("wait 5 minutes", "en")
    assert got._replace(remainder="x").spans == got.spans != ()
    assert type(got)._make(tuple(got)).spans == ()


@pytest.mark.parametrize("lang,text", [
    ("uk", "21 століття"), ("uk", "XXI століття"),
    ("ru", "история 19 века"), ("sr", "početak 21 veka"),
    ("be", "пачатак 21 стагоддзя"), ("hr", "početkom 21 stoljeća"),
    ("az", "XXI əsr"), ("az", "21 əsr"), ("fil", "ika-21 siglo"),
    ("tr", "2. yüzyıl"), ("ru", "II века"), ("id", "5 abad"),
    ("tr", "2 yüzyıl"), ("ru", "2 века"),
    ("es", "20 siglo"), ("en", "20 century"),
])
def test_an_ordinal_or_shared_form_century_is_no_length(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


def test_minutes_to_a_number_stay_a_length():
    assert _seconds("add 5 minutes to 10", "en") == 300


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1913")
@pytest.mark.parametrize("lang,text", [
    ("da", "fem minutter over fem"), ("nb", "fem minutter over fem"),
    ("en", "five minutes past five"), ("nl", "een kwartier over vijf"),
    ("en", "five minutes past five in the evening"),
])
def test_minutes_of_a_clock_time_1913_still_read(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1533")
def test_a_length_from_an_anchor_1533_still_reads():
    assert extract_duration("a week from this month", "en", anchor=A) is None


@pytest.mark.parametrize("lang,text", [
    # an ordinal, written with a bare number or a form that is also a singular
    ("ru", "2 век"), ("ru", "во 2 веке"), ("ru", "в 4 веке до нашей эры"),
    ("ru", "история 3 века"), ("ru", "монета 2 века"),
    ("ru", "2 тысячи лет и 3 века"),
    ("uk", "у 2 столітті"), ("uk", "церква 4 століття"),
    ("be", "у 3 стагоддзі"), ("pl", "w 2 wieku"), ("pl", "2 wiek"),
    ("pl", "w 4 wieku przed naszą erą"), ("cs", "ve 4 století"),
    ("de", "im 4 Jahrhundert"), ("de", "2 Jahrhundert nach Christus"),
    ("da", "det 4 århundrede"), ("da", "i 4 århundrede"),
    ("es", "el 3 siglo"), ("fr", "au 4 siècle"), ("fr", "le 4 siècle"),
    ("it", "nel 4 secolo"), ("en", "in the 4 century"),
    ("en", "a painting from 2 century BC"), ("sr", "u 4 veku"),
    ("sr", "crkva 4 veka"), ("hr", "crkva iz 4 stoljeća"),
    ("bg", "през 4 век"), ("bg", "2 век"), ("tr", "4 yüzyıl"),
    ("el", "τον 4 αιώνα"), ("fi", "4 vuosisata"), ("is", "á 4 öld"),
    ("is", "saga 2 aldar"), ("lv", "4 gadsimtā"), ("lt", "4 amžiuje"),
    ("lt", "4 amžiaus pilis"), ("hu", "4 század"), ("az", "4 əsr"),
    # a plural that closes a list or a range
    ("ru", "музыка 19 и 20 веков"), ("ru", "архитектура 18-19 веков"),
    ("ru", "искусство 15 и 16 веков"), ("sr", "umetnost 19 i 20 vekova"),
    ("en", "18 and 19 centuries"), ("fr", "les 19 et 20 siècles"),
    ("es", "los siglos 18 y 19"),
    ("ru", "рубеж 19/20 веков"), ("ru", "1/2 века"),
    # Roman numerals and ordinals
    ("fr", "les XIXe et XXe siècles"), ("fr", "aux 19e et 20e siècles"),
    ("it", "i secoli XIX e XX"), ("en", "the 18th and 19th centuries"),
    ("de", "im 19. und 20. Jahrhundert"), ("de", "vom 18. bis 20. Jahrhunderts"),
    ("nl", "in de 19e en 20e eeuwen"), ("da", "i det 18. og 19. århundreder"),
    # rates
    ("en", "3 days a year later"), ("en", "two weeks a month later"),
    ("en", "it lasted 2 days a week after the wedding"),
    ("en", "wait 2 hours per day 3"), ("es", "estuve fuera 3 días por Semana Santa"),
])
def test_review_rows_with_no_length(lang, text):
    assert extract_duration(text, lang, anchor=A) is None


@pytest.mark.parametrize("lang,text,seconds", [
    ("es", "2 días de esta semana estuve enfermo", 2 * 86400),
    ("es", "trabajé 3 días de este mes", 3 * 86400),
    ("pt", "trabalhei 3 dias desta semana", 3 * 86400),
    ("pt", "2 dias deste mês", 2 * 86400), ("gl", "2 días desta semana", 2 * 86400),
    ("fr", "3 jours de cette semaine", 3 * 86400),
    ("fr", "j'ai travaillé 3 jours de ce mois", 3 * 86400),
    ("it", "2 giorni di questa settimana", 2 * 86400),
    ("it", "2 giorni da questa settimana", 2 * 86400),
    ("ca", "2 dies d'aquesta setmana", 2 * 86400),
    ("ca", "2 dies de la setmana", 2 * 86400),
    ("nl", "2 dagen van deze week", 2 * 86400),
    ("nl", "2 dagen vanaf deze week", 2 * 86400),
    ("de", "2 Tage von dieser Woche", 2 * 86400),
    ("de", "drei Tage ab dieser Woche", 3 * 86400),
    ("sv", "2 dagar från denna vecka", 2 * 86400),
    ("sv", "2 dagar av denna vecka", 2 * 86400),
    ("da", "2 dage fra denne uge", 2 * 86400),
    ("da", "2 dage af denne uge", 2 * 86400),
    ("ro", "2 zile din această săptămână", 2 * 86400),
    ("ru", "2 дня с этой недели", 2 * 86400),
    ("ru", "2 дня из этой недели", 2 * 86400),
    ("pl", "2 dni z tego tygodnia", 2 * 86400),
    ("en", "I was sick for 3 days from this month", 3 * 86400),
    ("en", "3 days from this week", 3 * 86400),
    ("es", "2 horas por año nuevo", 7200),
    ("es", "espera 5 minutos y 30", 300), ("es", "5 minutos y 20", 300),
    ("es", "5 minutos y 20 segundos", 320), ("fr", "5 minutes et 20", 300),
    ("it", "5 minuti e 20", 300), ("pt", "5 minutos e 20", 300),
    ("ca", "5 minuts i 20", 300), ("ro", "5 minute și 20", 300),
    ("de", "warte 10 Minuten nach 5", 600), ("en", "10 minutes after 5", 600),
    ("nl", "10 minuten over 5", 600), ("en", "add 5 minutes to 10", 300),
    ("en", "5 minutes to 9", 300),
    ("de", "zwei Stunden am Tag vorher", 7200),
    ("de", "zwei Stunden am Tag, als er kam", 7200),
    ("es", "2 horas al día próximo", 7200),
    ("sv", "3 dagar i veckan som gick", 3 * 86400),
    ("nb", "vi jobbet 5 timer i uken som gikk", 5 * 3600),
    ("da", "podcast på 30 minutter om året der gik", 1800),
    ("da", "vi talte i 2 timer om dagen i går", 7200),
    ("da", "2 timer om dagen før sengetid", 7200),
    ("en", "remind me every month for 2 hours", 7200),
    ("en", "5 minutes every month and 3 hours", 185 * 60),
])
def test_review_rows_that_stay_lengths(lang, text, seconds):
    assert _seconds(text, lang) == seconds


def test_a_schedule_length_beside_two_rates():
    # 27 June 2017 plus three months is 27 September: 92 days
    assert _seconds("1 hour a day, 5 days a week, for 3 months", "en") \
        == 92 * 86400


@pytest.mark.parametrize("lang,text,years", [
    ("es", "1 siglo", 100), ("da", "1 århundrede", 100),
    # "after 20 centuries": веков is no singular form, so a true count
    ("ru", "после 20 веков", 2000),
    ("fr", "2 millenaires", 2000), ("hy", "5 հազարամյակներ", 5000),
    ("eo", "5 jarcentoj", 500), ("mwl", "5 seclos", 500),
    ("an", "5 sieglos", 500), ("lt", "2 amžiai", 200),
])
def test_century_plurals(lang, text, years):
    assert _seconds(text, lang) == _century(years)


@pytest.mark.xfail(raises=AssertionError, strict=True,
                   reason="https://github.com/TigreGotico/chronologia/issues/1937")
@pytest.mark.parametrize("text,seconds", [
    ("bake for 40 minutes, once a week", 2400),
    ("call me in 10 minutes once a day", 600),
    ("once a year for 2 weeks", 14 * 86400),
])
def test_once_a_period_is_a_rate_1937(text, seconds):
    assert _seconds(text, "en") == seconds


@pytest.mark.parametrize("lang,text,mention", [
    ("en", "between 2000 and 3000 hours", "between 2000 and 3000 hours"),
    ("es", "de 2000 a 3000 horas", "2000 a 3000 horas"),
    ("pt", "de 2000 a 3000 horas", "2000 a 3000 horas"),
])
def test_a_range_from_a_year_like_count_is_one_mention(lang, text, mention):
    got = extract_duration(text, lang)
    assert [text[a:b] for a, b in got.spans] == [mention]
    assert [m.text for m in extract_durations(text, lang)] == [mention]
