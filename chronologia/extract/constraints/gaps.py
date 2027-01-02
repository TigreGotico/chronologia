"""What stands between two facts, and what the words of one event name."""
from __future__ import annotations

from datetime import timedelta
from typing import FrozenSet, List, NamedTuple, Optional, Sequence, Tuple

from chronologia.extract.constraints.values import Fact, Kind
from chronologia.extract.constraints.words import Words
from chronologia.extract.places import _is_place_phrase, _match_conn_at

Event = Tuple[Fact, ...]

#: the longest span that names one day
_ONE_DAY = timedelta(hours=36)
WEEK = timedelta(days=7)
YEAR = timedelta(days=366)
#: a season or a decade beside a clock names a thing: "the summer concert at 6 pm"
MONTH = timedelta(days=31)


def has(event: Event, kind: Kind) -> bool:
    return any(fact.kind is kind for fact in event)


def sentence_ends(last: Fact, first: Fact, tokens, text: str) -> bool:
    """Whether a sentence ends between two facts.  A semicolon parts clauses."""
    end = last.match.span[1]
    ends = [at for at in range(end, first.match.span[0] + 1)
            if tokens[at].sentence_break_before
            and text[tokens[at - 1].char_end:tokens[at].char_start].strip() != ";"]
    # de "am Freitag, dem 13., um 9": the stop is of the ordinal, and its token holds it
    if ends[:1] == [end] and last.kind is Kind.DAY and tokens[end - 1].ordinal \
            and not text[tokens[end - 1].char_end:tokens[end].char_start].strip(" ,)"):
        ends = ends[1:]
    return bool(ends)


def distinct(event: Event) -> List[Fact]:
    """The facts of ``event``, each once: the same words of a text say the same."""
    return list({(fact.kind, fact.match.construction, fact.part and fact.part.of_clock,
                  *((name, token.text, token.value)
                    for name, token in fact.match.slots.items())): fact
                 for fact in event}.values())


def one_day_each(event: Event, part: Event) -> Optional[Tuple[Fact, Fact]]:
    """The day of ``event`` and that of ``part``, when each has exactly one.  A day said
    twice is one: "tomorrow, tomorrow"."""
    days = [[fact for fact in side if fact.kind is Kind.DAY] for side in (event, part)]
    if all(side and all(day.resolution.value == side[-1].resolution.value
                        for day in distinct(side)) for side in days):
        return days[0][-1], days[1][0]
    return None


def labels(event: Event, part: Event, tokens, words: Words) -> bool:
    """A weekday beside a written date, or behind a day word (ruling 15a), names
    the same day.  Between the weekday and the date can stand a comma, a part of the day
    and an article: "friday, july 13", "friday evening, july 13", "july 13, a friday"."""
    pair = one_day_each(event, part)
    if pair is None:
        return False
    last, first = pair
    between = tokens[last.match.span[1]:first.match.span[0]]
    if last.match.construction == "named_day":
        return first.is_weekday() and all(token.text in words.glue for token in between)
    # fr "samedi à midi 3 mai", and not "monday at 9, july 13"
    timed = Kind.DAY if any(token.break_before for token in tokens[
        last.match.span[1]:first.match.span[0] + 1]) else Kind.CLOCK
    parts = {id(token) for fact in (*event, *part) if fact.kind in (Kind.PART, timed)
             for token in tokens[slice(*fact.match.span)]}
    return (last.is_weekday() and first.is_written_date()
            or first.is_weekday() and last.is_written_date()) and all(
        id(token) in parts or token.text in words.glue
        # the tokens write de "einem", pt "um" as the number one
        or token.text in words.articles for token in between)


def phrase_end(phrase: Event, tokens, words: Words) -> Tuple[int, bool]:
    """Where a phrase ends, with the hour word of de "9:30 Uhr" and the year word of pl
    "2027 roku", and if a clause ends there."""
    end = phrase[-1].match.span[1]
    while end < len(tokens) and (tokens[end].text in words.hours or (
            phrase[-1].match.construction == "year_ref"
            and words.spec.units.get(tokens[end].text) == "year")) \
            and not tokens[end].break_before:
        end += 1
    return end, end == len(tokens) or tokens[end].break_before


def opens_clause(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether the weekday behind a day opens a clause of its own: "exam on the
    20th, on monday at 9 i study".  Two of three things make both one date: it is the weekday
    of that day, no preposition leads it, and no word follows its clock.  So does a weekday
    with nothing behind it."""
    pair = one_day_each(event, part)
    if pair is None or not pair[1].is_weekday():
        return False
    date, weekday = (day.resolution.value.start.weekday() for day in pair)
    bare = words.on.isdisjoint(token.text for token in tokens[
        event[-1].match.span[1]:pair[1].match.span[1]])
    ends = phrase_end(part, tokens, words)[1]
    return not (ends and len(part) == 1) and (date == weekday) + bare + ends < 2


class Gap(NamedTuple):
    """What stands between an event and the phrase behind it."""
    words: FrozenSet[str]
    lead: str               # the last word in front of the function words of the phrase
    at_end: bool            # only function words stand there
    breaks_at_end: bool     # punctuation directly behind the event
    breaks_at_phrase: bool  # punctuation in front of the phrase and its function words
    breaks_between: bool    # punctuation elsewhere


def end_before(event: Event, phrase: Event, tokens, words: Words) -> int:
    """Where ``event`` ends in front of ``phrase``, with the hour word behind its clock: hr
    "u dva sata | poslijepodne"."""
    end = event[-1].match.span[1]
    return end + (event[-1].kind is Kind.CLOCK and end < phrase[0].match.span[0]
                  and not tokens[end].break_before
                  and words.spec.units.get(tokens[end].text) == "hour")


def gap_between(event: Event, phrase: Event, tokens, words: Words) -> Gap:
    end, start = end_before(event, phrase, tokens, words), phrase[0].match.span[0]
    opening = start
    while opening > end and not tokens[opening].break_before \
            and tokens[opening - 1].text in words.glue:
        opening -= 1
    breaks = {at for at in range(end, start + 1) if tokens[at].break_before}
    lead = tokens[opening - 1].text if opening > end else ""
    if lead in words.limits and opening - 1 > end \
            and tokens[opening - 2].text not in words.particles:
        lead = tokens[opening - 2].text     # "not before 11 am"
    spec = words.spec
    if opening == end + 1 and spec.positions.get("from") == "post" \
            and lead in spec.connectors.get("from", ()):
        lead = ""       # hi "दोपहर से | 2 दिन पहले": the word belongs to the event
    return Gap(frozenset(token.text for token in tokens[end:start]), lead, opening == end,
               end in breaks, opening in breaks, bool(breaks - {end, opening}))


def times_the_clock(event: Event, phrase: Event, gap: Gap, tokens, words: Words) -> bool:
    """Whether a part of the day behind other words is that of the clock: a place, company,
    a number of people, one word or the deed of a reminder stands in front of it, and no
    word that opens another thing: "at 11 we meet in the bar tonight", "at 8 for two people
    tonight", "remind me at 8 to call mum tonight"; not "at 8 with ideas for tonight"."""
    bound = _bound_in_reminder(event, phrase, tokens, words)
    at_a_place = stands_behind_a_place(event, phrase, tokens, words)
    if bound and not (at_a_place and bound.start == phrase_end(event, tokens, words)[0]):
        return False    # de "vor dem Besuch heute Abend", not "um 8 vor dem Kino heute Abend"
    start, end = event[-1].match.span
    named = min(token.index for token in phrase[0].match.slots.values())
    if gap.at_end or tokens[end].text in words.planned_for and tokens[end + 1].is_number \
            or at_a_place:
        return True
    deed = any(token.text in words.reminders for token in tokens[:start]) \
        and (not words.to_do or tokens[end].text in words.to_do)
    # "remind me at 9 to lock up after the party tonight"; "before" is a bound
    after = words.limits if deed and words.spec.requests and _is_hour_of(
        phrase, event) else frozenset()
    lone = any(len(fact.times) == 1 for fact in event if fact.kind is Kind.CLOCK)
    # cs "ve 3 | večírek dnes večer": an evening has no hour 3
    return (deed or named == end + 1) and (lone or _is_hour_of(phrase, event)) \
        and gap.lead not in words.source \
        and _of_another_thing(words).isdisjoint(gap.words - words.to_do - after)


def _is_hour_of(phrase: Event, event: Event) -> bool:
    """Whether a clock of two readings is one of an afternoon up to 5, or of an evening from
    6 on: neither "at 1 ... after the party this evening" nor "at 9 ... this afternoon"."""
    hours = next(fact.part.hours for fact in phrase if fact.kind is Kind.PART)
    times = next(fact.times for fact in event if fact.kind is Kind.CLOCK)
    at, next_day = hours.get(times[0].hour) or (0, 0)
    return len(times) == 2 and bool(next_day or (at < 18) == (hours.get(12) == (12, 0)))


def stands_behind_a_place(event: Event, phrase: Event, tokens, words: Words) -> bool:
    """Whether a place or company ends in front of a part of the day, and no word between
    opens another thing: "at 8 in the cinema in the evening"."""
    end, other = event[-1].match.span[1], _of_another_thing(words)
    named = min(token.index for token in phrase[0].match.slots.values())
    start = phrase[0].match.span[0]
    while start > end and tokens[start - 1].text in words.glue:
        start -= 1      # "the meeting in the afternoon" names no place
    return any(_is_place_phrase(tokens, at, named, words.spec)
               and other.isdisjoint(token.text for token in tokens[end:at])
               for at in range(end, start))


def _of_another_thing(words: Words) -> FrozenSet[str]:
    return (words.topics | words.operators | words.limits | words.planned_for
            | words.clause | words.joins)


def says_only_time(event: Event, tokens, words: Words) -> bool:
    """Whether the sentence of ``event`` holds time words and function words alone:
    "at 9 on friday"."""
    start, _ = sentence_at(event[0].match.span[0], tokens)
    _, end = sentence_at(event[-1].match.span[1] - 1, tokens)
    said = {at for fact in event for at in range(*fact.match.span)}
    return all(at in said or tokens[at].text in words.glue for at in range(start, end))


def sentence_at(at: int, tokens) -> Tuple[int, int]:
    """The first position of the sentence that holds ``at``, and the one behind it."""
    return (next((to for to in range(at, 0, -1) if tokens[to].sentence_break_before), 0),
            next((to for to in range(at + 1, len(tokens))
                  if tokens[to].sentence_break_before), len(tokens)))


def beside_reminder(events: Sequence[Event], tokens, words: Words) -> Optional[Event]:
    """The event nearest to the word "remind", when it names a day: de "erinnere mich heute
    Abend daran, morgen um 9 Uhr anzurufen".  Only in the first sentence with an event, and
    with no topic word in it."""
    first, last = sentence_at(events[0][0].match.span[0], tokens)
    near = [event for event in events if event[-1].match.span[0] < last]
    sentence = [token.text for token in tokens[first:last]]
    at = next((first + n for n, word in enumerate(sentence) if word in words.reminders), None)
    if at is None or len(near) < 2 or not words.topics.isdisjoint(sentence):
        return None

    def distance(event):
        """A clause is farther away than a word."""
        gaps = [range(*sorted((at, fact.match.span[0] if fact.match.span[0] > at
                               else fact.match.span[1] - 1))) for fact in event]
        return min((any(tokens[to + 1].break_before for to in gap), len(gap)) for gap in gaps)

    event = min(near, key=distance)
    return event if has(event, Kind.DAY) and not names_period(event) else None


def names_topic(start: int, end: int, tokens, words: Words) -> bool:
    """Whether the words between two positions open the topic of a reminder: "remind me
    tonight about the exam".  The reminder word can close the sentence: de "kannst du mich
    morgen an die Prüfung erinnern"."""
    return any(token.text in words.topics for token in tokens[start:end]) \
        and is_reminder(start, tokens, words)


def is_reminder(at: int, tokens, words: Words) -> bool:
    """Whether the sentence around ``at`` has a reminder word."""
    return any(token.text in words.reminders for token in tokens[slice(*sentence_at(at, tokens))])


def tells_content(start: int, end: int, tokens, words: Words) -> bool:
    """Whether the words between the clock of a reminder and a day say what to remember:
    "remind me at one | i have an exam | tomorrow".  One word more, "please", does not, and
    neither does en "to": "remind me at 5 to call mom tomorrow"."""
    said = [token.text for token in tokens[start:end] if token.text not in words.glue]
    return len(said) > 1 and words.to_do.isdisjoint(token.text for token in tokens[start:end]) \
        and is_reminder(start, tokens, words)


def names_past(fact: Fact, words: Words) -> bool:
    return any(token.text in words.past for token in fact.match.slots.values())


def dates_a_noun(event: Event, tokens, words: Words) -> bool:
    """Whether a past day or period says which thing is meant, and no time: "send the
    invoices of last month on friday"; not "last week on friday"."""
    last = event[-1]
    if last.kind is not Kind.DAY or not names_past(last, words):
        return False
    # not sv "vi sågs i förra veckan"
    at, leads = last.match.span[0], words.source - words.spec.place_leads
    if names_period((last,), WEEK):     # "the invoices from last month", not "from last week"
        leads = leads | words.planned_for | words.source & words.opens
    if tokens[at].text not in leads:    # de "vom letzten Monat", pt "de ontem"
        at -= 1
        while at >= 0 and tokens[at].text in words.glue - leads:
            at -= 1
    return at > 0 and tokens[at].text in leads


def _bound_in_reminder(event: Event, part: Event, tokens, words: Words) -> Optional[range]:
    """Where a word of limit or cause stands between the clock of a reminder and a part of
    the day, which belongs to the thing behind that word.  "After" is such a word for a
    morning: "remind me at 3 to call ben after the meeting this morning" is at 15:00."""
    if not words.bounds or words.reminders.isdisjoint(
            token.text for token in tokens[:event[-1].match.span[0]]):
        return None
    morning = any(map(is_morning, part))
    for at in reversed(range(event[-1].match.span[1], part[0].match.span[0])):
        size = _match_conn_at(tokens, at, words.bounds) \
            or morning and tokens[at].text in words.limits
        if size:
            return range(at, at + size)
    return None


def is_morning(fact: Fact) -> bool:
    return (fact.kind is Kind.PART and fact.part.answer.start.hour < 12
            and not fact.part.yields_to)


def is_of_the_deed(event: Event, part: Event, tokens, words: Words) -> bool:
    """Whether the evening behind a clock is that of a thing in the deed of a reminder, and
    says nothing about the clock: "remind me at 6 to shower before the concert tonight".
    The evening itself stands behind the word in "unless it is tonight".  Directly behind
    the clock the thing is the topic: de "um 9 wegen der Party heute Abend".  Behind "after"
    it is none."""
    bound = _bound_in_reminder(event, part, tokens, words)
    return bound is not None and (
        bound.start > phrase_end(event, tokens, words)[0]
        or not _match_conn_at(tokens, bound.start, words.bounds)) and any(
        token.text not in words.glue | words.spec.exclusion_filler
        for token in tokens[bound.stop:part[0].match.span[0]])


def is_frame(event: Event, tokens, words: Words) -> bool:
    """Whether the clause up to the end of ``event`` holds a day or a part of the
    day and nothing else: "on friday, we meet at 8" is one clause."""
    if has(event, Kind.CLOCK):
        return False
    named = {at for fact in event for at in range(*fact.match.span)}
    for at in reversed(range(event[-1].match.span[1])):
        if at not in named and tokens[at].text not in words.glue:
            return False
        if tokens[at].break_before and at <= event[0].match.span[0]:
            return True
    return True


def names_period(event: Event, longer_than: timedelta = _ONE_DAY) -> bool:
    """Whether the days of ``event`` are a week, a month or a season, so that no
    one day holds the clock."""
    spans = [fact.resolution.value for fact in event if fact.kind is Kind.DAY]
    return bool(spans) and all(span.end - span.start > longer_than for span in spans)


def weeks_with(day: Event, period: Event) -> List[Fact]:
    """The month, the season or the year of ``period`` that holds many of the weekday of
    ``day``, so that "friday in october" names no one day.  A week has one friday, and so
    has "friday the 13th in october"."""
    if any(fact.days and fact.days.day for fact in day):
        return []
    return [fact for fact in period if fact.kind is Kind.DAY
            and fact.match.construction != "relative_offset"    # "friday in a month"
            and fact.resolution.value.end - fact.resolution.value.start > WEEK
            ] if any(fact.is_weekday() and not fact.days.spans for fact in day) else []
