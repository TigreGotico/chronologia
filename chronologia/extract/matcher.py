"""Tokens -> matches, with precedence and longest-span resolution."""
from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise
from typing import Dict, FrozenSet, List, Optional, Tuple

from numtag import Kind, Reason as NumberReason

from chronologia.extract import tokenizer
from chronologia.calendars import CALENDARS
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
    """Whether ``token`` is a BC/AD era marker -- the surface test the ``ERA`` slot
    applies, shared with the ``YEAR`` slot's lookahead below."""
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


def _bind(element: SlotElement, token: Token, spec: LangSpec,
          era_follows: bool = False) -> bool:
    name = element.name
    if not element.is_slot:
        return token.text in spec.connectors.get(name, frozenset())
    if name == "NUM":
        return token.is_number
    if name == "UNIT":
        return token.text in spec.units
    if name == "DMUNIT":
        # day/month only -- the narrow sibling of UNIT that licenses the
        # "Nth UNIT of <bare year>" order (no "the year"/ISO-week wording).
        # Week and quarter already resolve a bare trailing year through their
        # own dedicated constructions (iso_week_ref, quarter_ref); adding them
        # here too would create a same-span precedence tie against those
        # constructions with no guarantee scoped_ordinal's plain WEEK_OF_YEAR/
        # day-counting semantics agree with iso_week_ref's ISO semantics, so
        # this slot deliberately stays narrower than UNIT.
        return spec.units.get(token.text) in ("day", "month")
    if name == "DAYUNIT":
        # day-only sibling of UNIT -- the "the day after/before <named day>" idiom
        # (constructions ``named_day_after``/``named_day_before``) only ever shifts by
        # a WHOLE DAY (``resolver._named_day_offset`` declines any other unit), so a
        # sub-day unit ("an hour") must never bind this slot at all.
        return spec.units.get(token.text) == "day"
    if name == "BDAY":
        # the business-day class noun ("business", "Werktag", "weekday")
        return (token.text in spec.connectors.get("business", frozenset())
                or token.text in spec.connectors.get("weekday", frozenset()))
    if name == "EVERY":
        # "of every month": the scope recurs, read as a rule by recurrence
        return token.text in spec.connectors.get("every", frozenset())
    if name == "USG":
        return token.text in spec.singular_units
    if name in ("MARKER", "DIRECTION_MARKER"):
        return token.text in spec.directions
    if name == "DAY_WORD":
        return token.text in spec.named_days
    if name == "WEEK_IDIOM":
        # the spelled numeral of "jeudi en huit"
        return week_idiom_weeks(token, spec) is not None
    if name == "REL_MARKER":
        return token.text in spec.rel_markers
    if name == "WEEKEND":
        return token.text in spec.weekend_words
    if name == "WEEKDAY":
        return token.text in spec.weekdays
    if name == "WEEKDAYFULL":
        return token.text in spec.weekday_full
    if name == "HOLIDAY":
        return token.text in spec.holidays
    if name == "MONTH":
        return token.text in spec.months
    if name == "CAL_MONTH":
        return any(token.text in months
                   for months in spec.calendar_months.values())
    if name == "DAY":
        return (token.is_number and 1 <= (token.value or 0) <= 31
                and float(token.value).is_integer())
    if name == "ERA":
        # an era marker trailing a bare YEAR ("500 BC", "44 AD") so a construction
        # that grounds on a year -- calendar_date, weekend_of_month, quarter_ref --
        # can compose with an era-qualified year exactly like the dedicated
        # era_bc/era_ad constructions do, instead of silently reading the number as a
        # bare Gregorian year and stranding the marker.  BC/AD only, on purpose:
        # calendar-backed eras (hijri, solar_hijri) count another calendar's
        # months, so they cannot share a Gregorian MONTH slot; and the Buddhist
        # "be" collides with the verb ("will june be there") and this slot has no
        # end-of-clause guard, while a resolver decline does not retry a shorter
        # match.
        return _is_era_marker(token, spec)
    if name == "YEAR":
        # a bare number reads as a year when it is too big to be a day/count (>=32) or
        # written with >=4 digits; an apostrophe cue ("'20", "'08") licenses even a
        # small two-digit run as a year -- it is the strong signal a two-digit year
        # was intended, so it is not silently dropped.
        n_digits = sum(c.isdigit() for c in token.raw)
        if not token.is_number:
            return False
        # An explicit era marker the SAME order goes on to bind removes the
        # day-of-month ambiguity the >=32 floor exists to guard: "31" in "march 15th,
        # 31 bc" cannot be anything but a year, and the day slot is already filled.
        if era_follows:
            return True
        return ((token.value or 0) >= 32
                or n_digits >= 4
                or (token.apostrophe and n_digits == 2))
    if name in ("SPDAY", "SPMONTH"):
        # a spoken day or month: a cardinal, or the ordinal "first" for a day
        high = 31 if name == "SPDAY" else 12
        value = spoken_value(token)
        return (value is not None and 1 <= value <= high
                and (not token.ordinal
                     or (name == "SPDAY" and value == 1)))
    if name == "SPDAYMONTH":
        # "venti tre": numtag joins a tens word and a unit word into one
        # number, which holds a day (the tens) and a month (the unit)
        value = token.value or 0
        return (token.is_number and not token.count and not token.ordinal
                and (21 <= value <= 29 or 31 <= value <= 39)
                and token.mention is not None
                and len(token.mention.text.split()) == 2)
    if name == "SPYEAR":
        return (token.is_number and not token.count and not token.ordinal
                and 1000 <= (token.value or 0) <= 2999)
    if name == "ZEROPAD":
        # the spoken zero before a one-digit day or month
        return token.is_number and token.value == 0 and not token.ordinal
    if name == "YEARANY":
        # like YEAR, but WITHOUT the >=32 lower bound: used only by constructions
        # whose leading word already disambiguates a trailing number as a year rather
        # than a day/count ("new year 27" cannot mean a day-of-month -- there is no
        # month/day slot in this construction), so the two-digit-year pivot must bind
        # uniformly regardless of whether the value happens to be <32 ("27") or >=32
        # ("99").
        n_digits = sum(c.isdigit() for c in token.raw)
        return token.is_number and n_digits >= 2
    if name == "SMALLYEAR":
        # a year below the bare GYEAR window (< 1000), licensed ONLY when an explicit
        # "year_word" sits in front of it in the order string -- that word is what
        # tells "in year 5" apart from "in a year" + a stranded count.
        raw = token.raw.rstrip(".")
        return (token.is_number and raw.isdigit() and raw[0] != "0"
                and 0 < int(raw) < GYEAR_MIN)
    if name == "GYEAR":
        # a standalone Gregorian year: a bare digit run inside the GYEAR
        # window, so small integers ("5", "123") and digit soup
        # ("1234567890") never read as a year when nothing else anchors them
        raw = token.raw.rstrip(".")
        # an apostrophe two-digit run is a bare year on its own ("'99", "in '05"): the
        # apostrophe licenses it even though it falls below the 4-digit GYEAR window
        # -- the resolver pivots it through the anchor window.
        if token.apostrophe and raw.isdigit() and len(raw) == 2:
            return True
        # a leading zero marks a clock reading ("0600"), never a year
        return (token.is_number and not token.count and raw.isdigit()
                and raw[0] != "0" and GYEAR_MIN <= int(raw) <= GYEAR_MAX)
    if name in ("MILTIME", "MILTIMEZ"):
        raw = token.raw.rstrip(".")
        if not (token.is_number and not token.count and raw.isdigit()
                and len(raw) == 4):
            return False
        hh, mm = int(raw[:2]), int(raw[2:])
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            return False
        # MILTIMEZ (the bare, no-"hours" form) only fires with a leading zero,
        # so "1500" stays a year while "0600" reads as a clock
        return raw[0] == "0" if name == "MILTIMEZ" else True
    if name == "MILTIMENZ":
        # a bare four-digit HHMM whose leading digit is NOT zero -- the shape that
        # reads as a year on its own ("1500"), licensed to a clock only when a
        # military zone qualifier follows ("1500 Zulu", "1500Z").
        raw = token.raw.rstrip(".")
        if not (token.is_number and not token.count and raw.isdigit()
                and len(raw) == 4):
            return False
        hh, mm = int(raw[:2]), int(raw[2:])
        return 0 <= hh <= 23 and 0 <= mm <= 59 and raw[0] != "0"
    if name == "LANDMARK":
        return token.text in spec.clock_landmarks
    if name == "DAYPART":
        return token.text in spec.dayparts
    if name == "DPDEIX":
        return token.text in spec.daypart_deictics
    if name == "ZONE":
        if token.text in spec.zone_cities:
            return True
        # the acronym ("utc"/"gmt") must be a known zone surface; a signed
        # offset ("utc+2") rides on the same token. Any other tail ("estです")
        # is not a zone.
        base = re.fullmatch(r"([a-z]+)(?:[+-]\d{1,2}(?::?\d{2})?)?", token.text)
        if base is not None:
            return (base.group(1) in spec.clock_zones
                    or token.upper and base.group(1) in spec.capital_zones)
        # a bare RFC/ISO signed numeric offset ("-0500", "+05:30") is a zone
        # with no acronym; its fixed offset is parsed at resolve time.
        return re.fullmatch(r"[+-](?:0\d|1[0-4]):?[0-5]\d", token.text) is not None
    if name == "QUANT":
        return token.text in spec.quantifiers
    if name == "ISO":
        return _ISO.fullmatch(token.text) is not None
    if name == "ISOWEEK":
        return _ISOWEEK.fullmatch(token.text) is not None
    if name == "NUMDATE":
        return _NUMDATE.fullmatch(token.text) is not None
    # a day and a month with no year ("25/12"): the tokenizer keeps the two-part slash
    # run whole as a fraction.
    if name == "DAYMONTH":
        return _DAYMONTH.fullmatch(token.text) is not None
    if name == "PADDAYMONTH":
        return _PADDAYMONTH.fullmatch(token.text) is not None
    # -- clock_time slots --------------------------------------------------
    if name == "CLOCK":
        return _CLOCK.fullmatch(token.text) is not None
    if name in ("DOTCLOCK", "PADCLOCK"):
        # the dot as a clock separator -- the British/European 24-hour timetable form
        # "HH.MM" ("the 07.42 to London", "departs at 15.30"). Licensing lives in the
        # grammar orders (a leading "at", a trailing meridiem, or an article on the
        # padded form); an uncued bare decimal binds no clock order and stays a
        # number.
        m = re.fullmatch(r"(\d{1,2})\.(\d{2})", token.raw)
        if m is None:
            return False
        hh, mm = int(m.group(1)), int(m.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            return False
        return len(m.group(1)) == 2 if name == "PADCLOCK" else True
    if name == "HOUR":
        # An hour is an integer: a dotted decimal ("7.42") is DOTCLOCK.  Only a
        # digit after the dot is a decimal tail; an ordinal_dot tokenizer keeps a
        # sentence-final period in ``raw`` ("a las 10."), which stays an hour.
        return (token.is_number and not re.search(r"\.\d", token.raw)
                and 0 <= (token.value or 0) <= 24)
    if name == "MINUTE":
        return (token.is_number and 0 <= (token.value or 0) <= 59
                and float(token.value or 0).is_integer())
    if name == "MINZERO":
        # the zero said before a one-digit minute: "las tres cero cinco"
        return token.is_number and token.value == 0
    if name == "QUARTS":
        # the quarter *count* of the Catalan sistema de campanar ("dos quarts de
        # deu"): how many quarters of the coming hour have already struck.
        # 0..9 binds a nonsense count so the resolver refuses it explicitly.
        return token.is_number and 0 <= (token.value or 0) <= 9
    if name == "FRACTION":
        return token.text in spec.clock_fractions
    if name == "HALF":
        # the half hour that minutes count from ("vijf voor half vier"), in a
        # locale whose bare half names the half before the hour
        return (spec.conventions.bare_half_to
                and spec.clock_fractions.get(token.text) == 30)
    if name == "CLOCKMIN":
        return token.text in spec.clock_dir_minutes
    if name == "CLOCKDIR":
        return token.text in spec.clock_dirs
    if name == "CLOCKTO":
        # the "to the hour" words alone, never a past-the-hour word
        return spec.clock_dirs.get(token.text, 0) < 0
    if name == "MERIDIEM":
        return token.text in spec.meridiems
    # -- season_ref / scoped_ordinal slots ---------------------------------
    if name == "SEASON":
        return token.text in spec.seasons
    if name == "EVENT":
        return token.text in spec.solar_events
    if name == "SOLARQUAL":
        return token.text in spec.solar_quals
    if name in ("ORD", "SORD"):
        # an ordinal is a whole number written as one: a written fraction
        # ("dia 5/3", "dia 1/1") names no nth anything, whatever its value
        return (token.is_number and (token.value or 0) >= 1
                and float(token.value).is_integer()
                and "/" not in token.text)
    if name == "NTOLAST":
        # the trailing "last" of an "<ordinal> to last" / "next to last"
        # idiom ("the second-to-last friday") -- the same surfaces as the
        # bare ``ordlast`` literal (last/previous/prior/past), reused here as
        # a SLOT (rather than a literal) so the resolver can tell an
        # nth-to-last order apart from the bare "the last friday" one.
        return token.text in spec.connectors.get("ordlast", frozenset())
    if name == "PENULT":
        # "penultimate" -- a single-word synonym for "second-to-last".
        return token.text in spec.connectors.get("penult", frozenset())
    if name == "NORD":
        # a *digit* day-of-month ordinal ("3rd", "15th") -- the surface run still
        # carries its ordinal suffix, so ``raw`` is not all-digits.
        raw = token.raw.rstrip(".")
        return (token.is_number and 1 <= (token.value or 0) <= 31
                and float(token.value).is_integer()
                and raw[:1].isdigit() and not raw.isdigit())
    if name == "WORDORD":
        # a day-of-month ordinal spoken as a declined word ("двадцатого") --
        # never a cardinal or a digit, which the day fold leaves unflagged.
        return token.day_ordinal and 1 <= (token.value or 0) <= 31
    if name == "DORD":
        # an ordinal that still WEARS its ordinal mark: a digit run whose ``raw``
        # keeps the trailing dot an ``ordinal_dot`` locale writes its ordinals with
        # ("20." in "v 20. storočí").
        return (token.is_number and (token.value or 0) >= 1
                and token.raw[:1].isdigit() and token.raw.endswith("."))
    if name in ("SUBH", "SUBM", "SUBS"):
        return token.is_number and (token.value or 0) >= 0
    if name == "SEL_UNIT":
        return token.text in spec.scope_units or token.text in spec.units
    if name == "CMUNIT":
        # a century or millennium scope unit ONLY -- the postposed Romance
        # ordinal ("século XII", "secolo XII") binds this, never a plain unit
        # like "anno"/"semana" (which would hijack a year or ISO-week reading)
        return spec.scope_units.get(token.text) in ("century", "millennium")
    if name == "DCUNIT":
        # a DECADE scope unit only -- the head of the decade-naming phrase ("dekade
        # 1990", "thập kỷ 1990") in the languages that frame a decade this way instead
        # of pluralising the numeral.
        return spec.scope_units.get(token.text) == "decade"
    if name == "SCOPE_UNIT":
        # the outer scope of an ordinal ("the third CENTURY") is never a
        # sub-day unit -- excluding hour/minute keeps "15 uur"/"15 uhr" a
        # clock, not a spurious "15th hour" scoped ordinal (matters where a
        # unit word doubles as the o'clock word, e.g. Dutch "uur").
        if token.text in spec.scope_units:
            return True
        kind = spec.units.get(token.text)
        return kind is not None and kind not in ("hour", "minute", "second")
    # -- day-cycle / regnal / roman slots ----------------------------------
    if name == "CYCLE_DAY":
        return token.text in spec.cycle_positions
    if name == "ERANAME":
        return token.text in spec.regnal_names
    if name == "ANCHOR_DAY":
        return token.text in spec.roman_anchors
    if name == "ARCHON":
        return token.text in spec.archon_names
    if name == "PRIDIE":
        return token.text in spec.connectors.get("pridie", frozenset())
    if name == "HOURSPAN":
        return token.text in spec.connectors.get("hour_span", frozenset())
    # -- deep-time / named-period slots ------------------------------------
    if name == "PERIOD":
        return token.text in spec.periods
    if name == "SCALE":
        return token.text in spec.scales
    if name == "PART":
        return token.text in spec.period_parts
    if name == "DECADE":
        return token.text in spec.decade_words
    if name == "DNUM":
        # a numeral that *names* a decade, for the languages whose decade phrase is a
        # framing year-word plus a plain number ("les années 1980", "gli anni
        # ottanta", "anii optzeci").
        if not token.is_number or token.value is None:
            return False
        n = token.value
        if not float(n).is_integer() or int(n) % 10:
            return False
        n = int(n)
        return 0 <= n <= 90 or GYEAR_MIN <= n <= GYEAR_MAX
    return False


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
        era_follows = (el.name == "YEAR" and ti + 1 < len(tokens)
                       and _is_era_marker(tokens[ti + 1], spec)
                       and any(e.name == "ERA" for e in elements[ei + 1:]))
        if (ti < len(tokens) and _bind(el, tokens[ti], spec, era_follows)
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
        self._lead_orders = frozenset(self.spec.construction_flags.get(
            "clock_time", {}).get("lead_orders", ()))
        self._article_free_orders = frozenset(
            self.spec.construction_flags.get("clock_time", {}).get(
                "article_free_orders", ()))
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
            self.spec.connectors.get(k, ()) for k in ("from", "since", "until")))
        # the locale reads "HOUR minutes" with no part of the day
        self._bare_minutes = any("MERIDIEM" not in raw and "MINUTE" in raw
                                 for raw in self._lead_orders)
        self._hour_word_orders = frozenset(
            self.spec.construction_flags.get("clock_time", {}).get(
                "hour_word_orders", ()))
        # a minute under ten has its zero: "ноль пять"
        self._zero_minutes = self.spec.construction_flags.get(
            "clock_time", {}).get("minute_needs_zero", False)
        self._counted_parts = frozenset(
            entry.split()[1] for entry in self.spec.counted_meridiem_hours)
        self._alone_orders = frozenset(self.spec.construction_flags.get(
            "clock_time", {}).get("alone_orders", ()))
        self._lead_words = frozenset().union(
            self.spec.weekdays, self.spec.named_days,
            *(self.spec.connectors.get(k, ()) for k in _CLOCK_LEADS))
        self._day_joins = self._lead_words.union(
            *(self.spec.connectors.get(k, ()) for k in ("and", "article")))
        self._day_names = frozenset(self.spec.weekday_full).union(self.spec.named_days)
        self._clock_words = frozenset().union(
            self.spec.clock_landmarks, self.spec.clock_fractions)
        self._counted = self.spec.counted_noun.union(
            self.spec.counted_dose, self.spec.months) - self.spec.counted_one
        # plural surfaces of the period nouns: units, weekends, quarters
        connectors = self.spec.connectors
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
        """``(connector heads, needs month, needs clock)`` for one order."""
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

    def _licenses_daypart(self, tokens, start, end):
        """Whether a date word before a bare day part, or a number after it, ties the day
        part to a day."""
        spec = self.spec
        prev = tokens[start - 1]
        if prev.is_number or prev.text in spec.named_days or (
                prev.text in spec.weekdays or prev.text in spec.rel_markers
                or prev.text in spec.directions):
            return True
        nxt = tokens[end] if end < len(tokens) else None
        return nxt is not None and (nxt.is_number
                                    or nxt.text in spec.clock_fractions
                                    or nxt.text in spec.clock_landmarks)

    def _follows_every(self, tokens, i):
        while i and tokens[i - 1].is_number:
            i -= 1
        return i > 0 and tokens[i - 1].text in self.spec.connectors.get("every", ())

    def _candidates(self, tokens: Tuple[Token, ...]) -> List[MatchCandidate]:
        out: List[MatchCandidate] = []
        refused = []
        clocked_days = []
        texts = {t.text for t in tokens} | {t.text.split(" ", 1)[0]
                                            for t in tokens}
        has_month = any(t.text in self.spec.months for t in tokens)
        has_clock = any(_CLOCK.fullmatch(t.text) for t in tokens)
        n_numbers = sum(spoken_value(t) is not None for t in tokens)
        for (precedence, name, order), (heads, needs_month, needs_clock,
                         needs_numbers) in zip(
                self.compiled.table, self._needs):
            # an order whose required words are absent cannot match anywhere
            if (needs_month and not has_month) or (
                    needs_clock and not has_clock) or (
                    n_numbers < needs_numbers) or any(
                    texts.isdisjoint(h) for h in heads):
                continue
            for start in range(len(tokens)):
                best = _walk(order.elements, tokens, 0, start, self.spec, {})
                if best is None:
                    continue
                end, slots = best
                if end > start:
                    if ("NUM" in slots and name not in _FRACTION_COUNTS
                            and not float(slots["NUM"].value).is_integer()):
                        refused.append((start, end))
                        continue
                    # Three spoken numbers are a date only when they stand alone: a
                    # number just before the day makes a longer run (a phone or code),
                    # and what follows the year must be a break, a function word or
                    # the end, never a counted noun ("cinque tre duemila euro").
                    if name == "spoken_numeric_date" and not (
                            _stands_alone(tokens, start, end, self.spec)):
                        continue
                    # "каждый день с четверга", "каждые 2 дня с четверга": the
                    # recurrence starts on Thursday
                    if (name == "weekday_offset"
                            and self.spec.units[slots["UNIT"].text] == "day"
                            and self._follows_every(tokens, start)):
                        continue
                    # "las 8 horas del lunes" is a clock time on Monday, not
                    # an offset from it
                    if (name == "weekday_offset" and start
                            and self._hour_word_orders
                            and tokens[start].is_number
                            and tokens[start - 1].text in self.spec.hour_articles
                            and tokens[start + 1].text in self.spec
                                .connectors.get("oclock", ())
                            and tokens[start + 2].text in self.spec
                                .connectors.get("of", ())
                            and self._hour_word_holds(
                                tokens, start - 1, start + 2, tokens[start])):
                        continue
                    # The week idiom reads only where nothing after it may
                    # be the noun it counts: "jeudi en huit heures" counts
                    # hours, "en huit manches" may count rounds.
                    if (name == "day_week_idiom" and week_idiom_state(
                            tokens, end - 2, self.spec) != "ok"):
                        continue
                    # In "lundi en huit" and "samedi en huit au soir" the numeral
                    # belongs to the week idiom: neither the bare day nor a clock on
                    # "huit" is a reading of its own.
                    if (name in ("weekday_ref", "named_day")
                            and week_idiom_state(tokens, end, self.spec)
                            in ("ok", "open")):
                        continue
                    if (name == "clock_time" and week_idiom_state(
                            tokens, start - 1, self.spec) == "ok"):
                        continue
                    # A weekday whose genitive surface is ALSO the dictionary-default
                    # genitive of a "week" word ("prošle nedelje" -- dictionaries give
                    # "last week" as the primary reading of that exact genitive, not
                    # "last Sunday") is a genuinely ambiguous phrase: refuse the
                    # weekday reading instead of silently picking one sense.
                    if (name in ("weekday_ref", "weekday_of_week")
                            and ("WEEKDAY" in slots or "WEEKDAYFULL" in slots)
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")).text
                            in self.spec.connectors.get(
                                "weekday_week_ambiguous", frozenset())):
                        continue
                    # A "this" marker that a locale keeps away from a weekday ("neste
                    # luns") gives no weekday reading of its own; the bare weekday
                    # reads instead.
                    if (name == "weekday_ref" and "REL_MARKER" in slots
                            and slots["REL_MARKER"].text
                            in self.spec.connectors.get(
                                "this_not_weekday", frozenset())):
                        continue
                    # A word one or two before a day part that leaves its day unknown
                    # gives no reading: an indefinite numeral ("শীতের এক কুয়াশাভরা
                    # সকালে", "one foggy winter morning") or a day word with two
                    # directions (Bengali কাল).
                    if name == "daypart_ref":
                        _con = self.spec.connectors
                        _prev_no = _con.get("weekday_refused_prev",
                                            frozenset())
                        _wd = {k for k in range(max(1, start - 2), start)
                               if tokens[k - 1].text in self.spec.weekdays
                               and not (k > 1 and tokens[k - 2].text
                                        in _prev_no)}
                        if any((tokens[k].mention.text if tokens[k].mention
                                else tokens[k].raw).lower()
                               in _con.get("daypart_refused", frozenset())
                               and k not in _wd
                               for k in range(max(0, start - 2), start)):
                            continue
                        if (start > 0 and start - 1 not in _wd
                                and tokens[start - 1].text in _con.get(
                                    "daypart_refused_next", frozenset())):
                            continue
                    # A weekday that a word before it leaves undated (Marwari "ईस्टर
                    # रै अदीतवार", "काल सोमवार"), or that opens a range or an offset
                    # after it ("सोमवार सूं", "मंगळवार रै पछै"), gives no reading of
                    # its own.
                    if name in ("weekday_ref", "weekday_of_week",
                                "weekday_offset") and (
                            (start > 0 and tokens[start - 1].text
                             in self.spec.connectors.get(
                                 "weekday_refused_prev", frozenset()))
                            or any(t.text in self.spec.connectors.get(
                                "weekday_refused_next", frozenset())
                                for t in tokens[end:end + 2])):
                        continue
                    # cs "pro" is December in "5. pro 2026" and "for" elsewhere
                    if ("MONTH" in slots and slots["MONTH"].text
                            in self.spec.connectors.get("month_after_day", ())
                            and not _day_before(tokens,
                                                slots["MONTH"].index)):
                        continue
                    # A bare month that opens an offset after it ("नवंबर पछै", after
                    # November) is not that month, nor is ca "des" in "des de"
                    # (since), where the match holds the "de".
                    refused_next = self.spec.connectors.get(
                        "month_refused_next", ())
                    if (refused_next and slots
                            and not set(slots) - {"MONTH", "CAL_MONTH"}
                            and any({b.text, f"{a.text} {b.text}"}
                                    & refused_next for a, b in
                                    pairwise(tokens[start:end + 1]))):
                        continue
                    # In such a locale a week word right before a weekday
                    # ("आगलै हफ्तै सोमवार सूं", "इण हफ्तै रै सनीचर") is
                    # part of the weekday phrase: it reads only with it.
                    if (name == "rel_period"
                            and self.spec.connectors.get(
                                "weekday_refused_next")
                            and any(t.text in self.spec.weekdays
                                    for t in tokens[end:end + 2])):
                        continue
                    # A period next to a genitive names a day of something else: "आगलै
                    # हफ्तै रै सनीचर" (a day of next week), "मंगळवार रै आगलै दिन" (the
                    # day after Tuesday).
                    if (name == "rel_period" and "UNIT" in slots
                            and slots["UNIT"].text in self.spec.connectors.get(
                                "period_refused_unit", frozenset())):
                        continue
                    if name == "rel_period":
                        _gen = self.spec.connectors.get(
                            "period_refused_genitive", frozenset())
                        if ((end < len(tokens) and tokens[end].text in _gen)
                                or (start > 0
                                    and tokens[start - 1].text in _gen)):
                            continue
                    # A count right after a genitive counts from the noun before it,
                    # not from now: Marwari "क्रिसमस रै दो दिन पछै" is two days after
                    # Christmas.
                    if (name == "relative_offset" and start > 0
                            and tokens[start - 1].text
                            in self.spec.connectors.get(
                                "offset_refused", frozenset())):
                        continue
                    # A weekday joined to a market noun by a link word ("ssuq l
                    # letnayen", the Monday market) names the market, not a date.
                    if name == "weekday_ref" and start > 0:
                        _markets = self.spec.connectors.get(
                            "weekday_market", frozenset())
                        if ((start > 1 and tokens[start - 2].text in _markets
                             and tokens[start - 1].text
                             in self.spec.connectors.get(
                                 "weekday_link", frozenset()))
                                or (tokens[start - 1].text in _markets
                                    and "_" in tokens[start].text)):
                            continue
                    # A marker contracted with its preposition ("deste", "desta")
                    # always comes before its noun, so a match never ends on it: "a
                    # semana deste natal" is the week of Christmas, not this week.
                    if (tokens[end - 1].text
                            in self.spec.connectors.get(
                                "rel_preposed", frozenset())):
                        continue
                    # A marker after a holiday that a period noun follows opens
                    # that period: "no Natal este ano" is this year.
                    if (name == "holiday_ref" and "REL_MARKER" in slots
                            and slots["REL_MARKER"].index
                            > slots["HOLIDAY"].index
                            and end < len(tokens)
                            and tokens[end].text in self.spec.units):
                        continue
                    # Minutes after a named hour ("midi vingt") close the
                    # phrase: "à midi 20 juin" and "à midi deux amis" count
                    # something else.
                    if (name == "clock_time" and "LANDMARK" in slots
                            and "MINUTE" in slots
                            and (self.spec.conventions.landmark_dir_minute_closes
                                 if "CLOCKDIR" in slots else
                                 self.spec.conventions.landmark_minute_closes)
                            and self._no_landmark_minute(tokens, slots, end)):
                        continue
                    # "passou de 6 para 8 horas" changes a length, "dez para
                    # as três horas de aula" counts one, and "um quarto para
                    # o meio-dia e meia" names a later hour.
                    if (name == "clock_time" and "CLOCKDIR" in slots
                            and ("HOUR" in slots or "LANDMARK" in slots)
                            and self._no_to_clock(tokens, slots, end)):
                        continue
                    if name == "clock_time" and self._led_range(
                            tokens, slots, start, end):
                        continue
                    if (name == "holiday_ref" and "REL_MARKER" in slots
                            and "holiday_postposed" in self.spec.connectors
                            and slots["REL_MARKER"].index
                            > slots["HOLIDAY"].index
                            and not self._postposed_holiday(tokens, slots, end)):
                        continue
                    # An ISO week of a year is one week: a plural week noun
                    # ("duas semanas de 2026", "the last weeks of 2026")
                    # counts weeks or names a stretch of them.
                    if (name == "iso_week_ref"
                            and any(t.text in self._plural_periods
                                    for t in tokens[start:end])):
                        continue
                    # Some words open a day part only right after a day: "el llunes de
                    # mañana" is Monday morning, but in "a partir de mañana" and "el
                    # día de mañana" the word "mañana" is tomorrow.
                    if (name == "daypart_ref" and "REL_MARKER" not in slots
                            and tokens[start].text
                            in self.spec.connectors.get(
                                "daypart_after_day", frozenset())
                            and (start == 0
                                 or (tokens[start - 1].text
                                     not in self.spec.weekdays
                                     and tokens[start - 1].text
                                     not in self.spec.named_days))):
                        continue
                    # "friday, next week is busy": a weekday and a relative
                    # week in different clauses are two mentions, not one
                    # day of the shifted week.
                    if (name == "weekday_of_week"
                            and any(t.break_before
                                    for t in tokens[start + 1:end])):
                        continue
                    # A bare weekday match immediately followed by an unconsumed
                    # genitive/duration "day" word ("nedelju dana") is the frozen
                    # idiom that disambiguates a week-doubling weekday word AS a week
                    # -- but expressing that reading needs grammar this family does
                    # not have.
                    if (name == "weekday_ref" and end < len(tokens)
                            and self.spec.units.get(tokens[end].text)
                            == "day"):
                        continue
                    # A marker after the period noun ("del mes que viene")
                    # is not the marker of a period noun that follows it:
                    # "del mes este año" holds a month and a year, so "este"
                    # opens "este año" and stays out of the month scope.
                    if (name == "scoped_ordinal" and "REL_MARKER" in slots
                            and "SCOPE_UNIT" in slots
                            and slots["REL_MARKER"].index
                            > slots["SCOPE_UNIT"].index
                            and end < len(tokens)
                            and tokens[end].text in self.spec.units):
                        continue
                    # A marker that only modifies a singular period ("the following
                    # week") gives no date before a plural period word ("the following
                    # weeks were hard"), which names no single period.
                    _mi = (slots["REL_MARKER"].index if "REL_MARKER" in slots
                           else start - 1)
                    if (0 <= _mi < len(tokens) - 1
                            and tokens[_mi].text in self.spec.connectors.get(
                                "singular_only", frozenset())
                            and tokens[_mi + 1].text in self._plural_periods):
                        continue
                    # "Last" also means final (Priberam s.v. "último", 1: "Que vem ou
                    # está depois de todos"), and an "of" phrase after the period says
                    # what it is the final one of: "o último dia de escola" is the
                    # final day of school, not yesterday.
                    if (name == "rel_period" and "REL_MARKER" in slots
                            and slots["REL_MARKER"].text
                            in self.spec.connectors.get(
                                "ordlast", frozenset())
                            and self._final_of(tokens,
                                               slots["REL_MARKER"].index,
                                               end)):
                        continue
                    # A weekday word that is also a feminine ordinal ("a segunda
                    # dose", "pela segunda vez", "quinta vez") names a Monday only
                    # when no ordinal noun follows it.
                    _wd = slots.get("WEEKDAY") or slots.get("WEEKDAYFULL")
                    if (name == "weekday_ref" and _wd is not None
                            and end < len(tokens)
                            and not tokens[end].break_before
                            and ((_wd.text in self.spec.connectors.get(
                                "weekday_ordinal_homonym", frozenset())
                                  and tokens[end].text
                                  in self.spec.connectors.get(
                                      "ordinal_noun", frozenset()))
                                 or (_wd.text in self.spec.connectors.get(
                                     "weekday_fraction_homonym", frozenset())
                                     and tokens[end].text
                                     in self.spec.connectors.get(
                                         "fraction_noun", frozenset())))):
                        continue
                    # "faz N anos" counts back ("faz dois anos") only at the start of
                    # a clause; after a subject it is the verb "to turn" ("a minha
                    # filha faz dez anos").
                    if (name == "relative_offset" and "MARKER" in slots
                            and slots["MARKER"].text
                            in self.spec.connectors.get(
                                "past_clause_initial", frozenset())
                            and "UNIT" in slots
                            and self.spec.units.get(
                                slots["UNIT"].text) == "year"
                            and slots["MARKER"].index > 0
                            and tokens[slots["MARKER"].index - 1].text
                            not in self.spec.connectors.get(
                                "clause_lead", frozenset())):
                        continue
                    # A month count is an age too ("o bebé faz dois meses": Priberam
                    # s.v. "fazer", 13: "Atingir determinado tempo ou determinada
                    # quantidade", https://dicionario.priberam.org/fazer), but only
                    # with its subject alone before "faz" (see ``_subject_opens``).
                    if (name == "relative_offset" and "MARKER" in slots
                            and slots["MARKER"].text
                            in self.spec.connectors.get(
                                "past_clause_initial", frozenset())
                            and "UNIT" in slots
                            and self.spec.units.get(
                                slots["UNIT"].text) == "month"
                            and slots["MARKER"].index > 0
                            and not (end < len(tokens)
                                     and tokens[end].text
                                     in self.spec.connectors.get(
                                         "elapsed_que", frozenset()))
                            and self._subject_opens(tokens,
                                                    slots["MARKER"].index)):
                        continue
                    # Impersonal "fazer" also names the weather (Priberam s.v.
                    # "fazer", 26: "Haver determinada condição atmosférica",
                    # https://dicionario.priberam.org/fazer): "faz um dia lindo", "faz
                    # um dia de sol".
                    if (name == "relative_offset" and "MARKER" in slots
                            and slots["MARKER"].text
                            in self.spec.connectors.get(
                                "past_clause_initial", frozenset())
                            and "NUM" in slots and slots["NUM"].value == 1
                            and "UNIT" in slots
                            and self.spec.units.get(
                                slots["UNIT"].text) == "day"
                            and end < len(tokens)
                            and not tokens[end].break_before
                            and (tokens[end].text in self.spec.connectors.get(
                                "weather_adjective", frozenset())
                                 or (end + 1 < len(tokens)
                                     and tokens[end].text
                                     in self.spec.connectors.get(
                                         "of", frozenset())
                                     and tokens[end + 1].text
                                     in self.spec.connectors.get(
                                         "weather_noun", frozenset())))):
                        continue
                    # A numeral that is also the indefinite article, with
                    # the bare unit and a genitive after it, is "one day of
                    # winter", not "in one day" (``marker_indef_one.voc``).
                    if (name == "relative_offset" and "NUM" in slots
                            and tokens[slots["NUM"].index].mention
                            and tokens[slots["NUM"].index].mention.text.lower()
                            in self.spec.connectors.get(
                                "indef_one", frozenset())
                            and "UNIT" in slots
                            and slots["UNIT"].index == slots["NUM"].index + 1
                            and end < len(tokens)
                            and tokens[end].text
                            in self.spec.connectors.get("of", frozenset())):
                        continue
                    # A relative clause after the unit makes the count a noun phrase:
                    # Kabyle "deg sebɛa wussan i d-yeqqimen" is "in the seven days
                    # that remain", no offset.
                    if (name == "relative_offset" and "UNIT" in slots
                            and end < len(tokens)
                            and slots["UNIT"].index == end - 1
                            and _connector_span("count_relative", tokens,
                                                end, self.spec)):
                        continue
                    # A direction word after the unit counts only if it can follow its
                    # count: "dois anos atrás" does, while "em" is a preposition and
                    # "dois anos em maio" is not "in two years".
                    postposed = self.spec.connectors.get(
                        "postposed_direction")
                    if (postposed and name == "relative_offset"
                            and "MARKER" in slots and "UNIT" in slots
                            and slots["MARKER"].index > slots["UNIT"].index
                            and slots["MARKER"].text not in postposed):
                        continue
                    # Some direction words are sourced with a count of days only
                    # (Kabyle "seld sin wussan", "sin wussan ɣer deffir").  They
                    # take no other unit, and a postposed one before the count is
                    # the adverb "back".
                    if (name == "relative_offset" and "MARKER" in slots
                            and "UNIT" in slots
                            and slots["MARKER"].text in self.spec.connectors.get(
                                "day_count_only", frozenset())
                            and (self.spec.units.get(slots["UNIT"].text) != "day"
                                 or (postposed
                                     and slots["MARKER"].text in postposed
                                     and slots["MARKER"].index
                                     < slots["UNIT"].index))):
                        continue
                    # A spelled ordinal after an indefinite article ("a third of the
                    # month is gone", "an eighth of March") is a fraction, never a
                    # day-of-month: a date names its day with the definite article or
                    # none ("the third of the month", "third of March").
                    if (name == "month_day_ref" and "ORD" in slots
                            and slots["ORD"].index > 0
                            and tokens[slots["ORD"].index - 1].text
                            in self.spec.connectors.get("indef", frozenset())):
                        continue
                    # The mirror of the veto above, on the other side of the weekday:
                    # a COUNT immediately before a weekday word that doubles as a
                    # duration ("ორი კვირა" -- two weeks, or two Sundays) can only be
                    # the duration, and a locale that ships no such duration unit
                    # cannot express it.
                    if (name == "weekday_ref" and start > 0
                            and tokens[start - 1].is_number
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")) is not None
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")).text
                            in self.spec.connectors.get(
                                "weekday_counted_ambiguous", frozenset())):
                        continue
                    # "the year 1 am" is the Anno Mundi era marker, not the 01:00
                    # ante-meridiem clock: veto a bare HOUR+MERIDIEM clock reading
                    # whose hour sits immediately after a year-word ("year"/"years"),
                    # so the clock parser never captures the era-marked value.
                    if (name == "clock_time" and "MERIDIEM" in slots
                            and "CLOCK" not in slots and start > 0
                            and tokens[start - 1].text
                            in self.spec.connectors.get(
                                "year_word", frozenset())):
                        continue
                    # A subtractive-clock reading ("6 to 8" == 6 minutes to eight)
                    # whose hour is immediately followed by a DURATION unit is not a
                    # clock at all: "6 to 8 hours" / "5 to 10 minutes" name an
                    # interval length, not a time of day.
                    # The hour word after an hour with its article is no
                    # length: "dez para as três horas".
                    if (name == "clock_time" and "CLOCKDIR" in slots
                            and end < len(tokens)
                            and tokens[end].text in (
                                set(self.spec.units)
                                | set(self.spec.singular_units))
                            and not (
                                tokens[end].text
                                in self.spec.connectors.get("oclock", ())
                                and "HOUR" in slots
                                and tokens[slots["HOUR"].index - 1].text
                                in self.spec.connectors.get("article", ()))):
                        continue
                    # "semmus d mraw n ddqayeq" is fifteen minutes
                    if "MINUTE" in slots and self._counts_minutes(
                            tokens, slots["MINUTE"].index + 1):
                        continue
                    # A fraction-of-the-hour reading ("половина двадцатого")
                    # whose hour word is followed by a unit or scope-unit noun
                    # names that noun's ordinal, not a clock: "в половине
                    # двадцатого века" is the middle of the 20th century, not
                    # 19:30.  Veto it so the noun phrase is left unread.
                    if (name == "clock_time" and "FRACTION" in slots
                            and "HOUR" in slots and end < len(tokens)
                            and tokens[end].text in (
                                set(self.spec.units)
                                | set(self.spec.singular_units)
                                | set(self.spec.scope_units))):
                        continue
                    # "new year 15 minutes" is a duration, not the year 2015:
                    # YEARANY's only gate below YEAR's own is >=2 digits (no >=32
                    # lower bound, see its _bind docstring), so it also swallows the
                    # leading number of a trailing duration/count phrase.
                    if (name == "new_year_ref" and "YEARANY" in slots
                            and end < len(tokens)
                            and tokens[end].text in (
                                set(self.spec.units)
                                | set(self.spec.singular_units))):
                        continue
                    # Positional licensing for the bare-daypart reading: a capitalised
                    # daypart word that is the tail of a capitalised multi-word phrase
                    # ("Guy Fawkes Night", "Twelfth Night") is a proper-noun holiday
                    # name, not the night band -- refuse the bare "DAYPART" order so
                    # the daypart never hijacks the noun and strands the rest of the
                    # name.
                    if (name == "daypart_ref" and list(slots) == ["DAYPART"]
                            and self.spec.conventions.bare_daypart_initial
                            and start > 0
                            and not tokens[start].sentence_break_before
                            and not self._licenses_daypart(tokens, start, end)):
                        continue
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and slots["DAYPART"].text in self.spec.connectors.get(
                                "daypart_after_day", frozenset())
                            and not _follows_day(
                                tokens, slots["DAYPART"].index, self.spec)):
                        continue
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and "REL_MARKER" not in slots
                            and self.spec.conventions.daypart_proper_noun_guard
                            and start > 0
                            and tokens[start].cap
                            and tokens[start].prev_cap):
                        continue
                    # The mirror, on the other side of the day-part, of the
                    # counted-weekday veto above: a COUNT on a unit whose clock
                    # reading the locale REFUSES ("saa tatu usiku" -- Swahili hour
                    # three of the night, unreadable because the traditional count
                    # runs from sunrise and both conventions occur in print) sitting
                    # immediately before a bare day-part word.
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and "REL_MARKER" not in slots
                            and _counted_refused_unit_before(
                                tokens, start, self.spec)):
                        continue
                    # A day-part word that is also a named-day word (es
                    # "mañana") after "<article> <noun> de" is the named day.
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and "REL_MARKER" not in slots
                            and _named_day_homograph(
                                tokens, slots["DAYPART"].index, self.spec)):
                        continue
                    if ("DAYPART" in slots and _counted_plural_daypart(
                            tokens, slots["DAYPART"].index, self.spec)):
                        continue
                    if (name == "calendar_date" and "MONTH" in slots
                            and "DAY" not in slots and "YEAR" not in slots
                            and not self._month_homograph_licensed(
                                tokens, slots["MONTH"].index)):
                        continue
                    # "the last TWO days of the month" is not "the 2nd day of the
                    # month": a rel-marker ("last"/"next"/"this") sitting UNCONSUMED
                    # immediately before a scoped-ordinal match means the number is a
                    # COUNT under that modifier ("last two" -- a 2-day span), not the
                    # ordinal day-of-month the ORD slot read.
                    if (name == "scoped_ordinal" and start > 0
                            and tokens[start - 1].text in self.spec.rel_markers):
                        continue
                    # be "3 дня" and "трэцяй дня" are 15:00, and "трэцяга дня"
                    # the third day
                    if (name == "scoped_ordinal" and "SCOPE_UNIT" in slots
                            and self.spec.counted_meridiems
                            and slots["SCOPE_UNIT"].text in self.spec.meridiems
                            and (not slots["ORD"].ordinal
                                 or is_ordinal_hour(slots["ORD"], self.spec))):
                        continue
                    # "június 5-én, pénteken" is a date and its weekday; "június
                    # első péntekje" counts Fridays.  The number is the day after a
                    # comma, when it is no ordinal, and above the five weeks that a
                    # month can hold.
                    if (name == "scoped_ordinal" and "MONTH" in slots
                            and "WEEKDAY" in slots and "ORD" in slots
                            and slots["MONTH"].index == slots["ORD"].index - 1
                            and slots["WEEKDAY"].index == slots["ORD"].index + 1
                            and (slots["WEEKDAY"].break_before
                                 or not slots["ORD"].ordinal
                                 or slots["ORD"].value > 5)):
                        continue
                    # "3 mar 2019" is a date: an abbreviation that names a month
                    # and a weekday is the month between a cardinal and a year
                    if (name == "scoped_ordinal" and "GYEAR" in slots
                            and "WEEKDAY" in slots and "ORD" in slots
                            and slots["WEEKDAY"].text in self.spec.months
                            and slots["WEEKDAY"].index == slots["ORD"].index + 1
                            and slots["GYEAR"].index
                            == slots["WEEKDAY"].index + 1
                            and not slots["ORD"].ordinal):
                        continue
                    # a weekday with no extent is lent by the other end of a
                    # range: "friday the 13th to the 15th"
                    if (name == "month_day_ref" and "WEEKDAYFULL" in slots
                            and (slots["WEEKDAYFULL"].char_start is None
                                 or self._beside_named_day(tokens, start)
                                 or not self._names_the_day(tokens, end))):
                        continue
                    if (name == "month_day_ref" and order.raw in self._closed_orders
                            and not self._closed_day(tokens, start, end,
                                                     slots["ORD"], order.raw
                                                     in self._clocked_orders)):
                        continue
                    # No punctuation between an hour and the minute right
                    # after it ("he scored three, twenty"); a lead order
                    # (``lead_orders``) also refuses punctuation anywhere
                    # between them and needs a clock lead before the hour,
                    # never a noun ("room three twenty in the afternoon").
                    # A minute with its unit after a comma on an older order
                    # still reads ("um 3 Uhr, 20 Minuten").
                    # "12 noon", "12 midnight": only twelve stands before the
                    # name of its own instant
                    if (name == "clock_time" and "LANDMARK" in slots
                            and "HOUR" in slots and "CLOCKDIR" not in slots
                            and slots["HOUR"].value != 12):
                        continue
                    if name == "clock_time" and "MINUTE" in slots:
                        _h = slots["HOUR"].index if "HOUR" in slots else -1
                        _m = slots["MINUTE"].index
                        if ("MINZERO" in slots
                                and not 1 <= tokens[_m].value <= 9):
                            continue
                        if _m == _h + 1 and tokens[_m].break_before:
                            continue
                        # "1st to 3rd period" is no minute to three
                        if "CLOCKDIR" in slots and tokens[_m].ordinal:
                            continue
                        # pl "za pięć ósma rano" is five to eight, and "kup 2 3
                        # rano" has no hour: a bare one is an ordinal there
                        if _m == _h + 1 and (
                                tokens[_m].ordinal and tokens[_m].spelled
                                or start == _h and not tokens[_h].ordinal
                                and self.spec.lead_hour_endings):
                            continue
                        # "um 8 Uhr 3 Stunden": a number with a unit of its
                        # own counts that unit, not minutes past the hour
                        # ("at 17 30 hours" is one clock: no clock word
                        # stands between hour and minute)
                        if (_m == end - 1 and end < len(tokens)
                                and self.spec.units.get(tokens[end].text)
                                not in ((None, "minute", "hour")
                                        if _m == _h + 1
                                        else (None, "minute"))):
                            continue
                        if (self._zero_minutes and _m > _h
                                and "CLOCKDIR" not in slots
                                and self._is_no_minute(tokens, end, slots)):
                            continue
                        # de "um 8 Uhr ein": a minute that stands alone is
                        # "eins" (``marker_minute_article.voc``)
                        if (_m > _h and tokens[_m].spelled in self.spec
                                .connectors.get("minute_article", ())
                                and not (end < len(tokens) and self.spec.units
                                         .get(tokens[end].text) == "minute")):
                            continue
                        if (_m == end - 1 and _m > _h
                                and not {"MINZERO", "CLOCKDIR"} & set(slots)
                                and self._counts_next_word(tokens, _m)):
                            continue
                        if order.raw in self._lead_orders and (
                                tokens[_m].ordinal
                                or any(t.break_before
                                       for t in tokens[_h + 1:_m + 1])
                                or not self._clock_lead(tokens, _h)
                                or ("MERIDIEM" not in slots
                                    and not self._bare_minute_holds(
                                        tokens, end, slots))):
                            continue
                    elif (name == "clock_time" and self._lead_orders
                          and order.raw in self._lead_orders
                          and not self._clock_lead(tokens,
                                                   slots["HOUR"].index)):
                        continue
                    elif (name == "clock_time"
                          and order.raw in self._article_free_orders
                          and not self._frees_article(tokens, start, end)):
                        continue
                    if (name == "clock_time"
                            and order.raw in self._hour_word_orders
                            and not self._hour_word_holds(
                                tokens, start, end, slots["HOUR"])):
                        continue
                    if (name in ("clock_time", "clock_this_daypart")
                            and "HOUR" in slots):
                        if not self._clock_words_hold(tokens, start, end,
                                                      order.raw, slots):
                            continue
                    # A bare hour that is really a day-of-month is a date, not a
                    # clock: "June 15 in the morning" tokenises the day number "15" as
                    # a HOUR under the "at? HOUR in? article? MERIDIEM" order, whose
                    # 4-token span then out-spans the 2-token "June 15" calendar_date
                    # in _select -- so the clock hijacks the day-of-month.  Veto a
                    # HOUR right after a MONTH (one article may stand between).  Only
                    # the bare reading: Catalan "les" is both "at" and the article,
                    # so with CLOCKDIR/FRACTION ("les nou i quart") the veto would
                    # drop a real clock.  A month that has its day takes no second one:
                    # after an "at" of clause_dated_at.voc the number is the hour
                    # ("il 5 giugno alle 9").  An ordinal is no hour ("alle prime ore").
                    if (name == "clock_time" and "HOUR" in slots
                            and "CLOCKDIR" not in slots
                            and "FRACTION" not in slots):
                        _hi = slots["HOUR"].index - 1
                        _art = self.spec.connectors.get(
                            "article", frozenset())
                        _dated_at = False
                        if _hi >= 0 and tokens[_hi].text in _art:
                            _dated_at = (tokens[_hi].dated_clock
                                         and not slots["HOUR"].ordinal)
                            _hi -= 1
                        # ru "1 июля 10 утра до 6 вечера"
                        _dated_at |= ("MERIDIEM" in slots
                                      and bool(self.spec.counted_meridiems))
                        if (_hi >= 0 and tokens[_hi].text in self.spec.months
                                and not (_dated_at
                                         and self._has_day(tokens, _hi))):
                            continue
                    # A bare-hour clock immediately after an article-less "at" is not
                    # a licensed clock time in a language that always names the hour
                    # WITH its agreeing article ("a la una", "às três") -- "a un
                    # rato"/"daqui a um bocado" tokenise the everyday indefinite
                    # article/count "un"/"um" as the numeral 1, and the bare "a"
                    # connector alone then reads it as 01:00, fabricating a time out
                    # of "in a while" and "reached an agreement".
                    if (name == "clock_time" and "HOUR" in slots
                            and "CLOCKDIR" not in slots
                            and "FRACTION" not in slots
                            and "MINUTE" not in slots
                            and "MERIDIEM" not in slots
                            and self.spec.conventions.bare_at_markers):
                        _ai = slots["HOUR"].index - 1
                        if (_ai >= 0 and tokens[_ai].text
                                in self.spec.conventions.bare_at_markers):
                            continue
                    # A bare hour does not drop the minutes said after it
                    # ("vinieron las tres treinta" is not 03:00).
                    if (name == "clock_time" and self._bare_minutes
                            and set(slots) == {"HOUR"}
                            and all(t.text in self.spec.connectors.get(
                                        "oclock", ())
                                    for t in tokens[slots["HOUR"].index + 1:end])
                            and _minutes_close_clause(tokens, end)):
                        continue
                    # "alarm for 10" is a clock, "alarm for 10 minutes" is a
                    # length, and "alarm for 7 e meia" has minutes that the
                    # bare hour would drop (``marker_alarm_at.voc``).
                    if (name == "clock_time"
                            and _connector_span("alarm_at", tokens, start,
                                                self.spec)
                            and (_alarm_hour_goes_on(tokens, end, self.spec)
                                 or ("MERIDIEM" not in slots
                                     and _day_cue_follows(tokens, end,
                                                          self.spec)))):
                        continue
                    # A holiday name takes no indefinite article when it is an
                    # adjective plus a weekday: "have a good friday" is the adjective
                    # and the day, not Good Friday.
                    if "HOLIDAY" in slots and start > 0:
                        _surface = slots["HOLIDAY"].text.split()
                        _indef = self.spec.connectors.get(
                            "holiday_indef", frozenset())
                        _prev = tokens[start - 1]
                        if (len(_surface) > 1 and _indef
                                and any(w in self.spec.weekdays
                                        for w in _surface)
                                and (_prev.text in _indef
                                     or (_prev.is_number
                                         and _prev.value == 1))):
                            continue
                    if "CAL_MONTH" in slots:
                        cal = _calendar_for_surface(
                            self.spec, slots["CAL_MONTH"].text)
                        # A calendar with a bounded tabulated sibling (umm_al_qura
                        # backs the unbounded islamic_civil arithmetic) must not read
                        # a YEAR beyond that table as a genuine reckoned year:
                        # "ramadan 2027" is the Gregorian-2027 occurrence of the
                        # holiday, not AH 2027 (2588 CE).
                        if cal is not None and "YEAR" in slots:
                            sib = next((c for c in CALENDARS.values()
                                        if getattr(c, "fallback", None) == cal
                                        and getattr(c, "labels", None)), None)
                            try:
                                _yr = int(slots["YEAR"].value)
                            except (TypeError, ValueError):
                                _yr = None
                            if (sib is not None and _yr is not None
                                    and _yr > max(y for y, _ in sib.labels)):
                                continue
                    elif "HOLIDAY" in slots:
                        # trace the well-known binding (key + provenance) so
                        # explain() shows which holiday and which source named it
                        key = self.spec.holidays.get(slots["HOLIDAY"].text)
                        src = self.spec.holiday_sources.get(key, "")
                        cal = f"{key} <{src}>" if key else None
                    else:
                        cal = None
                    kept = (clocked_days if order.raw in self._clocked_orders
                            else out)
                    kept.append(MatchCandidate(
                        Match(name, (start, end), slots, calendar=cal),
                        precedence))
        # "next month friday evening": the evening is that of the friday, and the
        # month is a reading of its own
        times = {c.match.span[0] for c in out
                 if c.match.construction in ("clock_time", "daypart_ref")}

        def _names_no_day(match):
            end = match.span[1]
            if (match.construction != "weekday_of_week"
                    or self.spec.units.get(match.slots["UNIT"].text) == "week"
                    or tokens[end - 1] is not match.slots["WEEKDAYFULL"]):
                return False
            joins = {w for key in ("at", "article", "in", "during")
                     for w in self.spec.connectors.get(key, ())}
            while (end not in times and end < len(tokens)
                   and tokens[end].text in joins):
                end += 1
            return end in times

        out = [c for c in out if not _names_no_day(c.match)]
        # "les 2,5 dernières semaines" is no single last week
        out = [c for c in out
               if c.match.construction not in ("rel_period", "weekend_ref")
               or not any(lo <= c.match.span[0] and c.match.span[1] <= hi
                          for lo, hi in refused)]
        out = self._flag_place_names(tokens,
                                     self._flag_counted_hours(tokens, out))
        return out + [d for d in clocked_days
                      if self._has_clock(tokens, d.match, out)
                      and not self._has_other_date(tokens, d.match, out)]

    def _clock_words_hold(self, tokens, start, end, raw, slots) -> bool:
        """The locale's word lists against a clock reading with an hour."""
        hour = slots["HOUR"].index
        words = [t.text for t in tokens[start:end]]
        said = tokens[hour].spelled or tokens[hour].raw
        if (said in self.spec.not_hours
                or hour and f"{tokens[hour - 1].text} {said}"
                in self.spec.not_hours):
            return False
        if (hour and f"{tokens[hour - 1].text} {said}" in self.spec.not_lone_hours
                and not {"MINUTE", "MERIDIEM"} & set(slots)):
            return False
        if (self.spec.lead_hour_endings and "MERIDIEM" not in slots
                and hour and tokens[hour].ordinal
                and tokens[hour - 1].text
                in self.spec.connectors.get("clock_lead", ())
                and not _said_with(tokens[hour], self.spec.lead_hour_endings)):
            return False
        opens = start == 0 or tokens[start].break_before
        closes = end == len(tokens) or tokens[end].break_before
        if "MINUTE" in slots:
            minute = slots["MINUTE"].index
            if any(i >= 0 and tokens[i].text in self.spec.clock_not_article
                   for i in (hour - 1, minute - 1)):
                return False
        if (raw in self._alone_orders and not (opens and closes)
                and (opens or not self._clock_lead(tokens, hour))):
            return False
        # A zone in words is not read, and the clock without it is wrong:
        # "на 6 вечера по Киеву".
        if ((raw in _PART_OF_DAY_ORDERS or raw == "na HOUR")
                and tokens[start].zone_said):
            return False
        if (raw in _PART_OF_DAY_ORDERS
                and not self._part_of_day_hour(tokens, start, end, hour,
                                               slots["MERIDIEM"])):
            return False
        if raw == "na HOUR" and not self._alarm_day_before(tokens, start, end):
            return False
        night = slots.get("MERIDIEM")
        # a range end borrows the period of the other end: it wrote no words
        if night is not None and night.char_start is None:
            return True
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
            return False
        if (night is not None and night.text in self.spec.meridiem_needs_of
                and tokens[night.index - 1].text not in self.spec.meridiem_of
                and not self.spec.connectors.get("at", frozenset())
                .intersection(words)):
            return False
        return True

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

    def _led_range(self, tokens, slots, start, end):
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
