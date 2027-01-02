"""The orders of the constructions that every locale inherits.

An order is a string of slots (``ORD``, ``WEEKDAY``) and connectors (``of``,
``article``); ``?`` marks an optional one.  A connector that a locale has no
vocabulary for matches nothing, so ``article?`` serves a language with no article.

A locale changes what it inherits with the ``base_grammar`` block of its
``lang.json``:

* ``disable: [name]`` takes a construction out.
* ``override: {name: [orders]}`` replaces the orders of this file.
* ``extend: {name: [orders]}`` adds orders: es, it and pt "CMUNIT ORD", "siglo
  XII".
* ``marker_position`` and ``season_year_order`` add the orders of the tables
  below.

The orders of its ``constructions`` block come on top, so a locale keeps each one
that it declares.
"""
from __future__ import annotations

from typing import Dict, List, Mapping, Sequence

BASE_GRAMMAR: Dict[str, List[str]] = {
    # "en el año 44 antes de Cristo", "im Jahr 44 v. Chr."
    "era_bc": [
        "in? article? year_word? NUM bc",
    ],
    # "the 3rd century BC", "siglo III a. C.", where the numeral beside the mark is
    # no year
    "scoped_bc": [
        "article? PART? ORD CMUNIT bc",
        "article? PART? CMUNIT ORD bc",
    ],
    "scoped_ordinal": [
        "article? ORD SEL_UNIT of article? SORD SCOPE_UNIT",
        "article? ordlast SEL_UNIT of article? SORD SCOPE_UNIT",
        "article? ORD WEEKDAY of MONTH of? YEAR?",
        "article? ordlast WEEKDAY of MONTH of? YEAR?",
        "article? ORD WEEKDAY of MONTH of article? year_word YEAR",
        "article? ordlast WEEKDAY of MONTH of article? year_word YEAR",
        "article? ORD WEEKDAY of article? month_word of MONTH of? YEAR?",
        "article? ordlast WEEKDAY of article? month_word of MONTH of? YEAR?",
        "article? ORD WEEKDAY of article? month_word? of? MONTH of? article? REL_MARKER year_word",
        "article? ordlast WEEKDAY of article? month_word? of? MONTH of? article? REL_MARKER year_word",
        "article? ORD WEEKDAY of article? month_word? of? MONTH of? article? year_word REL_MARKER",
        "article? ordlast WEEKDAY of article? month_word? of? MONTH of? article? year_word REL_MARKER",
        "article? ORD WEEKDAY of REL_MARKER? article? EVERY? SCOPE_UNIT",
        "article? ordlast WEEKDAY of REL_MARKER? article? EVERY? SCOPE_UNIT",
        # de "der erste Montag jedes Monats": a genitive scope with no "of"
        "article? ORD WEEKDAY EVERY SCOPE_UNIT",
        "article? ordlast WEEKDAY EVERY SCOPE_UNIT",
        # "every month on the first monday", pt "todos os meses no 1.º domingo"
        "EVERY article? SCOPE_UNIT on? article? ORD WEEKDAY",
        "EVERY article? SCOPE_UNIT on? article? ordlast WEEKDAY",
        # "the 3rd business day of march", "o 3.º dia útil do mês".  Before "ORD UNIT of
        # MONTH", where the day of the noun is a bare day.
        "article? ORD DAYUNIT? BDAY DAYUNIT? of? MONTH of? YEAR?",
        "article? ordlast DAYUNIT? BDAY DAYUNIT? of? MONTH of? YEAR?",
        "article? ORD DAYUNIT? BDAY DAYUNIT? of? REL_MARKER? article? EVERY? SCOPE_UNIT",
        "article? ordlast DAYUNIT? BDAY DAYUNIT? of? REL_MARKER? article? EVERY? SCOPE_UNIT",
        "article? ORD UNIT of MONTH of? YEAR?",
        "article? ordlast UNIT of MONTH of? YEAR?",
        # "the first week of january next year", "o último dia de janeiro do ano
        # passado": the year is that of the month
        "article? ORD UNIT of MONTH of? article? REL_MARKER? year_word REL_MARKER?",
        "article? ordlast UNIT of MONTH of? article? REL_MARKER? year_word REL_MARKER?",
        "article? ORD UNIT of article? year_word YEAR?",
        "article? ordlast UNIT of article? year_word YEAR?",
        # "the 12th month of 2026", "the 100th day of 2026".  ``iso_week_ref`` and
        # ``quarter_ref`` read a week and a quarter of a year, so no ``UNIT`` here.
        "article? ORD DMUNIT of GYEAR",
        "article? ordlast DMUNIT of GYEAR",
        # "the last monday of 2026", pt "de", de and pl with no connector
        "article? ORD WEEKDAY of? GYEAR",
        "article? ordlast WEEKDAY of? GYEAR",
        "article? ORD WEEKDAY in GYEAR",
        "article? ordlast WEEKDAY in GYEAR",
        # "the first monday of the year 2027", ru "первый понедельник 2027 года", pl
        # "pierwszy poniedziałek roku": the year word stands on either side
        "article? ORD WEEKDAY of? article? year_word GYEAR?",
        "article? ordlast WEEKDAY of? article? year_word GYEAR?",
        "article? ORD WEEKDAY GYEAR? year_word",
        "article? ordlast WEEKDAY GYEAR? year_word",
        "article? ORD UNIT of REL_MARKER? article? SCOPE_UNIT",
        "article? ordlast UNIT of REL_MARKER? article? SCOPE_UNIT",
        # "the mid-20th century": a third of the century.  Before "ORD SCOPE_UNIT", which
        # leaves the part.
        "article? PART ORD SCOPE_UNIT",
        "article? ORD SCOPE_UNIT",
    ],
    # "last friday", and "friday" alone for the next one.  "el viernes pasado" is in
    # ``MARKER_POSTFIX_ORDERS``.
    "weekday_ref": [
        "REL_MARKER WEEKDAY",
        "WEEKDAYFULL",
    ],
    # "friday the 13th", "am Freitag, dem 13.", "sexta-feira, dia 13": the number
    # carries the sign of a day, an ordinal mark or the word for one.
    "month_day_ref": [
        "at? REL_MARKER? WEEKDAYFULL article? NORD",
        "at? REL_MARKER? WEEKDAYFULL article? DORD",
        "at? REL_MARKER? WEEKDAYFULL article? day_label ORD",
    ],
    # "friday of next week", "next week friday": the day of that calendar week, and
    # not the next friday.  ``WEEKDAYFULL`` keeps the short forms "so", "zo" and "man"
    # out.
    "weekday_of_week": [
        "article? WEEKDAYFULL of? article? REL_MARKER UNIT",
        "REL_MARKER UNIT article? WEEKDAYFULL",
    ],
    # "last week", "next month".  "semana pasada" is in ``MARKER_POSTFIX_ORDERS``; an
    # article inside ("la semana que viene", Greek, Hungarian) is an ``override``.
    "rel_period": [
        "REL_MARKER UNIT",
    ],
    # "the next 3 weeks" is the 21 days from today, and no three calendar weeks
    "rel_span": [
        "article? REL_MARKER NUM UNIT",
    ],
    # "the next 2 quarters" are the next two whole calendar quarters, as "the next
    # quarter" is one.  A quarter is no ``UNIT``: the resolver shifts by units, and
    # ``quarter_word`` has its own construction.
    "rel_span_quarter": [
        "article? REL_MARKER NUM quarter_word",
    ],
    # "the next 2 weekends": from the start of the nearest weekend to the end of the
    # last one.  A weekend is no ``UNIT`` either.
    "rel_span_weekend": [
        "article? REL_MARKER NUM WEEKEND",
    ],
    # "the first weekend of march 2027": the weekend whose Saturday is in the month
    "weekend_of_month": [
        "article? ORD WEEKEND of MONTH of? YEAR? ERA?",
        "article? ordlast WEEKEND of MONTH of? YEAR? ERA?",
        "article? ORD WEEKEND of MONTH of? article? REL_MARKER? year_word REL_MARKER?",
        "article? ordlast WEEKEND of MONTH of? article? REL_MARKER? year_word REL_MARKER?",
    ],
    # "next winter", "el verano de 2024", "summer 2024", "summer".  "2024 yaz" is in
    # ``SEASON_YEAR_FIRST_ORDERS`` and "el verano pasado" in ``MARKER_POSTFIX_ORDERS``.
    "season_ref": [
        "during? article? SEASON of YEAR",
        "during? REL_MARKER SEASON",
        "during? article? SEASON YEAR?",
    ],
    # "during christmas", "durante o natal".  ``during`` holds en "in" and fr "en".
    # ``in`` stays out, because in most locales it marks an offset: ru "через", fi
    # "kuluttua".
    "holiday_ref": [
        "during? REL_MARKER HOLIDAY",
        "during? article? HOLIDAY YEAR?",
    ],
    # "the first half of 2020", "la première moitié", "erste Hälfte 2020", "the first
    # half of august", "the last half of 2027", "the second half of the century".
    # ``ordlast`` is the second half.  It has no order with ``SCOPE_UNIT``, whose
    # marker moves the decade or the century: "the first half of next century".  The
    # other word orders are an ``extend``: ar "النصف الأول من 2020", tr "2020'nin ilk
    # yarısı".
    "half_period": [
        "article? NUM half of? GYEAR",
        "article? ordlast half of? GYEAR",
        # "the first half of the year 2020", de "erste Hälfte des Jahres 2020", ru
        # "первая половина 2020 года".  With no number it is the year of the anchor.
        "article? NUM half of? article? year_word GYEAR?",
        "article? ordlast half of? article? year_word GYEAR?",
        "article? NUM half of? GYEAR? year_word",
        "article? ordlast half of? GYEAR? year_word",
        # "the first half of last year", es "del año pasado"
        "article? NUM half of? article? REL_MARKER year_word",
        "article? ordlast half of? article? REL_MARKER year_word",
        "article? NUM half of? article? year_word REL_MARKER",
        "article? ordlast half of? article? year_word REL_MARKER",
        "article? NUM half of? REL_MARKER? article? SCOPE_UNIT",
        "article? NUM half of? MONTH of? YEAR? ERA?",
        "article? ordlast half of? MONTH of? YEAR? ERA?",
        "article? NUM half of? MONTH of? article? REL_MARKER? year_word REL_MARKER?",
        "article? ordlast half of? MONTH of? article? REL_MARKER? year_word REL_MARKER?",
    ],
    # "the first quarter of august", a quarter of the days of that month.  "the last
    # quarter of 2027" has no order here: ``quarter_ref`` reads "last quarter".
    "quarter_of_month": [
        "article? NUM quarter_word of? MONTH of? YEAR? ERA?",
        "article? ordlast quarter_word of? MONTH of? YEAR? ERA?",
        "article? NUM quarter_word of? MONTH of? article? REL_MARKER? year_word REL_MARKER?",
        "article? ordlast quarter_word of? MONTH of? article? REL_MARKER? year_word REL_MARKER?",
    ],
    # "early march", "begyndelsen af marts", "início de março de 2019": a third of the
    # month.  tr "mart başı" and hu "március eleje" are an ``extend``.
    "month_fuzzy": [
        "article? PART of? MONTH of? YEAR?",
        # "late january last year", "Ende Januar letzten Jahres", "principios de enero
        # del año que viene": the year is that of the month
        "article? PART of? MONTH of? article? REL_MARKER? year_word REL_MARKER?",
    ],
    # "early spring 2027", "late winter": a third of the season
    "season_fuzzy": [
        "article? PART of? SEASON of? YEAR?",
    ],
    # "this morning", and "yesterday evening" beside its day.  A locale where the word
    # for morning is also tomorrow (es "mañana", gl "mañá") overrides the bare order.
    "daypart_ref": [
        "REL_MARKER DAYPART",
        "DAYPART",
    ],
    "named_day": [
        "DAY_WORD",
    ],
    "iso_date": [
        "ISO",
    ],
    "iso_week_date": [
        "ISOWEEK",
    ],
    # "05/03/2024": ``conventions.dmy`` tells which part is the day
    "numeric_date": [
        "NUMDATE",
    ],
    # "in the Renaissance"
    "named_period": [
        "in? during? article? PART? PERIOD",
    ],
    # "two weeks from tuesday"
    "weekday_offset": [
        "indef? QUANT? UNIT from WEEKDAY",
        "indef? NUM UNIT from WEEKDAY",
    ],
    # "the day after tomorrow"
    "named_day_after": [
        "article? indef? DAYUNIT after DAY_WORD",
    ],
    # "the day before yesterday"
    "named_day_before": [
        "article? indef? DAYUNIT before DAY_WORD",
    ],
    # "in january", "last october", "next march 5th", "im März dieses Jahres".  The
    # orders with no marker stay in the locales, which differ on them.
    # ``marker_during.voc`` holds the "in" of a month, and ``marker_in.voc`` can hold
    # the one of an offset ("след", "через", "za").  Two groups of locales disable the
    # construction: where "during" stands behind its noun (et "jaanuari jooksul", fi,
    # hu, eu), and the Scandinavian ones, where "i jul" is Christmas and no July.
    "calendar_date": [
        "during MONTH DAY? YEAR?",
        "during? REL_MARKER MONTH DAY?",
        "during? DAY? MONTH of? REL_MARKER year_word",
    ],
}

# What ``marker_position`` adds: the marker stands behind its noun.
MARKER_POSTFIX_ORDERS: Dict[str, List[str]] = {
    "weekday_ref": [
        "article? WEEKDAY REL_MARKER",
        "article? WEEKDAYFULL REL_MARKER",
    ],
    "rel_period": [
        "article? UNIT REL_MARKER",
    ],
    # "el viernes de la semana que viene", "sexta-feira da semana passada"
    "weekday_of_week": [
        "article? WEEKDAYFULL of? article? UNIT REL_MARKER",
        "article? UNIT REL_MARKER article? WEEKDAYFULL",
    ],
    # "el verano pasado", "l'été dernier", "الصيف الماضي".  Greek and Turkic have the
    # marker before the season and behind the weekday and the period.
    "season_ref": [
        "article? SEASON REL_MARKER",
    ],
    # "el último viernes del mes que viene".  Elsewhere the marker behind the noun can
    # open the next phrase: "the last friday of the month this year".
    "scoped_ordinal": [
        "article? ORD WEEKDAY of article? SCOPE_UNIT REL_MARKER",
        "article? ordlast WEEKDAY of article? SCOPE_UNIT REL_MARKER",
    ],
    # "mars dernier", "marzo pasado", "noviembre del año que viene"
    "calendar_date": [
        "during? MONTH REL_MARKER",
        "during? DAY? MONTH of? article? year_word REL_MARKER",
    ],
}

# "fin janvier dernier", "finales de enero pasado", "el último día de enero
# pasado": a locale that reads "janvier dernier" reads its parts in the same way,
# so the ``marker_position`` of ``calendar_date`` adds these.
MONTH_PART_POSTFIX_ORDERS: Dict[str, List[str]] = {
    "month_fuzzy": [
        "article? PART of? MONTH REL_MARKER",
    ],
    "half_period": [
        "article? NUM half of? MONTH REL_MARKER",
        "article? ordlast half of? MONTH REL_MARKER",
    ],
    "quarter_of_month": [
        "article? NUM quarter_word of? MONTH REL_MARKER",
        "article? ordlast quarter_word of? MONTH REL_MARKER",
    ],
    "weekend_of_month": [
        "article? ORD WEEKEND of MONTH REL_MARKER",
        "article? ordlast WEEKEND of MONTH REL_MARKER",
    ],
    "scoped_ordinal": [
        "article? ORD WEEKDAY of MONTH REL_MARKER",
        "article? ordlast WEEKDAY of MONTH REL_MARKER",
        "article? ORD UNIT of MONTH REL_MARKER",
        "article? ordlast UNIT of MONTH REL_MARKER",
    ],
}

# What ``season_year_order`` adds: "2024 yaz", "2024ko uda".
SEASON_YEAR_FIRST_ORDERS: Dict[str, List[str]] = {
    "season_ref": [
        "YEAR SEASON",
    ],
}

# The knobs of a ``base_grammar`` block and their values.  ``post`` and ``both``,
# and ``year_first`` and ``both``, add the same orders: the base ones always stay.
# ``marker_position`` is one value for each construction, or a mapping of a
# construction to its value, where one that is absent is ``pre``.
KNOB_SCHEMA: Dict[str, frozenset] = {
    "marker_position": frozenset({"pre", "post", "both"}),
    "season_year_order": frozenset({"season_first", "year_first", "both"}),
}

#: The keys of a ``base_grammar`` block.
BASE_GRAMMAR_KEYS: frozenset = frozenset(
    {"disable", "override", "extend", *KNOB_SCHEMA})


def merge_orders(cfg: Mapping,
                 inline_orders: Mapping[str, Sequence[str]]
                 ) -> Dict[str, List[str]]:
    """The orders of a locale by construction: those of its ``constructions``
    block, and behind them those that it inherits."""
    grammar = cfg.get("base_grammar", {})
    override = grammar.get("override", {})
    extend = grammar.get("extend", {})
    position = grammar.get("marker_position", "pre")
    year_first = grammar.get("season_year_order") in ("year_first", "both")

    def postposed(name: str) -> bool:
        value = (position.get(name) if isinstance(position, Mapping)
                 else position)
        return value in ("post", "both")

    out = {name: list(orders) for name, orders in inline_orders.items()}
    for name, orders in BASE_GRAMMAR.items():
        if name in grammar.get("disable", ()):
            continue
        inherited = list(override.get(name, orders))
        if postposed(name):
            inherited += MARKER_POSTFIX_ORDERS.get(name, ())
        if postposed("calendar_date"):
            inherited += MONTH_PART_POSTFIX_ORDERS.get(name, ())
        if year_first:
            inherited += SEASON_YEAR_FIRST_ORDERS.get(name, ())
        inherited += extend.get(name, ())
        merged = out.setdefault(name, [])
        declared = set(merged)
        merged += [order for order in inherited if order not in declared]
    return out
