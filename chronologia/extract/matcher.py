"""Tokens -> matches, with precedence and longest-span resolution."""
from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise
from typing import Callable, Dict, FrozenSet, List, Optional, Tuple

from numtag import Kind, Reason as NumberReason

from chronologia.extract import tokenizer
from chronologia.calendars import CALENDARS, TabulatedCalendar
from chronologia.extract.compiler import CompiledSpec
from chronologia.extract.era_names import name_joins
from chronologia.extract.model import (LangSpec, Match, Reason, SlotElement,
                                           Token)

# the literal shapes a slot may bind are exactly the shapes the tokenizer kept
# whole, so they are compiled from the tokenizer's own patterns rather than
# restated here -- a second copy of a regex this subtle drifts out of step, and
# a slot that accepts more than the tokenizer emits can never fire anyway.
_ISO = re.compile(tokenizer._ISO)
_ISOWEEK = re.compile(tokenizer._ISOWEEK)
_NUMDATE = re.compile(tokenizer._NUMDATE_ANY)
_CLOCK = re.compile(tokenizer._CLOCK)
_DAYMONTH = re.compile(tokenizer._SLASHFRAC)
_PADDAYMONTH = re.compile(r"\d{2}/\d{2}")
_DOTCLOCK = re.compile(r"(\d{1,2})\.(\d{2})")
_DECIMALS = re.compile(r"\.\d")
_ZONE_ACRONYM = re.compile(r"([a-z]+)(?:[+-]\d{1,2}(?::?\d{2})?)?")
_ZONE_OFFSET = re.compile(r"[+-](?:0\d|1[0-4]):?[0-5]\d")

# The last year of each published table, by the calendar that goes on behind it.
_LAST_TABLE_YEAR = {
    table.fallback: max(year for year, _ in table.labels)
    for table in CALENDARS.values()
    if isinstance(table, TabulatedCalendar) and table.fallback}


def is_date_part(token: Token, spec: LangSpec) -> bool:
    """True for a day or year number, a month, or a holiday name written as a day and a
    month ("25 de abril"); a name that starts with an article ("le 14 juillet") starts
    with a word that is no part of the date."""
    return (token.is_number or token.text in spec.months
            or (token.text in spec.holidays
                and token.text.split()[0].isdigit()))


def follows_place_noun(tokens: Tuple[Token, ...], first: int,
                       spec: LangSpec) -> bool:
    """True when the date part ``tokens[first]`` directly follows a place noun, with no
    break between and at most one place link word."""
    nouns = spec.connectors.get("place_noun", frozenset())
    if (not nouns or first == 0 or tokens[first].break_before
            or not is_date_part(tokens[first], spec)):
        return False
    before = first - 1
    if (tokens[before].text in spec.connectors.get("place_link", frozenset())
            and before > 0 and not tokens[before].break_before):
        before -= 1
    return tokens[before].text in nouns


def _calendar_for_surface(spec: LangSpec, surface: str):
    """Which registered calendar owns a calendar-month surface (surfaces are unique across
    calendars within a language, so the first hit is the only hit)."""
    for cal_key, months in spec.calendar_months.items():
        if surface in months:
            return cal_key
    return None


#: The years a bare numeral may name: four digits CE, five for the Holocene
#: Era (HE = CE + 10000).  Every path that reads a year from a number uses
#: this one window, so a larger magnitude is refused.
GYEAR_MIN, GYEAR_MAX = 1000, 99999


def _said_with(token: Token, endings) -> bool:
    # "дев'яту" is two tokens, so only its mention has the word
    said = token.spelled or (token.mention.text if token.mention else "")
    return said.lower().endswith(tuple(endings))


def is_ordinal_hour(token: Token, spec: LangSpec) -> bool:
    """Whether a number is said as an hour: uk "шостої" agrees with "година",
    and "шостого" ranks a day."""
    return _said_with(token, spec.hour_endings)


def ranks_day(token: Token, spec: LangSpec) -> bool:
    """Whether a number is the rank of a day, "третьего", and not an hour."""
    # uk "двадцяти восьми" leaves the word "восьми" after the 20
    return ((token.ordinal or token.spelled.lower() in spec.unread_days)
            and not is_ordinal_hour(token, spec))


@dataclass(frozen=True)
class MatchCandidate:
    match: Match
    precedence: int


# Connector sets whose word may stand before the hour of a lead order.
_CLOCK_LEADS = ("at", "alarm_at", "clock_lead", "by", "before", "after",
                "until", "from", "to", "between", "since", "hour_approx",
                "clock_approx")


def _is_bare_hour(match: Match) -> bool:
    """A clock that is a marker and an hour only: "at 5", "a las 3"."""
    hour = match.slots.get("HOUR")
    return (match.construction == "clock_time" and hour is not None
            and set(match.slots) == {"HOUR"}
            and match.span[0] < hour.index == match.span[1] - 1)


def _day_part_at(tokens: Tuple[Token, ...], i: int, spec: LangSpec) -> bool:
    """Whether a day part stands at ``tokens[i]``, with or without an "of" and
    with no punctuation before it ("n tmeddit", "n tameddit", "tameddit-a")."""
    if i < len(tokens) and tokens[i].break_before:
        return False
    if i < len(tokens) and tokens[i].text in spec.connectors.get("of", ()):
        i += 1
    return i < len(tokens) and (tokens[i].text in spec.meridiems
                                or tokens[i].text in spec.dayparts)


def ends_clock_minutes(tokens: Tuple[Token, ...], i: int,
                       spec: LangSpec) -> bool:
    """Whether ``tokens[i]`` is the noun after the minutes of a clock: an hour,
    a clock direction, a count and the noun, with or without an "of" before it
    (Kabyle "ssetta u ɛecra n dqayeq", 6:10), with no punctuation inside.

    A direction of ``marker_count_and.voc`` joins two counts as often
    ("semmus d mraw n ddqayeq", fifteen minutes).  It makes a clock with
    a noun that names only an hour ("ttnac d mraw n ddqayeq", 12:10), after
    another clock marker ("ɣef 5 d 10 n ddqayeq"), before a day part ("5 d 10
    n ddqayeq n tmeddit") or in a range ("seg 5 d 10 n ddqayeq ar 6").
    """
    words = spec.connectors
    if tokens[i].text not in words.get("minute_noun", ()):
        return False
    end = i + 1
    if i and tokens[i - 1].text in words.get("of", ()):
        i -= 1
    if i and _CLOCK.fullmatch(tokens[i - 1].text):  # "6:10 n ddqayeq"
        return True
    if i < 3:
        return False
    hour, direction, minutes = tokens[i - 3:i]
    if not (hour.is_number and direction.text in spec.clock_dirs
            and minutes.is_number and minutes.value < 60):
        return False
    # "24 ɣir 10 n ddqayeq" is 23:50, and "24 u 10" is no clock
    if (hour.value * 60 + spec.clock_dirs[direction.text] * minutes.value
            > 24 * 60):
        return False
    # "yennayer 12, ɣir 10 n dqayeq": 12 January, only 10 minutes
    if any(t.break_before for t in tokens[i - 2:end]):
        return False
    count_and = words.get("count_and", frozenset())
    return (direction.text not in count_and or direction.joins_clock
            or hour.spelled in words.get("clock_hour", ())
            or _day_part_at(tokens, end, spec)
            or i > 3 and tokens[i - 4].text in words.get(
                "at", frozenset()) - count_and)


def mark_clock_joins(tokens: Tuple[Token, ...],
                     spec: LangSpec) -> Tuple[Token, ...]:
    """``tokens`` with a mark on each word of ``marker_count_and.voc`` that is the
    direction of a clock, so that a part of them reads as the whole does."""
    words = spec.connectors
    count_and = words.get("count_and", ())
    if not count_and:
        return tokens
    out = list(tokens)
    for i in range(len(tokens)):
        if ends_clock_minutes(tokens, i, spec):
            at = i - 2 - (tokens[i - 1].text in words.get("of", ()))
            if at >= 0 and tokens[at].text in count_and:
                out[at] = replace(tokens[at], joins_clock=True)
    return tuple(out)


def _is_era_marker(token: Token, spec: LangSpec) -> bool:
    return (token.text in spec.connectors.get("bc", frozenset())
            or token.text in spec.connectors.get("ad", frozenset()))


def spoken_value(token: Token) -> Optional[float]:
    """The value of a number token that is not a count."""
    if token.is_number:
        return None if token.count else token.value
    mention = token.mention
    if (mention is not None and mention.kind is Kind.CARDINAL
            and mention.value == "1"
            and mention.char_span == (token.char_start, token.char_end)):
        return 1
    return None


def _is_zone(token: Token, spec: LangSpec) -> bool:
    if token.text in spec.zone_cities:
        return True
    # the acronym ("utc", "gmt"), with its signed offset on the same token
    # ("utc+2").  Any other tail ("estです") is no zone.
    acronym = _ZONE_ACRONYM.fullmatch(token.text)
    if acronym is not None:
        return (acronym.group(1) in spec.clock_zones
                or token.upper and acronym.group(1) in spec.capital_zones)
    return _ZONE_OFFSET.fullmatch(token.text) is not None


def _is_whole(token: Token) -> bool:
    return token.is_number and token.value % 1 == 0


def _is_day(token: Token, spec: LangSpec) -> bool:
    return _is_whole(token) and 1 <= token.value <= 31


def _digits(token: Token) -> int:
    return sum(c.isdigit() for c in token.raw)


def _is_year(token: Token, spec: LangSpec) -> bool:
    """A number too big for a day (32 and above), or with four digits or more.
    An apostrophe makes two digits a year: "'20", "'08"."""
    if not token.is_number:
        return False
    digits = _digits(token)
    return (token.value >= 32 or digits >= 4
            or token.apostrophe and digits == 2)


def _is_spoken_day(token: Token, spec: LangSpec) -> bool:
    """A cardinal, or the ordinal "first"."""
    value = spoken_value(token)
    return (value is not None and 1 <= value <= 31
            and (not token.ordinal or value == 1))


def _is_spoken_month(token: Token, spec: LangSpec) -> bool:
    value = spoken_value(token)
    return value is not None and 1 <= value <= 12 and not token.ordinal


def _is_spoken_day_and_month(token: Token, spec: LangSpec) -> bool:
    """it "venti tre" in "venti tre duemila": numtag joins a tens word and a
    unit word into one number, which holds the day and the month."""
    value = token.value
    return (token.is_number and not token.count and not token.ordinal
            and (21 <= value <= 29 or 31 <= value <= 39)
            and token.mention is not None
            and len(token.mention.text.split()) == 2)


def _is_spoken_year(token: Token, spec: LangSpec) -> bool:
    return (token.is_number and not token.count and not token.ordinal
            and 1000 <= token.value <= 2999)


def _is_small_year(token: Token, spec: LangSpec) -> bool:
    """A year below the window of a bare one, behind a year word: "in year 5"."""
    raw = token.raw.rstrip(".")
    return (token.is_number and raw.isdigit() and raw[0] != "0"
            and 0 < int(raw) < GYEAR_MIN)


def _is_bare_year(token: Token, spec: LangSpec) -> bool:
    """A digit run that is a year with nothing beside it: "1984", "'99".  A
    leading zero marks a clock ("0600")."""
    raw = token.raw.rstrip(".")
    if token.apostrophe and raw.isdigit() and len(raw) == 2:
        return True
    return (token.is_number and not token.count and raw.isdigit()
            and raw[0] != "0" and GYEAR_MIN <= int(raw) <= GYEAR_MAX)


def _is_military(token: Token, spec: LangSpec) -> bool:
    """Four digits that are an hour and a minute: "1500 hours"."""
    raw = token.raw.rstrip(".")
    return (token.is_number and not token.count and raw.isdigit()
            and len(raw) == 4 and int(raw[:2]) <= 23 and int(raw[2:]) <= 59)


def _is_dot_clock(token: Token, spec: LangSpec) -> bool:
    """The timetable form "15.30", "7.42".  Only an order with a cue has this
    slot, so a bare decimal stays a number."""
    clock = _DOTCLOCK.fullmatch(token.raw)
    return (clock is not None and int(clock.group(1)) <= 23
            and int(clock.group(2)) <= 59)


def _is_hour(token: Token, spec: LangSpec) -> bool:
    """A number up to 24 with no decimals.  A dot that ends a sentence stays in
    ``raw`` ("a las 10.")."""
    return (token.is_number and not _DECIMALS.search(token.raw)
            and 0 <= token.value <= 24)


def _is_rank(token: Token, spec: LangSpec) -> bool:
    """A whole number that is not written as a fraction ("dia 5/3")."""
    return (_is_whole(token) and token.value >= 1
            and "/" not in token.text)


def _is_digit_ordinal_day(token: Token, spec: LangSpec) -> bool:
    """Digits with their ordinal ending: "3rd", "15th"."""
    raw = token.raw.rstrip(".")
    return _is_day(token, spec) and raw[:1].isdigit() and not raw.isdigit()


def _is_dotted_ordinal(token: Token, spec: LangSpec) -> bool:
    """Digits with the dot that the locale writes an ordinal with: cs "20." in
    "v 20. století"."""
    return (token.is_number and token.value >= 1
            and token.raw[:1].isdigit() and token.raw.endswith("."))


def _is_scope_unit(token: Token, spec: LangSpec) -> bool:
    """A unit that an ordinal can count.  nl "15 uur" is a clock, so no unit
    below the day."""
    return (token.text in spec.scope_units
            or spec.units.get(token.text)
            not in (None, "hour", "minute", "second"))


def _is_decade_number(token: Token, spec: LangSpec) -> bool:
    """A number that names a decade behind a year word: fr "les années 1980",
    it "gli anni ottanta"."""
    return token.is_number and token.value % 10 == 0 and (
        0 <= token.value <= 90 or GYEAR_MIN <= token.value <= GYEAR_MAX)


# The slots of an order, each with the test of the word that it takes.
SLOTS: Dict[str, Callable[[Token, LangSpec], bool]] = {
    # numbers
    "NUM": lambda t, spec: t.is_number,
    "DAY": _is_day,
    "ORD": _is_rank,
    "SORD": _is_rank,
    "NORD": _is_digit_ordinal_day,
    # ru "двадцатого": a cardinal or a digit has no such mark
    "WORDORD": lambda t, spec: t.day_ordinal and 1 <= t.value <= 31,
    "DORD": _is_dotted_ordinal,
    "SUBH": lambda t, spec: t.is_number and t.value >= 0,
    "SUBM": lambda t, spec: t.is_number and t.value >= 0,
    "SUBS": lambda t, spec: t.is_number and t.value >= 0,
    # years
    "YEAR": _is_year,
    # "new year 27": the word before it makes any two digits a year
    "YEARANY": lambda t, spec: t.is_number and _digits(t) >= 2,
    "SMALLYEAR": _is_small_year,
    "GYEAR": _is_bare_year,
    # BC and AD only.  Another era counts another calendar's months, and the
    # Buddhist "be" is also a verb ("will june be there").
    "ERA": _is_era_marker,
    # a date that is said as numbers alone
    "SPDAY": _is_spoken_day,
    "SPMONTH": _is_spoken_month,
    "SPDAYMONTH": _is_spoken_day_and_month,
    "SPYEAR": _is_spoken_year,
    "ZEROPAD": lambda t, spec: (t.is_number and t.value == 0
                                and not t.ordinal),
    # dates and clocks that the tokenizer keeps whole
    "ISO": lambda t, spec: _ISO.fullmatch(t.text) is not None,
    "ISOWEEK": lambda t, spec: _ISOWEEK.fullmatch(t.text) is not None,
    "NUMDATE": lambda t, spec: _NUMDATE.fullmatch(t.text) is not None,
    "DAYMONTH": lambda t, spec: _DAYMONTH.fullmatch(t.text) is not None,
    "PADDAYMONTH": lambda t, spec: _PADDAYMONTH.fullmatch(t.text) is not None,
    "CLOCK": lambda t, spec: _CLOCK.fullmatch(t.text) is not None,
    "DOTCLOCK": _is_dot_clock,
    "PADCLOCK": lambda t, spec: _is_dot_clock(t, spec) and t.raw[2] == ".",
    "MILTIME": _is_military,
    # with no word behind it "1500" is a year, and "0600" is a clock
    "MILTIMEZ": lambda t, spec: _is_military(t, spec) and t.raw[0] == "0",
    "MILTIMENZ": lambda t, spec: _is_military(t, spec) and t.raw[0] != "0",
    # the parts of a clock
    "HOUR": _is_hour,
    "MINUTE": lambda t, spec: _is_whole(t) and 0 <= t.value <= 59,
    # es "las tres cero cinco"
    "MINZERO": lambda t, spec: t.is_number and t.value == 0,
    # ca "dos quarts de deu"; the resolver refuses a count above three
    "QUARTS": lambda t, spec: t.is_number and 0 <= t.value <= 9,
    "FRACTION": lambda t, spec: t.text in spec.clock_fractions,
    # nl "vijf voor half vier": a half that stands before its hour
    "HALF": lambda t, spec: (spec.conventions.bare_half_to
                             and spec.clock_fractions.get(t.text) == 30),
    "CLOCKMIN": lambda t, spec: t.text in spec.clock_dir_minutes,
    "CLOCKDIR": lambda t, spec: t.text in spec.clock_dirs,
    "CLOCKTO": lambda t, spec: spec.clock_dirs.get(t.text, 0) < 0,
    "MERIDIEM": lambda t, spec: t.text in spec.meridiems,
    "LANDMARK": lambda t, spec: t.text in spec.clock_landmarks,
    "HOURSPAN": lambda t, spec: t.text in spec.connectors.get("hour_span", ()),
    "ZONE": _is_zone,
    # units
    "UNIT": lambda t, spec: t.text in spec.units,
    "USG": lambda t, spec: t.text in spec.singular_units,
    # "the 5th day of 2020".  A week or a quarter of a year has a construction
    # of its own.
    "DMUNIT": lambda t, spec: spec.units.get(t.text) in ("day", "month"),
    # "the day after christmas"
    "DAYUNIT": lambda t, spec: spec.units.get(t.text) == "day",
    "SCOPE_UNIT": _is_scope_unit,
    "SEL_UNIT": lambda t, spec: (t.text in spec.scope_units
                                 or t.text in spec.units),
    # pt "século XII"; "anno" and "semana" are no such unit
    "CMUNIT": lambda t, spec: (spec.scope_units.get(t.text)
                               in ("century", "millennium")),
    # vi "thập kỷ 1990"
    "DCUNIT": lambda t, spec: spec.scope_units.get(t.text) == "decade",
    "QUANT": lambda t, spec: t.text in spec.quantifiers,
    # days, months and the words that place them
    "DAY_WORD": lambda t, spec: t.text in spec.named_days,
    "WEEKDAY": lambda t, spec: t.text in spec.weekdays,
    "WEEKDAYFULL": lambda t, spec: t.text in spec.weekday_full,
    "WEEKEND": lambda t, spec: t.text in spec.weekend_words,
    "BDAY": lambda t, spec: (t.text in spec.connectors.get("business", ())
                             or t.text in spec.connectors.get("weekday", ())),
    "MONTH": lambda t, spec: t.text in spec.months,
    "CAL_MONTH": lambda t, spec: any(
        t.text in months for months in spec.calendar_months.values()),
    "HOLIDAY": lambda t, spec: t.text in spec.holidays,
    "MARKER": lambda t, spec: t.text in spec.directions,
    "DIRECTION_MARKER": lambda t, spec: t.text in spec.directions,
    "REL_MARKER": lambda t, spec: t.text in spec.rel_markers,
    "WEEK_IDIOM": lambda t, spec: week_idiom_weeks(t, spec) is not None,
    "EVERY": lambda t, spec: t.text in spec.connectors.get("every", ()),
    # "the second-to-last friday"
    "NTOLAST": lambda t, spec: t.text in spec.connectors.get("ordlast", ()),
    "PENULT": lambda t, spec: t.text in spec.connectors.get("penult", ()),
    "DAYPART": lambda t, spec: t.text in spec.dayparts,
    "DPDEIX": lambda t, spec: t.text in spec.daypart_deictics,
    "SEASON": lambda t, spec: t.text in spec.seasons,
    "EVENT": lambda t, spec: t.text in spec.solar_events,
    "SOLARQUAL": lambda t, spec: t.text in spec.solar_quals,
    # cycles, reigns and the Roman calendar
    "CYCLE_DAY": lambda t, spec: t.text in spec.cycle_positions,
    "ERANAME": lambda t, spec: t.text in spec.regnal_names,
    "ARCHON": lambda t, spec: t.text in spec.archon_names,
    "ANCHOR_DAY": lambda t, spec: t.text in spec.roman_anchors,
    "PRIDIE": lambda t, spec: t.text in spec.connectors.get("pridie", ()),
    # decades, named periods and deep time
    "DECADE": lambda t, spec: t.text in spec.decade_words,
    "DNUM": _is_decade_number,
    "PERIOD": lambda t, spec: t.text in spec.periods,
    "PART": lambda t, spec: t.text in spec.period_parts,
    "SCALE": lambda t, spec: t.text in spec.scales,
}


def _bind(element: SlotElement, token: Token, spec: LangSpec) -> bool:
    if element.is_slot:
        return SLOTS[element.name](token, spec)
    return token.text in spec.connectors.get(element.name, ())


def _counted_refused_unit_before(tokens: Tuple[Token, ...], start: int,
                                 spec: LangSpec) -> bool:
    """Is there a counted ``daypart_counted_ambiguous`` unit before ``start``?"""
    ambiguous = spec.connectors.get("daypart_counted_ambiguous", frozenset())
    if not ambiguous:
        return False
    k = start - 1
    if k >= 0 and not tokens[k].is_number and tokens[k].text not in ambiguous:
        k -= 1          # step over the genitive linker
    return (k >= 1 and tokens[k].is_number
            and tokens[k - 1].text in ambiguous)


def _follows_day(tokens, index: int, spec) -> bool:
    """Does the day-part word at ``index`` come right after a day?

    The day is a day word: Danish "i morgen tidlig".  When the part is itself
    a day word, only a weekday makes it the part: Bokmål "lørdag morgen" is
    Saturday morning, and "morgen" alone is tomorrow.
    """
    if index == 0:
        return False
    day = tokens[index - 1].text
    if tokens[index].text in spec.named_days:
        return day in spec.weekdays and not tokens[index].break_before
    return day in spec.named_days


def _day_before(tokens: Tuple[Token, ...], at: int) -> bool:
    """Whether the day of a date stands right before the month word at ``at``.

    An ordinal is a day ("5. pro").  A plain number from 1 to 31 is one only
    in "24-pro", "24/pro" and before a year of four digits ("24 pro 2024"): cs
    "v 5 pro 2 osoby" is "at 5 for 2 people".
    """
    if at == 0:
        return False
    day, month = tokens[at - 1], tokens[at]
    if day.ordinal:
        return True
    if not day.is_number or day.value not in range(1, 32):
        return False
    if (day.trailing_hyphen or day.trailing_symbol) \
            and month.char_start == day.char_end + 1:
        return True
    year = tokens[at + 1] if at + 1 < len(tokens) else None
    return (year is not None and year.is_number and len(year.raw) == 4
            and not month.break_before and not year.break_before)


def _named_day_homograph(tokens: Tuple[Token, ...], index: int,
                         spec: LangSpec) -> bool:
    """Is the day-part word at ``index`` a named day that a noun owns?

    True after "<determiner> <noun> <of_bare>": "la fiesta de mañana" is
    tomorrow's.  After a verb, "muy" or at the start it is the adverb
    (Diccionario Vox, «mañana» sense 5: "de mañana loc. adv. Al amanecer, en
    las primeras horas del día"; sense 7: "muy de mañana loc. adv. Muy
    temprano, de madrugada").
    """
    if (index < 2 or tokens[index].text not in spec.named_days
            or tokens[index - 1].text not in spec.connectors.get("of_bare", ())):
        return False
    owner = tokens[index - 2]
    possessive = spec.connectors.get("possessive", ())
    if index == 2:
        if possessive or owner.text in spec.connectors.get("degree", ()):
            return False
    else:
        # step back over "<noun> of_bare" pairs: "el partido de fútbol de mañana"
        head = index - 3
        while head >= 2 and tokens[head].text in spec.connectors.get(
                "of_bare", ()):
            head -= 2
        if (tokens[head].text not in spec.connectors.get("article", ())
                and tokens[head].text not in possessive
                and tokens[head].text not in spec.connectors.get(
                    "article_contracted", ())):
            return False
    return not (owner.is_number or owner.text in spec.named_days
                or owner.text in spec.weekdays or owner.text in spec.dayparts
                or owner.text in spec.clock_landmarks
                or owner.text in spec.clock_fractions
                or owner.text in spec.connectors.get("oclock", ()))


def _counted_plural_daypart(tokens: Tuple[Token, ...], index: int,
                            spec: LangSpec) -> bool:
    """Is the plural day-part word at ``index`` counted, not a part of the day?"""
    if tokens[index].text not in spec.connectors.get("daypart_plural",
                                                     frozenset()):
        return False
    if index > 0 and tokens[index - 1].is_number:
        return True
    return _connector_span("daypart_plural_after", tokens, index + 1,
                           spec) > 0


def week_idiom_weeks(token: Token, spec: LangSpec) -> Optional[int]:
    """The weeks a spelled week-idiom numeral adds ("huit" -> 1), or ``None``. Digits are
    no idiom: the locution is attested with the spelled numeral only."""
    said = (token.mention.text if token.mention is not None
            else token.text).lower()
    return spec.week_idioms.get(said) if said.isalpha() else None


#: The constructions whose number is a length, which a fraction can count.  Every
#: other one numbers a year, a week, a quarter or a run of whole periods.
_FRACTION_COUNTS = frozenset({
    "relative_offset", "named_day_offset_from", "named_day_span_idiom",
    "unit_ago_weekday", "deep_time"})


def _digit_week_numeral(token: Token, spec: LangSpec) -> bool:
    """A digit count that spells an idiom numeral ("8" for "huit"): the numerals count the
    day named as day one, so they are 7 x weeks + 1."""
    return (token.is_number and token.mention is None
            and token.value is not None and float(token.value).is_integer()
            and int(token.value) in {7 * w + 1
                                     for w in spec.week_idioms.values()})


def week_idiom_state(tokens: Tuple[Token, ...], i: int,
                     spec: LangSpec) -> Optional[str]:
    """What the week idiom ("jeudi en huit") that may open at ``i`` is.

    ``None``: no idiom opens there.  ``"unit"``: a unit word follows ("en huit
    heures" counts hours).  ``"ok"``: the idiom ends the text, or a break, a
    listed follower, a day part, a meridiem or a clock follows.  ``"open"``:
    anything else, e.g. the noun the numeral counts ("en huit manches") or a
    digit numeral ("jeudi en 8"), which no source attests.
    """
    if not spec.week_idioms or i < 1 or i + 1 >= len(tokens):
        return None
    if tokens[i].text not in spec.connectors.get("week_idiom_in", frozenset()):
        return None
    num = tokens[i + 1]
    digit = _digit_week_numeral(num, spec)
    if week_idiom_weeks(num, spec) is None and not digit:
        return None
    j = i - 1
    if j >= 1 and tokens[j].text in spec.rel_markers:
        j -= 1
    if not (tokens[j].text in spec.weekdays
            or tokens[j].text in spec.named_days):
        return None
    if any(t.break_before for t in tokens[j + 1:i + 2]):
        return None
    if i + 2 < len(tokens) and tokens[i + 2].text in spec.units:
        return "unit"
    if digit:
        return "open"
    if i + 2 >= len(tokens):
        return "ok"
    nxt = tokens[i + 2]
    if not (nxt.break_before or ":" in nxt.text
            or nxt.text in spec.week_idiom_follow
            or nxt.text in spec.dayparts or nxt.text in spec.meridiems):
        return "open"
    joins = spec.week_idiom_join
    ins = spec.connectors.get("week_idiom_in", frozenset())
    for k in range(i + 2, len(tokens) - 2):
        if tokens[k].sentence_break_before:
            break
        # "et en quinze minutes" counts minutes: a numeral before a unit word
        # is no second idiom
        if (tokens[k].text in joins and tokens[k + 1].text in ins
                and (week_idiom_weeks(tokens[k + 2], spec) is not None
                     or _digit_week_numeral(tokens[k + 2], spec))
                and not (k + 3 < len(tokens)
                         and tokens[k + 3].text in spec.units)):
            return "open"
    return "ok"


def _connector_span(name: str, tokens: Tuple[Token, ...], ti: int,
                    spec: LangSpec) -> int:
    """Longest run of tokens from ``ti`` matching a connector surface."""
    surfaces = spec.connectors.get(name)
    if not surfaces or ti >= len(tokens):
        return 0
    targets, longest = _connector_targets(surfaces)
    best = 0
    run = ""
    for k in range(ti, len(tokens)):
        run = tokens[k].text if not run else f"{run} {tokens[k].text}"
        if len(run) > longest:
            break
        if run in targets:
            best = k - ti + 1
    return best


@lru_cache(maxsize=None)
def _connector_targets(surfaces: frozenset) -> Tuple[frozenset, int]:
    """The surfaces of a connector as :func:`_connector_span` compares them, and the length
    of the longest."""
    targets = frozenset(filter(None, (" ".join(s.lower().replace(".", " ").split())
                                      for s in surfaces)))
    return targets, max(map(len, targets), default=0)


def joins_no_hours(tokens: Tuple[Token, ...], last: int, spec: LangSpec,
                   in_band: bool = False) -> bool:
    """Whether the bare number at ``last`` ends a range that has no clock.

    A range of days, with a range word that takes the masculine article and
    numbers that rise: es "del 10 al 12".  Or a count, in two frames: "10 to 12
    people" and "between 10 and 12 people".  No word before the count names an
    hour or opens a clock: up to the start of the clause, or beside the range
    word that stands before the first number.

    ``in_band`` says that a part of the day outside ``tokens`` frames the range,
    so its numbers are no days."""
    first = last - 1
    while first >= 0 and not tokens[first].is_number:
        first -= 1
    if first < 0 or any(t.break_before for t in tokens[first + 1:last + 1]):
        return False
    start = first
    while start and not tokens[start].break_before:
        start -= 1
    lead = [t.text for t in tokens[start:first]]
    before = lead[-1] if lead else ""
    joined = " ".join(t.text for t in tokens[first + 1:last])
    words = spec.connectors
    if " ".join(lead[-2:]) in words.get("since", ()) and len(lead) > 1:
        # ca "des de 2 al 4": without the range, "des" is December (#2185)
        return False
    after = ("" if last + 1 == len(tokens) or tokens[last + 1].break_before
             else tokens[last + 1].text)
    if (not in_band and joined in words.get("day_range_to", ())
            and before in words.get("from", ())
            and before not in spec.hour_leads
            # it "dal 10 al 12 mattina", es "del 10 al 12 de la mañana": hours
            and after not in {*spec.meridiems, *spec.dayparts, *words.get("of", ())}
            and tokens[first].value < tokens[last].value):
        return True
    if after not in spec.counted_noun:
        return False
    between = before in words.get("between", ())
    if joined in spec.hour_leads or not (
            joined in words.get("to", ())
            or between and joined in words.get("and", ())):
        return False
    led = between or before in words.get("from", ())
    if before in words.get("article", ()) and not led:
        return False
    clock = spec.hour_leads.union(words.get("at", ()), words.get("oclock", ()))
    # "at the party tomorrow from 10 to 12 people": "from" cuts the "at" off
    return not any(w in clock or spec.units.get(w) == "hour"
                   for w in (lead[-2:] if led else lead))


#: an hour after a preposition that opens no clock on its own: "на 6 утра"
_PART_OF_DAY_ORDERS = frozenset({"na HOUR MERIDIEM ZONE?",
                                 "by HOUR MERIDIEM ZONE?",
                                 "hour_approx HOUR MERIDIEM ZONE?"})


def alarm_marker_span(tokens: Tuple[Token, ...],
                      spec: LangSpec) -> Optional[Tuple[int, int]]:
    """The first alarm noun with its preposition in ``tokens`` (``marker_alarm_at.voc``),
    as the index of its first token and its length."""
    tokens = tuple(tokens)
    for i in range(len(tokens)):
        n = _connector_span("alarm_at", tokens, i, spec)
        if n:
            return i, n
    return None


def is_alarm_bare_range(left: Tuple[Token, ...],
                        spec: LangSpec) -> bool:
    """Whether the left side of a split at "to" is an alarm marker and one bare number:
    "alarm for 20" in "alarm for 20 to 8"."""
    marker = alarm_marker_span(left, spec)
    if marker is None:
        return False
    rest = tuple(left)[sum(marker):]
    return len(rest) == 1 and rest[0].is_number


def _day_cue_follows(tokens: Tuple[Token, ...], end: int,
                     spec: LangSpec) -> bool:
    """Whether a meridiem word reads with a second hour right after this bare hour: "alarm
    for 7 or 8 pm", "7 or 8 in the morning"."""
    if (end + 1 >= len(tokens) or tokens[end].break_before
            or tokens[end].text not in spec.alarm_joiners
            or not tokens[end + 1].is_number):
        return False
    for offset, token in enumerate(tokens[end + 2:end + 5]):
        if token.break_before:
            break
        if token.text in spec.meridiems:
            # A meridiem word that is also a date word ("mañana") reads as the
            # date word right after the second hour, so it stops the window
            # there; behind another word it is the meridiem.
            if offset == 0 and (token.text in spec.named_days
                                or token.text in spec.weekdays):
                return False
            return True
        if token.text in spec.named_days or token.text in spec.weekdays:
            return False
    return False


def _alarm_hour_goes_on(tokens: Tuple[Token, ...], end: int,
                        spec: LangSpec) -> bool:
    """Whether the words after the hour of an "alarm for <hour>" reading make it a length
    or leave minutes unread: a unit ("10 minutes"), a word that adds to a count
    (``marker_alarm_length.voc``: "10 more minutes"), a number, a clock fraction or
    direction, or any word before a second counted unit ("10 through 15 minutes")."""
    if end >= len(tokens):
        return False
    word = tokens[end].text
    second = tokens[end + 1:end + 3]
    return (word in spec.units
            or word in spec.connectors.get("alarm_length", frozenset())
            or tokens[end].is_number
            or word in spec.clock_fractions or word in spec.clock_dirs
            or word in spec.clock_dir_minutes
            or (len(second) == 2 and second[0].is_number
                and second[1].text in spec.units))


def _minutes_close_clause(tokens: Tuple[Token, ...], end: int) -> bool:
    """Whether the words from ``end`` are the minutes of a clock and close
    the clause: "las tres treinta", "as tres cero cinco".  A minute under ten
    has its zero.  A number before another word can count that word ("a las
    3 20 personas")."""
    if end >= len(tokens) or tokens[end].break_before:
        return False
    zero = (tokens[end].is_number and tokens[end].value == 0
            and end + 1 < len(tokens) and not tokens[end + 1].break_before)
    end += zero
    minute = tokens[end]
    if (not minute.is_number or minute.ordinal
            or minute.trailing_currency or minute.trailing_percent
            or minute.value not in (range(1, 10) if zero else range(10, 60))):
        return False
    return end + 1 == len(tokens) or tokens[end + 1].break_before


def _meridiem_binds(tokens: Tuple[Token, ...], ti: int,
                    spec: LangSpec) -> bool:
    """Whether the part-of-day word at ``ti`` can set a clock's meridiem."""
    if tokens[ti].sentence_break_before:
        return False
    if tokens[ti].text not in spec.connectors.get("meridiem_after_deixis",
                                                  frozenset()):
        return True
    return ti > 0 and tokens[ti - 1].text in spec.connectors.get(
        "thisdeixis", frozenset())


def _dotted_meridiem_ends(tokens: Tuple[Token, ...], ti: int,
                          slots: Dict[str, Token]) -> bool:
    """Whether the dot before ``ti`` closes a dotted meridiem ("p.m. EST").

    A code after any other sentence end is no zone ("às 18h. EST de
    Setúbal", "às 6 da tarde. EST é a sigla").
    """
    meridiem = slots.get("MERIDIEM")
    return (ti > 0 and meridiem is tokens[ti - 1]
            and all(len(letter) == 1 for letter in meridiem.text.split()))


def _walk(elements: Tuple[SlotElement, ...], tokens: Tuple[Token, ...],
          ei: int, ti: int, spec: LangSpec,
          slots: Dict[str, Token]) -> Optional[Tuple[int, Dict[str, Token]]]:
    """The single longest completion of ``elements`` from token ``ti``."""
    if ei == len(elements):
        return (ti, dict(slots))
    el = elements[ei]
    best: Optional[Tuple[int, Dict[str, Token]]] = None

    def consider(cand: Optional[Tuple[int, Dict[str, Token]]]) -> None:
        nonlocal best
        # strict ``>`` keeps the earlier branch on a tie (first-maximal)
        if cand is not None and (best is None or cand[0] > best[0]):
            best = cand

    if el.is_slot:
        # "march 15th, 31 bc": before its era any number is a year
        era_year = (el.name == "YEAR" and ti + 1 < len(tokens)
                    and tokens[ti].is_number
                    and _is_era_marker(tokens[ti + 1], spec)
                    and any(e.name == "ERA" for e in elements[ei + 1:]))
        if (ti < len(tokens) and (era_year or _bind(el, tokens[ti], spec))
                and (el.name != "MERIDIEM"
                     or _meridiem_binds(tokens, ti, spec))
                and (el.name != "ZONE" or not tokens[ti].sentence_break_before
                     or _dotted_meridiem_ends(tokens, ti, slots))):
            bound = dict(slots)
            bound["CLOCKDIR" if el.name == "CLOCKTO" else el.name] = tokens[ti]
            consider(_walk(elements, tokens, ei + 1, ti + 1, spec, bound))
            # A digit ordinal the language writes with a hyphenated inflectional
            # suffix ("5-е", "2-го") tokenises as the number plus a stray suffix
            # letter; absorb that trailing suffix so the numeral binds its
            # day-of-month / Nth-weekday slot exactly as the spelled ordinal
            # ("второе") does.
            suffixes = spec.connectors.get("ordinal_suffix")
            if (suffixes and tokens[ti].is_number
                    and ti + 1 < len(tokens)
                    and tokens[ti + 1].text in suffixes):
                if el.name == "HOUR":
                    bound[el.name] = replace(tokens[ti], ordinal=True)
                consider(_walk(elements, tokens, ei + 1, ti + 2, spec, bound))
    else:
        consumed = _connector_span(el.name, tokens, ti, spec)
        if (consumed and el.name == "bc"
                and _connector_span("bc_name", tokens, ti, spec) == consumed
                and not name_joins(
                    tokens, ti, ti + consumed, ei == 0,
                    spec.connectors.get("at", frozenset())
                    - spec.connectors.get("in", frozenset()),
                    spec.connectors.get("article", frozenset()))):
            consumed = 0
        # "Wake me at 7. This evening I go out": a today word in the next
        # sentence does not join the clock before it.
        if consumed and not (el.name == "thisdeixis"
                             and tokens[ti].sentence_break_before):
            consider(_walk(elements, tokens, ei + 1, ti + consumed, spec,
                           slots))
    if el.optional:
        consider(_walk(elements, tokens, ei + 1, ti, spec, slots))
    return best


def _stands_alone(tokens: Tuple[Token, ...], start: int, end: int,
                  spec: LangSpec) -> bool:
    """Whether the numbers ``tokens[start:end]`` form a date of their own."""
    # a folded number loses its break flag, so the gap in characters must be
    # the one space of a plain run
    if any(t.char_start - p.char_end != 1
           for p, t in zip(tokens[start:end], tokens[start + 1:end])):
        return False
    connectors = spec.connectors
    cue = False
    if start > 0 and not tokens[start].break_before:
        prev = tokens[start - 1]
        if prev.is_number or prev.text in connectors.get(
                "spoken_date_refused_after", frozenset()):
            return False
        cue = prev.text in connectors.get("spoken_date_cue", frozenset())
    if end == len(tokens) or tokens[end].break_before:
        return True
    # dictation speaks its punctuation ("punto", "due punti"), a break
    if _connector_span("spoken_punctuation", tokens, end, spec):
        return True
    nxt = tokens[end].text
    if cue:
        # a unit before a number is a clock ("ore dieci"), not a count
        unit_count = nxt in spec.units and not (
            end + 1 < len(tokens) and tokens[end + 1].is_number)
        return not (tokens[end].is_number or unit_count
                    or nxt in connectors.get("spoken_date_refused_next",
                                             frozenset()))
    return nxt in connectors.get("spoken_date_follow", frozenset())


class ConstructionMatcher:
    """Runs a compiled table over a token stream."""

    def _closed_day(self, tokens, start, end, num, clocked) -> bool:
        """Whether a day with no month ("el día 14") is a date and not a count,
        a score or a day of something else.  ``clocked`` is a day with no word
        for "day", which ``_has_clock`` looks at too."""
        if (num.break_before or num.trailing_symbol or num.trailing_currency
                # "le 1er" is a day, "le premier" can be the first train
                or clocked and num.ordinal and (num.value != 1 or num.spelled)
                # "cada dia menys el 24", "no el 24"
                or clocked and start > 0 and not tokens[start].break_before
                and tokens[start - 1].text in self._day_excluders):
            return False
        if (not clocked and start > 0 and not tokens[start].break_before
                and tokens[start - 1].text in self.spec.day_blockers):
            return False
        if end >= len(tokens) or tokens[end].break_before:
            return True

        def at(phrase):
            words = phrase.split()
            got = [t.text for t in tokens[end:end + len(words)]]
            return end + len(words) if got == words else None

        if any(at(p) is not None for p in self.spec.day_followers):
            return True
        return any(
            (i := at(p)) is not None and i < len(tokens)
            and (tokens[i].is_number or _CLOCK.fullmatch(tokens[i].text))
            for p in self.spec.day_leads)

    def _has_other_date(self, tokens, day, cands) -> bool:
        """Whether the sentence of a numbered day has a date that the number
        only repeats or cannot join: "demain soir le 2 à 20h", "le 25 à 20h
        pour noël", "le mois prochain le 24 à 20h", "en juillet le 24 à 20h"."""
        others = [c.match for c in cands]
        front = min([day.span[0]] + [
            m.span[0] for m in others if m.construction == "daypart_ref"
            and m.span[1] == day.span[0]])
        dated = [m.span for m in others
                 if m.construction == "calendar_date" and "DAY" in m.slots]
        for m in others:
            if m.construction == "rel_period" and "REL_MARKER" in m.slots:
                other = (self.spec.rel_markers[m.slots["REL_MARKER"].text]
                         and self.spec.units.get(m.slots["UNIT"].text)
                         in ("week", "month", "year"))
            elif m.construction == "holiday_ref":
                other = True
            elif m.construction in ("named_day", "relative_offset"):
                other = m.span[1] in (front - 1, front)   # "demà al vespre"
            else:   # a month with no day of its own
                other = (m.construction == "calendar_date" and "MONTH" in m.slots
                         and not any(lo <= m.span[0] and m.span[1] <= hi
                                     for lo, hi in dated))
            if other and not any(
                    t.sentence_break_before
                    for t in tokens[min(m.span[1], day.span[1]):
                                    max(m.span[0], day.span[0]) + 1]):
                return True
        return False

    def _has_clock(self, tokens, day, cands) -> bool:
        """Whether a clock stands beside a day that is its article and number
        alone: "le 24 à 23h", "à 23h le 24", and not "le 24" or "le 8 à 9"."""
        start, end = day.span
        for clock in (c.match for c in cands
                      if c.match.construction == "clock_time"):
            first, last = clock.span
            # "a las 12 plantas": a locale that lists no word that may follow
            # an hour needs the hour word ("23h")
            if ((last == start and not tokens[start].sentence_break_before
                     or first in (end, end + 1)
                     and not tokens[end].sentence_break_before
                     and tokens[end].text not in self._range_words)
                    # "le 5 à 23h vendredi"
                    and not any(t.text in self._clocked_blockers
                                for t in tokens[last:last + 1])
                    and (not _is_bare_hour(clock) or self.spec.clock_follow
                         and self._clock_ends(tokens, last))):
                return True
        return False

    def _names_the_day(self, tokens, end) -> bool:
        """Whether the number before ``end`` is the day of "friday the 13th".

        Behind it stands nothing, punctuation, a clock ("at 6", "evening") or one
        more day ("and monday the 16th"). An ordinal behind it must be a
        day by the same rule: "monday 1st and 2nd period" and "montag 1./2.
        stunde" name no day. Nor does "friday the 13th, november"."""
        while end < len(tokens):
            at = end
            while at < len(tokens) and tokens[at].text in self._day_joins:
                at += 1
            apart = tokens[end].break_before
            if at == len(tokens) or not (tokens[at].ordinal
                                         or tokens[at].raw.endswith(".")):
                break
            if not (apart or at > end):
                return False
            end = at + 1
        else:
            return True
        if apart:
            return tokens[end].text not in self.spec.months
        if any(t.text in self._day_names for t in tokens[end:at]):
            return True
        if at == len(tokens):
            return False
        if tokens[at].text in self.spec.dayparts:
            return True
        return (at > end and tokens[at - 1].text in self._lead_words
                and (tokens[at].is_number or tokens[at].text[0].isdigit()
                     or tokens[at].text in self._clock_words))

    def _beside_named_day(self, tokens, start) -> bool:
        """"tomorrow, thursday the 5th at 8", pl "jutro, w czwartek 5. o 8"."""
        if start > 1 and tokens[start - 1].text in self.spec.connectors.get("at", ()):
            start -= 1
        return start > 0 and tokens[start - 1].text in self.spec.named_days

    def __init__(self, compiled: CompiledSpec):
        self.compiled = compiled
        self.spec = compiled.spec
        connectors = self.spec.connectors
        clock = self.spec.construction_flags.get("clock_time", {})
        self._lead_orders = frozenset(clock.get("lead_orders", ()))
        self._article_free_orders = frozenset(
            clock.get("article_free_orders", ()))
        self._hour_word_orders = frozenset(clock.get("hour_word_orders", ()))
        self._alone_orders = frozenset(clock.get("alone_orders", ()))
        # a minute under ten has its zero: "ноль пять"
        self._zero_minutes = clock.get("minute_needs_zero", False)
        self._closed_orders = frozenset(self.spec.construction_flags.get(
            "month_day_ref", {}).get("closed_orders", ()))
        # the closed orders whose day has no word for "day" (``_has_clock``)
        self._clocked_orders = frozenset(
            o for o in self._closed_orders if o.startswith("day_article"))
        self._day_excluders = (self.spec.day_excluders
                               | self.spec.exclusion_triggers)
        # "le 5 à 23h vendredi": no reader has a rule for the two days
        self._clocked_blockers = frozenset(self.spec.weekdays).union(
            self.spec.named_days)
        self._range_words = frozenset().union(*(
            connectors.get(k, ()) for k in ("from", "since", "until")))
        # the locale reads "HOUR minutes" with no part of the day
        self._bare_minutes = any("MERIDIEM" not in raw and "MINUTE" in raw
                                 for raw in self._lead_orders)
        self._counted_parts = frozenset(
            entry.split()[1] for entry in self.spec.counted_meridiem_hours)
        self._lead_words = frozenset().union(
            self.spec.weekdays, self.spec.named_days,
            *(connectors.get(k, ()) for k in _CLOCK_LEADS))
        self._day_joins = self._lead_words.union(
            *(connectors.get(k, ()) for k in ("and", "article")))
        self._day_names = frozenset(self.spec.weekday_full).union(self.spec.named_days)
        self._clock_words = frozenset().union(
            self.spec.clock_landmarks, self.spec.clock_fractions)
        self._counted = self.spec.counted_noun.union(
            self.spec.counted_dose, self.spec.months) - self.spec.counted_one
        # plural surfaces of the period nouns: units, weekends, quarters
        self._plural_periods = frozenset(self.spec.plural_units) | frozenset(
            word
            for key in ("weekend", "quarter_word")
            for word in connectors.get(key, ())
            if word.endswith("s") and word[:-1] in connectors.get(key, ()))

        # what each order needs somewhere in the utterance before a walk can
        # bind it: its required literal connectors and a required month
        self._needs = [self._order_needs(order)
                       for _p, _n, order in compiled.table]

    def _order_needs(self, order):
        """``(connector heads, needs month, needs clock, count of numbers)`` for
        one order."""
        heads = []
        needs_month = False
        needs_clock = False
        needs_numbers = 0
        spec = self.spec
        slot_words = {"WEEKDAY": spec.weekdays,
                      "WEEKDAYFULL": spec.weekday_full,
                      "REL_MARKER": spec.rel_markers}
        for el in order.elements:
            if el.optional:
                continue
            if el.is_slot:
                needs_month = needs_month or el.name == "MONTH"
                needs_clock = needs_clock or el.name == "CLOCK"
                needs_numbers += el.name in ("SPDAY", "SPMONTH", "SPYEAR",
                                                  "SPDAYMONTH")
                if el.name in slot_words:
                    heads.append(frozenset(slot_words[el.name]))
                continue
            surfaces = self.spec.connectors.get(el.name)
            if not surfaces:
                continue
            targets, _ = _connector_targets(surfaces)
            heads.append(targets | {t.split(" ", 1)[0] for t in targets})
        return tuple(heads), needs_month, needs_clock, needs_numbers

    def _live_orders(self, tokens):
        """The orders whose required words, months and numbers are all in the
        text: no other order can match anywhere."""
        texts = {t.text for t in tokens} | {t.text.split(" ", 1)[0]
                                            for t in tokens}
        has_month = any(t.text in self.spec.months for t in tokens)
        has_clock = any(_CLOCK.fullmatch(t.text) for t in tokens)
        numbers = sum(spoken_value(t) is not None for t in tokens)
        return [entry for entry, (heads, needs_month, needs_clock,
                                  needs_numbers)
                in zip(self.compiled.table, self._needs)
                if (has_month or not needs_month)
                and (has_clock or not needs_clock)
                and numbers >= needs_numbers
                and not any(texts.isdisjoint(h) for h in heads)]

    def _candidates(self, tokens: Tuple[Token, ...]) -> List[MatchCandidate]:
        """Every reading that no rule of ``_REFUSALS`` refuses."""
        out: List[MatchCandidate] = []
        fractions = []
        clocked_days = []
        for precedence, name, order in self._live_orders(tokens):
            rules = self._EVERY_CONSTRUCTION + self._REFUSALS.get(name, ())
            kept = clocked_days if order.raw in self._clocked_orders else out
            for start in range(len(tokens)):
                best = _walk(order.elements, tokens, 0, start, self.spec, {})
                if best is None or best[0] == start:
                    continue
                end, slots = best
                if ("NUM" in slots and name not in _FRACTION_COUNTS
                        and slots["NUM"].value % 1):
                    fractions.append((start, end))
                    continue
                for refuses in rules:
                    if refuses(self, tokens, start, end, slots, order.raw):
                        break
                else:
                    kept.append(MatchCandidate(
                        Match(name, (start, end), slots,
                              calendar=self._calendar_of(slots)),
                        precedence))
        out = self._drop_outer_months(tokens, out)
        # "les 2,5 dernières semaines" is no single last week
        out = [c for c in out
               if c.match.construction not in ("rel_period", "weekend_ref")
               or not any(lo <= c.match.span[0] and c.match.span[1] <= hi
                          for lo, hi in fractions)]
        out = self._flag_place_names(tokens,
                                     self._flag_counted_hours(tokens, out))
        return out + [d for d in clocked_days
                      if self._has_clock(tokens, d.match, out)
                      and not self._has_other_date(tokens, d.match, out)]

    def _calendar_of(self, slots) -> Optional[str]:
        """The calendar of a month name, or the key and the source of a holiday
        for ``explain``."""
        if "CAL_MONTH" in slots:
            return _calendar_for_surface(self.spec, slots["CAL_MONTH"].text)
        if "HOLIDAY" in slots:
            key = self.spec.holidays[slots["HOLIDAY"].text]
            return f"{key} <{self.spec.holiday_sources.get(key, '')}>"
        return None

    def _drop_outer_months(self, tokens, cands):
        """``cands`` without "next month friday" in "next month friday evening":
        the evening is that of the friday, and the month is a reading of its
        own."""
        spec = self.spec
        times = {c.match.span[0] for c in cands
                 if c.match.construction in ("clock_time", "daypart_ref")}
        joins = {w for key in ("at", "article", "in", "during")
                 for w in spec.connectors.get(key, ())}

        def leads_a_time(match):
            end = match.span[1]
            if (match.construction != "weekday_of_week"
                    or spec.units.get(match.slots["UNIT"].text) == "week"
                    or tokens[end - 1] is not match.slots["WEEKDAYFULL"]):
                return False
            while (end not in times and end < len(tokens)
                   and tokens[end].text in joins):
                end += 1
            return end in times

        return [c for c in cands if not leads_a_time(c.match)]

    # A rule tells that a match, ``tokens[start:end]`` with its ``slots``, is no
    # reading.  ``raw`` is the text of its order.  ``_REFUSALS``, behind the
    # rules, lists them by construction.

    # -- every construction --------------------------------------------------

    def _month_lacks_its_day(self, tokens, start, end, slots, raw):
        """cs "pro" is December in "5. pro 2026" and "for" elsewhere."""
        return ("MONTH" in slots and slots["MONTH"].text
                in self.spec.connectors.get("month_after_day", ())
                and not _day_before(tokens, slots["MONTH"].index))

    def _month_opens_offset(self, tokens, start, end, slots, raw):
        """A bare month before "after" ("नवंबर पछै") is not that month, nor is
        ca "des" in "des de" (since), where the match holds the "de"."""
        refused = self.spec.connectors.get("month_refused_next")
        return bool(refused and slots
                    and slots.keys() <= {"MONTH", "CAL_MONTH"}
                    and any({b.text, f"{a.text} {b.text}"} & refused
                            for a, b in pairwise(tokens[start:end + 1])))

    def _ends_on_preposed_marker(self, tokens, start, end, slots, raw):
        """pt "deste" always stands before its noun: "a semana deste natal" is
        the week of Christmas, not this week."""
        return tokens[end - 1].text in self.spec.connectors.get(
            "rel_preposed", ())

    def _singular_marker_before_plural(self, tokens, start, end, slots, raw):
        """"the following week" is a date, "the following weeks" is none."""
        marker = (slots["REL_MARKER"].index if "REL_MARKER" in slots
                  else start - 1)
        return (0 <= marker < len(tokens) - 1
                and tokens[marker].text in self.spec.connectors.get(
                    "singular_only", ())
                and tokens[marker + 1].text in self._plural_periods)

    def _minute_is_a_length(self, tokens, start, end, slots, raw):
        """kab "semmus d mraw n ddqayeq" is fifteen minutes."""
        return "MINUTE" in slots and self._counts_minutes(
            tokens, slots["MINUTE"].index + 1)

    def _day_part_is_counted(self, tokens, start, end, slots, raw):
        return "DAYPART" in slots and _counted_plural_daypart(
            tokens, slots["DAYPART"].index, self.spec)

    def _holiday_is_an_adjective(self, tokens, start, end, slots, raw):
        """"have a good friday" is an adjective and a weekday."""
        indefinite = self.spec.connectors.get("holiday_indef")
        if "HOLIDAY" not in slots or not start or not indefinite:
            return False
        words = slots["HOLIDAY"].text.split()
        before = tokens[start - 1]
        return (len(words) > 1 and any(w in self.spec.weekdays for w in words)
                and (before.text in indefinite
                     or before.is_number and before.value == 1))

    def _year_beyond_the_table(self, tokens, start, end, slots, raw):
        """"ramadan 2027" is the Ramadan of 2027 CE and not of 2027 AH."""
        if "CAL_MONTH" not in slots or "YEAR" not in slots:
            return False
        last = _LAST_TABLE_YEAR.get(
            _calendar_for_surface(self.spec, slots["CAL_MONTH"].text))
        return last is not None and int(slots["YEAR"].value) > last

    # -- spoken_numeric_date, iso_week_ref, new_year_ref, calendar_date ------

    def _numbers_go_on(self, tokens, start, end, slots, raw):
        """Three spoken numbers are a date only alone.  A number before them
        makes a phone number, and a noun behind them is counted: "cinque tre
        duemila euro"."""
        return not _stands_alone(tokens, start, end, self.spec)

    def _weeks_are_plural(self, tokens, start, end, slots, raw):
        """"duas semanas de 2026", "the last weeks of 2026"."""
        return any(t.text in self._plural_periods for t in tokens[start:end])

    def _year_counts_a_unit(self, tokens, start, end, slots, raw):
        """"new year 15 minutes" is a length and not the year 2015."""
        return ("YEARANY" in slots and end < len(tokens)
                and (tokens[end].text in self.spec.units
                     or tokens[end].text in self.spec.singular_units))

    def _month_is_a_common_word(self, tokens, start, end, slots, raw):
        return ("MONTH" in slots and "DAY" not in slots and "YEAR" not in slots
                and not self._month_homograph_licensed(
                    tokens, slots["MONTH"].index))

    # -- weekdays ------------------------------------------------------------

    def _opens_week_idiom(self, tokens, start, end, slots, raw):
        """The day of "lundi en huit" is no reading of its own."""
        return week_idiom_state(tokens, end, self.spec) in ("ok", "open")

    def _week_idiom_counts(self, tokens, start, end, slots, raw):
        """"jeudi en huit heures" counts hours, and "en huit manches" can count
        rounds."""
        return week_idiom_state(tokens, end - 2, self.spec) != "ok"

    def _weekday_is_a_week(self, tokens, start, end, slots, raw):
        """"prošle nedelje": the dictionaries give "last week" first, and not
        "last Sunday"."""
        day = slots.get("WEEKDAY") or slots.get("WEEKDAYFULL")
        return day is not None and day.text in self.spec.connectors.get(
            "weekday_week_ambiguous", ())

    def _this_dates_no_weekday(self, tokens, start, end, slots, raw):
        """gl "neste luns": the bare weekday reads instead."""
        return ("REL_MARKER" in slots and slots["REL_MARKER"].text
                in self.spec.connectors.get("this_not_weekday", ()))

    def _neighbour_leaves_weekday_open(self, tokens, start, end, slots, raw):
        """mwr "ईस्टर रै अदीतवार", "काल सोमवार" before the weekday, and a range
        or an offset behind it: "सोमवार सूं", "मंगळवार रै पछै"."""
        words = self.spec.connectors
        behind = words.get("weekday_refused_next", ())
        return (start > 0 and tokens[start - 1].text
                in words.get("weekday_refused_prev", ())
                or any(t.text in behind for t in tokens[end:end + 2]))

    def _weekday_names_a_market(self, tokens, start, end, slots, raw):
        """kab "ssuq l letnayen" is the Monday market."""
        words = self.spec.connectors
        markets = words.get("weekday_market", ())
        return start > 0 and (
            start > 1 and tokens[start - 2].text in markets
            and tokens[start - 1].text in words.get("weekday_link", ())
            or tokens[start - 1].text in markets and "_" in tokens[start].text)

    def _weekday_before_day_word(self, tokens, start, end, slots, raw):
        """"nedelju dana" is an idiom for a week, which no order reads."""
        return end < len(tokens) and self.spec.units.get(
            tokens[end].text) == "day"

    def _weekday_is_an_ordinal(self, tokens, start, end, slots, raw):
        """pt "a segunda dose", "quinta vez": a feminine ordinal before its
        noun."""
        day = slots.get("WEEKDAY") or slots.get("WEEKDAYFULL")
        if day is None or end == len(tokens) or tokens[end].break_before:
            return False
        words, noun = self.spec.connectors, tokens[end].text
        return (day.text in words.get("weekday_ordinal_homonym", ())
                and noun in words.get("ordinal_noun", ())
                or day.text in words.get("weekday_fraction_homonym", ())
                and noun in words.get("fraction_noun", ()))

    def _weekday_is_counted(self, tokens, start, end, slots, raw):
        """ka "ორი კვირა" is two weeks or two Sundays."""
        day = slots.get("WEEKDAY") or slots.get("WEEKDAYFULL")
        return (day is not None and start > 0 and tokens[start - 1].is_number
                and day.text in self.spec.connectors.get(
                    "weekday_counted_ambiguous", ()))

    def _week_in_another_clause(self, tokens, start, end, slots, raw):
        """"friday, next week is busy" has two dates."""
        return any(t.break_before for t in tokens[start + 1:end])

    def _offset_starts_a_recurrence(self, tokens, start, end, slots, raw):
        """"каждый день с четверга", "каждые 2 дня с четверга" start on
        Thursday."""
        if self.spec.units[slots["UNIT"].text] != "day":
            return False
        while start and tokens[start - 1].is_number:
            start -= 1
        return start > 0 and tokens[start - 1].text in self.spec.connectors.get(
            "every", ())

    def _offset_is_a_clock(self, tokens, start, end, slots, raw):
        """"las 8 horas del lunes" is a clock time on Monday."""
        words = self.spec.connectors
        return bool(
            start and self._hour_word_orders and tokens[start].is_number
            and tokens[start - 1].text in self.spec.hour_articles
            and tokens[start + 1].text in words.get("oclock", ())
            and tokens[start + 2].text in words.get("of", ())
            and self._hour_word_holds(tokens, start - 1, start + 2,
                                      tokens[start]))

    # -- rel_period ----------------------------------------------------------

    def _period_before_weekday(self, tokens, start, end, slots, raw):
        """mwr "आगलै हफ्तै सोमवार सूं": the week reads only with its weekday."""
        return bool(
            self.spec.connectors.get("weekday_refused_next")
            and any(t.text in self.spec.weekdays for t in tokens[end:end + 2]))

    def _period_unit_refused(self, tokens, start, end, slots, raw):
        """mwr "मंगळवार रै आगलै दिन" is the day after Tuesday."""
        return "UNIT" in slots and slots["UNIT"].text in (
            self.spec.connectors.get("period_refused_unit", ()))

    def _period_beside_genitive(self, tokens, start, end, slots, raw):
        """mwr "आगलै हफ्तै रै सनीचर" is a day of next week."""
        genitive = self.spec.connectors.get("period_refused_genitive", ())
        return (end < len(tokens) and tokens[end].text in genitive
                or start > 0 and tokens[start - 1].text in genitive)

    def _last_means_final(self, tokens, start, end, slots, raw):
        """pt "o último dia de escola" is the final day of school, not
        yesterday (Priberam s.v. "último", 1: "Que vem ou está depois de
        todos")."""
        return ("REL_MARKER" in slots and slots["REL_MARKER"].text
                in self.spec.connectors.get("ordlast", ())
                and self._final_of(tokens, slots["REL_MARKER"].index, end))

    # -- relative_offset -----------------------------------------------------

    def _count_follows_genitive(self, tokens, start, end, slots, raw):
        """mwr "क्रिसमस रै दो दिन पछै" counts from Christmas, not from now."""
        return start > 0 and tokens[start - 1].text in (
            self.spec.connectors.get("offset_refused", ()))

    def _faz_is_no_past(self, tokens, start, end, slots, raw):
        """pt "faz dois anos" counts back only where it opens a clause.

        Behind a subject "fazer" is to turn an age: "a minha filha faz dez
        anos", and with months "o bebé faz dois meses" (Priberam s.v. "fazer",
        13: "Atingir determinado tempo ou determinada quantidade").  It also
        names the weather: "faz um dia lindo", "faz um dia de sol" (26: "Haver
        determinada condição atmosférica").
        https://dicionario.priberam.org/fazer"""
        spec, words = self.spec, self.spec.connectors
        if ("MARKER" not in slots or "UNIT" not in slots
                or slots["MARKER"].text
                not in words.get("past_clause_initial", ())):
            return False
        marker = slots["MARKER"].index
        unit = spec.units.get(slots["UNIT"].text)
        if unit == "year":
            return marker > 0 and (tokens[marker - 1].text
                                   not in words.get("clause_lead", ()))
        if unit == "month":
            return (marker > 0
                    and not (end < len(tokens) and tokens[end].text
                             in words.get("elapsed_que", ()))
                    and self._subject_opens(tokens, marker))
        if (unit != "day" or "NUM" not in slots or slots["NUM"].value != 1
                or end == len(tokens) or tokens[end].break_before):
            return False
        return (tokens[end].text in words.get("weather_adjective", ())
                or end + 1 < len(tokens)
                and tokens[end].text in words.get("of", ())
                and tokens[end + 1].text in words.get("weather_noun", ()))

    def _one_is_an_article(self, tokens, start, end, slots, raw):
        """"one day of winter" is not "in one day" (``marker_indef_one.voc``)."""
        if ("NUM" not in slots or "UNIT" not in slots or end == len(tokens)
                or slots["UNIT"].index != slots["NUM"].index + 1):
            return False
        words, mention = self.spec.connectors, slots["NUM"].mention
        return (mention is not None
                and mention.text.lower() in words.get("indef_one", ())
                and tokens[end].text in words.get("of", ()))

    def _clause_describes_count(self, tokens, start, end, slots, raw):
        """kab "deg sebɛa wussan i d-yeqqimen": in the seven days that
        remain."""
        return ("UNIT" in slots and end < len(tokens)
                and slots["UNIT"].index == end - 1
                and _connector_span("count_relative", tokens, end,
                                    self.spec) > 0)

    def _direction_on_wrong_side(self, tokens, start, end, slots, raw):
        """pt "dois anos atrás" counts back, and "dois anos em maio" has a
        preposition.  Kabyle "seld sin wussan" and "sin wussan ɣer deffir" are
        sourced with days only, and a postposed one before its count is the
        adverb "back"."""
        if "MARKER" not in slots or "UNIT" not in slots:
            return False
        words, marker, unit = (self.spec.connectors, slots["MARKER"],
                               slots["UNIT"])
        postposed = words.get("postposed_direction", ())
        if (postposed and marker.index > unit.index
                and marker.text not in postposed):
            return True
        return marker.text in words.get("day_count_only", ()) and (
            self.spec.units.get(unit.text) != "day"
            or marker.text in postposed and marker.index < unit.index)

    # -- holiday_ref, scoped_ordinal, month_day_ref --------------------------

    def _marker_opens_a_period(self, tokens, start, end, slots, raw):
        """pt "no Natal este ano" is this year, and "del mes este año" holds a
        month and a year: the marker belongs to the period behind it."""
        head = slots.get("HOLIDAY") or slots.get("SCOPE_UNIT")
        return ("REL_MARKER" in slots and head is not None
                and slots["REL_MARKER"].index > head.index
                and end < len(tokens) and tokens[end].text in self.spec.units)

    def _marker_dates_no_holiday(self, tokens, start, end, slots, raw):
        return ("REL_MARKER" in slots
                and "holiday_postposed" in self.spec.connectors
                and slots["REL_MARKER"].index > slots["HOLIDAY"].index
                and not self._postposed_holiday(tokens, slots, end))

    def _ordinal_is_a_count(self, tokens, start, end, slots, raw):
        """"the last two days of the month" is not the 2nd day of it."""
        return start > 0 and tokens[start - 1].text in self.spec.rel_markers

    def _ordinal_is_an_hour(self, tokens, start, end, slots, raw):
        """be "3 дня" and "трэцяй дня" are 15:00, "трэцяга дня" is the third
        day."""
        return ("SCOPE_UNIT" in slots and bool(self.spec.counted_meridiems)
                and slots["SCOPE_UNIT"].text in self.spec.meridiems
                and (not slots["ORD"].ordinal
                     or is_ordinal_hour(slots["ORD"], self.spec)))

    def _ordinal_is_the_day(self, tokens, start, end, slots, raw):
        """hu "június 5-én, pénteken" is a date and its weekday, "június első
        péntekje" counts Fridays, and a month has five of them at most.  "3 mar
        2019" is a date where "mar" is a weekday too."""
        if "WEEKDAY" not in slots or "ORD" not in slots:
            return False
        number, weekday = slots["ORD"], slots["WEEKDAY"]
        if weekday.index != number.index + 1:
            return False
        if ("MONTH" in slots and slots["MONTH"].index == number.index - 1
                and (weekday.break_before or not number.ordinal
                     or number.value > 5)):
            return True
        return ("GYEAR" in slots and not number.ordinal
                and weekday.text in self.spec.months
                and slots["GYEAR"].index == weekday.index + 1)

    def _ordinal_is_a_fraction(self, tokens, start, end, slots, raw):
        """"a third of the month is gone", "an eighth of March"."""
        return ("ORD" in slots and slots["ORD"].index > 0
                and tokens[slots["ORD"].index - 1].text
                in self.spec.connectors.get("indef", ()))

    def _weekday_lacks_its_day(self, tokens, start, end, slots, raw):
        """"friday the 13th".  A weekday with no extent comes from the other end
        of a range: "friday the 13th to the 15th"."""
        return "WEEKDAYFULL" in slots and (
            slots["WEEKDAYFULL"].char_start is None
            or self._beside_named_day(tokens, start)
            or not self._names_the_day(tokens, end))

    def _day_has_no_month(self, tokens, start, end, slots, raw):
        return raw in self._closed_orders and not self._closed_day(
            tokens, start, end, slots["ORD"], raw in self._clocked_orders)

    # -- daypart_ref ---------------------------------------------------------

    def _day_part_of_unknown_day(self, tokens, start, end, slots, raw):
        """A word one or two before the day part leaves its day open: bn "এক
        কুয়াশাভরা সকালে" (one foggy morning), or a day word with two directions,
        "কাল"."""
        words = self.spec.connectors
        refused = words.get("daypart_refused", ())
        for i in range(max(0, start - 2), start):
            if (i and tokens[i - 1].text in self.spec.weekdays
                    and not (i > 1 and tokens[i - 2].text
                             in words.get("weekday_refused_prev", ()))):
                continue
            said = tokens[i].mention.text if tokens[i].mention else tokens[i].raw
            if said.lower() in refused or i == start - 1 and (
                    tokens[i].text in words.get("daypart_refused_next", ())):
                return True
        return False

    def _day_part_needs_a_day(self, tokens, start, end, slots, raw):
        """es "el llunes de mañana" is Monday morning, and in "a partir de
        mañana" the same word is tomorrow."""
        after_day = self.spec.connectors.get("daypart_after_day", ())
        if ("REL_MARKER" not in slots and tokens[start].text in after_day
                and (start == 0
                     or tokens[start - 1].text not in self.spec.weekdays
                     and tokens[start - 1].text not in self.spec.named_days)):
            return True
        return ("DAYPART" in slots and slots["DAYPART"].text in after_day
                and not _follows_day(tokens, slots["DAYPART"].index, self.spec))

    def _bare_day_part_unlicensed(self, tokens, start, end, slots, raw):
        """In a locale with ``bare_daypart_initial``, a bare day part behind
        other words reads only beside a day, a weekday or a number."""
        spec = self.spec
        if (slots.keys() != {"DAYPART"} or start == 0
                or not spec.conventions.bare_daypart_initial
                or tokens[start].sentence_break_before):
            return False
        before = tokens[start - 1]
        if (before.is_number or before.text in spec.named_days
                or before.text in spec.weekdays
                or before.text in spec.rel_markers
                or before.text in spec.directions):
            return False
        return not (end < len(tokens)
                    and (tokens[end].is_number
                         or tokens[end].text in spec.clock_fractions
                         or tokens[end].text in spec.clock_landmarks))

    def _day_part_ends_a_name(self, tokens, start, end, slots, raw):
        """"Guy Fawkes Night", "Twelfth Night"."""
        return ("DAYPART" in slots and "REL_MARKER" not in slots
                and self.spec.conventions.daypart_proper_noun_guard
                and start > 0 and tokens[start].cap and tokens[start].prev_cap)

    def _day_part_of_refused_hour(self, tokens, start, end, slots, raw):
        """sw "saa tatu usiku" is hour three of the night, and the locale reads
        no such hour: the count runs from sunrise, and both counts are in
        print."""
        return ("DAYPART" in slots and "REL_MARKER" not in slots
                and _counted_refused_unit_before(tokens, start, self.spec))

    def _day_part_is_tomorrow(self, tokens, start, end, slots, raw):
        """es "la fiesta de mañana" is the party of tomorrow."""
        return ("DAYPART" in slots and "REL_MARKER" not in slots
                and _named_day_homograph(tokens, slots["DAYPART"].index,
                                         self.spec))

    # -- clock_time ----------------------------------------------------------

    def _hour_counts_weeks(self, tokens, start, end, slots, raw):
        """"samedi en huit au soir" has no eight o'clock."""
        return week_idiom_state(tokens, start - 1, self.spec) == "ok"

    def _minute_behind_landmark(self, tokens, start, end, slots, raw):
        """Minutes behind a named hour ("midi vingt") close the phrase: "à midi
        20 juin" and "à midi deux amis" count something else."""
        conventions = self.spec.conventions
        return ("LANDMARK" in slots and "MINUTE" in slots
                and (conventions.landmark_dir_minute_closes
                     if "CLOCKDIR" in slots
                     else conventions.landmark_minute_closes)
                and self._no_landmark_minute(tokens, slots, end))

    def _to_joins_no_clock(self, tokens, start, end, slots, raw):
        """pt "passou de 6 para 8 horas" changes a length, "dez para as três
        horas de aula" counts one, and "um quarto para o meio-dia e meia" names
        a later hour."""
        return ("CLOCKDIR" in slots and ("HOUR" in slots or "LANDMARK" in slots)
                and self._no_to_clock(tokens, slots, end))

    def _led_range(self, tokens, start, end, slots, raw):
        """Whether "9 to 5" behind "from" is a range and no nine minutes to
        five.  A second range word makes it the start of one: "from ten to
        nine until noon".  "twenty to nine" in words, and a count above 24, are
        minutes."""
        words = self.spec.connectors
        joints = words.get("to", frozenset()) | words.get("until", frozenset())
        if ("CLOCKDIR" not in slots or "MINUTE" not in slots
                or slots["CLOCKDIR"].text not in joints):
            return False
        minute = slots["MINUTE"]
        in_words = bool(minute.spelled)
        return (start == minute.index > 0
                and tokens[start - 1].text in words.get("from", ())
                and minute.value < 25
                and not (in_words and minute.value == 20)
                and not (end < len(tokens) and tokens[end].text in joints))

    def _hour_is_a_year(self, tokens, start, end, slots, raw):
        """"the year 1 am" is the era Anno Mundi."""
        return ("MERIDIEM" in slots and "CLOCK" not in slots and start > 0
                and tokens[start - 1].text
                in self.spec.connectors.get("year_word", ()))

    def _clock_counts_a_unit(self, tokens, start, end, slots, raw):
        """"6 to 8 hours" is a length, and pt "dez para as três horas" is a
        clock: there the hour has its article.  "в половине двадцатого века" is
        the middle of a century."""
        if end == len(tokens):
            return False
        spec, noun = self.spec, tokens[end].text
        unit = noun in spec.units or noun in spec.singular_units
        if "CLOCKDIR" in slots and unit and not (
                noun in spec.connectors.get("oclock", ()) and "HOUR" in slots
                and tokens[slots["HOUR"].index - 1].text
                in spec.connectors.get("article", ())):
            return True
        return ("FRACTION" in slots and "HOUR" in slots
                and (unit or noun in spec.scope_units))

    def _landmark_of_another_hour(self, tokens, start, end, slots, raw):
        """Only twelve stands before "noon" and "midnight"."""
        return ("LANDMARK" in slots and "HOUR" in slots
                and "CLOCKDIR" not in slots and slots["HOUR"].value != 12)

    def _minute_belongs_elsewhere(self, tokens, start, end, slots, raw):
        """Whether the number is the minute of another thing than this hour."""
        if "MINUTE" not in slots:
            return False
        units = self.spec.units
        hour = slots["HOUR"].index if "HOUR" in slots else -1
        at = slots["MINUTE"].index
        minute = tokens[at]
        if "MINZERO" in slots and not 1 <= minute.value <= 9:
            return True
        # "1st to 3rd period"
        if "CLOCKDIR" in slots and minute.ordinal:
            return True
        unit = units.get(tokens[end].text) if end < len(tokens) else None
        if at == hour + 1:
            # "he scored three, twenty"; "um 3 Uhr, 20 Minuten" is a clock
            if minute.break_before or minute.ordinal and minute.spelled:
                return True
            # pl "za pięć ósma rano" is five to eight, and "kup 2 3 rano" has
            # no hour: a bare one is an ordinal there
            if (start == hour and self.spec.lead_hour_endings
                    and not tokens[hour].ordinal):
                return True
        if at == end - 1:
            # "um 8 Uhr 3 Stunden" has hours of its own, "at 17 30 hours" is one
            # clock, with no clock word between the hour and the minute
            if unit not in (None, "minute") and not (
                    unit == "hour" and at == hour + 1):
                return True
            if (at > hour and "MINZERO" not in slots and "CLOCKDIR" not in slots
                    and self._counts_next_word(tokens, at)):
                return True
        if at < hour:
            return False
        # de "um 8 Uhr ein": a minute that stands alone is "eins"
        if (minute.spelled in self.spec.connectors.get("minute_article", ())
                and unit != "minute"):
            return True
        return (self._zero_minutes and "CLOCKDIR" not in slots
                and self._is_no_minute(tokens, end, slots))

    def _hour_has_no_lead(self, tokens, start, end, slots, raw):
        """An order of ``lead_orders`` needs a clock lead before its hour, never
        a noun ("room three twenty in the afternoon"), and no punctuation up to
        its minute."""
        if raw not in self._lead_orders:
            return False
        hour = slots["HOUR"].index
        if not self._clock_lead(tokens, hour):
            return True
        if "MINUTE" not in slots:
            return False
        minute = slots["MINUTE"].index
        return (tokens[minute].ordinal
                or any(t.break_before for t in tokens[hour + 1:minute + 1])
                or "MERIDIEM" not in slots
                and not self._bare_minute_holds(tokens, end, slots))

    def _article_stays(self, tokens, start, end, slots, raw):
        return (raw in self._article_free_orders and "MINUTE" not in slots
                and not self._frees_article(tokens, start, end))

    def _hour_word_counts(self, tokens, start, end, slots, raw):
        return raw in self._hour_word_orders and not self._hour_word_holds(
            tokens, start, end, slots["HOUR"])

    def _words_refuse_hour(self, tokens, start, end, slots, raw):
        """The locale's word lists against a clock reading with an hour."""
        if "HOUR" not in slots:
            return False
        hour = slots["HOUR"].index
        words = [t.text for t in tokens[start:end]]
        said = tokens[hour].spelled or tokens[hour].raw
        if (said in self.spec.not_hours
                or hour and f"{tokens[hour - 1].text} {said}"
                in self.spec.not_hours):
            return True
        if (hour and f"{tokens[hour - 1].text} {said}" in self.spec.not_lone_hours
                and not {"MINUTE", "MERIDIEM"} & set(slots)):
            return True
        if (self.spec.lead_hour_endings and "MERIDIEM" not in slots
                and hour and tokens[hour].ordinal
                and tokens[hour - 1].text
                in self.spec.connectors.get("clock_lead", ())
                and not _said_with(tokens[hour], self.spec.lead_hour_endings)):
            return True
        opens = start == 0 or tokens[start].break_before
        closes = end == len(tokens) or tokens[end].break_before
        if "MINUTE" in slots:
            minute = slots["MINUTE"].index
            if any(i >= 0 and tokens[i].text in self.spec.clock_not_article
                   for i in (hour - 1, minute - 1)):
                return True
        if (raw in self._alone_orders and not (opens and closes)
                and (opens or not self._clock_lead(tokens, hour))):
            return True
        # A zone in words is not read, and the clock without it is wrong:
        # "на 6 вечера по Киеву".
        if ((raw in _PART_OF_DAY_ORDERS or raw == "na HOUR")
                and tokens[start].zone_said):
            return True
        if (raw in _PART_OF_DAY_ORDERS
                and not self._part_of_day_hour(tokens, start, end, hour,
                                               slots["MERIDIEM"])):
            return True
        if raw == "na HOUR" and not self._alarm_day_before(tokens, start, end):
            return True
        night = slots.get("MERIDIEM")
        # a range end borrows the period of the other end: it wrote no words
        if night is not None and night.char_start is None:
            return False
        lone = not ({"MINUTE", "FRACTION", "CLOCK", "CLOCKDIR", "QUARTS"}
                    & set(slots))
        # a day leads such a clock only where nothing follows: "sutra 8 časova",
        # and not "sutra dva časa vožnje", two hours of driving tomorrow
        leads = self._lead_words
        if night is None and not closes:
            leads = leads.difference(self.spec.weekdays, self.spec.named_days)
        if (lone and self.spec.clock_led.intersection(words)
                and (tokens[hour].ordinal
                     or not (hour == 0 or tokens[hour].break_before)
                     and tokens[hour - 1].text not in leads
                     and tokens[hour - 1].text not in self.spec.clock_articles
                     and tokens[hour - 1].text
                     not in self.spec.connectors.get("oclock", ()))):
            return True
        if (night is not None and night.text in self.spec.meridiem_needs_of
                and tokens[night.index - 1].text not in self.spec.meridiem_of
                and not self.spec.connectors.get("at", frozenset())
                .intersection(words)):
            return True
        return False

    def _hour_is_the_day(self, tokens, start, end, slots, raw):
        """In "June 15 in the morning" the 15 is the day of the month.

        A month that has its day takes no second one, so behind an "at" of
        ``clause_dated_at.voc`` the number is the hour ("il 5 giugno alle 9"),
        and so is ru "1 июля 10 утра до 6 вечера".  ca "les nou i quart" is a
        clock: "les" is both "at" and the article."""
        if "HOUR" not in slots or "CLOCKDIR" in slots or "FRACTION" in slots:
            return False
        month = slots["HOUR"].index - 1
        dated = "MERIDIEM" in slots and bool(self.spec.counted_meridiems)
        if month >= 0 and tokens[month].text in self.spec.connectors.get(
                "article", ()):
            dated = dated or (tokens[month].dated_clock
                              and not slots["HOUR"].ordinal)
            month -= 1
        return (month >= 0 and tokens[month].text in self.spec.months
                and not (dated and self._has_day(tokens, month)))

    def _hour_has_no_article(self, tokens, start, end, slots, raw):
        """pt "às três" has its article, so the "um" of "daqui a um bocado" is
        no 01:00."""
        markers = self.spec.conventions.bare_at_markers
        if (not markers or "HOUR" not in slots or slots["HOUR"].index == 0
                or not slots.keys().isdisjoint(
                    ("CLOCKDIR", "FRACTION", "MINUTE", "MERIDIEM"))):
            return False
        return tokens[slots["HOUR"].index - 1].text in markers

    def _hour_drops_its_minutes(self, tokens, start, end, slots, raw):
        """"vinieron las tres treinta" is not 03:00."""
        oclock = self.spec.connectors.get("oclock", ())
        return (self._bare_minutes and slots.keys() == {"HOUR"}
                and all(t.text in oclock
                        for t in tokens[slots["HOUR"].index + 1:end])
                and _minutes_close_clause(tokens, end))

    def _alarm_is_a_length(self, tokens, start, end, slots, raw):
        """"alarm for 10" is a clock, "alarm for 10 minutes" a length, and
        "alarm for 7 e meia" has minutes that the bare hour would drop."""
        return (_connector_span("alarm_at", tokens, start, self.spec) > 0
                and (_alarm_hour_goes_on(tokens, end, self.spec)
                     or "MERIDIEM" not in slots
                     and _day_cue_follows(tokens, end, self.spec)))

    _EVERY_CONSTRUCTION = (
        _month_lacks_its_day, _month_opens_offset,
        _ends_on_preposed_marker, _singular_marker_before_plural,
        _minute_is_a_length, _day_part_is_counted,
        _holiday_is_an_adjective, _year_beyond_the_table)

    # The rules of each construction.
    _REFUSALS = {
        "calendar_date": (_month_is_a_common_word,),
        "clock_this_daypart": (_words_refuse_hour,),
        "clock_time": (
            _hour_counts_weeks, _minute_behind_landmark,
            _to_joins_no_clock, _led_range, _hour_is_a_year,
            _clock_counts_a_unit, _landmark_of_another_hour,
            _minute_belongs_elsewhere, _hour_has_no_lead, _article_stays,
            _hour_word_counts, _words_refuse_hour, _hour_is_the_day,
            _hour_has_no_article, _hour_drops_its_minutes,
            _alarm_is_a_length),
        "day_week_idiom": (_week_idiom_counts,),
        "daypart_ref": (
            _day_part_of_unknown_day, _day_part_needs_a_day,
            _bare_day_part_unlicensed, _day_part_ends_a_name,
            _day_part_of_refused_hour, _day_part_is_tomorrow),
        "holiday_ref": (_marker_opens_a_period, _marker_dates_no_holiday),
        "iso_week_ref": (_weeks_are_plural,),
        "month_day_ref": (_ordinal_is_a_fraction, _weekday_lacks_its_day,
                          _day_has_no_month),
        "named_day": (_opens_week_idiom,),
        "new_year_ref": (_year_counts_a_unit,),
        "rel_period": (_period_before_weekday, _period_unit_refused,
                       _period_beside_genitive, _last_means_final),
        "relative_offset": (
            _count_follows_genitive, _faz_is_no_past, _one_is_an_article,
            _clause_describes_count, _direction_on_wrong_side),
        "scoped_ordinal": (_marker_opens_a_period, _ordinal_is_a_count,
                           _ordinal_is_an_hour, _ordinal_is_the_day),
        "spoken_numeric_date": (_numbers_go_on,),
        "weekday_of_week": (_weekday_is_a_week,
                            _neighbour_leaves_weekday_open,
                            _week_in_another_clause),
        "weekday_offset": (
            _offset_starts_a_recurrence, _offset_is_a_clock,
            _neighbour_leaves_weekday_open),
        "weekday_ref": (
            _opens_week_idiom, _weekday_is_a_week, _this_dates_no_weekday,
            _neighbour_leaves_weekday_open, _weekday_names_a_market,
            _weekday_before_day_word, _weekday_is_an_ordinal,
            _weekday_is_counted),
    }

    def _has_day(self, tokens: Tuple[Token, ...], month: int) -> bool:
        """Whether a day that the month has leads ``tokens[month]``: "5
        giugno", "5 di giugno", but not "31 giugno"."""
        i = month - 1
        if i >= 0 and tokens[i].text in self.spec.connectors.get("of", ()):
            i -= 1
        # a leap year, for 29 February
        days = monthrange(2024, self.spec.months[tokens[month].text])[1]
        return i >= 0 and tokens[i].is_number and 1 <= tokens[i].value <= days

    def _part_of_day_hour(self, tokens: Tuple[Token, ...], start: int,
                          end: int, hour: int, part: Token) -> bool:
        """Whether the number between a preposition such as "на" and a part of
        the day is the hour: "на 6 утра", never "на 3 дня"."""
        token, spec = tokens[hour], self.spec
        if not (float(token.value).is_integer() and 1 <= token.value <= 12):
            return False
        # "дня" holds no 10 or 11
        if spec.units.get(part.text) == "day" and 7 <= token.value <= 11:
            return False
        # "дзесяць хвілін на восьмую раніцы" has minutes before the hour
        if start and (tokens[start - 1].text in spec.clock_fractions
                      or spec.units.get(tokens[start - 1].text) == "minute"):
            return False
        if is_ordinal_hour(token, spec):
            return True
        # "на 3 дня" is three days; "к 3 дня" is 15:00, "к 3 дням" is days
        return not token.ordinal and not (
            2 <= token.value <= 4 and part.text in spec.counted_meridiems
            and tokens[start].text in spec.connectors["na"])

    def _alarm_day_before(self, tokens: Tuple[Token, ...], start: int,
                          end: int) -> bool:
        """Whether an alarm noun and its day stand before "на" and a bare
        hour: "будильник на завтра на 6", never "столик на завтра на 6"."""
        spec = self.spec
        return (start > 0 and not tokens[start].sentence_break_before
                and (tokens[start - 1].text in spec.named_days
                     or tokens[start - 1].text in spec.weekdays)
                and alarm_marker_span(tokens[:start], spec) is not None
                and not _alarm_hour_goes_on(tokens, end, spec)
                and not (end < len(tokens)
                         and (tokens[end].text in spec.months
                              or tokens[end].text in spec.meridiems)))

    def _frees_article(self, tokens, start, end) -> bool:
        """Whether the article behind a clock belongs to the date behind it.
        With no "at" word only the first word is a clock: "9h le 5 juin", but
        "un cours de 2h le 5 juin".  In "le 5 juin à 18h le 7 juin" either
        date can own the clock, so it joins none."""
        spec = self.spec
        if tokens[start].text not in spec.connectors.get("at", ()):
            return start == 0 or tokens[start].break_before
        return not (
            start and (tokens[start - 1].is_number
                       or tokens[start - 1].text in spec.months
                       or tokens[start - 1].text in spec.weekdays)
            and end + 2 < len(tokens)
            and tokens[end].text in spec.connectors.get("article", ())
            and tokens[end + 1].is_number
            and tokens[end + 2].text in spec.months)

    def _clock_lead(self, tokens: Tuple[Token, ...], hour: int) -> bool:
        """Whether the words before an hour open a clock phrase. An ordinal
        is no hour ("the first twenty in the afternoon")."""
        if tokens[hour].ordinal:
            return False
        i = hour - 1
        if i >= 0 and tokens[i].text in self.spec.connectors.get(
                "article", frozenset()):
            i -= 1
        if i < 0 or tokens[i + 1].break_before:
            return True
        # "alarma para las siete treinta"
        if i and f"{tokens[i - 1].text} {tokens[i].text}" in (
                self.spec.connectors.get("alarm_at", ())):
            return True
        return tokens[i].text in self._lead_words or self._states_hour(
            tokens, hour)

    def _states_hour(self, tokens: Tuple[Token, ...], hour: int) -> bool:
        """Whether the verb that states the hour, with its article, stands
        before it: "son las doce"."""
        return (hour > 1 and f"{tokens[hour - 2].text} {tokens[hour - 1].text}"
                in self.spec.connectors.get("hour_statement", ()))

    def counts_hours(self, tokens: Tuple[Token, ...], hour: int) -> bool:
        """Whether the hour has only its article before it, with no "at"
        word, in a locale with ``hour_word_orders``: "las dos horas" is also
        a length of time, "a las dos horas" is not."""
        words = self.spec.connectors
        return (bool(self._hour_word_orders) and hour > 0
                and tokens[hour - 1].text in words.get("article", ())
                and not (hour > 1
                         and tokens[hour - 2].text in words.get("at", ()))
                and not self._states_hour(tokens, hour)
                and not self.opens_range(tokens, hour))

    def opens_range(self, tokens: Tuple[Token, ...], hour: int) -> bool:
        """Whether the hour with the clock word starts a range of clock
        times: "de las 8 horas a las 17 horas"."""
        return self._range_end(tokens, hour) is not None

    def closes_range(self, tokens: Tuple[Token, ...], hour: int) -> bool:
        """Whether the hour ends such a range."""
        return any(t.is_number and self._range_end(tokens, i) == hour
                   for i, t in enumerate(tokens[:hour]))

    def _range_end(self, tokens: Tuple[Token, ...],
                   hour: int) -> Optional[int]:
        """The index of the hour that ends the range that ``hour`` starts, in
        a locale with ``hour_word_orders``."""
        words = self.spec.connectors
        of = words.get("of", frozenset()) | words.get("from", frozenset())
        if (not self._hour_word_orders or hour + 1 >= len(tokens)
                or tokens[hour + 1].text not in words.get("oclock", ())
                or all(t.text not in of for t in tokens[max(hour - 2, 0):hour])):
            return None
        i = hour + 2
        while i < len(tokens) and (tokens[i].text in of
                                   or tokens[i].text in self.spec.weekdays):
            i += 1
        if i < len(tokens) and tokens[i].text not in self.spec.hour_articles:
            if tokens[i].text not in words.get("at", ()):
                return None
            i += 1
        if (i + 1 < len(tokens) and tokens[i + 1].is_number
                and tokens[i].text in self.spec.hour_articles):
            return i + 1
        return None

    def _hour_word_holds(self, tokens: Tuple[Token, ...], start: int,
                         end: int, hour: Token) -> bool:
        """Whether an hour with the clock word is a clock.  After the bare
        article it is one only as the whole text, which can name its
        weekday: "las 8 horas del lunes"."""
        of = self.spec.connectors.get("of", ())
        on_weekday = (end + 1 < len(tokens) and tokens[end].text in of
                      and tokens[end + 1].text in self.spec.weekdays)
        if self.counts_hours(tokens, hour.index):
            return (start == 0 and hour.value != 24
                    and end + 2 * on_weekday == len(tokens))
        # "das 8 horas do luns ás 17 horas do martes" is no single time
        if on_weekday and (self.opens_range(tokens, hour.index)
                           or self.closes_range(tokens, hour.index)):
            return False
        # pl "na piątą sobotę" is a Saturday
        if hour.ordinal and end < len(tokens) and tokens[end].text in self.spec.weekdays:
            return False
        return self._clock_ends(tokens, end)

    def _counts_next_word(self, tokens: Tuple[Token, ...], i: int) -> bool:
        """Whether the number at ``i``, said after an hour, is no minute because it is
        a percentage or a price, or counts a noun or a month behind it: de "um 10 Uhr
        zwei Tabletten", "um 8 Uhr 5 Mai".  Only a one counts a singular: "um 8 Uhr 5
        Spritze geben" is 8:05.  From ten up, and with a zero ("8 Uhr 05"),
        it is always the minutes."""
        number = tokens[i]
        if number.value >= 10 or number.raw.startswith("0"):
            return False
        if number.trailing_percent or number.trailing_currency:
            return True
        after = tokens[i + 1:i + 4]
        if (len(after) == 3 and after[0].text in self.spec.number_joins
                and after[1].is_number):
            # "2 oder 3 Tabletten"
            after = after[2:]
        return bool(after) and not after[0].break_before and (
            after[0].text in self._counted
            or number.value == 1 and after[0].text in self.spec.counted_one)

    def _is_no_minute(self, tokens: Tuple[Token, ...], end: int,
                      slots: Dict[str, Token]) -> bool:
        """Whether the number behind the hour of a clock that ends before
        ``end`` is a day, a count or a second hour (``minute_needs_zero``)."""
        number, part = slots["MINUTE"], slots.get("MERIDIEM")
        hour, minute = slots["HOUR"].index, number.index
        if (number.ordinal or number.day_ordinal or number.trailing_percent
                or number.trailing_currency or number.trailing_hyphen
                or any(t.break_before for t in tokens[hour + 1:minute + 1])):
            return True
        if (minute + 1 < len(tokens)
                and tokens[minute + 1].char_start == number.char_end):
            # ru "в 9 20го", as "в 9 20-го" above, is a day
            return True
        if tokens[minute - 1].text in self.spec.connectors.get("and", ()):
            # bg "в 9 и 11" in digits is two hours, and so is "в девет и
            # единадесет"; "в девет и десет" is 9:10
            digits = number.char_end - number.char_start == len(number.raw)
            if digits or 10 < number.value < 24 and number.value % 5:
                return True
        # ru "в пять тридцать три дня в неделю" is three days: 2, 3 and 4 count
        # the word, unless it ends the clause ("в пять тридцать три дня", 17:33)
        # and the hour is said with it
        if (part is not None and part.text in self._counted_parts
                and "MINZERO" not in slots
                and number.value % 10 in (2, 3, 4)
                and number.value not in (12, 13, 14)
                and not (part.ends_clause
                         and f"{slots['HOUR'].value:.0f} {part.text}"
                         in self.spec.counted_meridiem_hours)):
            return True
        # ru "в два три дня" is two or three days
        return (number.value < 10 and "MINZERO" not in slots
                and not number.raw.startswith("0"))

    def _clock_ends(self, tokens: Tuple[Token, ...], end: int) -> bool:
        """Whether the words from ``end`` leave the number before them to
        the clock: the clause ends, or a word follows that no number counts
        (``clause_clock_follow.voc``, ``clause_minute_follow.voc``)."""
        if end == len(tokens) or tokens[end].break_before:
            return True
        words = self.spec.connectors
        text = tokens[end].text
        after = [t for t in tokens[end + 1:end + 3]
                 if t.text not in words.get("article", ())]
        if text in words.get("of", ()) and text not in self.spec.clock_follow:
            # "a las ocho treinta del lunes"
            return bool(after) and (after[0].text in self.spec.weekdays
                                    or after[0].text in self.spec.dayparts)
        if (end + 1 < len(tokens)
                and tokens[end + 1].raw.lower() in self.spec.count_tails):
            # "20 por ciento", "treinta y pico invitados"; "a las tres
            # treinta y pico" is a time
            return (text in self.spec.number_joins
                    and self._clock_ends(tokens, end + 2))
        if text in self.spec.number_joins and after and (
                tokens[end + 1].is_number
                or after[0].text in self.spec.clock_fractions):
            # "a las tres treinta o cuarenta personas"
            return False
        return (text in self.spec.clock_follow
                or text in self.spec.weekdays or text in self.spec.named_days)

    def _bare_minute_holds(self, tokens: Tuple[Token, ...], end: int,
                           slots: Dict[str, Token]) -> bool:
        """Whether the number after an hour is its minutes in a clock with no
        part of the day, which ends before ``end``."""
        words = self.spec.connectors
        hour, minute = slots["HOUR"].index, slots["MINUTE"]
        if (not hour or minute.trailing_currency or minute.trailing_percent):
            return False
        # "la 3 20" and "a cinco treinta" are no hours: above one the
        # article is plural
        article = tokens[hour - 1].text
        if (article in self.spec.conventions.bare_at_markers
                or (tokens[hour].value != 1
                    and article not in self.spec.hour_articles)):
            return False
        lead = hour - 2
        if lead >= 0 and tokens[lead].text in words.get("at", ()):
            lead -= 1
        if "CLOCKDIR" in slots:
            # "entre les dues i tres" holds two hours
            if (lead >= 0 and tokens[lead].text in words.get("between", ())
                    and slots["CLOCKDIR"].text in words.get("and", ())):
                return False
        elif ("MINZERO" not in slots and minute.value < 10
                and not minute.raw.startswith("0")):
            # "las tres cinco": a minute under ten has its zero
            return False
        return self._clock_ends(tokens, end)

    def _flag_place_names(self, tokens: Tuple[Token, ...],
                          cands: List[MatchCandidate]) -> List[MatchCandidate]:
        """Mark each date or holiday that directly follows a place noun."""
        flagged: List[MatchCandidate] = []
        for cand in cands:
            match = cand.match
            if (("MONTH" in match.slots or "HOLIDAY" in match.slots)
                    and follows_place_noun(tokens, match.span[0], self.spec)):
                cand = MatchCandidate(
                    replace(match,
                            reasons=match.reasons | {Reason.LOCATION_NAME}),
                    cand.precedence)
            flagged.append(cand)
        return flagged

    def _month_homograph_licensed(self, tokens: Tuple[Token, ...],
                                  at: int) -> bool:
        """Whether the month word at ``at``, with no day or year, reads as the
        month.

        A word the locale lists in ``marker_month_homograph.voc`` is also a
        common word: Persian "می" is May and the prefix of the continuous verb
        ("می کشد", it takes), written apart from its verb.  The prefix always
        leads a verb, so the word is the month after the month noun ("ماه
        می"), at the end of the text or clause ("تا می"), or before a
        relative marker ("می آینده"), the year noun ("می سال آینده"), "until"
        or "and" ("از می تا ژوئن").
        Every other month word is always the month.
        """
        connectors = self.spec.connectors
        if tokens[at].text not in connectors.get("month_homograph",
                                                 frozenset()):
            return True
        if at > 0 and self.spec.units.get(tokens[at - 1].text) == "month":
            return True
        after = at + 1
        if after == len(tokens) or tokens[after].break_before:
            return True
        if (tokens[after].text in self.spec.rel_markers
                or self.spec.units.get(tokens[after].text) == "year"):
            return True
        return tokens[after].text in (connectors.get("until", frozenset())
                                      | connectors.get("and", frozenset()))

    def _flag_counted_hours(self, tokens: Tuple[Token, ...],
                            cands: List[MatchCandidate]) -> List[MatchCandidate]:
        """Mark each bare-hour clock whose number counts the next noun."""
        nouns = self.spec.counted_noun
        aux = self.spec.connectors.get("participle_aux", frozenset())
        lengths = (self.spec.connectors.get("in", frozenset())
                   | self.spec.connectors.get("during", frozenset()))
        flagged: List[MatchCandidate] = []
        for cand in cands:
            match = cand.match
            start, end = match.span
            if ((_is_bare_hour(match) and tokens[start].text in aux)
                    or (match.construction == "clock_time" and start > 0
                        and tokens[start - 1].text in lengths
                        and self.spec.units.get(tokens[end - 1].text)
                        == "hour")
                    or (match.construction == "clock_time"
                        and tokens[end - 1].is_number
                        and joins_no_hours(tokens, end - 1, self.spec))
                    # it "10 e" is a decade, but not in "tra 10 e 12 persone"
                    or (match.construction == "decade_ref"
                        and end < len(tokens) and tokens[end].is_number
                        and joins_no_hours(tokens, end, self.spec))):
                cand = MatchCandidate(replace(match, doubt=True),
                                      cand.precedence)
            elif (_is_bare_hour(match) and end < len(tokens)
                    and not tokens[end].break_before
                    and not tokens[end - 1].raw.endswith(".")
                    and self._counted_noun_follows(tokens, match, nouns)
                    and (_connector_span("alarm_at", tokens, start, self.spec)
                         or self._opens_a_count(
                             tokens[max(0, start - 1):
                                    match.slots["HOUR"].index]))):
                cand = MatchCandidate(replace(match, doubt=True),
                                      cand.precedence)
            flagged.append(cand)
        return flagged

    def _opens_a_count(self, before: Tuple[Token, ...]) -> bool:
        """Whether a preposition in ``before``, the words in front of a number,
        opens a count.  In sq "në orën 10" the hour word makes it a clock."""
        return (any(t.text in self.spec.at_counts for t in before)
                and all(self.spec.units.get(t.text) != "hour" for t in before))

    def _counted_noun_follows(self, tokens: Tuple[Token, ...], match: Match,
                              nouns: FrozenSet[str]) -> bool:
        """Does a counted noun follow the hour of a bare-hour clock?"""
        end = match.span[1]
        if tokens[end].text in nouns:
            return True
        mention = tokens[match.slots["HOUR"].index].mention
        word = tokens[end]
        return (mention is not None and NumberReason.ARTICLE in mention.reasons
                and end + 1 < len(tokens) and not tokens[end + 1].break_before
                and word.text.endswith(tuple(self.spec.connectors.get(
                    "attributive_ending", ())))
                and word.text not in self.spec.connectors.get("oclock", ())
                and tokens[end + 1].text in nouns)

    def _subject_opens(self, tokens: Tuple[Token, ...], marker: int) -> bool:
        """Whether the words before ``tokens[marker]`` are its subject alone and open the
        sentence: a subject pronoun ("ela faz"), or a determiner phrase ("o bebé faz",
        "a minha filha faz")."""
        def opens(i: int) -> bool:
            return i == 0 or tokens[i].break_before

        if tokens[marker].break_before:
            return False
        if (tokens[marker - 1].text in self.spec.connectors.get(
                "subject_pronoun", frozenset()) and opens(marker - 1)):
            return True
        determiners = self.spec.connectors.get("subject_determiner",
                                               frozenset())
        return any(first >= 0 and opens(first)
                   and all(t.text in determiners
                           for t in tokens[first:marker - 1])
                   for first in (marker - 2, marker - 3))

    @staticmethod
    def _select(candidates: List[MatchCandidate]) -> List[MatchCandidate]:
        """Pick the non-overlapping winners: longest span, then precedence.

        Runs before resolution, so a winner stands even if the resolver
        declines it; confidence ranking is a separate question."""
        ordered = sorted(candidates,
                         key=lambda c: (-c.match.length, c.precedence,
                                        c.match.span[0]))
        taken: set = set()
        chosen: List[MatchCandidate] = []
        for cand in ordered:
            span = range(*cand.match.span)
            if any(i in taken for i in span):
                continue
            taken.update(span)
            chosen.append(cand)
        chosen.sort(key=lambda c: c.match.span[0])
        return chosen

    def _postposed_holiday(self, tokens, slots, end):
        """Whether a marker after a holiday dates it: "o Natal passado", not
        "postais de Natal passados" or "o Natal, passado um mês"."""
        words = self.spec.connectors
        marker, holiday = slots["REL_MARKER"], slots["HOLIDAY"].index
        if (marker.text not in words["holiday_postposed"]
                or marker.break_before
                or (holiday and tokens[holiday - 1].text
                    not in words["holiday_postposed_cue"])):
            return False
        if end == len(tokens) or tokens[end].break_before:
            return True
        block = words.get("holiday_postposed_block")
        if block is None:
            return False
        after = [t.text for t in tokens[end:end + 2]]
        counted = (len(after) == 2 and after[1] in self.spec.units
                   and (tokens[end].is_number
                        or after[0] in words.get("indef", ())))
        return not counted and " ".join(after) not in block

    def _no_landmark_minute(self, tokens, slots, end):
        words = self.spec.connectors
        landmark, minute = slots["LANDMARK"].index, slots["MINUTE"].index
        # "à midi, 20" and "menu à midi 13€" give no minute
        if (tokens[minute].trailing_currency
                or any(t.break_before
                       for t in tokens[landmark + 1:minute + 1])):
            return True
        if (end < len(tokens) and not tokens[end].break_before
                and tokens[end].text not in self.spec.meridiems
                and tokens[end].text not in self.spec.named_days
                and tokens[end].text not in self.spec.weekdays):
            return True
        before = landmark - 1
        if before >= 0 and tokens[before].text in words.get("article", ()):
            before -= 1
        lead = tokens[before].text if before >= 0 else None
        if "CLOCKDIR" in slots:
            # "tra mezzogiorno e due" is a range
            return (slots["CLOCKDIR"].text in words.get("and", ())
                    and lead in words.get("between", ()))
        # "midi 5": bare digits are minutes only after "à"
        return tokens[minute].raw.isdigit() and lead not in words.get("at", ())

    def _counts_minutes(self, tokens, i):
        """Whether the number before ``tokens[i]`` counts minutes that are not
        the minutes of a clock."""
        words = self.spec.connectors
        if i < len(tokens) and tokens[i].text in words.get("of", ()):
            i += 1
        return (i < len(tokens)
                and tokens[i].text in words.get("minute_noun", ())
                and not ends_clock_minutes(tokens, i, self.spec))

    def _no_to_clock(self, tokens, slots, end):
        words = self.spec.connectors
        tail = None
        if end < len(tokens) and not tokens[end].break_before:
            tail = tokens[end]
        if ("LANDMARK" in slots and tail is not None
                and tail.text in self.spec.clock_dirs
                and end + 1 < len(tokens)
                and tokens[end + 1].text in self.spec.clock_fractions):
            return slots["LANDMARK"].index > slots["CLOCKDIR"].index
        target = slots.get("LANDMARK") or slots.get("HOUR")
        count = slots.get("MINUTE") or slots.get("FRACTION")
        if count is None:
            return False
        joint = slots["CLOCKDIR"]
        minutes_first = joint.text in words.get("clock_minutes_first", ())
        # "às dez para duas pessoas"
        if (minutes_first and tail is not None
                and tail.text in (self.spec.counted_noun
                                  | self.spec.year_counted_noun)
                and max(count.index, target.index) == joint.index + 1):
            return True
        if count.index > target.index:
            # "dez para sete" is ten before seven.  Eight counts no minutes in
            # "às oito para quatro", "a las diez" is an hour, and "dois" is none.
            # "Cinco para cinco" is one clock in both orders.  In digits, "às 20
            # para 4" is an hour of the 24-hour clock.
            lead = tokens[target.index - 1].text if target.index else ""
            return (minutes_first
                    and target.value in self.spec.conventions.bare_to_minutes
                    and target.value != count.value
                    and f"{joint.text} {count.spelled}" not in self.spec.not_hours
                    and lead not in self.spec.hour_articles
                    and not (lead in self.spec.hour_leads and target.value > 12
                             and not target.spelled))
        if "LANDMARK" not in slots and not any(
                t.text in words.get("oclock", ())
                for t in tokens[target.index + 1:end]):
            return False
        cues = words.get("to_clock_cue")
        if cues is None:
            return False
        if tail is not None and tail.text in words.get("of", ()):
            return True
        first = count.index
        if first and tokens[first - 1].text in words.get("indef", ()):
            first -= 1
        if not first or tokens[first].break_before:
            return False
        lead = tokens[first - 1].text
        return not (lead in cues or lead in self.spec.named_days
                    or lead in self.spec.weekdays)

    def _final_of(self, tokens: Tuple[Token, ...], marker: int,
                  end: int) -> bool:
        """Whether the "last <unit>" right before ``tokens[end]`` is the adjective "final"
        with an "of" complement after it."""
        connectors = self.spec.connectors
        if (end >= len(tokens) or tokens[end].break_before
                or tokens[end].text not in connectors.get("ordlast_of",
                                                          frozenset())):
            return False
        following = [t.text for t in tokens[end + 1:end + 3]]
        if following and (
                f"{tokens[end].text} {following[0]}"
                in connectors.get("ordlast_of_locution", frozenset())
                or any(word in connectors.get("manner_noun", frozenset())
                       for word in following)):
            return False
        articles = connectors.get("ordlast_article")
        return not articles or (marker > 0
                                and tokens[marker - 1].text in articles)

    def match(self, tokens: Tuple[Token, ...], veto=None,
              flag=None) -> Tuple[Match, ...]:
        """The non-overlapping parse winners.

        ``flag`` (match -> match) adds reasons first; ``veto`` (match -> bool)
        drops candidates before the overlap contest, so a shorter reading
        survives instead of losing to a winner the caller declines."""
        cands = [c for c in self._candidates(tokens) if not c.match.doubt
                 and not self._counts_a_unit(c.match, tokens)]
        if flag is not None:
            cands = [c if (m := flag(c.match)) is c.match
                     else MatchCandidate(m, c.precedence) for c in cands]
        if veto is not None:
            cands = [c for c in cands if not veto(c.match)]
        return tuple(c.match for c in self._select(self._drop_weak(cands, tokens)))

    def _counts_a_unit(self, m, tokens):
        """A leading-zero hhmm before "minutes" or "seconds" is a count
        ("0030 minutes"), not a military clock."""
        if "MILTIMEZ" not in m.slots or m.span[1] >= len(tokens):
            return False
        return self.spec.units.get(tokens[m.span[1]].text) in ("minute", "second")

    def _drop_weak(self, cands, tokens):
        """Drop a reading of a ``marker_weak_day.voc`` phrase when another
        reading covers other tokens: in Danish "dagens middag i går" the day
        is yesterday, and "dagens ret" names today only alone."""
        weak = self.spec.connectors.get("weak_day")
        if not weak:
            return cands
        def is_weak(m):
            b, e = m.span
            return e - b == 1 and tokens[b].text in weak
        spans = [c.match.span for c in cands if not is_weak(c.match)]
        return [c for c in cands if not is_weak(c.match) or not any(
            e <= c.match.span[0] or b >= c.match.span[1] for b, e in spans)]
