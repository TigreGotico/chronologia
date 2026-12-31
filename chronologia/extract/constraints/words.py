"""The function words of a language, and the stops that end no sentence."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import FrozenSet, List, NamedTuple, Sequence, Tuple

from chronologia.extract.constraints.values import Fact
from chronologia.extract.model import LangSpec, Token

#: connector keys that join two references
_SEPARATORS = frozenset({"and", "or", "to", "from", "between", "until",
                         "since", "with"})
#: connector keys whose words are no function word between a day and its clock
_NO_GLUE = _SEPARATORS | {"length_noun", "night_phrase", "recur_part_of_day"}
#: connector keys of a range or a limit: the word before a fact is its operator
_OPERATORS = ("to", "until", "since", "between")


class Words(NamedTuple):
    """The function words of a language, by what they do between two facts."""
    glue: FrozenSet[str]
    joins: FrozenSet[str]       # and, or
    clause: FrozenSet[str]      # but, that, because
    operators: FrozenSet[str]   # to, until, except
    topics: FrozenSet[str]      # about: the day behind it belongs to a thing
    tails: FrozenSet[str]       # in, with: the clause goes on behind a clock
    separators: FrozenSet[str]


def words_of(spec: LangSpec) -> Words:
    def of(*keys):
        return frozenset().union(*(spec.connectors.get(key, ()) for key in keys))

    glue = of(*(key for key in spec.connectors if key not in _NO_GLUE))
    return Words(
        glue=glue,
        joins=of("and", "or") - glue,
        clause=spec.contrast_words | spec.subordinators,
        operators=(of(*_OPERATORS) | spec.exclusion_triggers) - glue,
        topics=spec.request_topics,
        tails=spec.clock_tails | spec.place_leads | of("on", "in", "at") - of(
            "article", "clause_opener"),
        separators=of(*_SEPARATORS) - glue)


def touches(one: Tuple[int, int], other: Tuple[int, int], tokens: Sequence[Token],
            words: Words) -> bool:
    """Whether only function words stand between two spans, and no punctuation."""
    (_, end), (start, _) = sorted((one, other))
    return (all(token.text in words.glue for token in tokens[end:start])
            and not any(token.break_before for token in tokens[end:start + 1]))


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
                     or before.text in spec.connectors.get("at", ())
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
    return len(word) < 5 and bool(same) and all(
        re.fullmatch(".*".join(map(re.escape, word)) + ".*", name) for name in same)
