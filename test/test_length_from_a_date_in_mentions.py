"""extract_timespans counts a length from its date, as extract_timespan does.

Each expected day is counted on the calendar from Monday 2026-06-01: Christmas
is 25 December 2026, the next Easter Sunday is 28 March 2027 and the first
Friday is 5 June.
"""
from datetime import date, datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)
CHRISTMAS = date(2026, 12, 25)
EASTER = date(2027, 3, 28)


def days(count):
    return timedelta(days=count)


def mentions(text, lang, hour=9):
    return extract_timespans(text, lang, datetime(2026, 6, 1, hour))


ONE_DAY = [
    ("en", "two days before christmas", CHRISTMAS - days(2)),
    ("en", "we leave two days before christmas", CHRISTMAS - days(2)),
    ("en", "a week before christmas", CHRISTMAS - days(7)),
    ("en", "we meet two days after easter", EASTER + days(2)),
    ("en", "two days before friday", date(2026, 6, 3)),
    ("en", "a week after june 5", date(2026, 6, 12)),
    ("en", "two weeks from tomorrow", date(2026, 6, 16)),
    ("en", "the day after tomorrow", date(2026, 6, 3)),
    ("en", "the day after the day after tomorrow", date(2026, 6, 4)),
    ("es", "dos días antes de navidad", CHRISTMAS - days(2)),
    ("pt", "dois dias antes do natal", CHRISTMAS - days(2)),
    ("pt", "três dias depois da páscoa", EASTER + days(3)),
    ("fr", "deux jours avant noël", CHRISTMAS - days(2)),
    ("de", "zwei tage vor weihnachten", CHRISTMAS - days(2)),
    ("it", "due giorni prima di natale", CHRISTMAS - days(2)),
    ("nl", "twee dagen voor kerst", CHRISTMAS - days(2)),
    ("ca", "dos dies abans de nadal", CHRISTMAS - days(2)),
    ("gl", "dous días antes do nadal", CHRISTMAS - days(2)),
    ("ro", "două zile înainte de crăciun", CHRISTMAS - days(2)),
    ("el", "δύο μέρες πριν τα χριστούγεννα", CHRISTMAS - days(2)),
    # the length stands behind its date
    ("hi", "क्रिसमस से दो दिन पहले", CHRISTMAS - days(2)),
    # working days: from Monday 1 June, and past the weekend of 26 December
    ("en", "in 5 business days", date(2026, 6, 8)),
    ("en", "3 working days after christmas", date(2026, 12, 30)),
    ("pt", "dentro de quatro dias úteis", date(2026, 6, 5)),
    ("es", "dentro de tres días hábiles", date(2026, 6, 4)),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,day", ONE_DAY)
def test_a_length_moves_its_date(lang, text, day, hour):
    got, = mentions(text, lang, hour)
    assert got.span.start.datetime() == datetime(day.year, day.month, day.day)
    assert got.span.end - got.span.start == days(1)
    assert got.span == extract_timespan(
        text, lang, datetime(2026, 6, 1, hour)).span


def test_the_mention_holds_the_words_of_the_length():
    text = "we leave two days before christmas and rest"
    got, = mentions(text, "en")
    assert got.text == "two days before christmas"
    assert text[slice(*got.char_span)] == got.text
    assert 0 < got.confidence < 1


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,first,last", [
    ("two days before christmas at 5 pm",
     datetime(2026, 12, 23, 17), datetime(2026, 12, 23, 17, 1)),
    ("half an hour before 9 am tomorrow",
     datetime(2026, 6, 2, 8, 30), datetime(2026, 6, 2, 8, 31)),
    ("from two days before christmas to new year",
     datetime(2026, 12, 23), datetime(2027, 1, 2)),
])
def test_a_length_with_a_clock_or_a_range(text, first, last, hour):
    got, = mentions(text, "en", hour)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (first, last)


@pytest.mark.parametrize("lang,text,expected", [
    ("en", "two days before christmas and three days after easter",
     [CHRISTMAS - days(2), EASTER + days(3)]),
    ("de", "drei tage nach ostern und zwei tage vor weihnachten",
     [EASTER + days(3), CHRISTMAS - days(2)]),
    # the length goes to the date behind its marker, and Friday stays Friday
    ("en", "dinner on friday two days before christmas",
     [date(2026, 6, 5), CHRISTMAS - days(2)]),
    ("de", "am freitag zwei tage vor weihnachten",
     [date(2026, 6, 5), CHRISTMAS - days(2)]),
    ("es", "el viernes dos días antes de navidad",
     [date(2026, 6, 5), CHRISTMAS - days(2)]),
    # no length stands at the date here
    ("en", "two days ago we met before christmas", [date(2026, 5, 30), CHRISTMAS]),
    ("en", "he was born two days before and christmas was cold", [CHRISTMAS]),
])
def test_each_date_keeps_its_own_length(lang, text, expected):
    assert [m.span.start.datetime().date()
            for m in mentions(text, lang)] == expected


def test_the_whole_text_reading_leaves_friday_alone():
    got = extract_timespan("dinner on friday two days before christmas", "en",
                           datetime(2026, 6, 1, 9))
    assert got.span.start.datetime() == datetime(2026, 6, 5)


@pytest.mark.parametrize("lang,text", [
    ("uk", "виставка триватиме з понеділка до середи наступного тижня"),
    ("ru", "выставка с понедельника до среды следующей недели"),
])
def test_a_range_word_that_also_means_before_starts_no_length(lang, text):
    got, = mentions(text, lang)
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        datetime(2026, 6, 8), datetime(2026, 6, 11))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "it rained for two days. before christmas it snowed", CHRISTMAS),
    ("en", "we worked 3 days; after easter we rest", EASTER),
    ("en", "he stayed two weeks (before christmas)", CHRISTMAS),
    ("en", "i slept two days, before christmas we travel", CHRISTMAS),
    ("nl", "het regende twee dagen. voor kerst sneeuwde het", CHRISTMAS),
    ("es", "llovió dos días. antes de navidad nevó", CHRISTMAS),
    ("pt", "choveu dois dias; antes do natal nevou", CHRISTMAS),
])
def test_a_length_stops_at_the_end_of_its_clause(lang, text, expected, hour):
    assert [m.span.start.datetime().date()
            for m in mentions(text, lang, hour)] == [expected]
    got = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert got.span.start.datetime().date() == expected


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "christmas, two days before", CHRISTMAS - days(2)),
    ("en", "christmas two days before", CHRISTMAS - days(2)),
    ("en", "on christmas two days before, we rest", CHRISTMAS - days(2)),
    # the words behind the marker are what the length counts from
    ("en", "i arrive friday 2 days before the wedding", date(2026, 6, 5)),
    ("de", "ich komme am freitag 2 tage vor der hochzeit", date(2026, 6, 5)),
    ("es", "llego el viernes 2 días antes de la boda", date(2026, 6, 5)),
    ("es", "llego el viernes 2 días antes de mi boda", date(2026, 6, 5)),
    ("pt", "chego na sexta 2 dias antes da reunião", date(2026, 6, 5)),
    ("fr", "j'arrive vendredi 2 jours avant la fête", date(2026, 6, 5)),
    ("it", "arrivo venerdì 2 giorni prima del matrimonio", date(2026, 6, 5)),
    ("en", "i arrive friday half an hour before 5 pm", date(2026, 6, 5)),
    # a length in front of the date, and "for" behind a comma
    ("nb", "hun fyller nitti år den 13. juli, så vi samles for å feire",
     date(2026, 7, 13)),
    ("uk", "від понеділка за два дні до різдва", date(2026, 6, 1)),
    ("ru", "с понедельника за два дня до рождества", date(2026, 6, 1)),
    ("ru", "приеду в пятницу за 2 дня до свадьбы", date(2026, 6, 5)),
])
def test_a_length_behind_a_date(lang, text, expected, hour):
    got = [m.span.start.datetime().date() for m in mentions(text, lang, hour)]
    assert got[:1] == [expected]


def _both(lang, text, hour):
    one = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    return [one.span.start.datetime()] + [
        m.span.start.datetime() for m in mentions(text, lang, hour)]


def _at(moment, hour=0):
    return [datetime(moment.year, moment.month, moment.day, hour)] * 2


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", [
    'two days before "christmas"', "two days before (christmas)",
    "two days before - christmas", "two days before: christmas"])
def test_a_mark_that_opens_the_date_keeps_its_length(text, hour):
    assert _both("en", text, hour) == _at(CHRISTMAS - days(2))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "remind me on easter two days before to buy eggs",
     _at(EASTER - days(2))),
    ("en", "remind me for christmas two days before to buy gifts",
     _at(CHRISTMAS - days(2))),
    ("fr", "rappelle-moi à noël deux jours avant pour acheter des cadeaux",
     _at(CHRISTMAS - days(2))),
    ("es", "recuérdame en navidad dos días antes para comprar regalos",
     _at(CHRISTMAS - days(2))),
    ("pt", "lembra-me no natal dois dias antes para comprar prendas",
     _at(CHRISTMAS - days(2))),
    ("it", "ricordami a natale due giorni prima per comprare regali",
     _at(CHRISTMAS - days(2))),
    ("it", "ricordami a natale due giorni prima di comprare regali",
     _at(CHRISTMAS - days(2))),
    ("en", "remind me for christmas two days before please",
     _at(CHRISTMAS - days(2))),
    ("en", "remind me for christmas two days before so i can buy gifts",
     _at(CHRISTMAS - days(2))),
    ("en", "remind me for christmas two days before and buy gifts",
     _at(CHRISTMAS - days(2))),
    ("en", "call mom on june 5, one week before that", _at(date(2026, 5, 29))),
    ("ca", "recorda'm per nadal dos dies abans comprar regals",
     _at(CHRISTMAS - days(2))),
    ("en", "friday two weeks after at 5 pm", _at(date(2026, 6, 19), 17)),
    ("en", "friday two weeks after 5 pm", _at(date(2026, 6, 19), 17)),
    ("en", "june 5 one week before 9 am", _at(date(2026, 5, 29), 9)),
    ("en", "friday two weeks after in the evening", _at(date(2026, 6, 19), 18)),
    ("pt", "lembra-me no natal dois dias antes às 18h",
     _at(CHRISTMAS - days(2), 18)),
    ("fr", "vendredi deux semaines après à 17h", _at(date(2026, 6, 19), 17)),
    ("fr", "à noël deux jours avant le soir", _at(CHRISTMAS - days(2), 18)),
    ("ro", "de crăciun două zile înainte la ora 18",
     _at(CHRISTMAS - days(2), 18)),
    # the cue of the holiday stands in front of the length
    ("fr", "à noël deux jours avant à midi", _at(CHRISTMAS - days(2), 12)),
    ("it", "a natale due giorni prima alle 18", _at(CHRISTMAS - days(2), 18)),
    ("es", "recuérdame en navidad dos días antes por la mañana",
     _at(CHRISTMAS - days(2), 6)),
    ("es", "en navidad dos días antes a las 5", _at(CHRISTMAS - days(2), 5)),
])
def test_no_noun_or_date_behind_the_marker_is_no_reference(
        lang, text, expected, hour):
    assert _both(lang, text, hour) == expected


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2292")
@pytest.mark.parametrize("lang,text", [
    ("en", "i arrive friday 2 days before my wedding"),
    ("sv", "jag kommer på fredag 2 dagar före bröllopet"),
    ("pl", "przyjadę w piątek 2 dni przed weselem"),
])
def test_a_noun_without_an_article_is_what_the_length_counts_from(lang, text):
    assert _both(lang, text, 9) == _at(date(2026, 6, 5))


def test_a_bare_unit_behind_a_date_is_its_attribute():
    """fa: from tuesday to wednesday of the week after, in the library"""
    text = "از سه‌شنبه تا چهارشنبهٔ هفتهٔ بعد در کتابخانه"
    got, = mentions(text, "fa")
    assert (got.span.start.datetime(), got.span.end.datetime()) == (
        datetime(2026, 6, 9), datetime(2026, 6, 11))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2292")
@pytest.mark.parametrize("lang,text,first", [
    ("fi", "perjantaina kaksi päivää ennen joulua", date(2026, 6, 5)),
    ("en", "in 2 weeks and 3 days before christmas", date(2026, 6, 15)),
])
def test_a_length_is_counted_from_one_date(lang, text, first):
    assert mentions(text, lang)[0].span.start.datetime().date() == first


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,expected", [
    ("two days before christmas i have a meeting at 6 pm",
     _at(CHRISTMAS - days(2), 18)),
    ("in 5 business days i have a meeting at 9 am",
     _at(date(2026, 6, 8), 9)),
])
def test_a_moved_day_joins_the_clock_that_closes_its_clause(
        text, expected, hour):
    assert _both("en", text, hour) == expected


@pytest.mark.parametrize("hour", [9, 14, 22])
def test_to_a_place_is_no_length_before(hour):
    """Next week on Monday I take the bike to the workshop."""
    text = "наступного тижня в понеділок я віднесу велосипед до майстерні"
    anchor = datetime(2026, 6, 1, hour)
    assert extract_timespan(text, "uk", anchor).span.start == datetime(2026, 6, 8)
    assert extract_timespans(text, "uk", anchor)[0].span.start == datetime(2026, 6, 8)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("es", "recuérdame en navidad dos días antes los regalos",
     CHRISTMAS - days(2)),
    ("es", "recuérdame en navidad dos días antes la compra",
     CHRISTMAS - days(2)),
    ("es", "recuérdame en navidad dos días antes el pavo",
     CHRISTMAS - days(2)),
    ("es", "recuérdame el viernes dos semanas después la factura",
     date(2026, 6, 19)),
    ("es", "recuérdame el 5 de junio una semana antes mi cita",
     date(2026, 5, 29)),
    ("pt", "lembra-me no natal dois dias antes as prendas",
     CHRISTMAS - days(2)),
    ("pt", "lembra-me no natal dois dias antes o bacalhau",
     CHRISTMAS - days(2)),
    ("pt", "lembra-me no natal dois dias antes a comprar prendas",
     CHRISTMAS - days(2)),
    ("pt", "lembra-me sexta duas semanas depois a fatura", date(2026, 6, 19)),
    ("it", "ricordami a natale due giorni prima i regali",
     CHRISTMAS - days(2)),
    ("it", "ricordami a natale due giorni prima il regalo per mamma",
     CHRISTMAS - days(2)),
    ("it", "ricordami a natale due giorni prima l'ordine",
     CHRISTMAS - days(2)),
    ("it", "ricordami a natale due giorni prima una cosa",
     CHRISTMAS - days(2)),
    ("ca", "recorda'm per nadal dos dies abans els regals",
     CHRISTMAS - days(2)),
    ("ca", "recorda'm divendres dues setmanes després la factura",
     date(2026, 6, 19)),
    ("gl", "lémbrame o venres dúas semanas despois a factura",
     date(2026, 6, 19)),
])
def test_an_article_behind_a_marker_that_needs_of_opens_the_thing_to_remember(
        lang, text, expected, hour):
    assert _both(lang, text, hour) == _at(expected)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "i arrive on friday 2 days before the weekend", date(2026, 6, 5)),
    ("en", "i arrive on friday 2 days before the end of the month",
     date(2026, 6, 5)),
    ("en", "the invoice is due june 30, two days before the end of the quarter",
     date(2026, 6, 30)),
    ("en", "we meet on friday two days after the first meeting",
     date(2026, 6, 5)),
    ("en", "we meet on friday two days after the second meeting",
     date(2026, 6, 5)),
    ("en", "the wedding is june 5, two days before the 7th", date(2026, 6, 5)),
    ("fr", "j'arrive vendredi deux jours avant le week-end", date(2026, 6, 5)),
    ("fr", "j'arrive vendredi deux jours avant la fin du mois",
     date(2026, 6, 5)),
    ("fr", "j'arrive vendredi deux jours avant le 7", date(2026, 6, 5)),
    ("pt", "chego na sexta dois dias antes do fim de semana",
     date(2026, 6, 5)),
    ("pt", "chego na sexta dois dias antes do fim do mês", date(2026, 6, 5)),
    ("es", "llego el viernes dos días antes del fin de semana",
     date(2026, 6, 5)),
    ("es", "llego el viernes dos días antes del 7", date(2026, 6, 5)),
    ("it", "arrivo venerdì due giorni prima del fine settimana",
     date(2026, 6, 5)),
    ("it", "arrivo venerdì due giorni prima della fine del mese",
     date(2026, 6, 5)),
    ("it", "arrivo venerdì due giorni prima del 7", date(2026, 6, 5)),
    ("it", "arrivo venerdì due giorni dopo la riunione", date(2026, 6, 5)),
    ("pt", "chego na sexta dois dias após a reunião", date(2026, 6, 5)),
    ("ca", "arribo divendres dos dies abans del 7", date(2026, 6, 5)),
    ("gl", "chego o venres dous días antes do 7", date(2026, 6, 5)),
    ("de", "ich komme am freitag zwei tage vor dem wochenende",
     date(2026, 6, 5)),
    ("nl", "ik kom vrijdag twee dagen voor het weekend", date(2026, 6, 5)),
])
def test_a_weekend_an_end_or_an_ordinal_with_its_article_takes_the_length(
        lang, text, expected, hour):
    assert mentions(text, lang, hour)[0].span.start.datetime().date() \
        == expected


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,friday,other", [
    ("en", "dentist at 9 am, friday, two days before june 10 at 5 pm gym",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 8, 17)),
    ("en", "dentist at 9 am, friday, a week after june 5 from 2 pm to 4 pm gym",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 12, 14)),
    ("de", "Zahnarzt um 9:00 Uhr, Freitag, zwei Tage vor dem 10. Juni "
           "um 17:00 Uhr Sport",
     datetime(2026, 6, 5, 9), datetime(2026, 6, 8, 17)),
])
def test_the_clock_of_a_counted_day_is_not_the_clock_of_the_day_in_front(
        lang, text, friday, other, hour):
    assert [m.span.start_datetime for m in mentions(text, lang, hour)] \
        == [friday, other]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text,expected", [
    ("see you friday after next may i call you", date(2026, 6, 12)),
    ("the friday after next monday", date(2026, 6, 12)),
])
def test_the_friday_after_next_is_no_length_from_a_month(text, expected, hour):
    assert _both("en", text, hour) == _at(expected)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("en", "dentist on friday 30 minutes before 9", date(2026, 6, 5)),
    ("en", "the train leaves friday ten minutes before nine", date(2026, 6, 5)),
    ("en", "tomorrow half an hour before nine", date(2026, 6, 2)),
    ("en", "friday an hour after 5", date(2026, 6, 5)),
    ("en", "friday a quarter of an hour before 8", date(2026, 6, 5)),
    ("en", "friday ten minutes before 9 people arrive", date(2026, 6, 5)),
    ("nl", "vrijdag een half uur voor negen", date(2026, 6, 5)),
    ("nl", "vrijdag een kwartier voor acht", date(2026, 6, 5)),
    ("nl", "morgen een kwartier voor acht", date(2026, 6, 2)),
    ("nl", "vrijdag tien minuten voor vier personen", date(2026, 6, 5)),
    ("de", "freitag zehn minuten vor neun", date(2026, 6, 5)),
    ("de", "freitag eine halbe stunde vor neun", date(2026, 6, 5)),
    ("da", "mødet er fredag ti minutter før ni", date(2026, 6, 5)),
    ("sv", "fredag tio minuter före nio", date(2026, 6, 5)),
    ("nb", "fredag ti minutter før ni", date(2026, 6, 5)),
    ("fr", "vendredi une demi-heure avant neuf", date(2026, 6, 5)),
    ("es", "el viernes media hora antes de nueve", date(2026, 6, 5)),
])
def test_minutes_before_a_bare_hour_leave_the_day(lang, text, expected, hour):
    one = extract_timespan(text, lang, datetime(2026, 6, 1, hour))
    assert one.span.start_datetime.date() == expected
    assert mentions(text, lang, hour)[0].span.start_datetime.date() == expected


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2358")
def test_a_quarter_without_an_article_leaves_the_day():
    assert mentions("vrijdag kwartier voor acht", "nl")[0] \
        .span.start_datetime.date() == date(2026, 6, 5)
