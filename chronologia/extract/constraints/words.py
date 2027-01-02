"""The function words of a language, and the stops that end no sentence."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Dict, FrozenSet, List, NamedTuple, Sequence, Tuple

from chronologia.extract.constraints.values import Fact
from chronologia.extract.model import LangSpec, Match, Token

#: connector keys of the words that can stand between a day and its clock
_GLUE = (
    "article", "article_contracted", "article_singular", "date_article",
    "day_article", "genitive_article", "of", "of_the_plural", "genitive", "s",
    "on", "in", "during", "date_lead", "date_lead_dative", "date_lead_no_deixis",
    "at", "at_with_unit", "clock_lead", "clock_link", "clock_of", "to_clock",
    "clock_adverb", "clock_approx", "hour_approx", "oclock", "hours", "hour_span",
    "for", "for_date", "every", "na", "holiday_cue", "offsetlink", "postposition",
    "day_label", "dayframe", "weekday_link", "thisdeixis", "ng")
#: connector keys of the words that lead a day of the month
_DATE_LEADS = ("date_article", "day_article", "date_lead", "date_lead_dative",
               "date_lead_no_deixis", "day_label")
#: connector keys of a range or a limit: the word before a fact is its operator
_OPERATORS = ("to", "until", "since", "between")


class Words(NamedTuple):
    """The function words of a language, by what they do between two facts."""
    spec: LangSpec
    glue: FrozenSet[str]
    joins: FrozenSet[str]       # and, or
    clause: FrozenSet[str]      # but, that, because
    subordinators: FrozenSet[str]   # that, because
    operators: FrozenSet[str]   # to, until, except
    ends: FrozenSet[str]        # to, until: also fr "à", which is "at" too
    clock_ends: FrozenSet[str]  # the same with the "to" of a clock: pt "das 9 às 11"
    opens: FrozenSet[str]       # from, by: "friday from 9"
    between: FrozenSet[str]     # "between 2 and 4"
    governs: FrozenSet[str]     # until, since, from: "until friday" is no time of an event
    for_day: FrozenSet[str]     # by, before: also sv "för", which is "for"
    lengths: FrozenSet[str]     # for, in "for two hours"
    goals: FrozenSet[str]       # to: the new time of a thing that moves
    whole: FrozenSet[str]       # all, every
    limits: FrozenSet[str]      # before, after: an operator only behind "not"
    particles: FrozenSet[str]   # de "nicht": before a limit it can negate the verb
    reminders: FrozenSet[str]   # remind, reminder
    bounds: Tuple[List[str], ...]   # before, because of: the longest first
    topics: FrozenSet[str]      # about: behind a reminder word, the time is that of a thing
    about: FrozenSet[str]       # about: a topic in every sentence, not only behind "remind"
    to_do: FrozenSet[str]       # to: "remind me at 8 to call mum"
    deeds: FrozenSet[str]       # pt "de", sv "att": the topics that also open a deed
    tails: FrozenSet[str]       # in, with: the clause goes on behind a clock
    of: FrozenSet[str]          # of, but no word that is also "in"
    on: FrozenSet[str]          # on, in, at
    source: FrozenSet[str]      # of, from, ru "за": a past day behind it can belong to a thing
    articles: FrozenSet[str]    # a: "july 13, a friday"
    of_part: FrozenSet[str]     # in: "in the evening"
    hours: FrozenSet[str]       # de "Uhr", which the clock "9:30" leaves over
    past: FrozenSet[str]        # last, yesterday
    date_leads: FrozenSet[str]  # de "am": the number behind it is a day of the month
    planned_for: FrozenSet[str]     # for: an ordinal behind it can be one
    neuter_leads: FrozenSet[str]    # ru "на": "на пятое", not "на пятом"
    day_genitives: FrozenSet[str]   # ru "го" of "24-го"
    day_articles: FrozenSet[str]    # the, but not pt "no", which is also "in"

    def is_day(self, token: Token) -> bool:
        """Whether the word names a day, or ends a date with its month."""
        return token.text in self.spec.weekdays or token.text in self.spec.named_days \
            or token.text in self.spec.months


#: the words of each language, with the spec that they come from
_WORDS: Dict[str, Tuple[LangSpec, Words]] = {}


def words_of(spec: LangSpec) -> Words:
    held = _WORDS.get(spec.lang)
    if held is None or held[0] is not spec:
        held = _WORDS[spec.lang] = spec, _read_words(spec)
    return held[1]


def _read_words(spec: LangSpec) -> Words:
    def of(*keys):
        return frozenset().union(*(spec.connectors.get(key, ()) for key in keys))

    glue = of(*_GLUE)
    # pl "od godziny": the unit opens nothing in "spotkanie na 2 godziny | o 9"
    opens = frozenset(word for phrase in of("from", "by") for word in phrase.split()
                      if word not in spec.units)
    return Words(
        spec=spec,
        glue=glue,
        joins=of("and") | spec.month_or | spec.choices,
        clause=spec.contrast_words | spec.subordinators,
        subordinators=spec.subordinators,
        operators=(of(*_OPERATORS) | spec.exclusion_triggers) - glue,
        ends=of("to", "until"),
        clock_ends=of("to", "until", "to_clock"),
        opens=opens,
        between=of("between"),
        governs=(of(*_OPERATORS, "before", "after") | spec.exclusion_triggers | opens)
        - of("of", "on", "in", "at", "article", "every"),
        for_day=of("by", "before", "after"),
        goals=of("to", "goal"),
        whole=of("whole", "every"),
        lengths=frozenset(spec.connectors.get("recur_for", ("for",))),
        limits=of("before", "after") - glue,
        particles=spec.exclusion_particles,
        reminders=spec.reminders,
        bounds=tuple(sorted(map(str.split, spec.reminder_bounds), key=len, reverse=True)),
        topics=spec.request_topics | spec.request_deeds,
        about=spec.request_topics - spec.place_leads - of(
            "of", "planned_for", "date_lead"),
        deeds=spec.request_deeds,
        to_do=spec.request_deeds | (of("to") if spec.requests else frozenset()),
        tails=spec.clock_tails | spec.place_leads | of("on", "in", "at") - of(
            "article", "clause_opener"),
        on=of("on", "in", "at"),
        of=of("of") - of("on", "in", "at", "date_lead"),
        source=of("of", "from", "offset_lead") - of("on", "in", "at"),
        articles=of("indef") | {"1"},   # the numeral "a" or "one"
        of_part=of("in"),
        hours=of("oclock", "hours"),
        past=frozenset(word for table in (spec.rel_markers, spec.named_days)
                       for word, shift in table.items() if shift < 0)
        | spec.daypart_yesterday_words,
        date_leads=of(*_DATE_LEADS) - of("in"),
        planned_for=of("planned_for"),
        neuter_leads=of("neuter_day_lead"),
        day_genitives=spec.day_genitives,
        day_articles=of("article") - of("in"))


def touches(one: Tuple[int, int], other: Tuple[int, int], tokens: Sequence[Token],
            words: Words) -> bool:
    """Whether only function words stand between two spans, and no punctuation."""
    (_, end), (start, _) = sorted((one, other))
    return (all(token.text in words.glue for token in tokens[end:start])
            and not any(token.break_before for token in tokens[end:start + 1]))


def is_repeated(match: Match, tokens: Sequence[Token], spec: LangSpec) -> bool:
    """Whether "every" stands before a match: es "todos los jueves"."""
    at = match.span[0] - 1
    while at > 0 and tokens[at].text in spec.connectors.get("article", ()):
        at -= 1
    return at >= 0 and tokens[at].text in spec.connectors.get("every", ())


def without_short_stops(tokens: Sequence[Token], facts: Sequence[Fact], spec: LangSpec,
                        text: str) -> List[Token]:
    """The tokens, with no break at the stop of an abbreviation: "tomorrow ca. 9
    pm", "12 jun. at 9", sv "kl. halv nio"."""
    ends = {fact.match.span[1] for fact in facts}
    kept = list(tokens[:1])
    for at, (before, token) in enumerate(zip(tokens, tokens[1:]), 1):
        if token.sentence_break_before \
                and text[before.char_end:token.char_start].strip() == "." \
                and (before.text + "." in spec.connectors.get("abbreviation", ())
                     or at in ends and _is_short_name(before.text, spec)):
            token = replace(token, break_before=False, sentence_break_before=False)
        kept.append(token)
    return kept


def _is_short_name(word: str, spec: LangSpec) -> bool:
    """Whether ``word`` is a short form in the table of the weekdays or the months."""
    if word in spec.weekdays:
        return word not in spec.weekday_full
    same = [name for name, month in spec.months.items()
            if month == spec.months.get(word) and name != word and len(name) >= len(word)]
    # ru "июне" is a case form: "июнь" does not hold its letters
    return bool(same) and all(
        re.fullmatch(".*".join(map(re.escape, word)) + ".*", name) for name in same)
