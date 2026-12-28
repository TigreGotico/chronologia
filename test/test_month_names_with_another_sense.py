"""Month names whose frequent sense is another word: ro "mai" (more), da "Maj"
and "August" (first names), uk "лютий" (fierce).

Both readers need a time cue beside such a word.  The anchor is 1 June 2026, so
the next May is May 2027, the next August is August 2026 and the next February
is February 2027.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = (9, 14, 22)


def month(year, n):
    return datetime(year, n, 1), datetime(year + n // 12, n % 12 + 1, 1)


MAY, AUGUST, FEBRUARY = month(2027, 5), month(2026, 8), month(2027, 2)
TOMORROW = datetime(2026, 6, 2), datetime(2026, 6, 3)


def _spans(lang, text, hour):
    """The span of extract_timespan in a list, and those of extract_timespans."""
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return ([(got.span.start_datetime, got.span.end_datetime)
             for got in ([one] if one else [])],
            [(m.span.start_datetime, m.span.end_datetime)
             for m in extract_timespans(text, lang, anchor)])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("ro", "nu mai avem nimic"),
    ("ro", "Vecinul meu mai are o bicicletă."),
    ("ro", "mai târziu"),
    ("ro", "mai mult sau mai puțin"),
    ("ro", "cel mai bun"),
    ("ro", "cea mai bună tavă de plăcintă"),
    ("ro", "a mai rămas o felie"),
    ("ro", "n-o mai auzisem"),
    ("ro", "nu-l mai văd"),
    ("ro", "nu le mai citise"),
    ("ro", "grădina e mai frumoasă"),
    ("da", "Maj har malet hele køkkenet grønt."),
    ("da", "Min nabo August har bygget et fuglehus."),
    ("ro", "spre mai bine"),
    ("ro", "prin mai multe sate"),
    ("ro", "atenție: mai avem doi pași"),
    ("da", "husk: Maj har fødselsdag"),
    ("da", "ferien er slut, August kommer hjem"),
    ("da", "det handler omkring August"),
    ("uk", "увага: лютий пес"),
    ("uk", "лютий мороз"),
    ("uk", "Лютий вітер з моря зірвав сіті."),
    ("uk", "Він глянув на мене лютим поглядом."),
])
def test_the_other_word_is_no_month(lang, text, hour):
    assert _spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("ro", "nu mai vin mâine"),
    ("ro", "cea mai bună zi e mâine"),
    ("da", "Maj og Peter kommer i morgen"),
    ("uk", "лютий пес прийде завтра"),
])
def test_the_date_beside_it_stays(lang, text, hour):
    assert _spans(lang, text, hour) == ([TOMORROW], [TOMORROW])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,expected", [
    ("ro", "în mai avem concediu", MAY),
    ("ro", "luna mai", MAY),
    ("ro", "mai viitor", MAY),
    ("ro", "mai 2027", MAY),
    ("ro", "3 mai", (datetime(2027, 5, 3), datetime(2027, 5, 4))),
    ("da", "i maj", MAY),
    ("da", "næste maj", MAY),
    ("da", "hele maj", MAY),
    ("da", "maj måned", MAY),
    ("da", "maj 2027", MAY),
    ("da", "den 5. maj", (datetime(2027, 5, 5), datetime(2027, 5, 6))),
    ("da", "i august", AUGUST),
    ("da", "inden august", AUGUST),
    ("da", "omkring maj", MAY),
    ("da", "cirka august", AUGUST),
    ("da", "senest maj", MAY),
    ("da", "SENEST MAJ", MAY),
    ("da", "tidligt maj", MAY),
    ("da", "sent august", AUGUST),
    ("da", "medio maj", MAY),
    ("da", "primo august", AUGUST),
    ("da", "ultimo maj", MAY),
    ("da", "start maj", MAY),
    ("da", "slut august", AUGUST),
    ("da", "frist: maj", MAY),
    ("ro", "livrare: mai", MAY),
    ("uk", "термін: лютий", FEBRUARY),
    ("uk", "термін: лютий, потім відпустка", FEBRUARY),
    ("uk", "весь лютий", FEBRUARY),
    ("uk", "увесь лютий", FEBRUARY),
    ("uk", "цілий лютий", FEBRUARY),
    ("uk", "у лютому", FEBRUARY),
    ("uk", "місяць лютий", FEBRUARY),
    ("uk", "наступний лютий", FEBRUARY),
    ("uk", "лютий 2027", FEBRUARY),
    ("uk", "лютий був холодним", FEBRUARY),
    ("uk", "5 лютого", (datetime(2027, 2, 5), datetime(2027, 2, 6))),
    ("ro", "din mai până în august", (month(2026, 5)[0], AUGUST[1])),
    ("da", "maj til august", (month(2026, 5)[0], AUGUST[1])),
    ("uk", "лютий - березень", (FEBRUARY[0], month(2027, 3)[1])),
])
def test_the_month_with_a_cue_stays(lang, text, expected, hour):
    assert _spans(lang, text, hour) == ([expected], [expected])


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,first,second", [
    ("ro", "aprilie sau mai", month(2027, 4), MAY),
    ("ro", "mai sau iunie", MAY, month(2026, 6)),
    ("ro", "mai și iulie", MAY, month(2026, 7)),
    ("da", "maj eller juni", MAY, month(2026, 6)),
    ("da", "april eller maj", month(2027, 4), MAY),
    ("da", "august eller september", AUGUST, month(2026, 9)),
    ("uk", "січень або лютий", month(2027, 1), FEBRUARY),
    ("uk", "лютий або березень", FEBRUARY, month(2027, 3)),
    ("uk", "лютий і березень", FEBRUARY, month(2027, 3)),
])
def test_a_month_beside_a_month_stays(lang, text, first, second, hour):
    assert _spans(lang, text, hour) == ([first], [first, second])


def test_three_months():
    assert _spans("ro", "aprilie, mai și iunie", 9)[1] \
        == [month(2027, 4), MAY, month(2026, 6)]


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", ["es ist August", "kommenden August",
                                  "August war heiß"])
def test_german_august_alone_is_a_mention(text, hour):
    assert _spans("de", text, hour)[1] == [AUGUST]
