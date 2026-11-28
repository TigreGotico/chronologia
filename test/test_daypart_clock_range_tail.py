# -*- coding: utf-8 -*-
"""A daypart before a led clock range frames it when other words follow.

"cet après-midi de trois heures à cinq heures dans la salle des fêtes": the
range stops at "heures", and the words after it are remainder.  Gold is hand
arithmetic: bare hour h in the afternoon is h + 12, and a clock point end is
one minute wide.  Anchor: Tuesday 27 June 2017, 13:04.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)


def _pm(start, end):
    return (datetime(2017, 6, 27, start + 12, 0),
            datetime(2017, 6, 27, end + 12, 1))


TAIL = [
    ("pt", "A reunião é esta tarde desde as duas até às quatro horas na sala "
           "do segundo andar.", 2, 4),
    ("pt", "A feira decorre esta tarde desde as cinco até às nove horas no "
           "largo da igreja.", 5, 9),
    ("es", "La reunión es esta tarde de tres a cinco, así que no llegues "
           "tarde.", 3, 5),
    ("fr", "Le marché reste ouvert cet après-midi de deux heures à six heures "
           "dans la cour de l'école.", 2, 6),
    ("fr", "La réunion se tiendra cet après-midi de trois heures à cinq "
           "heures dans la salle des fêtes.", 3, 5),
    ("da", "Mødet med naboerne varer i eftermiddag fra klokken fire til fem, "
           "så tag en kop kaffe med.", 4, 5),
    ("it", "Il corso si tiene oggi pomeriggio dalle tre alle sei nell'aula al "
           "secondo piano.", 3, 6),
    ("it", "La mostra resta aperta oggi pomeriggio dalle due alle cinque nella "
           "sala al primo piano.", 2, 5),
]


@pytest.mark.parametrize("lang,text,start,end", TAIL)
def test_daypart_frames_range_before_other_words(lang, text, start, end):
    r = extract_timespan(text, lang, ANCHOR)
    assert (r.span.start, r.span.end) == _pm(start, end)


def test_words_after_the_range_are_remainder():
    r = extract_timespan("La réunion se tiendra cet après-midi de trois "
                         "heures à cinq heures dans la salle des fêtes.",
                         "fr", ANCHOR)
    assert r.remainder == "La réunion se tiendra dans la salle des fêtes"


# Constructions that read correctly before this rule; they must not move.
KEPT = [
    ("de", "Der Kurs läuft heute Nachmittag von zwei bis vier Uhr in der "
           "Turnhalle der Schule.", 2, 4),
    ("de", "Die Probe dauert heute Nachmittag von zwei bis fünf, danach gibt "
           "es Kuchen.", 2, 5),
    ("hi", "बैठक आज दोपहर दो बजे से चार बजे तक बड़े कमरे में होगी।", 2, 4),
    ("hi", "आज दोपहर दो बजे से चार बजे तक बैठक होगी, उसके बाद चाय मिलेगी।",
     2, 4),
    ("es", "El taller va esta tarde de dos a cuatro en la sala, así que trae "
           "tu cuaderno.", 2, 4),
    # "pro" (prosinec) and "mai" far in the tail are no date of the range.
    ("cs", "Dnes odpoledne od čtyř do šesti bude v knihovně probíhat tichá "
           "čítárna pro všechny zájemce.", 4, 6),
    ("ro", "Atelierul de olărit se desfășoară în această după-amiază de la "
           "ora unu la ora două, așa că abia a început și mai poți prinde o "
           "roată liberă.", 1, 2),
]


@pytest.mark.parametrize("lang,text,start,end", KEPT)
def test_framed_range_already_read_is_kept(lang, text, start, end):
    r = extract_timespan(text, lang, ANCHOR)
    assert (r.span.start, r.span.end) == _pm(start, end)


def test_words_that_date_the_range_stop_the_frame():
    """"de mayo" may make the bounds days, so the bare range is not read as
    clock hours of this afternoon."""
    r = extract_timespan("esta tarde de 3 a 5 de mayo", "es", ANCHOR)
    assert (r.span.start, r.span.end) != _pm(3, 5)


# A whole-day date after the range is the day of the range: 27 June + 2 days
# is 29 June, and nothing is left over.
DATED = [
    ("en", "this afternoon from 3 to 5 in 2 days"),
    ("es", "esta tarde de 3 a 5 dentro de 2 días"),
    ("fr", "cet après-midi de 3 à 5 heures dans 2 jours"),
]


@pytest.mark.parametrize("lang,text", DATED)
def test_relative_day_after_the_range_dates_it(lang, text):
    r = extract_timespan(text, lang, ANCHOR)
    assert (r.span.start, r.span.end, r.remainder) == (
        datetime(2017, 6, 29, 15, 0), datetime(2017, 6, 29, 17, 1), "")


def test_words_after_the_day_are_remainder():
    r = extract_timespan("this afternoon from 3 to 5 in 2 days at the park",
                         "en", ANCHOR)
    assert (r.span.start, r.span.end, r.remainder) == (
        datetime(2017, 6, 29, 15, 0), datetime(2017, 6, 29, 17, 1),
        "at the park")
