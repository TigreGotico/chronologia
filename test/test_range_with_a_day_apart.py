"""A clock range takes the day that stands apart from it, as one clock does:
"tomorrow I have a meeting from 6 to 8 pm".

Said on Tuesday 27 June 2017.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)
ISSUE = "https://github.com/TigreGotico/chronologia/issues/2262"


def read(text, lang, hour):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, hour, 4))
    return got and (got.span.start_datetime, got.span.end_datetime,
                    got.remainder)


ROWS = [
    ("en", "tomorrow i have a meeting from 6 to 8 pm", (6, 28, 18),
     (6, 28, 20, 1), "i have a meeting"),
    ("en", "meeting tomorrow in the office from 6 to 8 pm", (6, 28, 18),
     (6, 28, 20, 1), "meeting in the office"),
    ("en", "meeting tomorrow about the project between 6 and 8 pm",
     (6, 28, 18), (6, 28, 20, 1), "meeting about the project"),
    ("en", "on friday the shop is open from 9 am to 6 pm", (6, 30, 9),
     (6, 30, 18, 1), "the shop is open"),
    ("en", "on july 5 we have a party from 6 to 8 pm", (7, 5, 18),
     (7, 5, 20, 1), "we have a party"),
    ("en", "yesterday he worked from 9 to 5", (6, 26, 9), (6, 26, 17, 1),
     "he worked"),
    ("en", "today I work from 9 to 5", (6, 27, 9), (6, 27, 17, 1), "I work"),
    ("es", "reunión mañana en la oficina de 6 a 8 de la tarde", (6, 28, 18),
     (6, 28, 20, 1), "reunión en la oficina"),
    ("ru", "встреча завтра в офисе с 18:00 до 20:00", (6, 28, 18),
     (6, 28, 20, 1), "встреча в офисе"),
    ("uk", "зустріч завтра в офісі з 18:00 до 20:00", (6, 28, 18),
     (6, 28, 20, 1), "зустріч в офісі"),
    ("de", "Meeting morgen im Büro von 14 bis 16 Uhr", (6, 28, 14),
     (6, 28, 16, 1), "Meeting im Büro"),
    ("nl", "vergadering morgen op kantoor van 14 tot 16 uur", (6, 28, 14),
     (6, 28, 16, 1), "vergadering op kantoor"),
    ("fr", "réunion demain au bureau de 14h à 16h", (6, 28, 14),
     (6, 28, 16, 1), "réunion au bureau"),
    ("pt", "reunião amanhã no escritório das 14h às 16h", (6, 28, 14),
     (6, 28, 16, 1), "reunião no escritório"),
    ("it", "riunione domani in ufficio dalle 14 alle 16", (6, 28, 14),
     (6, 28, 16, 1), "riunione in ufficio"),
    ("pl", "spotkanie jutro w biurze od 14 do 16", (6, 28, 14),
     (6, 28, 16, 1), "spotkanie w biurze"),
    # MASSIVE 1.1, CC BY 4.0
    ("it", "quali eventi sono in programma oggi nella mia città tra le due e "
     "le quattro del pomeriggio", (6, 27, 14), (6, 27, 16, 1),
     "quali eventi sono in programma nella mia città"),
    ("sl", "povej mi kaj se je danes zgodilo med osmo in deveto zjutraj",
     (6, 27, 8), (6, 27, 9, 1), "povej mi kaj se je zgodilo"),
    # the comma after a day that opens the sentence
    ("en", "tomorrow, we have a party from 6 to 8 pm", (6, 28, 18),
     (6, 28, 20, 1), "we have a party"),
]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end,rest", ROWS)
def test_the_range_is_on_the_day(lang, text, start, end, rest, hour):
    assert read(text, lang, hour) \
        == (datetime(2017, *start), datetime(2017, *end), rest)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end", [
    ("en", "tomorrow i have a meeting from 6 to 8 pm", (28, 18), (28, 20, 1)),
    ("en", "on friday the shop is open from 9 am to 6 pm", (30, 9),
     (30, 18, 1)),
    ("ru", "встреча завтра в офисе с 18:00 до 20:00", (28, 18), (28, 20, 1)),
    # MASSIVE 1.1, CC BY 4.0
    ("de", "muss ich heute zwischen acht uhr und siebzehn uhr irgendwo sein",
     (27, 8), (27, 17, 1)),
    ("pl", "czy muszę być gdzieś dzisiaj między ósmą rano a piątą po południu",
     (27, 8), (27, 17, 1)),
])
def test_all_spans_give_one_mention(lang, text, start, end, hour):
    got = extract_timespans(text, lang, datetime(2017, 6, 27, hour, 4))
    assert [(m.span.start_datetime, m.span.end_datetime) for m in got] \
        == [(datetime(2017, 6, *start), datetime(2017, 6, *end))]


@pytest.mark.parametrize("text,start", [
    # "today" is the day of the range
    ("I am free tomorrow, today I work from 9 to 5", (27, 9)),
    # the second clause has no day
    ("tomorrow is fine. The shop is open from 9 am to 5 pm", (27, 9)),
    ("call mom tomorrow, the shop is open from 9 am to 5 pm", (27, 9)),
    ("my birthday is on july 5, the party is from 6 to 8 pm", (27, 18)),
    # "but" and "that" cut the day from one clock too
    ("on friday he said that the shop is open from 9 am to 5 pm", (27, 9)),
    ("tomorrow but not from 6 to 8 pm", (27, 18)),
])
def test_a_day_of_another_clause_moves_no_range(text, start):
    got = extract_timespan(text, "en", datetime(2017, 6, 27, 8, 0))
    assert got.span.start_datetime == datetime(2017, 6, *start)


# the sentence leaves the day out, or makes it a bound
OTHER_DAYS = [
    ("en", "every day except monday the museum is open from 9 am to 6 pm",
     (27, 9), (27, 18, 1)),
    ("en", "since monday i work from 9 to 5", (27, 9), (27, 17, 1)),
    ("en", "before friday i work from 9 to 5", (27, 9), (27, 17, 1)),
    ("en", "after friday i work from 9 to 5", (27, 9), (27, 17, 1)),
    ("en", "until friday i work from 9 to 5", (27, 9), (27, 17, 1)),
    ("en", "the exhibition runs until july 5 at the museum from 9 am to 5 pm",
     (27, 9), (27, 17, 1)),
]


@pytest.mark.parametrize("lang,text,start,end", OTHER_DAYS)
def test_an_excluded_day_or_a_bound_is_not_the_day(lang, text, start, end):
    anchor = datetime(2017, 6, 27, 8, 0)
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start_datetime, got.span.end_datetime) \
        == (datetime(2017, 6, *start), datetime(2017, 6, *end))


@pytest.mark.parametrize("text", [
    "every day except monday the museum is open from 9 am to 6 pm",
    "the exhibition runs until july 5 at the museum from 9 am to 6 pm",
    "since monday i work from 9 am to 6 pm",
])
def test_all_spans_keep_the_range_behind_an_excluded_day_or_a_bound(text):
    got = extract_timespans(text, "en", datetime(2017, 6, 27, 8, 0))
    assert (got[-1].span.start_datetime, got[-1].span.end_datetime) \
        == (datetime(2017, 6, 27, 9), datetime(2017, 6, 27, 18, 1))


@pytest.mark.parametrize("lang,text", [
    ("fr", "tous les jours sauf le lundi le musée est ouvert de 9h à 18h"),
    ("es", "todos los días excepto el lunes el museo abre de 9 a 18"),
    ("pt", "todos os dias exceto segunda o museu abre das 9 às 18"),
])
def test_an_excluded_day_is_never_read(lang, text):
    assert extract_timespan(text, lang, datetime(2017, 6, 27, 9, 0)) is None


@pytest.mark.parametrize("lang,text", [
    ("es", "hasta el viernes la tienda abre de 9 a 18"),
    ("fr", "jusqu'à vendredi je travaille de 9h à 17h"),
])
def test_a_bound_stays_a_bound(lang, text):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 9, 0))
    assert (got.span.start_datetime, got.span.end_datetime) \
        == (datetime(2017, 6, 27, 9), datetime(2017, 7, 1))


@pytest.mark.parametrize("lang,text,day", [
    # the numbers name things
    ("en", "on friday he drove from exit 5 to exit 7", 30),
    ("en", "tomorrow read from page 10 to page 20", 28),
    ("fr", "vendredi on passe de la salle 3 à la salle 5", 30),
    ("de", "morgen lesen wir von Seite 5 bis Seite 7", 28),
    ("es", "mañana leemos de la página 5 a la 7", 28),
    # nothing says that the numbers are clocks
    ("es", "mañana leemos las páginas de 5 a 7", 28),
    ("es", "mañana la tienda abre de 9 a 18", 28),
])
def test_a_pair_that_is_no_clock_range_stays_out(lang, text, day):
    got = extract_timespan(text, lang, datetime(2017, 6, 27, 9, 0))
    assert (got.span.start_datetime, got.span.end_datetime) \
        == (datetime(2017, 6, day), datetime(2017, 6, day) + timedelta(days=1))


def test_all_spans_keep_the_clauses_apart():
    got = extract_timespans(
        "my birthday is on july 5, the party is from 6 pm to 8 pm", "en",
        datetime(2017, 6, 27, 9, 4))
    assert [m.span.start_datetime for m in got] \
        == [datetime(2017, 7, 5), datetime(2017, 6, 27, 18)]


@pytest.mark.xfail(strict=True, reason=ISSUE)
def test_words_behind_the_range():
    got = read("meeting tomorrow about the project from 6 to 8 pm with bob",
               "en", 14)
    assert got[:2] == (datetime(2017, 6, 28, 18), datetime(2017, 6, 28, 20, 1))
