"""A short month name behind an article is the noun: "set" and "mar" (sea).

The day is counted from Monday 2026-06-01.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans


def spans(lang, text, hour):
    anchor = datetime(2026, 6, 1, hour)
    one = extract_timespan(text, lang, anchor)
    return ([(one.span.start.datetime(), one.span.end.datetime())] if one else [],
            [(m.span.start.datetime(), m.span.end.datetime())
             for m in extract_timespans(text, lang, anchor)])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("it", "un set di coltelli"),
    ("it", "ho perso il set"),
    ("it", "una vacanza sul mar Rosso"),
    ("pt", "ganhou o set"),
    ("pt", "a casa perto do mar"),
    ("es", "la casa cerca del mar"),
    ("gl", "a casa preto do mar"),
    ("ca", "la casa prop del mar"),
    ("ast", "la casa cerca del mar"),
    ("ast", "la mar anda brava"),
    ("gl", "queren ver o mar"),
])
def test_the_noun_is_no_date(lang, text, hour):
    assert spans(lang, text, hour) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start,end", [
    ("it", "5 set", (2026, 9, 5), (2026, 9, 6)),
    ("it", "il 5 set 2026", (2026, 9, 5), (2026, 9, 6)),
    ("it", "set 2026", (2026, 9, 1), (2026, 10, 1)),
    ("it", "un set di coltelli per il 5 set", (2026, 9, 5), (2026, 9, 6)),
    ("it", "il 3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
    ("pt", "5 set 2026", (2026, 9, 5), (2026, 9, 6)),
    ("pt", "set 2026", (2026, 9, 1), (2026, 10, 1)),
    ("es", "el 3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
    ("pt", "um de março de 2027", (2027, 3, 1), (2027, 3, 2)),
    ("es", "uno de marzo de 2027", (2027, 3, 1), (2027, 3, 2)),
    ("ca", "3 mar 2027", (2027, 3, 3), (2027, 3, 4)),
])
def test_the_month_beside_a_number_stays(lang, text, start, end, hour):
    span = datetime(*start), datetime(*end)
    assert spans(lang, text, hour) == ([span], [span])


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="https://github.com/TigreGotico/chronologia/issues/2286")
@pytest.mark.parametrize("lang,text", [
    ("pt", "vou jogar um set"), ("es", "un mar de dudas")])
def test_the_article_that_folds_into_a_number(lang, text):
    assert spans(lang, text, 9) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,start,end", [
    ("it", "dal set al nov", (2026, 9, 1), (2026, 12, 1)),
    ("it", "dal set al nov 2026", (2026, 9, 1), (2026, 12, 1)),
    ("it", "dal gen al set 2027", (2027, 1, 1), (2027, 10, 1)),
    ("pt", "do set ao nov", (2026, 9, 1), (2026, 12, 1)),
    ("ca", "del mar al jun 2027", (2027, 3, 1), (2027, 7, 1)),
    ("pt", "um março às 10", (2027, 3, 1, 10), (2027, 3, 1, 10, 1)),
    ("pt", "segunda um março", (2027, 3, 1), (2027, 3, 2)),
    ("pt", "sábado um maio às 10", (2027, 5, 1, 10), (2027, 5, 1, 10, 1)),
    ("es", "día un marzo", (2027, 3, 1), (2027, 3, 2)),
])
def test_a_month_in_a_range_or_behind_its_day_is_no_noun(
        lang, text, start, end, hour):
    span = datetime(*start), datetime(*end)
    assert spans(lang, text, hour) == ([span], [span])


def test_a_month_behind_until_is_no_noun():
    assert spans("it", "fino al set", 9)[1] == [
        (datetime(2026, 9, 1), datetime(2026, 10, 1))]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("text,start,end", [
    ("we zijn morgen thuis", (2026, 6, 2), (2026, 6, 3)),
    ("kun je ons morgen bellen", (2026, 6, 2), (2026, 6, 3)),
    ("hij belt haar morgen", (2026, 6, 2), (2026, 6, 3)),
    ("bel ons morgen om 10 uur", (2026, 6, 2, 10), (2026, 6, 2, 10, 1)),
])
def test_dutch_tomorrow_stays_a_mention(text, start, end, hour):
    """extract_timespan loses it behind "zijn", "ons" and "haar"."""
    assert spans("nl", text, hour)[1] == [(datetime(*start), datetime(*end))]


def _months(first, last):
    end = datetime(2027, 1, 1) if last == 12 else datetime(2026, last + 1, 1)
    return [(datetime(2026, first, 1), end)]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text", [
    ("it", "dal set fino al nov"),
    ("it", "dal set fino a nov"),
])
def test_a_range_with_two_articles_keeps_both_months(lang, text, hour):
    assert spans(lang, text, hour) == (_months(9, 11), _months(9, 11))


@pytest.mark.parametrize("lang,text,one,many", [
    ("it", "entro il set", (datetime(2026, 6, 1, 9), datetime(2026, 10, 1)),
     datetime(2026, 9, 1)),
    ("pt", "até o set", (datetime(2026, 6, 1, 9), datetime(2026, 10, 1)),
     datetime(2026, 9, 1)),
    ("pt", "desde o set", (datetime(2025, 9, 1), datetime(2026, 6, 1, 9)),
     datetime(2026, 9, 1)),
])
def test_a_month_behind_a_bound_word_is_no_noun(lang, text, one, many):
    single, mentions = spans(lang, text, 9)
    assert single == [one]
    assert [start for start, _ in mentions] == [many]


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,one", [
    ("it", "tra il set e il nov", _months(9, 11)),
    ("pt", "entre o set e o nov", _months(9, 11)),
    ("it", "il set e il nov", _months(9, 9)),
])
def test_two_months_with_articles_are_two_mentions(lang, text, one, hour):
    assert spans(lang, text, hour) == (one, _months(9, 9) + _months(11, 11))


@pytest.mark.parametrize("lang,text", [
    ("es", "caminamos hasta el mar"),
    ("es", "entre el mar y la montaña"),
    ("es", "la vista desde el mar"),
    ("pt", "da serra até ao mar"),
    ("it", "siamo andati fino al mar"),
    ("it", "tra il set e la pausa"),
])
def test_a_way_to_the_sea_is_no_range(lang, text):
    assert spans(lang, text, 9) == ([], [])


@pytest.mark.parametrize("hour", [9, 14, 22])
@pytest.mark.parametrize("lang,text,n", [
    ("es", "vamos al mar hasta junio", 6),
    ("es", "nos quedamos en el mar hasta junio", 6),
    ("es", "una casa frente al mar hasta agosto", 8),
    ("es", "me gusta el mar, junio y el sol", 6),
    ("pt", "vamos ao mar até junho", 6),
    ("pt", "o mar e junho", 6),
    ("gl", "imos ao mar ata xuño", 6),
])
def test_the_sea_in_front_of_a_month(lang, text, n, hour):
    single, mentions = spans(lang, text, hour)
    assert single[0][1] == mentions[0][1] == _months(n, n)[0][1]
    assert mentions == _months(n, n)


@pytest.mark.parametrize("lang,text,last", [
    ("ca", "del mar al jun", 6),
    ("it", "dal mar al giu", 6),
    ("pt", "do mar ao jun", 6),
    ("it", "dal gen al mar 2027", 3),
])
def test_mar_in_a_range_of_months(lang, text, last):
    single, mentions = spans(lang, text, 9)
    assert single == mentions
    assert single[0][1].month == last + 1
