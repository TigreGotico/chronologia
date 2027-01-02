"""What the words of a clock allow, with the part of the day and the day in them."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from datetime import datetime, time, timedelta
from typing import List, Optional, Sequence, Tuple

from chronologia.astrodate import AstroDate, DateSpan
from chronologia.extract.constraints.parts import (is_this_behind, part_facts,
                                                 part_of_day)
from chronologia.extract.constraints.values import Fact, Kind, PartOfDay
from chronologia.extract.constraints.words import Words, touches, words_of
from chronologia.extract.model import LangSpec, Match, Resolution, Token
from chronologia.extract.resolver import Resolver, ends_named_day
from chronologia.extract.vetoes import _greeting_veto

#: a digit clock that can be in both halves of the day
_DIGIT_CLOCK = re.compile(r"([1-9]|1[01]):[0-5]\d")

#: the symbol of the hour in "8h" and "8h30"
_HOUR_LETTER = re.compile(r"\d\s*h")

#: connector keys of the words that make the number behind them a clock
_CLOCK_MARKS = ("at", "at_with_unit", "clock_lead", "clock_article", "clock_approx",
                "hour_approx", "from", "to", "until", "since", "between", "before", "after")

#: "at 8 this morning"
THIS_PART = "clock_this_daypart"


def clock_facts(match: Match, resolution: Resolution, spec: LangSpec,
                 tokens: Sequence[Token], anchor: datetime, text: Optional[str],
                 others: Sequence[Match]) -> List[Fact]:
    """The clock, and the day and the part of the day that its own words name:
    "at 2 tonight", "at 12 at night"."""
    start = resolution.value.start
    said = time(start.hour, start.minute, start.second, tzinfo=start.tzinfo)
    meridiem = match.slots.get("MERIDIEM")
    word = meridiem.text if meridiem else ""
    written = _written_hour(match)
    # "12 midnight", and bn "আড়াইটেয়" is half past two
    landmark = match.slots.get("LANDMARK")
    on_dial = spec.clock_landmarks[landmark.text] % 60 > 0 \
        if match.slots.keys() == {"LANDMARK"} else (
        written is not None and 1 <= written <= 12 and "LANDMARK" not in match.slots)
    apart = meridiem is not None and _is_word_apart(match, meridiem, spec, tokens, others)
    if on_dial and (apart or not _decides_half(meridiem, match, spec)):
        # "quarter to one" is 00:45 for the resolver and twelve on the dial
        past_midnight = said.hour == 0
        said = said.replace(hour=said.hour % 12 or 12)
        clock = Fact(Kind.CLOCK, match, resolution,
                     times=(said, said.replace(hour=(said.hour + 12) % 24)),
                     as_written=not past_midnight
                     and _reads_as_written(match, spec, tokens, text))
    else:
        clock = Fact(Kind.CLOCK, match, resolution, times=(said,))
    if apart:
        own, alone = _split_match(match, meridiem, spec, tokens)
        band = Resolver(spec).resolve(alone, anchor)
        consumed = tuple(i for i in resolution.consumed if i not in band.consumed)
        return [replace(clock, match=own, resolution=replace(resolution, consumed=consumed)),
                *part_facts(alone, band, spec, anchor,
                             of_today=_is_of_today(match, meridiem, spec, tokens))]
    if len(clock.times) == 2 and word:
        # "ein Uhr mittags"
        return [clock, Fact(Kind.PART, match, resolution, part=part_of_day(
            spec, word, resolution.value, 0).on_the_date())]
    if len(clock.times) == 2:
        beside = _unread_part(match, spec, tokens, others)
        if beside is None:
            return [clock]
        own = Match("daypart_ref", (beside.index, beside.index + 1), {"DAYPART": beside})
        return [clock, Fact(Kind.PART, own, Resolution(resolution.value, (beside.index,)),
                            part=part_of_day(spec, beside.text, resolution.value, 0))]
    facts = [clock]
    if ends_named_day(spec, match, resolution):
        # the clock is on the date after the day that the words name
        facts.append(Fact(Kind.PART, match, resolution, part=PartOfDay(
            word, resolution.value, 0, {said.hour: (said.hour, 1)})))
    return facts


def noon_as_part(facts: List[Fact], spec: LangSpec, tokens: Sequence[Token]) -> List[Fact]:
    """The facts, with "noon" or "midnight" as the part of the day of a clock beside it
    that is at most an hour away: de "Freitagmittag um 1" is 13:00.  Else the word is a
    clock of its own: "lunch at noon, meeting at 1"."""
    clocks = [fact for fact in facts if fact.kind is Kind.CLOCK]
    for noon in clocks if len(clocks) > 1 else ():
        if not is_noon(noon):
            continue
        centre = noon.times[0].hour
        # the keys are the hour on the dial, and the hour from 13
        hours = {said: (hour, 0) for hour in range(max(centre - 1, 0), centre + 2)
                 for said in (hour, hour % 12 or 12)}
        if any(hours.get(clock.times[0].hour) in {(at.hour, 0) for at in clock.times}
               and (touches(noon.match.span, clock.match.span, tokens, words_of(spec))
                    or _names_noon_thing(noon.match, clock.match, tokens, words_of(spec)))
               # it "da mezzogiorno | all'una"
               and not ends_unread_range(clock.match, tokens, words_of(spec), ())
               for clock in clocks if clock is not noon):
            part = PartOfDay(noon.match.slots["LANDMARK"].text, noon.resolution.value, 0,
                             hours, of_clock=True)
            first, last = noon.match.span[1], clocks[-1].match.span[0]
            if any(fact.kind is Kind.DAY and first < fact.match.span[0] < last for fact in facts):
                # "noon meeting | tomorrow at 1": the noon is a word of the meeting
                facts = [replace(fact, times=(time(part.hours[fact.times[0].hour][0]),))
                         if fact in clocks and len(fact.times) == 2 and fact.times[0].hour in hours
                         else fact for fact in facts if fact is not noon]
                continue
            facts = [Fact(Kind.PART, noon.match, noon.resolution, part=part)
                     if fact is noon else fact for fact in facts]
    return facts


def _names_noon_thing(noon: Match, clock: Match, tokens: Sequence[Token],
                      words: Words) -> bool:
    """Whether the noon is part of the name of the thing that the clock times: tr "yarın öğle
    yemeği | saat 1'de" (lunch).  Not "at noon a meeting, at 1 a call"."""
    at, start = noon.slots["LANDMARK"].index, clock.span[0]
    return (at == noon.span[0] and tokens[max(at - 1, 0)].text not in words.on
            and not any(token.break_before or token.text in words.joins
                        for token in tokens[at + 1:start + 1]))


def is_noon(fact: Fact) -> bool:
    """Whether the clock is the word "noon" or "midnight" alone."""
    return fact.kind is Kind.CLOCK and fact.match.slots.keys() == {"LANDMARK"}


def four_digit_clock(match: Match, resolution: Resolution,
                      anchor: datetime) -> List[Fact]:
    """The clock of "friday at 1500", or nothing for "friday at 1575"."""
    hour, minute = divmod(resolution.value.start.year, 100)
    if hour > 23 or minute > 59:
        return []
    start = AstroDate(anchor.year, anchor.month, anchor.day, hour, minute)
    clock = Resolution(DateSpan(start, start + timedelta(minutes=1)), resolution.consumed)
    return [Fact(Kind.CLOCK, match, clock, times=(time(hour, minute),))]


def counts_next_word(match: Match, spec: LangSpec, tokens: Sequence[Token],
                      others: Sequence[Match]) -> bool:
    """Whether a lone hour belongs to the word behind it: de "um eine Besprechung zu
    planen", "in the second half"."""
    end = match.span[1]
    if match.slots.keys() != {"HOUR"} or match.slots["HOUR"].index != end - 1 \
            or end == len(tokens) or tokens[end].break_before \
            or any(other.span[0] <= end < other.span[1] for other in others):
        return False
    hour, word = tokens[end - 1], tokens[end]
    return (hour.spelled in spec.connectors.get("minute_article", ())
            or hour.ordinal and spec.clock_fractions.get(word.text) == 30)


def is_other_count(match: Match, spec: LangSpec, tokens: Sequence[Token],
                   text: Optional[str], others: Sequence[Match], as_written: bool) -> bool:
    """Whether the number of a clock is a try or a length: pt "hoje à primeira", "amanhã
    jornada de 8h", ru "завтра спать 9 часов"."""
    start, end = match.span
    hour = match.slots.get("HOUR")
    said = " " + (text or "")[:tokens[end - 1].char_end].lower()
    return ("MERIDIEM" not in match.slots
            and any(said.endswith(" " + phrase) for phrase in spec.first_try)
            or hour is not None and match.slots.keys() == {"HOUR"} and (
                # "a la 2": a singular article times the hour one only
                hour.index == end - 1 and hour.value != 1
                and tokens[hour.index - 1].text in spec.singular_at
                # ca "les primeres tomaques"
                or hour.ordinal and hour.index == start + 1 == end - 1 and end < len(tokens)
                and tokens[start].text in spec.connectors.get("article", ())
                and tokens[end].text not in words_of(spec).glue)
            or _leaves_minutes(match, spec, tokens, others)
            or ends_unread_range(match, tokens, words_of(spec), others)
            # "nights | 8 to 10" are two hours, and no 9:52
            or "CLOCKDIR" in match.slots and start > 0
            and tokens[start - 1].text in spec.connectors.get("recur_part_of_day", ())
            or _is_length_ahead(match, spec, tokens)
            or _is_article_one(match, tokens, others, spec)
            or start > 1 and tokens[start].text[0].isdigit()
            and tokens[start - 1].text in spec.connectors.get("of", ())
            and tokens[start - 2].text in spec.connectors.get("length_noun", ())
            or not as_written and _is_bare_count(match, spec, tokens, text or "", others))


def _is_length_ahead(match: Match, spec: LangSpec, tokens: Sequence[Token]) -> bool:
    """Whether the hours are a length from now: pt "em uma hora e meia"."""
    start, hour = match.span[0], match.slots.get("HOUR")
    if "FRACTION" not in match.slots or hour is None or start == 0 \
            or hour.index == match.span[1] - 1:
        return False
    lead = tokens[start - 1].text
    return (spec.units.get(tokens[hour.index + 1].text) == "hour"
            and spec.directions.get(lead, 0) > 0
            and lead not in spec.connectors.get("at", ()))


def ends_unread_range(match: Match, tokens: Sequence[Token], words: Words,
                      others: Sequence[Match]) -> Optional[Tuple[int, int]]:
    """The words of a range with an unread start that the clock ends: ru "с пяти | до шести
    часов вечера"."""
    start, connector = match.span[0], words.spec.connectors.get
    opens = {word for phrase in connector("from", ()) for word in phrase.split()}
    end = next((at for at in (start, start - 1)
                if at > 0 and tokens[at].text in words.clock_ends), 0)
    day_ends = connector("day_range_to", frozenset())
    read = {at for other in others for at in range(*other.span)}
    # fr "un film de 5 épisodes | à 9h" counts
    of_time = words.glue | words.hours | words.spec.meridiems.keys() | words.spec.dayparts.keys() \
        | words.spec.units.keys() | words.spec.clock_fractions.keys() | words.spec.months.keys() \
        | words.spec.weekdays.keys() | words.spec.named_days.keys()
    for at in range(end - 1, 0, -1):
        is_noon = tokens[at].text in words.spec.clock_landmarks
        # pt "na noite de nove para dez | às 23h" has its end
        if tokens[at].break_before or at in read \
                or tokens[at].text in day_ends and (
                    tokens[at].text not in words.glue
                    or tokens[at - 1].is_number and tokens[at + 1].is_number):
            return None
        if not (is_noon or tokens[at].is_number or tokens[at].text in of_time):
            return None
        if tokens[at - 1].text in opens:
            # fr "le soir du 22 | à 20h": a later hour in front is a day of the month, as
            # is the number of ro "pe data de 2 | la ora 21"
            hour = _written_hour(match)
            is_day = tokens[at - 1].text in words.glue and tokens[at].is_number and (
                hour is not None and tokens[at].value >= hour
                or any(" ".join(token.text for token in tokens[first:at])
                       in connector("day_article", ()) for first in range(at - 1)))
            # pt "de um | alarme para acordar às sete" has an article
            if tokens[at].is_number and tokens[at - 1].text in connector("of", ()) \
                    and words.spec.units.get(tokens[at + 1].text) in ("hour", "minute"):
                return None     # pt "uma reunião de 2 horas | às 9"
            starts = is_noon and tokens[at - 1].text in connector("from", ()) \
                or tokens[at].is_number and (
                    at + 1 == end or tokens[at].text not in words.articles)
            return (at - 1, match.span[1]) if starts and not is_day else None
    return None


def _leaves_minutes(match: Match, spec: LangSpec, tokens: Sequence[Token],
                    others: Sequence[Match]) -> bool:
    """Whether a word of minutes beside the clock is unread, so that its hour is wrong: bg
    "в три без петнайсет", pl "za pięć ósma"."""
    start, end = match.span
    end += any(spec.units.get(token.text) == "hour" for token in tokens[end:end + 1])
    read = {at for other in others for at in range(*other.span)}

    def minutes_at(at):
        """A number or "quarter" that no match reads, in the clause of the clock."""
        return 0 <= at < len(tokens) and at not in read and (
            tokens[at].is_number or tokens[at].text in spec.clock_fractions) \
            and not tokens[max(at, start)].break_before

    # not es "mesa para 4 | a las 21:00", whose clock has a word in front of its hour
    bare = start == min(token.index for token in match.slots.values())
    # de "um zwei | dreißig p. m.", and not "um acht | 20 leute"
    half = match.slots.keys() == {"HOUR"} and match.slots["HOUR"].index == end - 1 \
        and minutes_at(end) and tokens[end].is_number and 10 <= tokens[end].value < 60 \
        and [len(token.text) for token in tokens[end + 1:end + 3]] == [1, 1]
    return (half or bare and minutes_at(start - 1) and start > 1
            and tokens[start - 2].text in spec.clock_dirs
            or end < len(tokens) and end not in read and not tokens[end].break_before
            and tokens[end].text in spec.clock_fractions
            # mt "fis-sagħtejn | u nofs", hr "u sedam | i četvrt", id "pukul enam | lewat
            # seperempat", whose quarter is 0.25
            or end + 1 < len(tokens) and minutes_at(end + 1)
            and not any(token.break_before for token in tokens[end:end + 2])
            and (tokens[end + 1].value == 0.25
                 or tokens[end].text in {*spec.clock_dirs, *spec.connectors.get("and", ())}
                 and tokens[end + 1].text in spec.clock_fractions)
            # kab "ɣef tmanya qell | ṛebɛa": an hour and a word that no match reads
            or start > 2 and bare and tokens[start].is_number and tokens[start - 2].is_number
            and read.isdisjoint((start - 1, start - 2))
            and (tokens[start - 3].text in words_of(spec).on
                 or spec.units.get(tokens[start - 3].text) == "hour")
            and not any(tokens[start - 1].text in words for words in spec.connectors.values())
            and not any(token.break_before for token in tokens[start - 1:start + 1])
            # he "quarter to six" is 0.25 and 6
            or minutes_at(start - 1) and not (tokens[start - 1].is_number
                                              and tokens[start - 1].value >= 1))


def _is_bare_count(match: Match, spec: LangSpec, tokens: Sequence[Token], text: str,
                   others: Sequence[Match]) -> bool:
    """Whether an hour with its unit has no clock word and stands apart from every other
    time (ruling 2).  A word such as pt "reunião" names the time beside it."""
    start, end = match.span
    hour, clock = match.slots.get("HOUR"), match.slots.get("CLOCK")
    counted = (clock is not None and _HOUR_LETTER.search(
                   text[clock.char_start:clock.char_end].lower())
               or hour is not None and any(spec.units.get(token.text) == "hour"
                                           for token in tokens[hour.index + 1:end]))
    marks = {word for name in _CLOCK_MARKS for word in spec.connectors.get(name, ())}
    if counted and 0 < start and end < len(tokens) \
            and tokens[start - 1].text in spec.connectors.get("of", ()) \
            and tokens[end].text in spec.connectors.get("before", ()):
        return True     # fr "un avertissement de deux heures | avant la réunion"
    of_length = {*spec.connectors.get("of", ()), *spec.connectors.get("for_date", ())} \
        - set(spec.connectors.get("at", ()))
    marked = [other.span[0] for other in others if other.construction == match.construction
              and other.slots.keys() & {"HOUR", "CLOCK"} and not (marks - of_length).isdisjoint(
                  token.text for token in tokens[max(other.span[0] - 1, 0):other.span[1]])]
    if counted and _names_times_up_to(marked, end, others, tokens, spec) \
            and match.slots.keys() <= {"HOUR", "CLOCK"} and start > 0 \
            and tokens[start - 1].text in of_length and (marks - of_length).isdisjoint(
                token.text for token in tokens[start:end - 1]) \
            and not (end < len(tokens) and tokens[end].text in words_of(spec).clock_ends):
        return True     # nl "een vergadering van 2 uur | om 9 uur", not fr "de 8h à 10h"
    if not counted or not match.slots.keys() <= {"HOUR", "CLOCK"} \
            or not (marks | of_length).isdisjoint(
                token.text for token in tokens[max(start - 1, 0):end - 1]):
        return False
    if hour is not None and hour.value == 1 and marked:
        return True     # fr "une heure après demain à 9h"
    return stands_apart(match, others, tokens, spec)


def _names_times_up_to(clocks: Sequence[int], end: int, others: Sequence[Match],
                       tokens: Sequence[Token], spec: LangSpec) -> bool:
    """Whether only times and function words stand from ``end`` to one of the ``clocks``: not
    in nl "de wekker van 7 uur, | mijn trein gaat om 8:15"."""
    named = {at for other in others for at in range(*other.span)}
    return any(end <= clock and all(
        at in named or tokens[at].text in words_of(spec).glue for at in range(end, clock))
        for clock in clocks)


def stands_apart(match: Match, others: Sequence[Match], tokens: Sequence[Token],
                 spec: LangSpec) -> bool:
    """Whether a word with a meaning stands between ``match`` and every other time."""
    (start, end), linking = match.span, words_of(spec).glue.union(
        *(spec.connectors.get(name, ()) for name in ("cued_day_cue", "cued_day_cue_before")))
    return not any(
        all(token.text in linking for token in tokens[min(end, other.span[1]):
                                                      max(start, other.span[0])])
        for other in others)


def _is_article_one(match: Match, tokens: Sequence[Token], others: Sequence[Match],
                    spec: LangSpec) -> bool:
    """Whether a spelled "one" counts the thing behind it, apart from every other time: ca
    "ahir vam arribar a un acord", "yesterday we looked at one house"."""
    end, hour = match.span[1], match.slots.get("HOUR")
    if match.slots.keys() != {"HOUR"} or hour.value != 1 or hour.index != end - 1:
        return False
    words, lead = words_of(spec), tokens[max(hour.index - 1, 0)].text
    places = words.of_part | words.goals | spec.connectors.get("during", frozenset())
    return (bool(hour.spelled) and bool(others)
            # "we leave at one | sharp", and not ca "arribar a un | acord", ru "в одном | магазине"
            # it "all'una | partiamo domani" is a clock
            and (hour.index == match.span[0] or lead in places and all(
                other.span[1] <= match.span[0] for other in others))
            and lead not in words.day_articles - words.on
            and end < len(tokens) and not tokens[end].break_before
            and tokens[end].text not in (words.glue | words.tails | words.ends | words.joins
                                         | words.clause | words.topics)
            # es "a la una o | a las dos"
            and not any(other.construction == match.construction and other.span[0] > end
                        and touches((0, end + 1), other.span, tokens, words) for other in others)
            and stands_apart(match, others, tokens, spec))


def _written_hour(match: Match) -> Optional[int]:
    """The hour on the dial that the text gives; ``None`` for a landmark or a
    clock that is written for 24 hours ("0900")."""
    slots = match.slots
    if "HOUR" in slots:
        return int(slots["HOUR"].value)
    if "CLOCK" in slots:
        return int(slots["CLOCK"].text.split(":")[0])
    dotted = slots.get("DOTCLOCK") or slots.get("PADCLOCK")
    return int(dotted.raw.split(".")[0]) if dotted else None


def _decides_half(meridiem: Optional[Token], match: Match, spec: LangSpec) -> bool:
    """A noon word ("mittags") names the half of the day for twelve only."""
    if meridiem is None:
        return False
    if meridiem.text not in spec.noon_meridiems:
        return True
    hour = match.slots.get("HOUR")
    return hour is not None and hour.is_number and hour.value == 12


def _reads_as_written(match: Match, spec: LangSpec, tokens: Sequence[Token],
                      text: Optional[str]) -> bool:
    """Whether the words of a clock settle its half of the day when no part of the
    day does (rulings 17 and 23)."""
    slots, conventions = match.slots, spec.conventions
    if ("ZONE" in slots or "LANDMARK" in slots
            # de "halb eins" says one, and no twelve
            or conventions.lone_twelve_noon and _written_hour(match) == 12):
        return True
    direction = slots.get("CLOCKDIR")
    adds_minutes = (conventions.clock_word_minutes_24h and "MINUTE" in slots
                    and direction is not None and spec.clock_dirs[direction.text] > 0)
    if (conventions.clock_word_24h and "FRACTION" not in slots
            and (direction is None or adds_minutes)
            and any(token.text in spec.connectors.get("oclock", ())
                    for token in tokens[match.span[0]:match.span[1] + 1])):
        return True
    hour, clock = slots.get("HOUR"), slots.get("CLOCK")
    if hour is not None:
        # "h", the symbol of the unit in each language, marks the 24-hour form
        return (re.search(r"\d\s*[h:]", hour.raw.lower()) is not None
                or any(token.text == "h"
                       for token in tokens[hour.index + 1:hour.index + 2]))
    if (clock is None or text is None or clock.char_start is None
            or not _DIGIT_CLOCK.fullmatch(clock.raw)):
        return True
    if any(token.text in spec.connectors.get("clock_as_written", ())
           for token in tokens[match.span[1]:match.span[1] + 1]):
        return True     # de "9:30 am"
    # "8h30" and a spelled clock reach this place as "8:30"
    said_form = unicodedata.normalize("NFKC", text[clock.char_start:clock.char_end])
    return said_form.lower() != clock.raw


def _unread_part(match: Match, spec: LangSpec, tokens: Sequence[Token],
                 others: Sequence[Match]) -> Optional[Token]:
    """The am, pm or night word beside a clock that no match reads, with only the
    small words of a clock between them (ruling 27): es "madrugada a las 4:30"."""
    glue = {word for name in ("at", "clock_lead", "oclock", "hours", "clock_of",
                              "of", "article", "s")
            for word in spec.connectors.get(name, ())}
    read = {i for other in others for i in range(*other.span)}
    for step, i in ((1, match.span[1]), (-1, match.span[0] - 1)):
        while 0 <= i < len(tokens) and tokens[i].text in glue:
            i += step
        if step < 0 < i and tokens[i].text in spec.connectors.get("recur_part_of_day", ()) \
                and tokens[i - 1].text in spec.weekdays:
            # "monday evenings at 8"
            return replace(tokens[i], text=next(
                part for part in spec.dayparts if tokens[i].text.startswith(part)))
        if (not 0 <= i < len(tokens) or i in read
                or tokens[i].text not in spec.meridiems
                or tokens[i].text in spec.noon_meridiems):
            continue
        # after another word of its clause es "tarde" is the adverb "late"
        if (step < 0 and i > 0 and not tokens[i].break_before
                and tokens[i].text in spec.late_meridiems):
            continue
        if _greeting_veto(tokens, Match("daypart_ref", (i, i + 1), {}), spec):
            continue
        return tokens[i]
    return None


def _is_of_today(match: Match, meridiem: Token, spec: LangSpec,
                 tokens: Sequence[Token]) -> bool:
    """Whether "this" is beside the part of the day in a clock match: tr "bu | akşam saat
    10", vi "ba giờ chiều | nay"."""
    at, end = match.span
    return (match.construction == THIS_PART
            or meridiem.index == at > 0 and spec.rel_markers.get(tokens[at - 1].text) == 0
            or meridiem.index == end - 1 and is_this_behind(tokens, end, spec))


def _is_word_apart(match: Match, meridiem: Token, spec: LangSpec,
                   tokens: Sequence[Token], others: Sequence[Match]) -> bool:
    """Whether the part of the day in a clock match can belong to a day or to
    another clause: "at 2 tonight", "at 2 in the night of friday", "at 9, in the
    evening we celebrate"."""
    # one with no extent is the am or pm that the range reader tries: sv "12 kväll"
    if meridiem.text not in spec.dayparts or meridiem.char_start is None:
        return False
    first, end = match.span
    if (_is_of_today(match, meridiem, spec, tokens)
            or meridiem.text in spec.daypart_today_words
            or any(_clause_breaks(tokens, at, spec) for at in range(first + 1, end))):
        return True
    # sv "i" is both "of" and "in"
    words = spec.connectors
    of = set(words.get("of", ())).difference(
        *(words.get(name, ()) for name in ("on", "in", "at", "recur_on", "date_lead")))
    at = end
    while at < len(tokens) and tokens[at].text in of | set(words.get("article", ())):
        at += 1
    return (any(token.text in of for token in tokens[end:at])
            and any(other.span[0] == at for other in others))


def _split_match(match: Match, meridiem: Token, spec: LangSpec,
                 tokens: Sequence[Token]) -> Tuple[Match, Match]:
    """The clock and the part of the day of one clock match, each with its own words;
    the function words between them go with the part, up to a comma."""
    slots = {name: token for name, token in match.slots.items() if token is not meridiem}
    first, end = match.span
    rest = [token.index for token in slots.values()]
    if meridiem.index > max(rest):
        cut = max(rest) + 1
        cut = next((at for at in range(cut, meridiem.index + 1)
                    if _clause_breaks(tokens, at, spec)), cut)
        spans = (first, cut), (cut, end)
    else:
        cut = next((at for at in range(meridiem.index + 1, min(rest) + 1)
                    if _clause_breaks(tokens, at, spec)), meridiem.index + 1)
        spans = (cut, end), (first, cut)
    return (replace(match, span=spans[0], slots=slots),
            Match("daypart_ref", spans[1], {"DAYPART": meridiem}))


def _clause_breaks(tokens: Sequence[Token], at: int, spec: LangSpec) -> bool:
    """Whether punctuation stands before the token, but for the stop of a shortened
    word: ru "в 3 час. ночи"."""
    return tokens[at].break_before and tokens[at - 1].text + "." not in (
        spec.connectors.get("abbreviation", ()))
