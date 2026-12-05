"""Tokens -> matches, with precedence and longest-span resolution.

Each construction order is matched by a plain backtracking walk over its
:class:`SlotElement` sequence (optional slots try both present and
skipped; the longest consumption wins).  Slot binding is a single lookup
into the language's typed vocab maps -- there are no per-language regexes
to debug, only named slots.

Overlap resolution follows the doc: among competing matches the longest
span wins, ties broken by precedence (era > scoped > calendar > ...).
Selected matches never overlap.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Dict, FrozenSet, List, Optional, Tuple

from numtag import Kind, Reason as NumberReason

from chronologia.extract import tokenizer
from chronologia.calendars import CALENDARS
from chronologia.extract.compiler import CompiledSpec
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
    """True for a day or year number, a month, or a holiday name written as a
    day and a month ("25 de abril"); a name that starts with an article
    ("le 14 juillet") starts with a word that is no part of the date."""
    return (token.is_number or token.text in spec.months
            or (token.text in spec.holidays
                and token.text.split()[0].isdigit()))


def follows_place_noun(tokens: Tuple[Token, ...], first: int,
                       spec: LangSpec) -> bool:
    """True when the date part ``tokens[first]`` directly follows a place noun,
    with no break between and at most one place link word."""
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
    """Which registered calendar owns a calendar-month surface (surfaces are
    unique across calendars within a language, so the first hit is the
    only hit)."""
    for cal_key, months in spec.calendar_months.items():
        if surface in months:
            return cal_key
    return None


#: The years a bare numeral may name.  A written year is a 4-5 digit run, so
#: the window is 1000..99999: four digits for the Common Era, five for the
#: Human/Holocene Era form (HE = CE + 10000, see :mod:`chronologia.eras`) that
#: "the year 12000" is written in.  Every path that reads a year from a plain
#: number -- digits here, a spelled composition in the number fold, a
#: NUM x SCALE phrase in the resolver -- measures against this one window, so
#: a magnitude no digit year could carry is refused rather than resolved.
GYEAR_MIN, GYEAR_MAX = 1000, 99999


@dataclass(frozen=True)
class MatchCandidate:
    match: Match
    precedence: int


def _is_bare_hour(match: Match) -> bool:
    """A clock that is a marker and an hour only: "at 5", "a las 3"."""
    hour = match.slots.get("HOUR")
    return (match.construction == "clock_time" and hour is not None
            and set(match.slots) == {"HOUR"}
            and match.span[0] < hour.index == match.span[1] - 1)


def _is_era_marker(token: Token, spec: LangSpec) -> bool:
    """Whether ``token`` is a BC/AD era marker -- the surface test the ``ERA``
    slot applies, shared with the ``YEAR`` slot's lookahead below."""
    return (token.text in spec.connectors.get("bc", frozenset())
            or token.text in spec.connectors.get("ad", frozenset()))


def spoken_value(token: Token) -> Optional[float]:
    """The value of a number token that is not a count.  A lone word "one"
    that the number fold keeps as an article ("uno") has the value 1."""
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
        # day-only sibling of UNIT -- the "the day after/before <named day>"
        # idiom (constructions ``named_day_after``/``named_day_before``) only
        # ever shifts by a WHOLE DAY (``resolver._named_day_offset`` declines
        # any other unit), so a sub-day unit ("an hour") must never bind this
        # slot at all.  Before this slot existed, "an hour before tomorrow at
        # 9" matched the bare ``UNIT`` slot here, WON the span as the longest
        # match against the general offset construction, then the resolver
        # declined it (unit != day) -- and the matcher, having already
        # committed to that (losing) span, never fell back to matching
        # "tomorrow" as its own ``named_day`` reference with "an hour before"
        # left as a stranded pre-amble for the general anchored-offset pass.
        # The whole phrase silently vanished/mis-resolved instead. Binding
        # this slot to "day" only lets "an hour before tomorrow" fail this
        # construction outright, so the matcher picks the (correct) bare
        # ``named_day`` reading instead.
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
        return token.is_number and 1 <= (token.value or 0) <= 31
    if name == "ERA":
        # an era marker trailing a bare YEAR ("500 BC", "44 AD") so a
        # construction that grounds on a year -- calendar_date,
        # weekend_of_month, quarter_ref -- can compose with an era-qualified
        # year exactly like the dedicated era_bc/era_ad constructions do,
        # instead of silently reading the number as a bare (common-era)
        # Gregorian year and stranding the marker as remainder.
        #
        # Deliberately BC/AD only, not the full offset-era set:
        # * calendar-backed eras (hijri, solar_hijri) number a DIFFERENT
        #   calendar's own months, so mixing them with a Gregorian
        #   MONTH/quarter slot would be incoherent -- those stay on their
        #   own dedicated era_* constructions.
        # * Buddhist Era's "be" marker is guarded to fire ONLY at
        #   end-of-clause everywhere else in the grammar (see era_buddhist_be
        #   construction) specifically because it collides with the common
        #   English verb "be" ("will june be there").  This slot has no
        #   such position guard, and a resolver decline (``None``) here
        #   does NOT fall back to a shorter match without ERA -- the
        #   matcher tries the longest candidate span first and does not
        #   retry -- so speculatively binding "be" would silently break
        #   ordinary "june" + verb-"be" sentences that used to resolve
        #   fine.  Buddhist-Era composition with these three constructions
        #   stays unsupported (refuses -- see the resolvers' guards) rather
        #   than risk that regression.
        return _is_era_marker(token, spec)
    if name == "YEAR":
        # a bare number reads as a year when it is too big to be a day/count
        # (>=32) or written with >=4 digits; an apostrophe cue ("'20", "'08")
        # licenses even a small two-digit run as a year -- it is the strong
        # signal a two-digit year was intended, so it is not silently dropped.
        # The length checks measure the DIGIT run, not the raw: a 2-digit
        # ordinal ("10th") is 4 raw chars (two digits + "th") and used to sneak
        # "March 5th, 10th" into a bogus GYEAR=10 reading, yet a language year
        # surface carries its own suffix too (Basque "2020ko" = "of 2020"), so
        # counting digits keeps the real 4-digit year while rejecting the
        # 2-digit ordinal.
        n_digits = sum(c.isdigit() for c in token.raw)
        if not token.is_number:
            return False
        # An explicit era marker the SAME order goes on to bind removes the
        # day-of-month ambiguity the >=32 floor exists to guard: "31" in
        # "march 15th, 31 bc" cannot be anything but a year, and the day slot
        # is already filled.  Without this the ERA-bearing order fails to
        # match at all, the shorter month-day reading wins, and the parser
        # answers with the NEXT occurrence of march 15th while stranding "bc"
        # in the remainder -- a confident answer two millennia adrift.  The
        # marker must be claimed by an ERA element still ahead in this order:
        # loosening the floor for a marker no slot binds would only trade one
        # wrong year for another and strand the marker just the same.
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
        # like YEAR, but WITHOUT the >=32 lower bound: used only by
        # constructions whose leading word already disambiguates a trailing
        # number as a year rather than a day/count ("new year 27" cannot mean
        # a day-of-month -- there is no month/day slot in this construction),
        # so the two-digit-year pivot must bind uniformly regardless of
        # whether the value happens to be <32 ("27") or >=32 ("99").  Still
        # requires >=2 digits so a stray single digit doesn't get read as a
        # year.
        n_digits = sum(c.isdigit() for c in token.raw)
        return token.is_number and n_digits >= 2
    if name == "SMALLYEAR":
        # a year below the bare GYEAR window (< 1000), licensed ONLY when an
        # explicit "year_word" sits in front of it in the order string --
        # that word is what tells "in year 5" apart from "in a year" + a
        # stranded count.  Without the word a small number stays ambiguous
        # with a day/count and is refused here (year_ref's GYEAR order still
        # binds it unqualified once it reaches 4 digits).
        raw = token.raw.rstrip(".")
        return (token.is_number and raw.isdigit() and raw[0] != "0"
                and 0 < int(raw) < GYEAR_MIN)
    if name == "GYEAR":
        # a standalone Gregorian year: a bare digit run inside the GYEAR
        # window, so small integers ("5", "123") and digit soup
        # ("1234567890") never read as a year when nothing else anchors them
        raw = token.raw.rstrip(".")
        # an apostrophe two-digit run is a bare year on its own ("'99", "in
        # '05"): the apostrophe licenses it even though it falls below the
        # 4-digit GYEAR window -- the resolver pivots it through the anchor
        # window.  A leading zero here is a written year digit ("'05"), not a
        # clock reading, so it is allowed for the apostrophe form only.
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
        # a bare four-digit HHMM whose leading digit is NOT zero -- the shape
        # that reads as a year on its own ("1500"), licensed to a clock only
        # when a military zone qualifier follows ("1500 Zulu", "1500Z").  The
        # leading-zero forms are already MILTIMEZ, so excluding them here keeps
        # "0800Z"/"0300 Zulu" resolving through their existing order, unchanged.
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
        # the base acronym ("utc"/"gmt") must be a known zone surface; any
        # trailing signed offset ("utc+2") rides on the same token and is
        # parsed at resolve time.
        base = re.match(r"[a-z]+", token.text)
        if base is not None:
            return base.group(0) in spec.clock_zones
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
    # a day and a month with no year ("25/12"): the tokenizer keeps the
    # two-part slash run whole as a fraction.  PADDAYMONTH is the form the
    # numeric pattern writes, two digits each ("dd/MM"), for the place where
    # no day word licenses the date and a fraction ("1/2", "3/4") must stay
    # a fraction.
    if name == "DAYMONTH":
        return _DAYMONTH.fullmatch(token.text) is not None
    if name == "PADDAYMONTH":
        return _PADDAYMONTH.fullmatch(token.text) is not None
    # -- clock_time slots --------------------------------------------------
    if name == "CLOCK":
        return _CLOCK.fullmatch(token.text) is not None
    if name in ("DOTCLOCK", "PADCLOCK"):
        # the dot as a clock separator -- the British/European 24-hour
        # timetable form "HH.MM" ("the 07.42 to London", "departs at 15.30").
        # The tokenizer reads a dotted run as a decimal number ("07.42" ->
        # value 7.42), so the shape is recovered from the surviving ``raw``:
        # a valid wall clock, hour 0..23 and minute 00..59, spelled with a
        # single interior dot.  PADCLOCK additionally requires the zero-padded
        # two-digit hour of the timetable convention -- the stricter form used
        # where the licensing cue is only a leading article, so "the 3.14
        # release" keeps its decimal reading while "the 09.15 departure" reads
        # as a clock.  Licensing lives in the grammar orders (a leading "at",
        # a trailing meridiem, or an article on the padded form); an uncued
        # bare decimal binds no clock order and stays a number.
        m = re.fullmatch(r"(\d{1,2})\.(\d{2})", token.raw)
        if m is None:
            return False
        hh, mm = int(m.group(1)), int(m.group(2))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            return False
        return len(m.group(1)) == 2 if name == "PADCLOCK" else True
    if name == "HOUR":
        # an hour is an integer count -- a dotted decimal ("7.42") is the
        # timetable clock's HH.MM, handled by DOTCLOCK, not an hour whose
        # fractional minutes get silently truncated to :00.  The guard must
        # only reject a REAL decimal tail (a digit right after the dot), not
        # every dot in ``raw``: an ``ordinal_dot`` locale's tokenizer folds a
        # sentence-final period straight after a bare hour ("a las 10.",
        # "klokken 10.") into the token's ``raw`` (``\d+\.(?!\d)`` -- the dot
        # is deliberately NOT followed by a digit, so it can never be a
        # decimal tail), and a literal ``"." not in token.raw`` check used to
        # veto that token as a clock hour exactly like a genuine "7.42"
        # timetable decimal -- stranding the whole date+time merge outside
        # English (whose tokenizer never folds the trailing dot into ``raw``
        # in the first place, so it never hit this guard).  Requiring a digit
        # after the dot keeps "7.42" on DOTCLOCK while letting "10." bind HOUR.
        return (token.is_number and not re.search(r"\.\d", token.raw)
                and 0 <= (token.value or 0) <= 24)
    if name == "MINUTE":
        return token.is_number and 0 <= (token.value or 0) <= 59
    if name == "QUARTS":
        # the quarter *count* of the Catalan sistema de campanar ("dos quarts
        # de deu"): how many quarters of the coming hour have already struck.
        # Bound generously (0..9) so a nonsense count still binds here and is
        # refused explicitly by the resolver, rather than falling through to
        # some other construction that would guess a time.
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
        # a *digit* day-of-month ordinal ("3rd", "15th") -- the surface run
        # still carries its ordinal suffix, so ``raw`` is not all-digits.
        # Spelled ordinals ("first", "third") fold to a bare-digit ``raw``
        # and are deliberately excluded: "on the third floor"/"on the first
        # try" are homographs, not dates.  A plain cardinal ("3") is excluded
        # for the same reason.  Range-capped 1..31 (a day-of-month).
        raw = token.raw.rstrip(".")
        return (token.is_number and 1 <= (token.value or 0) <= 31
                and raw[:1].isdigit() and not raw.isdigit())
    if name == "WORDORD":
        # a day-of-month ordinal spoken as a declined word ("двадцатого") --
        # never a cardinal or a digit, which the day fold leaves unflagged.
        return token.day_ordinal and 1 <= (token.value or 0) <= 31
    if name == "DORD":
        # an ordinal that still WEARS its ordinal mark: a digit run whose
        # ``raw`` keeps the trailing dot an ``ordinal_dot`` locale writes its
        # ordinals with ("20." in "v 20. storočí").  ``ORD`` cannot be used
        # where the construction's other reading is a bare count, because the
        # number fold collapses the cardinal "20", the spelled "päť" and the
        # dotted ordinal "20." to one numeric token -- the dot in ``raw`` is
        # the only surviving evidence that an ordinal was written at all.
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
        # a DECADE scope unit only -- the head of the decade-naming phrase
        # ("dekade 1990", "thập kỷ 1990") in the languages that frame a decade
        # this way instead of pluralising the numeral.  Restricted to decade
        # words for the same reason CMUNIT is restricted to century and
        # millennium: a century word here would read "abad 1990" as a decade.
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
        # a numeral that *names* a decade, for the languages whose decade
        # phrase is a framing year-word plus a plain number ("les années 1980",
        # "gli anni ottanta", "anii optzeci").  A decade opens on a whole ten,
        # so only a whole ten binds here: either a bare tens the nearest-past
        # century convention places ("les années 80"), or a four-digit year
        # that is itself the base of its decade ("les années 1980").  The same
        # framing word introduces an ordinary run of years -- "les années
        # 1914-1918" are the war years, not a decade -- and refusing 1914 here
        # rather than in the resolver is what leaves that reading to the
        # range machinery, since the parse winner is chosen before any
        # construction is resolved.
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
    """Is there a counted ``daypart_counted_ambiguous`` unit before ``start``?

    The shape looked for is ``<unit> <count>`` -- the unit LEADS its count in
    the only locale that declares this vocabulary, matching how that language
    counts everything else ("saa tatu", hour three).  One intervening word is
    allowed between the count and the day-part, because the genitive linker
    stands there in the fuller phrasing ("saa sita **za** mchana"); allowing
    exactly one keeps the veto adjacent rather than letting it reach across a
    clause into an unrelated count.

    Returns ``False`` for every locale that ships no such vocabulary, which is
    every locale but Swahili.
    """
    ambiguous = spec.connectors.get("daypart_counted_ambiguous", frozenset())
    if not ambiguous:
        return False
    k = start - 1
    if k >= 0 and not tokens[k].is_number and tokens[k].text not in ambiguous:
        k -= 1          # step over the genitive linker
    return (k >= 1 and tokens[k].is_number
            and tokens[k - 1].text in ambiguous)


def _named_day_homograph(tokens: Tuple[Token, ...], index: int,
                         spec: LangSpec) -> bool:
    """Is the day-part word at ``index`` a named day that a noun owns?

    True for "<determiner> <noun> <of_bare> <word>" where the word is also
    a named-day word and the determiner is an article, a contracted
    article (``marker_article_contracted.voc``) or a possessive
    (``marker_possessive.voc``): "la fiesta de mañana", "mis citas de
    mañana" (tomorrow's).  A locale with no possessive list also reads a
    bare owner that opens the text, "reunión de mañá", as the day, unless
    that owner is a degree word.  Otherwise the word keeps the band: es "de
    mañana" after a verb ("Salimos de mañana"), after "muy" or at the
    start is the adverb
    (Diccionario Vox, «mañana» sense 5: "de mañana loc. adv. Al amanecer,
    en las primeras horas del día"; sense 7: "muy de mañana loc. adv. Muy
    temprano, de madrugada").  A clock, day, weekday or day-part owner also
    keeps the band ("el lunes de mañana").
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
    """Is the plural day-part word at ``index`` counted, not a part of the day?

    "three nights", "two mornings ago" and "for 3 nights" count days; they
    name no band.  A plural listed in ``daypart_plural`` is a count when a
    number stands directly before it or a ``daypart_plural_after`` word
    ("ago", "from now") follows it.  Spelled numbers are already digit
    tokens here.  A locale with no such vocabulary is untouched.
    """
    if tokens[index].text not in spec.connectors.get("daypart_plural",
                                                     frozenset()):
        return False
    if index > 0 and tokens[index - 1].is_number:
        return True
    return _connector_span("daypart_plural_after", tokens, index + 1,
                           spec) > 0


def week_idiom_weeks(token: Token, spec: LangSpec) -> Optional[int]:
    """The weeks a spelled week-idiom numeral adds ("huit" -> 1), or ``None``.

    The number fold writes "huit" as "8", so the spoken surface is read from
    the number mention.  Digits are no idiom: the locution is attested with
    the spelled numeral only."""
    said = (token.mention.text if token.mention is not None
            else token.text).lower()
    return spec.week_idioms.get(said) if said.isalpha() else None


def _digit_week_numeral(token: Token, spec: LangSpec) -> bool:
    """A digit count that spells an idiom numeral ("8" for "huit"): the
    numerals count the day named as day one, so they are 7 x weeks + 1."""
    return (token.is_number and token.mention is None
            and token.value is not None and float(token.value).is_integer()
            and int(token.value) in {7 * w + 1
                                     for w in spec.week_idioms.values()})


def week_idiom_state(tokens: Tuple[Token, ...], i: int,
                     spec: LangSpec) -> Optional[str]:
    """What the week idiom ("jeudi en huit") that may open at ``i`` is.

    ``None`` when no idiom opens there: no preposition and numeral of the
    idiom, no weekday or day word before them (one relative word may stand
    between, as in "jeudi prochain en huit"), or a break inside that run.
    ``"unit"`` when a unit word follows ("en huit heures" counts hours).
    ``"ok"`` when the idiom ends the utterance or a break, a word the locale
    lists in ``marker_week_idiom_follow.voc``, a day part, a meridiem or a
    clock follows.  ``"open"`` otherwise: the next word may be the noun the
    numeral counts ("en huit manches"), another idiom is joined to it
    ("vendredi en huit, ou en quinze"), or the numeral is in digits ("jeudi
    en 8"), which no source attests."""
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
    """Longest run of tokens from ``ti`` matching a connector surface.

    A connector surface may be **multi-word** ("vor christus", "v. chr.",
    "before the present"): it is compared against the token stream by
    surface text, punctuation-split the same way the tokenizer splits it
    (dots dropped).  The comparison is on the joined run rather than
    word-for-word because a connector surface that is ALSO multiword
    vocabulary somewhere in the language (English "week end", Basque "orain
    dela", Irish "go dtí") has already been glued into a single token by
    ``pipeline.merge_multiword``, and that token's text carries the whole
    surface, spaces included.  Returns the number of tokens consumed (0 if
    none matched).
    """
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
    """The surfaces of a connector as :func:`_connector_span` compares them,
    and the length of the longest.  The matcher asks for a connector at every
    token of every construction, so each set is normalised once."""
    targets = frozenset(filter(None, (" ".join(s.lower().replace(".", " ").split())
                                      for s in surfaces)))
    return targets, max(map(len, targets), default=0)


def alarm_marker_span(tokens: Tuple[Token, ...],
                      spec: LangSpec) -> Optional[Tuple[int, int]]:
    """The first alarm noun with its preposition in ``tokens``
    (``marker_alarm_at.voc``), as the index of its first token and its length."""
    tokens = tuple(tokens)
    for i in range(len(tokens)):
        n = _connector_span("alarm_at", tokens, i, spec)
        if n:
            return i, n
    return None


def is_alarm_bare_range(left: Tuple[Token, ...],
                        spec: LangSpec) -> bool:
    """Whether the left side of a split at "to" is an alarm marker and one bare
    number: "alarm for 20" in "alarm for 20 to 8".  An alarm names one instant
    and the pair is the clock "twenty to eight".  A meridiem, a day word or an
    article on the left makes it a real range, and a meridiem on the right is
    handled before this check."""
    marker = alarm_marker_span(left, spec)
    if marker is None:
        return False
    rest = tuple(left)[sum(marker):]
    return len(rest) == 1 and rest[0].is_number


def _day_cue_follows(tokens: Tuple[Token, ...], end: int,
                     spec: LangSpec) -> bool:
    """Whether a meridiem word reads with a second hour right after this bare
    hour: "alarm for 7 or 8 pm", "7 or 8 in the morning".  The cue counts only
    after one joiner word (``marker_alarm_joiner.voc``) and a second bare hour;
    a date word between the hour and the cue keeps the alarm reading."""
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
    """Whether the words after the hour of an "alarm for <hour>" reading make
    it a length or leave minutes unread: a unit ("10 minutes"), a word that
    adds to a count (``marker_alarm_length.voc``: "10 more minutes"), a number,
    a clock fraction or direction, or any word before a second counted unit
    ("10 through 15 minutes")."""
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


def _meridiem_binds(tokens: Tuple[Token, ...], ti: int,
                    spec: LangSpec) -> bool:
    """Whether the part-of-day word at ``ti`` can set a clock's meridiem.

    A part of day in the next sentence ("um 7 Uhr. Nachmittag habe ich
    frei") does not.  A part-of-day noun ("Abend", "Nachmittag") does only
    right after a today word ("um 8 Uhr heute Abend"); after a bare number
    it is a count or an ordinal ("am 3. Abend", "Kapitel 5 Nachmittag").
    The noun list is a locale fact (``marker_meridiem_after_deixis.voc``).
    """
    if tokens[ti].sentence_break_before:
        return False
    if tokens[ti].text not in spec.connectors.get("meridiem_after_deixis",
                                                  frozenset()):
        return True
    return ti > 0 and tokens[ti - 1].text in spec.connectors.get(
        "thisdeixis", frozenset())


def _walk(elements: Tuple[SlotElement, ...], tokens: Tuple[Token, ...],
          ei: int, ti: int, spec: LangSpec,
          slots: Dict[str, Token]) -> Optional[Tuple[int, Dict[str, Token]]]:
    """The single longest completion of ``elements`` from token ``ti``.

    Returns the ``(end, slots)`` with the greatest end position, or ``None`` if
    the elements cannot be matched from here. Branches are explored in a fixed
    order (bind, suffix-absorb, optional-skip) and ties are broken toward the
    earlier branch -- identical to ``max(all_completions, key=end)`` with
    Python's first-maximal tie-break, since that max is associative. Keeping
    only the running best (rather than materialising every completion) turns the
    exponential *space* of an order with many optional slots into O(depth), and
    avoids the list-concatenation churn on the hot path.
    """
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
                     or _meridiem_binds(tokens, ti, spec))):
            bound = dict(slots)
            bound["CLOCKDIR" if el.name == "CLOCKTO" else el.name] = tokens[ti]
            consider(_walk(elements, tokens, ei + 1, ti + 1, spec, bound))
            # A digit ordinal the language writes with a hyphenated
            # inflectional suffix ("5-е", "2-го") tokenises as the number plus
            # a stray suffix letter; absorb that trailing suffix so the numeral
            # binds its day-of-month / Nth-weekday slot exactly as the spelled
            # ordinal ("второе") does.  Only fires where a language declares the
            # suffix surfaces (ordinal_suffix connector, Russian and kin); the
            # decade "1980-е годы" still matches through its own plural slot on
            # the non-absorbing path, so nothing changes there.
            suffixes = spec.connectors.get("ordinal_suffix")
            if (suffixes and tokens[ti].is_number
                    and ti + 1 < len(tokens)
                    and tokens[ti + 1].text in suffixes):
                if el.name == "HOUR":
                    bound[el.name] = replace(tokens[ti], ordinal=True)
                consider(_walk(elements, tokens, ei + 1, ti + 2, spec, bound))
    else:
        consumed = _connector_span(el.name, tokens, ti, spec)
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
    """Whether the numbers ``tokens[start:end]`` form a date of their own.

    The parts are one space apart, and no number or identifier word stands
    before them.  After a date cue ("del") any word may follow the year except
    a number, a unit or a counted noun.  A spoken punctuation word, a break or
    the end may always follow; without a cue so may a follow word.
    """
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

    def __init__(self, compiled: CompiledSpec):
        self.compiled = compiled
        self.spec = compiled.spec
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
        """``(connector heads, needs month, needs clock)`` for one order.

        Each required (not optional) literal connector gives the set of
        surfaces it can start with, as :func:`_connector_span` compares them:
        a whole surface, or the first word of a multiword one.  A walk of the
        order can only succeed when, for each, some token's text (or the first
        word of a token glued from several words) is in that set; and when the
        order requires a ``MONTH``, when some token is a month.  A required
        weekday or relative-marker slot binds only a token whose text is in
        its word set, so that set is a head too."""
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
        """Whether a date word before a bare day part, or a number after
        it, ties the day part to a day."""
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

    def _candidates(self, tokens: Tuple[Token, ...]) -> List[MatchCandidate]:
        out: List[MatchCandidate] = []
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
                    # Three spoken numbers are a date only when they stand
                    # alone: a number just before the day makes a longer run
                    # (a phone or code), and what follows the year must be a
                    # break, a function word or the end, never a counted noun
                    # ("cinque tre duemila euro").  The words are a locale
                    # fact (``marker_spoken_date_follow.voc``).
                    if name == "spoken_numeric_date" and not (
                            _stands_alone(tokens, start, end, self.spec)):
                        continue
                    # The week idiom reads only where nothing after it may
                    # be the noun it counts: "jeudi en huit heures" counts
                    # hours, "en huit manches" may count rounds.
                    if (name == "day_week_idiom" and week_idiom_state(
                            tokens, end - 2, self.spec) != "ok"):
                        continue
                    # In "lundi en huit" and "samedi en huit au soir" the
                    # numeral belongs to the week idiom: neither the bare day
                    # nor a clock on "huit" is a reading of its own.  Where
                    # the idiom itself refuses, the phrase refuses.
                    if (name in ("weekday_ref", "named_day")
                            and week_idiom_state(tokens, end, self.spec)
                            in ("ok", "open")):
                        continue
                    if (name == "clock_time" and week_idiom_state(
                            tokens, start - 1, self.spec) == "ok"):
                        continue
                    # A weekday whose genitive surface is ALSO the
                    # dictionary-default genitive of a "week" word ("prošle
                    # nedelje" -- dictionaries give "last week" as the primary
                    # reading of that exact genitive, not "last Sunday") is a
                    # genuinely ambiguous phrase: refuse the weekday reading
                    # instead of silently picking one sense.  The ambiguous
                    # surface is a locale fact (``marker_weekday_week_ambiguous
                    # .voc`` -> ``spec.connectors["weekday_week_ambiguous"]``);
                    # a locale that ships none of these words is unaffected.
                    if (name in ("weekday_ref", "weekday_of_week")
                            and ("WEEKDAY" in slots or "WEEKDAYFULL" in slots)
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")).text
                            in self.spec.connectors.get(
                                "weekday_week_ambiguous", frozenset())):
                        continue
                    # A "this" marker that a locale keeps away from a
                    # weekday ("neste luns") gives no weekday reading of its
                    # own; the bare weekday reads instead.  The list is a
                    # locale fact (``marker_this_not_weekday.voc``).
                    if (name == "weekday_ref" and "REL_MARKER" in slots
                            and slots["REL_MARKER"].text
                            in self.spec.connectors.get(
                                "this_not_weekday", frozenset())):
                        continue
                    # A word one or two before a day part that leaves its day
                    # unknown gives no reading: an indefinite numeral
                    # ("শীতের এক কুয়াশাভরা সকালে", "one foggy winter morning")
                    # or a day word with two directions (Bengali কাল).  The
                    # list is a locale fact (``marker_daypart_refused.voc``).
                    # A genitive right after a weekday ("सुकरवार रै सांझ")
                    # names that weekday's day part, so it does not refuse,
                    # unless the weekday is itself refused ("काल सोमवार").
                    # The next-word list is a locale fact
                    # (``marker_daypart_refused_next.voc``): "सुकरवार री
                    # सांझ" reads, "टोळी री बैठक दिनूगै" reads, "इकतीस री
                    # रात" refuses.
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
                    # A weekday that a word before it leaves undated
                    # (Marwari "ईस्टर रै अदीतवार", "काल सोमवार"), or that
                    # opens a range or an offset after it ("सोमवार सूं",
                    # "मंगळवार रै पछै"), gives no reading of its own.  The
                    # lists are locale facts (``marker_weekday_refused_prev
                    # .voc``, ``marker_weekday_refused_next.voc``).
                    if name in ("weekday_ref", "weekday_of_week",
                                "weekday_offset") and (
                            (start > 0 and tokens[start - 1].text
                             in self.spec.connectors.get(
                                 "weekday_refused_prev", frozenset()))
                            or any(t.text in self.spec.connectors.get(
                                "weekday_refused_next", frozenset())
                                for t in tokens[end:end + 2])):
                        continue
                    # A bare month that opens an offset after it ("नवंबर पछै",
                    # after November) is not that month.  The list is a
                    # locale fact (``marker_month_refused_next.voc``).
                    if (slots and not set(slots) - {"MONTH", "CAL_MONTH"}
                            and end < len(tokens)
                            and tokens[end].text in self.spec.connectors.get(
                                "month_refused_next", frozenset())):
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
                    # A period next to a genitive names a day of something
                    # else: "आगलै हफ्तै रै सनीचर" (a day of next week),
                    # "मंगळवार रै आगलै दिन" (the day after Tuesday).  The
                    # list is a locale fact (``marker_period_refused_genitive
                    # .voc``).
                    # A plural unit names no single period: Marwari "इण
                    # दिनां" is "these days".  The list is a locale fact
                    # (``marker_period_refused_unit.voc``).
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
                    # A count right after a genitive counts from the noun
                    # before it, not from now: Marwari "क्रिसमस रै दो दिन
                    # पछै" is two days after Christmas.  Where that noun is
                    # no date this locale reads, the offset gives no
                    # reading.  The list is a locale fact
                    # (``marker_offset_refused.voc``).
                    if (name == "relative_offset" and start > 0
                            and tokens[start - 1].text
                            in self.spec.connectors.get(
                                "offset_refused", frozenset())):
                        continue
                    # A weekday joined to a market noun by a link word
                    # ("ssuq l letnayen", the Monday market) names the market,
                    # not a date.  Without the link the market is a place
                    # ("ɣer ssuq ssebt-agi", to the market this Saturday).
                    # Dictionary spelling writes the link into the weekday
                    # token ("ssuq el_lḥedd").  The market nouns and the link
                    # words are locale facts (``marker_weekday_market.voc``
                    # and ``marker_weekday_link.voc``).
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
                    # A marker contracted with its preposition ("deste",
                    # "desta") always comes before its noun, so a match never
                    # ends on it: "a semana deste natal" is the week of
                    # Christmas, not this week.  The list is a locale fact
                    # (``marker_rel_preposed.voc``).
                    if (tokens[end - 1].text
                            in self.spec.connectors.get(
                                "rel_preposed", frozenset())):
                        continue
                    # An ISO week of a year is one week: a plural week noun
                    # ("duas semanas de 2026", "the last weeks of 2026")
                    # counts weeks or names a stretch of them.
                    if (name == "iso_week_ref"
                            and any(t.text in self._plural_periods
                                    for t in tokens[start:end])):
                        continue
                    # Some words open a day part only right after a day:
                    # "el llunes de mañana" is Monday morning, but in "a
                    # partir de mañana" and "el día de mañana" the word
                    # "mañana" is tomorrow.  The list is a locale fact
                    # (``marker_daypart_after_day.voc``).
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
                    # A bare weekday match immediately followed by an
                    # unconsumed genitive/duration "day" word ("nedelju
                    # dana") is the frozen idiom that disambiguates a
                    # week-doubling weekday word AS a week -- but expressing
                    # that reading needs grammar this family does not have.
                    # Silently answering the lone-weekday sub-reading and
                    # stranding "dana" would be a worse wrong answer than no
                    # answer, so the whole phrase refuses instead: veto the
                    # weekday match whenever a bare day-unit word trails it.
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
                    # A marker that only modifies a singular period ("the
                    # following week") gives no date before a plural period
                    # word ("the following weeks were hard"), which names no
                    # single period.  Any candidate that reads such a word
                    # directly after the marker is refused, whether the
                    # marker is bound inside the candidate or stands just
                    # before it.  The marker list is a locale fact
                    # (``marker_singular_only.voc``).
                    _mi = (slots["REL_MARKER"].index if "REL_MARKER" in slots
                           else start - 1)
                    if (0 <= _mi < len(tokens) - 1
                            and tokens[_mi].text in self.spec.connectors.get(
                                "singular_only", frozenset())
                            and tokens[_mi + 1].text in self._plural_periods):
                        continue
                    # "Last" also means final (Priberam s.v. "último", 1:
                    # "Que vem ou está depois de todos"), and an "of" phrase
                    # after the period says what it is the final one of: "o
                    # último dia de escola" is the final day of school, not
                    # yesterday.  A construction that reads the "of" phrase
                    # as a date ("o último dia do mês", "a última semana de
                    # 2026") is a longer candidate and still wins.  A locale
                    # opts in by listing its "of" words in
                    # ``marker_ordlast_of.voc``: where the "last" word also
                    # means "previous" and the preposition also means "in"
                    # (de "letzte Woche im Büro", fr "la semaine dernière de
                    # nouveau"), the phrase names a place or an activity
                    # instead, so those locales ship no such file.  See
                    # ``_final_of`` for the article and locution tests.
                    if (name == "rel_period" and "REL_MARKER" in slots
                            and slots["REL_MARKER"].text
                            in self.spec.connectors.get(
                                "ordlast", frozenset())
                            and self._final_of(tokens,
                                               slots["REL_MARKER"].index,
                                               end)):
                        continue
                    # A weekday word that is also a feminine ordinal ("a
                    # segunda dose", "pela segunda vez", "quinta vez") names
                    # a Monday only when no ordinal noun follows it.  A
                    # weekday word that is also a fraction ("a terça parte")
                    # names no day before its fraction noun.  A punctuation
                    # mark between the two keeps the weekday: a calendar
                    # note ("segunda, aula de piano") names the day, then
                    # the event.  The four lists are locale facts
                    # (``marker_weekday_ordinal_homonym.voc``,
                    # ``marker_ordinal_noun.voc``,
                    # ``marker_weekday_fraction_homonym.voc`` and
                    # ``marker_fraction_noun.voc``); a locale shipping none
                    # is unaffected.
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
                    # "faz N anos" counts back ("faz dois anos") only at the
                    # start of a clause; after a subject it is the verb "to
                    # turn" ("a minha filha faz dez anos").  Any word but a
                    # lead word makes a year count an age; a month count
                    # has a narrower test below.  The
                    # tokenizer drops punctuation, so a clause start is the
                    # start of the utterance or a lead word such as "já".
                    # The marker and the lead words are locale facts
                    # (``marker_past_clause_initial.voc`` and
                    # ``marker_clause_lead.voc``).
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
                    # A month count is an age too ("o bebé faz dois meses":
                    # Priberam s.v. "fazer", 13: "Atingir determinado tempo
                    # ou determinada quantidade",
                    # https://dicionario.priberam.org/fazer), but only with
                    # its subject alone before "faz" (see
                    # ``_subject_opens``).  After a verb, an object or a
                    # place it counts back ("comprei o carro faz dois
                    # meses", "fui a Lisboa faz dois meses"), and so it does
                    # before "que" ("a minha mãe faz dois meses que está
                    # internada"): that "que" follows a time phrase
                    # (``marker_elapsed_que.voc``).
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
                    # Impersonal "fazer" also names the weather (Priberam
                    # s.v. "fazer", 26: "Haver determinada condição
                    # atmosférica", https://dicionario.priberam.org/fazer):
                    # "faz um dia lindo", "faz um dia de sol".  A count of
                    # one day refuses when a weather word qualifies the
                    # day with no punctuation after the unit: an
                    # adjective, or "de" and a weather noun.  Any other word
                    # leaves the count ("faz um dia inteiro que não como"),
                    # and so does a weather word that opens the next
                    # sentence ("O avião caiu faz um dia. Frio e chuva
                    # dificultam as buscas").  The lists are locale facts
                    # (``marker_weather_adjective.voc``,
                    # ``marker_weather_noun.voc`` and ``marker_of.voc``).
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
                    # A relative clause after the unit makes the count a
                    # noun phrase: Kabyle "deg sebɛa wussan i d-yeqqimen"
                    # is "in the seven days that remain", no offset.  The
                    # relative words are a locale fact
                    # (``marker_count_relative.voc``).
                    if (name == "relative_offset" and "UNIT" in slots
                            and end < len(tokens)
                            and slots["UNIT"].index == end - 1
                            and _connector_span("count_relative", tokens,
                                                end, self.spec)):
                        continue
                    # A direction word after the unit counts only if it can
                    # follow its count: "dois anos atrás" does, while "em"
                    # is a preposition and "dois anos em maio" is not "in
                    # two years".  The trailing words are a locale fact
                    # (``marker_postposed_direction.voc``); a locale without
                    # the file keeps every trailing marker.
                    postposed = self.spec.connectors.get(
                        "postposed_direction")
                    if (postposed and name == "relative_offset"
                            and "MARKER" in slots and "UNIT" in slots
                            and slots["MARKER"].index > slots["UNIT"].index
                            and slots["MARKER"].text not in postposed):
                        continue
                    # A spelled ordinal after an indefinite article ("a third
                    # of the month is gone", "an eighth of March") is a
                    # fraction, never a day-of-month: a date names its day
                    # with the definite article or none ("the third of the
                    # month", "third of March").
                    if (name == "month_day_ref" and "ORD" in slots
                            and slots["ORD"].index > 0
                            and tokens[slots["ORD"].index - 1].text
                            in self.spec.connectors.get("indef", frozenset())):
                        continue
                    # The mirror of the veto above, on the other side of the
                    # weekday: a COUNT immediately before a weekday word that
                    # doubles as a duration ("ორი კვირა" -- two weeks, or two
                    # Sundays) can only be the duration, and a locale that
                    # ships no such duration unit cannot express it.  Answering
                    # the weekday alone would hand a caller who asked for a
                    # span of weeks one specific Sunday, so the phrase refuses.
                    # This declines a false weekday reading; it does not assert
                    # the duration one, which stays unavailable.  The
                    # count-ambiguous surface is a locale fact
                    # (``marker_weekday_counted_ambiguous.voc`` ->
                    # ``spec.connectors["weekday_counted_ambiguous"]``), and is
                    # kept apart from ``weekday_week_ambiguous`` above because
                    # the two state different things: that one refuses the
                    # weekday reading outright, this one only under a count.
                    if (name == "weekday_ref" and start > 0
                            and tokens[start - 1].is_number
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")) is not None
                            and (slots.get("WEEKDAY") or slots.get(
                                "WEEKDAYFULL")).text
                            in self.spec.connectors.get(
                                "weekday_counted_ambiguous", frozenset())):
                        continue
                    # "the year 1 am" is the Anno Mundi era marker, not the
                    # 01:00 ante-meridiem clock: veto a bare HOUR+MERIDIEM
                    # clock reading whose hour sits immediately after a
                    # year-word ("year"/"years"), so the clock parser never
                    # captures the era-marked value.
                    if (name == "clock_time" and "MERIDIEM" in slots
                            and "CLOCK" not in slots and start > 0
                            and tokens[start - 1].text
                            in self.spec.connectors.get(
                                "year_word", frozenset())):
                        continue
                    # A subtractive-clock reading ("6 to 8" == 6 minutes to
                    # eight) whose hour is immediately followed by a DURATION
                    # unit is not a clock at all: "6 to 8 hours" / "5 to 10
                    # minutes" name an interval length, not a time of day.
                    # Reading them as a clock fabricated a bogus time (07:54)
                    # and stranded the unit -- so "cook for 6 to 8 hours" was
                    # returned as a minute-wide span.  Veto the CLOCKDIR reading
                    # when a duration unit trails the match, so the phrase stays
                    # a duration(-range) and extract_timespan defers to
                    # extract_duration.  A real clock range carries no trailing
                    # unit ("6 to 8 pm", "from 9 to 5"), so this is untouched.
                    if (name == "clock_time" and "CLOCKDIR" in slots
                            and end < len(tokens)
                            and tokens[end].text in (
                                set(self.spec.units)
                                | set(self.spec.singular_units))):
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
                    # YEARANY's only gate below YEAR's own is >=2 digits (no
                    # >=32 lower bound, see its _bind docstring), so it also
                    # swallows the leading number of a trailing duration/count
                    # phrase. A unit word immediately after the bound YEARANY
                    # token means the number was never a year at all -- veto
                    # this order so the bare "new year_word" order wins at the
                    # same start instead, leaving the whole "15 minutes" in
                    # the remainder for extract_duration to read.
                    if (name == "new_year_ref" and "YEARANY" in slots
                            and end < len(tokens)
                            and tokens[end].text in (
                                set(self.spec.units)
                                | set(self.spec.singular_units))):
                        continue
                    # Positional licensing for the bare-daypart reading: a
                    # capitalised daypart word that is the tail of a capitalised
                    # multi-word phrase ("Guy Fawkes Night", "Twelfth Night") is
                    # a proper-noun holiday name, not the night band -- refuse
                    # the bare "DAYPART" order so the daypart never hijacks the
                    # noun and strands the rest of the name.  Only the BARE form
                    # (no REL_MARKER licensing it) is guarded; "this Night" is
                    # not.  Gated on the locale convention so noun-capitalising
                    # languages are unaffected.
                    if (name == "daypart_ref" and list(slots) == ["DAYPART"]
                            and self.spec.conventions.bare_daypart_initial
                            and start > 0
                            and not tokens[start].sentence_break_before
                            and not self._licenses_daypart(tokens, start, end)):
                        continue
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and slots["DAYPART"].text in self.spec.connectors.get(
                                "daypart_after_day", frozenset())
                            and (start == 0 or tokens[start - 1].text
                                 not in self.spec.named_days)):
                        continue
                    if (name == "daypart_ref" and "DAYPART" in slots
                            and "REL_MARKER" not in slots
                            and self.spec.conventions.daypart_proper_noun_guard
                            and start > 0
                            and tokens[start].cap
                            and tokens[start].prev_cap):
                        continue
                    # The mirror, on the other side of the day-part, of the
                    # counted-weekday veto above: a COUNT on a unit whose
                    # clock reading the locale REFUSES ("saa tatu usiku" --
                    # Swahili hour three of the night, unreadable because the
                    # traditional count runs from sunrise and both conventions
                    # occur in print) sitting immediately before a bare
                    # day-part word.  The band alone is not the answer to that
                    # question: "saa moja asubuhi" names ONE HOUR inside the
                    # morning, so returning the 07:00-12:00 morning hands a
                    # caller who asked for an hour a five-hour span and drops
                    # the hour they asked about into the remainder -- a wrong
                    # answer with a visible fragment, which this library ranks
                    # below returning nothing.  Veto the band so the whole
                    # phrase refuses together.  As with the weekday veto, this
                    # declines a false reading without asserting the refused
                    # one, which stays unavailable.  The ambiguous unit is a
                    # locale fact (``marker_daypart_counted_ambiguous.voc`` ->
                    # ``spec.connectors["daypart_counted_ambiguous"]``), so a
                    # locale that reads its hours normally is untouched --
                    # English "at three tonight" deliberately keeps its hour.
                    # A bare band ("usiku") and a band on a named day ("kesho
                    # usiku") name no hour and are never vetoed.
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
                    # "the last TWO days of the month" is not "the 2nd day of
                    # the month": a rel-marker ("last"/"next"/"this") sitting
                    # UNCONSUMED immediately before a scoped-ordinal match means
                    # the number is a COUNT under that modifier ("last two" -- a
                    # 2-day span), not the ordinal day-of-month the ORD slot
                    # read.  Reading it fabricated June 2 for "the last two days
                    # of the month".  Veto the candidate so the mis-read
                    # cardinal-as-ordinal reading is not returned (honest None
                    # over silently-wrong); the legitimate "the last day" /
                    # "the 2nd day" (only an article before the match, the
                    # modifier bound INSIDE the order) is untouched.
                    if (name == "scoped_ordinal" and start > 0
                            and tokens[start - 1].text in self.spec.rel_markers):
                        continue
                    # A bare hour that is really a day-of-month is a date, not
                    # a clock: "June 15 in the morning" tokenises the day number
                    # "15" as a HOUR under the "at? HOUR in? article? MERIDIEM"
                    # order, whose 4-token span then out-spans the 2-token
                    # "June 15" calendar_date in _select -- so the clock hijacks
                    # the day-of-month and strands the month.  A HOUR sitting
                    # immediately after a MONTH surface (modulo one unconsumed
                    # article, "June the 15 ...") is not a time of day; veto the
                    # clock reading so the calendar_date wins.  A real clock
                    # after a month ("June 15 at 3pm") leads with "at", so its
                    # HOUR is preceded by that connector (or the day number),
                    # never a bare month, and stays untouched.  Gated to the
                    # genuinely bare reading (no CLOCKDIR/FRACTION): a spoken
                    # fractional clock ("les nou i quart" = quarter past nine)
                    # can never be misread as a day-of-month digit in the first
                    # place, and Catalan's own "at" marker doubles as the
                    # definite article ("les"), so a full year-less date
                    # ("25 de desembre les nou i quart") skipped the article
                    # straight onto its own MONTH and vetoed a real clock
                    # -- the CLOCKDIR/FRACTION already disambiguate it.
                    if (name == "clock_time" and "HOUR" in slots
                            and "CLOCKDIR" not in slots
                            and "FRACTION" not in slots):
                        _hi = slots["HOUR"].index - 1
                        _art = self.spec.connectors.get(
                            "article", frozenset())
                        if _hi >= 0 and tokens[_hi].text in _art:
                            _hi -= 1
                        if _hi >= 0 and tokens[_hi].text in self.spec.months:
                            continue
                    # A bare-hour clock immediately after an article-less "at"
                    # is not a licensed clock time in a language that always
                    # names the hour WITH its agreeing article ("a la una",
                    # "às três") -- "a un rato"/"daqui a um bocado" tokenise
                    # the everyday indefinite article/count "un"/"um" as the
                    # numeral 1, and the bare "a" connector alone then reads it
                    # as 01:00, fabricating a time out of "in a while" and
                    # "reached an agreement".  Veto that reading so those
                    # locales require the article-bearing connector ("la"/
                    # "las"/"al", "à"/"às"/"ao") the same way real clock times
                    # are spoken.  Positive clock evidence (CLOCKDIR/FRACTION/
                    # MINUTE/MERIDIEM) still licenses the bare form -- only the
                    # article-less HOUR-alone reading is refused.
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
                    # A holiday name takes no indefinite article when it is
                    # an adjective plus a weekday: "have a good friday" is the
                    # adjective and the day, not Good Friday.  A single-word
                    # name ("Karfreitag") has no such homograph and is kept.
                    # The locale lists the articles in
                    # ``marker_holiday_indef.voc``.  A language whose article
                    # is also its numeral ("een") reaches the matcher as the
                    # number 1, so a leading 1 counts as the article there.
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
                        # backs the unbounded islamic_civil arithmetic) must not
                        # read a YEAR beyond that table as a genuine reckoned
                        # year: "ramadan 2027" is the Gregorian-2027 occurrence of
                        # the holiday, not AH 2027 (2588 CE).  Dropping the
                        # reckoned candidate lets the holiday_ref reading win the
                        # selection.  Past/near AH years stay on the arithmetic
                        # path ("ramadan 1446", "ramadan 1000" are untouched).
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
                    out.append(MatchCandidate(
                        Match(name, (start, end), slots, calendar=cal),
                        precedence))
        return self._flag_place_names(tokens, self._flag_counted_hours(tokens, out))

    def _flag_place_names(self, tokens: Tuple[Token, ...],
                          cands: List[MatchCandidate]) -> List[MatchCandidate]:
        """Mark each date or holiday that directly follows a place noun.

        A day and a month right after a word of ``marker_place_noun.voc``
        ("avenida 25 de abril") is a street, a bridge or a square more often
        than a date.  The reading stays and carries ``Reason.LOCATION_NAME``.
        A comma, a colon or any other break, or any word between, leaves the
        date plain.  Only a word of ``marker_place_link.voc`` ("rue du 4
        septembre") may stand between the noun and the date.
        """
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

    def _flag_counted_hours(self, tokens: Tuple[Token, ...],
                            cands: List[MatchCandidate]) -> List[MatchCandidate]:
        """Mark each bare-hour clock whose number counts the next noun.

        In some languages the preposition of a clock also introduces a counted
        group: "wave at 5 people", "a las 3 vecinas" (to the three
        neighbours), "om 3 mensen" (about three people).  The locale lists
        those prepositions in ``marker_at_counts.voc`` and the nouns that count
        people or things in ``marker_counted_noun.voc``.  A bare hour behind
        one of the prepositions, or behind an alarm noun and its "for"
        (``marker_alarm_at.voc``), and directly before one of the nouns is
        doubtful, unless a comma or a sentence period ends the hour.  Any
        other word after the hour, a verb included, leaves the
        clock as it is.  A marker that is also an auxiliary
        (``marker_participle_aux.voc``, fr "il a huit chats") makes a bare
        hour doubtful in every context.  A clock that ends on an hour unit
        right behind a length marker (``marker_in.voc``,
        ``marker_during.voc``: fr "en huit heures") counts hours, and is
        doubtful too.  A doubtful clock stays a candidate, marked ``doubt``;
        :meth:`match` leaves it out of the parse winners.
        """
        prepositions, nouns = self.spec.at_counts, self.spec.counted_noun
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
                        == "hour")):
                cand = MatchCandidate(replace(match, doubt=True),
                                      cand.precedence)
            elif (_is_bare_hour(match) and end < len(tokens)
                    and not tokens[end].break_before
                    and not tokens[end - 1].raw.endswith(".")
                    and self._counted_noun_follows(tokens, match, nouns)
                    and (_connector_span("alarm_at", tokens, start, self.spec)
                         or any(t.text in prepositions for t in
                                tokens[max(0, start - 1):
                                       match.slots["HOUR"].index]))):
                cand = MatchCandidate(replace(match, doubt=True),
                                      cand.precedence)
            flagged.append(cand)
        return flagged

    def _counted_noun_follows(self, tokens: Tuple[Token, ...], match: Match,
                              nouns: FrozenSet[str]) -> bool:
        """Does a counted noun follow the hour of a bare-hour clock?

        An hour that is the indefinite article ("um eine kleine Sekunde")
        also reads past one attributive adjective, a word that ends in one
        of ``marker_attributive_ending.voc`` and is no clock word.  A numeral
        keeps the direct test: "um fünf kleine Kinder" is five o'clock.
        """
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
        """Whether the words before ``tokens[marker]`` are its subject alone
        and open the sentence: a subject pronoun ("ela faz"), or a
        determiner phrase ("o bebé faz", "a minha filha faz").  A pronoun
        after a word is an object instead ("falei com ela faz dois meses",
        pt-BR "vi ela faz dois meses").  Punctuation right before
        ``tokens[marker]`` sets the count apart from the subject, which
        then belongs to a later verb ("a minha mãe, faz dois meses,
        morreu").  The lists are locale facts
        (``marker_subject_pronoun.voc`` and
        ``marker_subject_determiner.voc``)."""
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

        This is the parse-winner contest, and it is deliberately
        **resolution-independent** -- it runs on the raw enumerated candidates
        before the resolver is consulted, so the winner stands even for
        readings the resolver later declines.  It is *not* the same question as
        confidence ranking (:func:`chronologia.extract.confidence.confidence`),
        which scores already-*resolved* readings for the candidate API: the two
        legitimately disagree (a bare ``calendar_date`` may out-score the
        anchored-offset reading that wins the parse), and they are kept as two
        explicit layers rather than one algorithm.  See ``docs/extraction.md``.
        """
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

    def _final_of(self, tokens: Tuple[Token, ...], marker: int,
                  end: int) -> bool:
        """Whether the "last <unit>" right before ``tokens[end]`` is the
        adjective "final" with an "of" complement after it.  An "of" word
        must follow the unit with no break between them, and it must not
        open an adverbial locution: a listed pair ("na última semana de
        manhã", "de novo"), or a manner noun as the next word or the one
        after it ("de forma notável", "de qualquer forma", "da mesma
        forma").  A locale that lists
        articles for the adjective also needs one right before the marker:
        en bare "last week" is "previous" ("I told you last week of the
        change"), only "the last week of school" is "final".  The lists are
        locale facts (``marker_ordlast_of.voc``,
        ``marker_ordlast_of_locution.voc``, ``marker_manner_noun.voc`` and
        ``marker_ordlast_article.voc``)."""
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

        ``flag`` is an optional ``match -> match`` that adds reasons to a raw
        candidate before ``veto`` sees it.
        ``veto`` is an optional ``match -> bool`` predicate applied to the raw
        candidates BEFORE the overlap contest (:meth:`_select`).  A vetoed
        candidate is removed up front, so a shorter reading it would otherwise
        out-span survives the contest instead of being silently suppressed by a
        winner the caller means to decline (e.g. a bare-"be" era reading that
        must yield to the plain year when it is not clause-final).
        """
        cands = [c for c in self._candidates(tokens) if not c.match.doubt]
        if flag is not None:
            cands = [c if (m := flag(c.match)) is c.match
                     else MatchCandidate(m, c.precedence) for c in cands]
        if veto is not None:
            cands = [c for c in cands if not veto(c.match)]
        return tuple(c.match for c in self._select(cands))
