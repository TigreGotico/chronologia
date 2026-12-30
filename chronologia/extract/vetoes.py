"""Refusal predicates: the vetoes that stop a reading whose surrounding
context makes it the wrong parse, and the rules that give a reading a reason."""
from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Optional

from chronologia.extract.matcher import (follows_place_noun, is_date_part,
                                         ranks_day)
from chronologia.extract.anchored import (_is_ordinal_surface, _phrases,
                                          marker_names_a_reference)
from chronologia.extract.model import Reason
from chronologia.extract.pipeline import consumed_pieces


# A temporal reference GOVERNED BY a negation/exclusion particle ("not
# tomorrow", "any day but Friday", "except Sundays") is NOT a positive date:
# resolving it positively hands back the exact day the user told us to avoid.
# Such a reference is refused (-> None).
#
# The trigger is a negation/exclusion word that GOVERNS the reference: it must
# sit in the CONTIGUOUS run of unconsumed tokens IMMEDIATELY before the span,
# reachable across only the function/scope words the exclusion idiom naturally
# skips (the trigger itself, a bound guard, a scope/quantifier word, a
# connector/article, or a copula filler).  The run STOPS at the first content
# word ("no wait, Tuesday" -> "wait" blocks) or a sentence-ending punctuation
# ("No cats allowed. See you Tuesday." -> the "." blocks), so a trigger lying in
# a different clause or sentence never reaches the reference.  A BOUND phrase
# ("not before Monday", "no later than Friday", "not until Tuesday") is a
# legitimately resolvable constraint, NOT an exclusion: a bound preposition in
# the run vetoes the veto, leaving those phrases byte-identical.  English trigger
# vocab only for now.
def _exclusion_vetoes(governing_text: str, spec) -> bool:
    """True when a negation/exclusion particle governs the reference to its right
    (the given residue carries a trigger and no bound preposition).

    ``governing_text`` must ALREADY be bounded to the residue immediately before
    the matched reference (the ``nseries`` list path passes the gap between two
    adjacent mentions).  A bound preposition (``spec.exclusion_bound_guards``)
    anywhere in it means the phrase is a bound ("before friday"), not an
    exclusion.  The single-span and candidate paths use
    :func:`_exclusion_governing_veto` instead, which derives the bounded region
    from the token stream rather than trusting the caller to slice it.
    """
    triggers = spec.exclusion_triggers
    if not triggers:
        return False
    words = re.findall(r"[^\W\d_]+", governing_text.lower(), re.UNICODE)
    if not words:
        return False
    if any(w in spec.exclusion_bound_guards for w in words):
        return False
    return any(w in triggers for w in words)


def _exclusion_governing_veto(tokens, consumed, text, spec) -> bool:
    """True when a negation/exclusion particle GOVERNS the winning reference and
    the phrase is not a resolvable bound.

    The governing region is the maximal run of unconsumed tokens IMMEDIATELY
    before the span (leftmost consumed token) in which every token is skippable
    -- a trigger, a bound guard, a scope/quantifier word, a connector/article, or
    a copula filler.  The walk stops at the first content word or a sentence
    boundary, so a trigger in another clause or sentence does not reach the date.

    A bound preposition anywhere in the run (``spec.exclusion_bound_guards``)
    marks a resolvable bound ("no later than Friday") -> no veto.  A hard trigger
    (a negation or a prepositional exclusion: not/no/except/unless/than and the
    per-locale equivalents) vetoes whenever it governs.  A coordinating trigger
    (``spec.exclusion_coord``, English "but") vetoes only when the run also
    carries a scope word ("every day but Tuesday" -> exclude Tuesday); standing
    alone it is a clause conjunction ("... but Tuesday is free") or a discourse
    opener ("But Tuesday works") and vetoes nothing.  In "closed every day
    but Tuesday" the Tuesday is the day that counts, so it is no veto.

    Vocabularies are per-locale data; a locale that declares no triggers makes
    the guard a no-op there rather than silently applying English particles.
    """
    triggers = spec.exclusion_triggers
    if not triggers or not consumed:
        return False
    span_start = min(consumed)
    skippable = set(triggers) | set(spec.exclusion_bound_guards) \
        | set(spec.exclusion_scope) | set(spec.exclusion_coord) \
        | set(spec.exclusion_filler)
    for name, forms in spec.connectors.items():
        if name != "freq_closed":
            skippable |= set(forms)
    run = []
    next_start = tokens[span_start].char_start if span_start < len(tokens) else None
    i = span_start - 1
    while i >= 0:
        tok = tokens[i]
        if tok.index in consumed:
            i -= 1
            continue
        if _sentence_boundary_between(text, tok.char_end, next_start):
            break
        w = tok.text.lower()
        if w not in skippable:
            break
        run.append(w)
        next_start = tok.char_start
        i -= 1
    if not run:
        return False
    words = set(run)
    if words & set(spec.exclusion_bound_guards):
        return False
    hard = set(triggers) - set(spec.exclusion_coord)
    if words & hard:
        return not (words & hard <= spec.exclusion_particles
                    and _negates_final_verb(tokens, consumed, text, spec))
    return bool(words & set(spec.exclusion_coord)
                and words & set(spec.exclusion_scope)
                and not _is_closed_before(tokens, i + 1, spec))


def _is_closed_before(tokens, end, spec) -> bool:
    """Whether the words in front of ``end`` end with a word for "closed", in
    the same sentence."""
    if tokens[end].sentence_break_before:
        return False
    before = f" {' '.join(t.text for t in tokens[:end])}"
    return any(before.endswith(f" {form}")
               for form in spec.connectors.get("freq_closed", ()))


def _negates_final_verb(tokens, consumed, text, spec) -> bool:
    """True when one infinitive-shaped lowercase word directly follows the
    reference and ends the clause ("sollte nicht um 18 Uhr einschalten"): the
    trigger then negates that verb, not the reference.  Any other word after
    the reference keeps the veto, so a new clause with no punctuation ("nicht
    am montag wir gehen schwimmen") still excludes the date, and so does a
    contrast later in the sentence ("nicht am Montag kommen, nur am Dienstag").
    """
    if not spec.exclusion_verb_suffixes:
        return False
    rest = text[tokens[max(consumed)].char_end:]
    verb = re.match(r"\s*([^\W\d_]+)", rest)
    if verb is None:
        return False
    after = rest[verb.end():].lstrip()
    if after and (after[0].isalnum() or after[0] in "-'"):
        return False
    end = next((i for i, c in enumerate(rest) if c in _SENTENCE_ENDS), len(rest))
    if set(re.findall(r"[^\W\d_]+", rest[:end].lower())) & spec.exclusion_contrast:
        return False
    word = verb.group(1)
    # "nicht am Montag morgen": a date or time word of the locale is no verb
    if any(word in vocab for vocab in (
            spec.named_days, spec.dayparts, spec.weekdays, spec.months,
            spec.units, spec.seasons, spec.period_parts, spec.clock_landmarks)):
        return False
    return word.islower() and word.endswith(tuple(spec.exclusion_verb_suffixes))


def _impossible_date_veto(tokens, consumed, text, engine, anchor,
                          counted=False, day_winner=False):
    """Whether the winning reading strands an IMPOSSIBLE day-of-month numeral --
    proof the parse is incomplete and must be refused (residue-veto design,
    #244) rather than surfaced as a fabricated broader span with the day dropped.

    Two shapes trigger:
      * an unconsumed numeral immediately followed by an unconsumed "of"
        connector, where either the "of" abuts the winning span or the
        "<number> of ..." fragment does not itself resolve to a valid date
        ("the 32nd of February 2017", "the 29th of February" in a non-leap year);
      * the connector-less "<number> <month>" order (Italian "32 aprile",
        German "32. April", Russian "32 апреля"): a bare numeral > 31 that abuts
        the winning span and does not itself name a valid date.
    A stranded but VALID date (a second mention, "... al 5 de junio de 2020")
    resolves on its own and does not veto.  Shared by _point_result (the
    single-winner path) and extract_candidates so the two public APIs never
    disagree on the top answer.
    A context-local re-entrancy guard (``_veto_active``) bounds the self-similar blow-up: both
    trigger shapes re-parse a stranded fragment through the public
    ``extract_timespan`` ("does this resolve to a real date?"), which re-enters
    this veto; a self-similar input ("5th of june 5th of june ...") would
    otherwise recurse ``2**n`` times.  The inner fragment only needs to know
    whether it RESOLVES, not whether it is itself impossible, so the veto is
    skipped while already inside it (one level is enough).
    """
    if _veto_active.get():
        return False
    token = _veto_active.set(True)
    try:
        return _impossible_date_veto_inner(tokens, consumed, text, engine,
                                           anchor, counted, day_winner)
    finally:
        _veto_active.reset(token)


def _reading_starts(tokens, engine) -> frozenset:
    """The index of the first token of each reading in ``tokens``, the winner
    or not.

    An ordinal that no slot takes ("the 0th weekend of june") leaves
    "weekend" and "june" as two readings, and the winner can be the one that
    the ordinal does not touch.
    """
    from chronologia.extract.timespan import _reason_flag
    spec = engine.spec
    return frozenset(m.span[0] for m in engine.matcher.match(
        tokens, lambda m: _candidate_veto(tokens, m, spec),
        _reason_flag(tokens, spec)))


def _impossible_date_veto_inner(tokens, consumed, text, engine, anchor,
                                counted, day_winner):
    from chronologia.extract.timespan import extract_timespan
    ordinal_things = engine.spec.connectors.get("ordinal_thing", ())
    of_surfaces = set(engine.spec.connectors.get("of", ()))
    places = {w for key in ("in", "at", "on", "during")
              for w in engine.spec.connectors.get(key, ())}
    starts = None
    for i in range(len(tokens) - 1):
        if not (tokens[i].index not in consumed and tokens[i].is_number):
            continue
        j = i + 1
        skipped_unit = False
        # an ordinal-scope construction ("the 0th WEEK of may", "the 13th
        # QUARTER of 2026") names one unit/scope noun between the numeral and
        # the "of" connector; skip a single such word (consumed or not -- it
        # may have been separately swallowed by an unrelated shorter match,
        # e.g. a bare "weekend" reading) so this reaches the connector the
        # same way the plain "<number> of ..." shape below does. An ordinal
        # that never bound at all (0, negative -- the ORD slot requires
        # >=1) never becomes a scoped_ordinal candidate in the first place,
        # so this is the only way such a stranding is ever detected.
        if j < len(tokens) and _ordish_scope_word(tokens[j].text, engine.spec):
            j += 1
            skipped_unit = True
        if not (j < len(tokens) and tokens[j].index not in consumed
                and tokens[j].text in of_surfaces):
            continue
        if j + 1 < len(tokens):
            if tokens[j + 1].index in consumed:
                return True                          # qualifier abuts winner
            if starts is None:
                starts = _reading_starts(tokens, engine)
            if j + 1 in starts:
                return True                          # qualifier abuts a reading
        if skipped_unit:
            # Shape 2 below (a stranded fragment that does not itself resolve
            # to a date) is NOT extended to the unit-skipping case: the
            # fragment scan below stops at the next CONSUMED token anywhere
            # later in the sentence, which -- once a unit word may sit
            # between the numeral and "of" -- can run across unrelated
            # clauses ("the first week of school starts in September") and
            # false-refuse a sentence that has nothing to do with a scoped
            # ordinal. Only the direct-abutment check above applies here.
            continue
        cs = tokens[i].char_start
        ce = None
        surface = text[tokens[i].char_start:tokens[i].char_end].lower()
        listed = surface in ordinal_things
        # beside a named day, a plain number and "of" open a counted group
        plain = (tokens[j].text not in places
                 and not _is_ordinal_surface(tokens[i]))
        dated = not (counted or day_winner and (listed or plain))
        parts = set(engine.spec.months)
        if not (listed or counted):
            parts |= (engine.spec.units.keys() | engine.spec.singular_units.keys()
                      | engine.spec.meridiems.keys() | engine.spec.dayparts.keys())
        for t in tokens[i:]:
            if t.index in consumed or t.char_start is None:
                break
            ce = t.char_end
            if t.index > tokens[j].index:
                dated = dated or t.is_number or t.text in parts
        # A counted offset ("dentro de dos días ... el cuarto de huéspedes")
        # and a counted group (ar "الجمعة بعد 5 من فضلك", please) lose no day,
        # unless a date word or a number follows.  "friday the 12th of
        # septemer" is a date, and in cs "od tří do pěti v knihovně" the "v" is
        # also "in": the number is an hour before a place.  A listed ordinal
        # can be a thing beside a unit: "o primeiro do mês".
        # Another winner loses its date only to a number that could be its day.
        if (dated and cs is not None and ce is not None
                and (day_winner or _could_be_its_day(tokens, consumed, i, j,
                                                     text, engine.spec))):
            frag = text[cs:ce]
            if extract_timespan(frag, engine.spec.lang, anchor) is None:
                return True                          # impossible stranded date
    for i, t in enumerate(tokens):
        if t.index in consumed or not t.is_number or t.value is None \
                or t.value != int(t.value) or t.value <= 31:
            continue
        # a number immediately followed by a unit word ("48 hours", "90
        # seconds") is a duration/count, not an attempted day-of-month --
        # its own trailing unit disambiguates it, so it never reaches the
        # "does this look like an impossible date" fallback below.
        if (i + 1 < len(tokens) and tokens[i + 1].index not in consumed
                and tokens[i + 1].text in (set(engine.spec.units)
                                           | set(engine.spec.singular_units))):
            continue
        # an article that opens the span takes no numeral before it as a day:
        # da "fylder halvfems den 16. september" is an age, then a date
        abuts = ((i > 0 and tokens[i - 1].index in consumed)
                 or (i + 1 < len(tokens) and tokens[i + 1].index in consumed
                     and tokens[i + 1].text
                     not in engine.spec.connectors.get("article", ())))
        if abuts and extract_timespan(t.text, engine.spec.lang, anchor) is None:
            return True                              # impossible day-of-month
    return False


def _could_be_its_day(tokens, consumed, i, j, text, spec) -> bool:
    """Whether the number ``i`` and its "of" ``j`` could be the day of the date
    in ``consumed``: they stand beside the date ("5 of septemer 2005") or are
    written as a day ("the fifth of septemer we meet at 9 am").  Counted things
    are no day ("in 2005 one of the schools closed"), and counted days always
    refuse the date ("one of the long and hot evenings in may")."""
    counted = _counted(tokens, consumed, i, j, spec)
    return counted == "days" or counted != "things" and (
        _stands_beside(tokens, consumed, i, j, spec)
        or _is_written_as_day(tokens, i, j, text, spec))


def _is_written_as_day(tokens, i, j, text, spec) -> bool:
    """Whether the number ``i`` with its "of" ``j`` is a day of the month in its
    form alone: an ordinal, a number before a month or "every" and a unit ("the
    32 of every month"), or a number of at most 31 in digits, before a unit
    ("cinco del mes"), behind a word for the day
    ("dia cinco de") or, from 2 up, behind an article ("el cinco de")."""
    follow = [t.text for t in tokens[j + 1:j + 3]]
    of_unit = any(word in spec.units or word in spec.singular_units
                  for word in follow)
    if (tokens[i].ordinal or any(word in spec.months for word in follow)
            or of_unit and follow[0] in spec.connectors.get("every", ())):
        return True
    if not 1 <= tokens[i].value <= 31:
        return False
    if of_unit or text[tokens[i].char_start].isdigit():
        return True
    before = tokens[i - 1].text if i else ""
    return (before in spec.units or before in spec.singular_units
            or tokens[i].value > 1
            and before in spec.connectors.get("article", ()))


def _stands_beside(tokens, consumed, i, j, spec) -> bool:
    """Whether only small words and date words part the number and the date.
    Two other words may follow the "of": a misspelt month, and a preposition
    that the locale does not list (eo "5 de septemro en 2005")."""
    small = {w for key in ("of", "article", "in", "on", "at", "during",
                           "year_word", "oclock")
             for w in spec.connectors.get(key, ())}

    def past_small_words(k, step):
        while (0 <= k < len(tokens) and tokens[k].index not in consumed
               and (tokens[k].text in small
                    or _is_date_word(tokens[k].text, spec))):
            k += step
        return k

    before = past_small_words(i - 1, -1)
    if before >= 0 and tokens[before].index in consumed:
        return True
    after = past_small_words(j + 1, 1)
    for _ in range(2):
        if after < len(tokens) and tokens[after].index not in consumed:
            after = past_small_words(after + 1, 1)
    return after < len(tokens) and tokens[after].index in consumed


def _counted(tokens, consumed, i, j, spec) -> str:
    """What a plain number and "of the" count: "things" in "one of the schools",
    "days" when the phrase has a plural of the calendar, whether or not the date
    has taken it ("one of the hot summer evenings"), or nothing in nl "de vijfde
    van de volgende maand" and "one of the next few days at 9 am".  A unit that
    the date has taken is a thing: "one of the best years, 2005".  A locale with
    no list of calendar plurals counts nothing, because sv "en av de närmaste
    dagarna" would look like things."""
    of_the = (tokens[j].text in spec.of_the_plurals
              or j + 1 < len(tokens)
              and tokens[j + 1].text in spec.connectors.get("article", ()))
    if (not of_the or not spec.calendar_plurals
            or _is_ordinal_surface(tokens[i])):
        return ""
    things = taken = False
    for t in tokens[j + 1:]:
        if _is_calendar_plural(t.text, spec):
            return "days"
        dated = _is_date_word(t.text, spec)
        if taken or t.index in consumed and not dated:
            break
        taken = t.index in consumed
        if not taken and (t.is_number or dated):
            return ""
        things = things or not dated \
            and t.text not in spec.connectors.get("article", ())
    return "things" if things else ""


def _is_calendar_plural(word, spec) -> bool:
    """Whether ``word`` is a plural such as "mondays" or "evenings"."""
    return (word in spec.calendar_plurals
            or any(word in spec.connectors.get(key, ()) for key in (
                "daypart_plural", "daypart_across_days", "recur_part_of_day")))


def _is_date_word(word, spec) -> bool:
    """Whether ``word`` is a word of the calendar or the clock."""
    return (any(word in words for words in (
                spec.months, spec.weekdays, spec.seasons, spec.units,
                spec.singular_units, spec.meridiems, spec.dayparts))
            or _is_calendar_plural(word, spec))


def _trailing_scope_veto(tokens, consumed, spec):
    """Whether the winning reading strands a trailing ``of? <SCOPE_UNIT>`` scope
    it could not bind -- the "last <plural-unit> of <period>" compound.

    ``os últimos dias do ano`` / ``ostatnie dni roku`` ("the last days of the
    year") is not a supported construction: the plural unit vetoes the
    ``scoped_ordinal`` reading (a scoped ordinal is grammatically singular), so
    only the bare relative-period reading ("the last days" = yesterday) is left,
    stranding "of the year" in the remainder.  Where the genitive/contraction
    doubles as the "of" connector this leaks a yesterday span with a scope tail;
    in English the same phrase is refused because ``scoped_ordinal`` claims the
    whole span and its plural veto sinks the parse.  This veto restores the
    consistent honest refusal: a reading that leaves an unbound trailing scope
    noun (optionally introduced by an "of" connector and/or article) immediately
    after the winning span is an incomplete parse and is refused, matching the
    ten locales where the compound already returns ``None``.
    """
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    # the trailing run must abut the winning span (no consumed gap): the scope
    # was trying to bind to the reading that just won.
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    rest = trailing[i:]
    # exactly one residual scope noun, optionally introduced by a connector
    # ("do ano"/"do mês") or standing on its own genitive ("roku"/"miesiąca").
    return len(rest) == 1 and _is_scope_noun(rest[0].text, spec)


def _stranded_ordinal_scope_veto(tokens, consumed, spec):
    """Whether the winning reading strands a trailing ``of? article? ORD
    SCOPE_UNIT`` tail it could not bind -- "the weekend of the 5th month",
    "the last weekend of the 13th month".

    ``weekend_of_month`` only binds a NAMED month (its ``MONTH`` slot); it has
    no order for an ORDINAL month number ("the 5th month"), so that shape is
    not a supported composition (see ``weekend_of_month``'s grammar comment --
    wiring the ``scoped_ordinal`` ordinal-month machinery into a weekend scope
    would need new grammar, not a small extension).  With no full-span match,
    the bare ``weekend_ref``/``rel_span_weekend`` reading wins on "weekend"
    alone and strands "of the 5th/13th month" -- an anchor-relative weekend
    with the intended scope silently dropped, exactly the leak this veto
    closes by refusing outright rather than surfacing the truncated span.

    Mirrors :func:`_trailing_scope_veto`'s shape but the residual STARTS WITH
    two tokens (an ordinal numeral then a scope noun) instead of being one
    bare scope noun, so it needs its own check rather than a shared one. The
    tail may carry arbitrary text AFTER those two tokens (a year, "next
    year", a trailing clause) -- the shape only needs to be a *prefix* of the
    stranded tail, since any of those trailers still means the ordinal-scope
    composition was intended but unsupported.
    """
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    rest = trailing[i:]
    return (len(rest) >= 2 and rest[0].is_number and (rest[0].value or 0) >= 1
            and _is_scope_noun(rest[1].text, spec))


def _stranded_compound_ordinal_veto(tokens, match, spec) -> bool:
    """Whether a century/millennium ``scoped_ordinal`` reading strands, right
    beside its ``ORD``/``SORD`` slot, a token this match did not consume --
    "abad kedua puluh" (Indonesian "twentieth" = kedua "second" + puluh
    "tens", century read as 2 with "puluh" stranded), "on dokuzuncu yuzyil"
    (Turkish "nineteenth" = on "ten" + dokuzuncu "ninth", century read as 9
    with the leading "on" stranded), "qarn bist o yekom" (Persian
    "twenty-first" = bist "twenty" + o "and" + yekom "first", century read
    as 20 with "o yekom" stranded).

    The per-locale number-word fold (``numfold*.py``) folds a bare digit run
    and, where a pronouncer exists, a SINGLE spelled-ordinal token -- it does
    not compose a multi-word spelled ordinal ("twentieth" = tens-word +
    ones-ordinal).  The matcher's ``ORD``/``SORD`` slot only requires
    ``token.is_number`` (see ``matcher.py``), so it happily binds whichever
    lone digit the fold produced, and the rest of the numeral is left beside
    it rather than inside the remainder where a human would notice the
    reading is wrong -- "the 2nd century" silently answered for "the
    twentieth century" is the one outcome this project refuses, more so
    than an honest "unsupported."

    Detected structurally, the same shape as
    :func:`_stranded_ordinal_scope_veto`/:func:`_stranded_fraction_prefix_veto`:
    a token immediately adjacent to ``ORD`` (on EITHER side -- leading for a
    prefix "ORD SCOPE_UNIT" order, trailing for a postposed "CMUNIT/
    SCOPE_UNIT ORD" order) that this match did not itself consume means a
    fragment of the same written numeral was left dangling next to the
    ordinal slot.  Refuses outright (the honest-None policy) rather than
    teach the fold to compose these compounds -- a separate, larger piece of
    work; a legitimate unrelated trailing clause is not adjacent without a
    connector/marker of its own, so this does not fire on it.
    """
    ord_tok = match.slots.get("ORD") or match.slots.get("SORD")
    scope_tok = match.slots.get("SCOPE_UNIT") or match.slots.get("CMUNIT")
    if ord_tok is None or scope_tok is None:
        return False
    if spec.scope_units.get(scope_tok.text) not in ("century", "millennium"):
        return False
    consumed_idx = set(range(*match.span))
    by_index = {t.index: t for t in tokens}
    for neighbor_idx in (ord_tok.index - 1, ord_tok.index + 1):
        neighbor = by_index.get(neighbor_idx)
        if neighbor is not None and neighbor_idx not in consumed_idx:
            return True
    return False


def _stranded_explicit_anchor_veto(tokens, consumed, text, spec, anchor):
    """Whether the winning reading strands a trailing ``from <date>`` explicit
    anchor it could not bind -- "the next 2 quarters from 500 BC".

    ``rel_span_quarter``/``rel_span``/``rel_period`` are always anchored to
    the CALL anchor (today) -- they carry no "from <explicit date>" order, so
    a trailing "from <date>" naming a DIFFERENT anchor is not a supported
    composition (that would need ``rel_span``'s calendar-aligned counting to
    accept an arbitrary start date, a bigger change than the marker fix that
    lets "from" double as an "after"-synonym for the offset-WITH-reference
    shape -- see ``apply_anchored_offset``). With no full-span match, the
    present-anchored reading wins alone and strands "from <date>" -- a
    silently wrong present-day span with the intended anchor dropped. Refuses
    outright rather than surfacing the truncated span, the same honest-None
    policy as :func:`_trailing_scope_veto`/:func:`_stranded_ordinal_scope_veto`.
    """
    from chronologia.extract.timespan import extract_timespan
    if not consumed:
        return False
    last = max(consumed)
    trailing = [t for t in tokens if t.index > last and t.index not in consumed]
    if not trailing or trailing[0].index != last + 1:
        return False
    of_surfaces = spec.connectors.get("of", frozenset())
    article_surfaces = spec.connectors.get("article", frozenset())
    from_surfaces = spec.connectors.get("from", frozenset())
    i = 0
    while i < len(trailing) and (trailing[i].text in of_surfaces
                                 or trailing[i].text in article_surfaces):
        i += 1
    if i >= len(trailing) or trailing[i].text not in from_surfaces:
        return False
    i += 1
    rest = trailing[i:]
    if not rest:
        return False
    cs, ce = rest[0].char_start, rest[-1].char_end
    if cs is None or ce is None:
        return False
    frag = text[cs:ce]
    return extract_timespan(frag, spec.lang, anchor) is not None


def _stranded_fraction_prefix_veto(tokens, consumed, spec):
    """Whether the winning reading strands a LEADING ``article? NUM
    FRACTION_WORD of?`` prefix it could not bind -- "first half of leap
    february 2028", "third quarter of somewhat march".

    ``half_period``'s MONTH order / ``quarter_of_month`` (see
    ``base_grammar.py``) bind ``of? MONTH`` directly adjacent -- no order
    tolerates a word interposed between "of" and the month name.  #658 closed
    the ADJACENT stranding ("first half of february" winning the bare month
    alone); an interposed word ("first half of LEAP february 2028") reopens
    the exact same leak from a different angle -- neither ``half_period`` nor
    ``quarter_of_month`` matches, so the bare ``calendar_date`` reading wins
    on "february 2028" alone and strands "first half of leap" ahead of it, a
    silently wrong (too-wide) answer.

    Mirrors :func:`_stranded_ordinal_scope_veto`'s prefix-tolerant shape
    (#651) but on the LEADING side of the winning span rather than the
    trailing one: the run of unconsumed tokens immediately BEFORE the winner
    (no consumed gap) only needs to *begin* with ``article? NUM
    FRACTION_WORD of?`` -- any further filler words ("leap") before the
    winning span are tolerated, since they still mean the ordinal-fraction
    composition was intended but unsupported.  Refuses outright rather than
    surfacing the truncated span, don't try to understand "leap" -- refusal
    beats silent-wide.
    """
    if not consumed:
        return False
    first = min(consumed)
    if first == 0:
        return False
    i = first - 1
    while i >= 0 and tokens[i].index not in consumed:
        i -= 1
    lead = [t for t in tokens[i + 1:first]]
    if not lead:
        return False
    article_surfaces = spec.connectors.get("article", frozenset())
    j = 0
    while j < len(lead) and lead[j].text in article_surfaces:
        j += 1
    if j >= len(lead) or not (lead[j].is_number and (lead[j].value or 0) >= 1):
        return False
    j += 1
    fraction_words = (set(spec.connectors.get("half", ()))
                      | set(spec.connectors.get("quarter_word", ())))
    if j >= len(lead) or lead[j].text not in fraction_words:
        return False
    j += 1
    # a trailing "of?" is optional -- some locales' month-fraction surface is
    # connector-less ("erste Hälfte Februar") -- but any presence of it here
    # is consumed as part of the recognised prefix, not counted as filler.
    of_surfaces = spec.connectors.get("of", frozenset())
    if j < len(lead) and lead[j].text in of_surfaces:
        j += 1
    return True


def _new_year_definite_article_veto(tokens, match, spec) -> bool:
    """True when a bare ``new_year_ref`` match is immediately preceded by the
    definite article ("the new year", "in the new year").

    Bare "new year" is New Year's Day; the DEFINITE-article form is the
    ambiguous "coming year" period, NOT the holiday, so it must not resolve to
    Jan 1.  The ``new_year_ref`` order carries no ``article`` slot, so "the" is
    never folded into the match -- this veto drops the reading whose left
    neighbour is the definite article, in BOTH public APIs, keeping them in
    agreement (both return the un-holiday reading -> None here).

    An EXPLICIT year ("the new year 2027") is not ambiguous at all -- there is
    only one Jan 1 named "2027", holiday or period reading agree on the same
    date -- so a bound ``YEARANY`` slot survives the veto same as "the hebrew
    new year 5786" already does (that construction carries no such veto).
    Bare "the new year" (no year number) keeps the ambiguous-period veto.
    """
    if match.construction != "new_year_ref":
        return False
    if "YEARANY" in match.slots:
        return False
    start = match.span[0]
    if start == 0:
        return False
    articles = spec.connectors.get("article", frozenset())
    return tokens[start - 1].text.lower() in articles


def _bare_be_trailing_veto(tokens, match, spec) -> bool:
    """True when a bare-"BE" Buddhist-Era match ("2560 BE") is followed by more
    tokens -- i.e. "be" is really the common English verb, not the abbreviation.

    "be" is an extremely common word and the tokenizer lower-cases surfaces, so
    a plain NUM-adjacency guard (enough for "bc"/"bp") would misread ordinary
    text: "in 2020 be ready" -> Buddhist Era 2020 (1477 CE).  The BE
    abbreviation is a clause-final postfix on the year ("2560 BE"), whereas the
    verb "be" leads into a continuation ("... be ready").  Restricting the bare
    abbreviation to end-of-clause (nothing trailing) keeps "2560 BE" while
    refusing the verb collision -- a clean miss on the rarer "2560 BE was ..."
    is strictly better than a silent-wrong on everyday "... be ...".  The
    spelled "Buddhist Era 2560" surface carries no such restriction.

    An explicit year-word cue leading the match ("the year 2560 BE") already
    disambiguates -- "year" cannot itself lead into the English verb "be", so
    trailing tokens after such a cued match are never the verb collision, and
    the veto must not fire there ("the year 2560 BE or so" stays the era).
    """
    if match.construction != "era_buddhist_be":
        return False
    year_words = spec.connectors.get("year_word", frozenset())
    start, end = match.span
    if any(tok.text in year_words for tok in tokens[start:end]):
        return False
    return end < len(tokens)


def _stray_capitalized_be_veto(tokens, match, spec) -> bool:
    """True for a ``year_ref`` match immediately followed by a capitalized,
    stray "BE" -- the token surface the tokenizer lower-cases into "be" but
    whose ``cap`` flag still marks it as written upper-case in the source.

    When :func:`_bare_be_trailing_veto` declines a bare "NUM BE" reading (no
    year-word cue, more text trailing), the plain ``year_ref`` candidate for
    that same NUM is still in the running and, being un-vetoed, wins the
    overlap contest -- turning "2560 BE or so" into a confidently WRONG plain
    year 2560 (543 years off) with "BE" stranded in the remainder.  An
    ordinary verb "be" ("2020 be ready") is written lower-case and must keep
    binding the plain year as today; only the upper-case abbreviation surface
    is suspicious enough to withhold a confident year and prefer a clean miss.
    """
    if match.construction != "year_ref":
        return False
    end = match.span[1]
    return end < len(tokens) and tokens[end].text == "be" and tokens[end].cap


def _stray_capitalized_am_veto(tokens, match, spec) -> bool:
    """True for a ``year_ref`` match immediately followed by a capitalized,
    stray "AM" -- the Anno Mundi abbreviation the tokenizer lower-cases into
    the same surface as the meridiem marker, but whose ``cap`` flag still
    marks it as written upper-case in the source.

    A ``year_ref`` order lets an explicit "year" word license
    a below-window (< 1000, ``SMALLYEAR``) bare number ("in year 5") so it is
    never silently stranded on the "in a year" relative reading.  That same
    order also now claims the leading "in the year 1" of "in the year 1 AM",
    stranding the capitalized "AM" instead of leaving the whole phrase for the
    (BCE, out-of-range, correctly declining) Anno Mundi era reading.

    Scoped to the ``SMALLYEAR`` slot only: a ``GYEAR`` (>= 1000) match
    stranding a trailing "AM"/"BE"/etc is long-standing, pinned behaviour
    ("in the year 5780 AM" -> plain year 5780, cosmetic remainder) and must
    stay untouched -- only the new below-window reading is suspicious enough
    to withhold. A lower-case "am" is the ordinary meridiem marker and must
    keep composing with a plain year+clock reading as before; only the
    upper-case abbreviation is suspicious enough to withhold the confident
    small-year reading and prefer a clean miss -- the same asymmetry
    :func:`_stray_capitalized_be_veto` already applies to the Buddhist Era
    "BE" collision.
    """
    if match.construction != "year_ref" or "SMALLYEAR" not in match.slots:
        return False
    end = match.span[1]
    return end < len(tokens) and tokens[end].text == "am" and tokens[end].cap


def _stranded_year_veto(tokens, match, spec) -> bool:
    """True for a yearless 29 February whose utterance names a year the
    construction did not bind -- "the 29th of February this year".

    29 February is the one day-and-month that does not occur every year, so
    resolving it without a year walks forward to a year that HAS it.  That
    walk can cross the year the speaker actually said: where a locale's date
    order does not reach a trailing year, "this year" or a trailing "de 2019"
    is left unbound and the answer is 2020 with the real year stranded in the
    remainder -- the silent-wrong shape the ERA guard in
    ``_resolve_calendar_date`` refuses for the same reason.  Declining leaves
    the speaker's own year visible instead of overridden.

    Every other day-and-month occurs in every year, so its roll never skips
    past a named one and its reading is left exactly as it was.

    Only the immediate tail is read: a four-digit year, alone or behind one
    glue word, and a rel-marked year word ("this year", "next year").  A year
    further away belongs to another clause ("29 february, and I moved in
    2019") and is none of this construction's business.
    """
    if match.construction != "calendar_date":
        return False
    day = match.slots.get("DAY")
    month = match.slots.get("MONTH")
    if day is None or month is None or "YEAR" in match.slots:
        return False
    if (spec.months.get(month.text), int(day.value)) != (2, 29):
        return False
    tail = tokens[match.span[1]:match.span[1] + 3]
    for skipped, tok in enumerate(tail[:2]):
        if tok.is_number:
            return (skipped == 0 or not tail[0].is_number) \
                and len(tok.raw.strip(".")) == 4 and tok.raw.strip(".").isdigit()
    if len(tail) >= 2:
        first, second = tail[0].text, tail[1].text
        if (first in spec.rel_markers and spec.units.get(second) == "year") \
                or (spec.units.get(first) == "year"
                    and second in spec.rel_markers):
            return True
    return False


def _stray_year_zero_veto(tokens, match, spec) -> bool:
    """True for a ``relative_offset`` "year" match immediately followed by a
    bare "0" -- e.g. "in year 0".

    ``SMALLYEAR`` (the #663 fix for "in year 5") deliberately refuses a
    raw "0" (``matcher.py``'s ``SMALLYEAR`` branch: ``raw[0] != '0'``) because
    bare "year 0" carries no astronomical-year-0 binding -- it already
    resolves to ``None``. Without this veto, the #663 fix's own carve-out
    reopens the original hole for N=0 only: "in year" alone still
    matches the plain relative-offset grammar ("in a year", +1y from the
    anchor) and "0" is left stranded, unconsumed, in the remainder -- the
    exact silent-wrong #663 was written to close for every OTHER N. Refusing
    the relative reading here keeps "in year 0" declining to ``None``,
    consistent with the pinned bare "year 0" -> ``None``, rather than
    inventing a binding the bare surface doesn't have.
    """
    if match.construction != "relative_offset":
        return False
    unit = match.slots.get("UNIT")
    if unit is None or spec.units.get(unit.text) != "year":
        return False
    end = match.span[1]
    return (end < len(tokens) and tokens[end].is_number
            and tokens[end].raw.rstrip(".") == "0")


def _month_holiday_collision_veto(tokens, match, spec) -> bool:
    """True for a BARE, single-token ``calendar_date`` MONTH match whose
    surface is one of :data:`_MONTH_HOLIDAY_COLLISIONS` for this language
    (Scandinavian "jul").

    "jul" is Danish/Swedish/Norwegian for Christmas; it is only listed as a
    MONTH surface (alongside the real month word "juli") so an in-context
    abbreviated date still resolves as July: "15. jul. 2026" binds a DAY,
    "jul 2026" binds a YEAR, and both keep their longer span regardless of
    this veto (a DAY- or YEAR-bound match is left untouched, and would win
    the overlap contest over the equal- or shorter-length holiday_ref reading
    anyway).  A BARE "jul" -- no day, no year, just the one token -- binds
    neither, so this veto drops the calendar_date candidate and lets the
    equal-length holiday_ref reading for the same token (spec.holidays maps
    "jul" -> "christmas") win the overlap contest instead.  Silently reading
    bare "jul" as the whole month of July, rather than Christmas Day, is the
    defect this veto closes.
    """
    if match.construction != "calendar_date":
        return False
    if match.length != 1:
        return False
    if "DAY" in match.slots or "YEAR" in match.slots:
        return False
    collisions = _MONTH_HOLIDAY_COLLISIONS.get(spec.lang)
    if not collisions:
        return False
    return tokens[match.span[0]].text in collisions


def _festival_month_veto(tokens, match, spec) -> bool:
    """True for a bare month name that is the complement of a festival noun.

    A word of ``marker_festival_noun.voc``, a word of ``marker_of.voc`` and
    the month name ("tameɣra n Yennayer") name the festival after the month.
    The month is not the date of the text.  A month with a day or a year
    keeps its reading.
    """
    if match.construction != "calendar_date" or set(match.slots) != {"MONTH"}:
        return False
    b = match.span[0]
    return (b > 1 and not tokens[b].break_before and not tokens[b - 1].break_before
            and tokens[b - 1].text in spec.connectors.get("of", ())
            and tokens[b - 2].text in spec.connectors.get("festival_noun", ()))


def _relday_daypart_homograph_veto(tokens, match, spec) -> bool:
    """True for a ``daypart_ref`` match whose ``DAYPART`` token is ALSO a
    ``DAY_WORD`` surface (Spanish/Galician "mañana" is both "tomorrow" and
    "morning") when the match is immediately preceded by a directional
    "before"/"after" marker ("antes"/"después").

    "antes de mañana" is unambiguously "before tomorrow", never "before [in]
    the morning" -- Spanish has no such reading of "antes de" + a bare
    daypart.  Without this veto, the matcher's own longest-span rule always
    prefers the 2-token ``daypart_ref`` reading ("de mañana" via the "of
    DAYPART" order, ``marker_of.voc`` binding "de") over the 1-token bare
    ``named_day`` reading of "mañana" alone, so "mañana" is read as "the
    morning" and the whole reference silently becomes a daypart band on
    TODAY -- stranding "antes"/the offset's own magnitude in the remainder.
    Portuguese/pt has no such collision ("amanhã" tomorrow vs
    "manhã" morning are different words), so this veto is a no-op there and
    everywhere the DAYPART surface does not double as a DAY_WORD.
    """
    if match.construction != "daypart_ref":
        return False
    dp_tok = match.slots.get("DAYPART")
    if dp_tok is None or dp_tok.text not in spec.named_days:
        return False
    b = match.span[0]
    if b == 0:
        return False
    dir_markers = (spec.connectors.get("before", frozenset())
                   | spec.connectors.get("after", frozenset())
                   | spec.connectors.get("offset_after", frozenset()))
    return tokens[b - 1].text in dir_markers


def _participle_season_veto(tokens, match, spec) -> bool:
    """True for a match that opens on a season word directly behind a form of
    the auxiliary listed in ``marker_participle_aux.voc``.

    French "été" is the season and the past participle of "être": "il a été
    malade le 15 mai" says nothing about summer.  The participle follows a form
    of "avoir", and the season never does, so the reading is dropped there and
    the date beside it stays.  One adverb from ``marker_participle_adverb.voc``
    can stand between them: "a toujours été".  A language with no such file
    is untouched.
    """
    start = match.span[0]
    if start == 0 or tokens[start].text not in spec.seasons:
        return False
    aux = spec.connectors.get("participle_aux", frozenset())
    if tokens[start - 1].text in aux:
        return True
    return (start > 1 and tokens[start - 2].text in aux
            and tokens[start - 1].text in spec.connectors.get("participle_adverb", ()))


def _every_season_veto(tokens, match, spec) -> bool:
    """True for a bare season directly after a word in ``marker_every.voc``.

    "ogni inverno" and "cada estiu" repeat each year and name no single
    season.  A season with a year or a relative marker keeps its reading.
    """
    if match.construction != "season_ref" or set(match.slots) != {"SEASON"}:
        return False
    b = match.span[0]
    return (b > 0 and tokens[b].text in spec.seasons
            and not tokens[b].break_before
            and tokens[b - 1].text in spec.connectors.get("every", ()))


def _season_modifier_veto(tokens, match, spec) -> bool:
    """True for a bare season that modifies a noun: "concert d'été", and for
    a bare part of the day after a word of ``marker_modifier_of.voc``:
    "une infirmière de nuit".

    The season stands after a word of ``marker_of.voc`` that follows a noun
    with a determiner ("son concert d'été", "il cameriere d'estate").  The
    phrase names a kind of event, not a time, so the season gives no reading
    and cannot outrank the offset or date beside it.  A year or a relative
    marker after the season ("le festival d'été 2018") makes the match more
    than a bare season, and a noun that is a unit of time ("le premier jour
    d'été") or a part of a period from ``marker_period_part.voc`` ("hele
    resten af sommeren") stays a frame.
    """
    b, e = match.span
    if match.construction == "season_ref" and set(match.slots) == {"SEASON"}:
        words, links = spec.seasons, spec.connectors.get("of", ())
    elif match.construction == "daypart_ref" and e - b == 1:
        words, links = spec.dayparts, spec.connectors.get("modifier_of", ())
    else:
        return False
    if (b < 3 or tokens[b].text not in words or tokens[b].break_before
            or tokens[b - 1].text not in links):
        return False
    noun = tokens[b - 2]
    determiners = (spec.connectors.get("article", frozenset())
                   | spec.connectors.get("determiner", frozenset()))
    return (not noun.break_before and tokens[b - 3].text in determiners
            and noun.text not in spec.units
            and noun.text not in spec.connectors.get("period_part", ())
            and noun.text not in spec.dayparts
            and noun.text not in spec.weekdays)


def _planted_season_veto(tokens, match, spec) -> bool:
    """True for a bare season that is the object of a verb in
    ``marker_planting_verb.voc``: the word names a plant, not the season.
    Only a season of ``marker_plant_season.voc`` is a plant, and a word of
    ``marker_season_quantifier.voc`` after it ("a primavera toda", also
    after a comma: "a primavera, toda ela") keeps it a stretch of time.

    Portuguese "primavera" is also the plant Primula.  The verb takes the
    season as its object directly ("reguei a primavera") or through a
    relative clause ("a primavera que ela plantou").  Only words of
    ``marker_planting_filler.voc`` may stand between, so "na primavera
    plantámos tomates" keeps its date.  In the relative clause one noun may
    follow a word of ``marker_planting_possessive.voc`` ("a primavera que
    minha avó plantou"), unless the verb takes its own object: a plural
    noun outside marker_planting_adjunct.voc ("a primavera que minha
    filha plantou rosas foi seca").  The main verb after the clause agrees
    with the singular season, and a third person singular verb does not end
    in -s, so "a primavera que minha avó plantou secou" stays the plant.
    After a word of ``marker_planting_time_cue.voc``
    the clause tells when ("na primavera que ela plantou tomates").  A
    language with no such file is untouched.
    """
    verbs = spec.planting_verbs
    if (not verbs or match.construction != "season_ref"
            or set(match.slots) != {"SEASON"}):
        return False
    s = match.slots["SEASON"].index
    if (tokens[s].raw.lower() not in spec.plant_seasons
            or (s + 1 < len(tokens)
                and tokens[s + 1].raw.lower() in spec.season_quantifiers)):
        return False
    fill = spec.planting_fillers
    i = s - 1
    while i >= 0 and tokens[i].raw.lower() in fill and not tokens[i + 1].break_before:
        i -= 1
    if i >= 0 and not tokens[i + 1].break_before and tokens[i].raw.lower() in verbs:
        return True
    if i >= 0 and not tokens[i + 1].break_before and tokens[i].raw.lower() in spec.planting_time_cues:
        return False
    j = s + 1
    if (j >= len(tokens) or tokens[j].break_before
            or tokens[j].raw.lower() not in spec.planting_relatives):
        return False
    j += 1
    while j < len(tokens) and not tokens[j].break_before and tokens[j].raw.lower() in fill:
        j += 1
    possessives = spec.planting_possessives
    if j < len(tokens) and not tokens[j].break_before and tokens[j].raw.lower() in possessives:
        j += 1
    noun_subject = (j < len(tokens) and tokens[j - 1].raw.lower() in possessives
                    and not tokens[j].break_before and tokens[j].raw.lower() not in verbs)
    j += noun_subject
    if (j >= len(tokens) or tokens[j].break_before
            or tokens[j].raw.lower() not in verbs):
        return False
    if not noun_subject or j + 1 >= len(tokens) or tokens[j + 1].break_before:
        return True
    after = tokens[j + 1].raw.lower()
    return (after in fill or after in spec.planting_adjuncts
            or not after.endswith("s"))


def _verb_season_veto(tokens, match, spec) -> bool:
    """True for a bare season word that is a verb form before its object.

    Portuguese "verão" is also the future of "ver" (they will see): «os
    turistas verão uma cachoeira».  The word is the verb when a word of
    ``marker_verb_season_object.voc`` (an article, a determiner, «que»)
    follows it directly, and no word of ``marker_verb_season_noun_cue.voc``
    («no», «este», «o», «durante») stands directly before it.  So «passámos o
    verão a ler» and «no verão os dias são longos» keep the season.
    """
    if (not spec.verb_seasons or match.construction != "season_ref"
            or set(match.slots) != {"SEASON"}):
        return False
    s = match.slots["SEASON"].index
    if (tokens[s].raw.lower() not in spec.verb_seasons or s + 1 >= len(tokens)
            or tokens[s + 1].break_before
            or tokens[s + 1].raw.lower() not in spec.verb_season_objects):
        return False
    return (s == 0 or tokens[s].break_before
            or tokens[s - 1].raw.lower() not in spec.verb_season_noun_cues)


def _season_argument_veto(tokens, match, spec) -> bool:
    """True for a bare season with no postposition after it, in a locale with
    ``marker_season_postcue.voc``.

    In a language with postpositions a season names a time only with a
    postposition after it ("सर्दियों में", in winter) or a demonstrative or
    relative word before it ("इस सर्दी", this winter).  With neither, the
    season is the subject or the object of its clause: "मुझे सर्दियाँ अधूरी-सी
    लगती हैं" (winters seem incomplete to me).  A focus particle of
    ``marker_season_focus.voc`` may stand before the postposition ("सर्दियों
    ही में").  A season after a word of ``marker_relative.voc`` ("जो
    सर्दियाँ आएँगी"), a season in a clause with a future verb ("सर्दियाँ
    शुरू होंगी" names the next winter) and a text that is only the season
    keep their reading.
    """
    posts = spec.connectors.get("season_postcue")
    if (not posts or match.construction != "season_ref"
            or set(match.slots) != {"SEASON"} or len(tokens) == 1):
        return False
    b, e = match.span
    c = spec.connectors
    focus = c.get("season_focus", ())
    while e < len(tokens) and not tokens[e].break_before and tokens[e].text in focus:
        e += 1
    if e < len(tokens) and not tokens[e].break_before and tokens[e].text in posts:
        return False
    if b > 0 and not tokens[b].break_before and (
            tokens[b - 1].text in spec.rel_markers
            or tokens[b - 1].text in c.get("relative", ())):
        return False
    first, last = b, e
    while first > 0 and not tokens[first].break_before:
        first -= 1
    while last < len(tokens) and not tokens[last].break_before:
        last += 1
    be = c.get("tense_future_be", frozenset())
    suffixes = c.get("tense_future_suffix", ())
    return not any(t.text in be or any(t.text.endswith(x) and len(t.text) > len(x)
                                       for x in suffixes)
                   for t in tokens[first:last])


def _persistive_clause(tokens, match, spec):
    """The clause of "today" followed directly by a word of
    ``marker_today_persistive.voc`` ("आज भी", "आज ई"), or ``None``.

    A part of the day, a clock word of ``marker_at.voc`` or a month in the
    clause, another day word, a weekday or a word of
    ``marker_other_day.voc`` in the text, or a particle at the end of its
    clause gives ``None``: the date stands.
    """
    c = spec.connectors
    particles = c.get("today_persistive")
    if (not particles or match.construction != "named_day"
            or set(match.slots) != {"DAY_WORD"}):
        return None
    i = match.slots["DAY_WORD"].index
    j = i + 1
    if (spec.named_days.get(tokens[i].text) != 0 or j >= len(tokens)
            or tokens[j].break_before or tokens[j].text not in particles
            or j + 1 == len(tokens) or tokens[j + 1].break_before):
        return None
    other = c.get("other_day", frozenset())
    if any(k != i and (t.text in spec.named_days or t.text in spec.weekdays
                       or t.text in other)
           for k, t in enumerate(tokens)):
        return None
    first, last = i, j + 1
    while first > 0 and not tokens[first].break_before:
        first -= 1
    while last < len(tokens) and not tokens[last].break_before:
        last += 1
    clause = tokens[first:last]
    at = c.get("at", frozenset())
    if any(t.text in at or t.text in spec.dayparts or t.text in spec.months
           for t in clause):
        return None
    return clause


def _persistive_today_veto(tokens, match, spec) -> bool:
    """True for a clause of :func:`_persistive_clause` with a habitual verb.

    hi "आज भी" and mwr "आज भी" mean "still, to this day" with a habitual
    verb: "वह आवाज़ आज भी गूंजती है" (the voice still echoes) names no date.
    The cue is a participle ending of ``marker_habitual_participle.voc``
    followed by a word of ``marker_habitual_aux.voc`` ("गूंजती है", "गूंजती
    लागै"), or a word of ``marker_remember.voc`` followed by such a word
    ("याद है").  A participle ending after a genitive of ``marker_of.voc``
    ("उसका पता है") is a noun.  Any other verb keeps today: "आज भी छुट्टी
    है", "आज ई बो आयो".
    """
    clause = _persistive_clause(tokens, match, spec)
    if clause is None:
        return False
    c = spec.connectors
    participles = c.get("habitual_participle", ())
    aux = c.get("habitual_aux", frozenset())
    remember = c.get("remember", frozenset())
    of = c.get("of", ())
    for k in range(len(clause) - 1):
        w = clause[k].text
        if clause[k + 1].text not in aux:
            continue
        if w in remember:
            return True
        prev = clause[k - 1].text if k else ""
        if (any(w.endswith(x) and len(w) > len(x) for x in participles)
                and not any(prev.endswith(g) for g in of)):
            return True
    return False


def _persistive_present(tokens, match, spec) -> bool:
    """True for a clause of :func:`_persistive_clause` that ends in a simple
    present: a verb with an ending of ``marker_present_ending.voc``.

    mwr "गांव आळा आज ई वां री बातां करै" may be "still talk about them" or
    "will talk about them today": the simple present is also a subjunctive
    and a future.  The reading stays and carries the reason.  A last word of
    ``marker_habitual_aux.voc``, ``marker_present_copula.voc``,
    ``marker_postposition.voc`` or ``marker_genitive_pronoun.voc``, or a last
    word after a genitive of ``marker_of.voc`` or
    ``marker_genitive_pronoun.voc``, is no verb: "आज भी बो म्हारै सागै".
    """
    clause = _persistive_clause(tokens, match, spec)
    if clause is None or len(clause) < 2:
        return False
    c = spec.connectors
    w, prev = clause[-1].text, clause[-2].text
    pronouns = c.get("genitive_pronoun", frozenset())
    no_verb = (c.get("habitual_aux", frozenset())
               | c.get("present_copula", frozenset())
               | c.get("postposition", frozenset()) | pronouns)
    return (w not in no_verb and prev not in pronouns
            and prev not in c.get("of", frozenset())
            and any(w.endswith(x) and len(w) > len(x)
                    for x in c.get("present_ending", ())))


def _until_today(tokens, i, spec):
    """The index of the word of ``marker_until.voc`` before the bare "today"
    at ``tokens[i]``, or ``None``.

    pt "até hoje" is a limit ("o prazo é até hoje") or "to this day" (Priberam
    s.v. «ainda»: "Até agora.").  A clock word of ``marker_at.voc``, a part
    of the day or a number after "today" ("até hoje à noite", "até hoje de
    manhã"), or another day word or weekday in the text gives ``None``.
    """
    c = spec.connectors
    if (not spec.persistive_memory_verbs or i == 0
            or spec.named_days.get(tokens[i].text) != 0
            or tokens[i].break_before or tokens[i - 1].text not in c["until"]):
        return None
    if any(k != i and (t.text in spec.named_days or t.text in spec.weekdays)
           for k, t in enumerate(tokens)):
        return None
    after = tokens[i + 1:i + 3]
    if after and not after[0].break_before:
        nxt = after[0]
        if (nxt.text in c.get("at", ()) or nxt.text in spec.dayparts
                or nxt.is_number or (len(after) > 1 and nxt.text in c.get("of", ())
                                     and after[1].text in spec.dayparts)):
            return None
    return i - 1


def _persistive_cue_after(tokens, i, spec) -> bool:
    """True when the clause after "hoje" at ``tokens[i]`` starts, after at
    most one subject word, with a verb of ``clause_persistive_verb.voc``,
    and no later word of the clause is in ``clause_persistive_block.voc``
    or an infinitive: "até hoje concordo que devem pagar" is a limit."""
    end = i + 1
    while end < len(tokens) and not tokens[end].break_before:
        end += 1
    for k in (i + 1, i + 2):
        if k >= end:
            return False
        if tokens[k].text in spec.persistive_verbs:
            return not any(
                t.text in spec.persistive_blockers
                or (t.text.endswith(("ar", "er", "ir", "or"))
                    and t.text not in spec.persistive_verbs)
                for t in tokens[k + 1:end])
    return False


def persistive_until_today(tokens, i, spec) -> bool:
    """True when "até hoje" with "today" at ``tokens[i]`` means "to this day".

    Two shapes are certain: a verb of ``clause_persistive_memory.voc``
    directly before "até" ("lembro até hoje de uma manhã"), and "até hoje"
    at the start of its clause, or after a word of ``marker_and.voc``,
    ``clause_contrast.voc`` or ``clause_subordinator.voc``, followed by the
    cue of :func:`_persistive_cue_after` ("e até hoje eu concordo").  A
    limit has no such cue: "até hoje podem votar", "o prazo é até hoje".
    """
    u = _until_today(tokens, i, spec)
    if u is None:
        return False
    if (u > 0 and not tokens[u].break_before
            and tokens[u - 1].text in spec.persistive_memory_verbs):
        return True
    lead = (spec.connectors.get("and", frozenset()) | spec.contrast_words
            | spec.subordinators)
    opens = u == 0 or tokens[u].break_before or tokens[u - 1].text in lead
    return opens and _persistive_cue_after(tokens, i, spec)


def _persistive_until_today_veto(tokens, match, spec) -> bool:
    """:func:`persistive_until_today` for a bare named-day match."""
    return (match.construction == "named_day"
            and set(match.slots) == {"DAY_WORD"}
            and persistive_until_today(tokens, match.slots["DAY_WORD"].index,
                                       spec))


def _persistive_until_today(tokens, match, spec) -> bool:
    """True for "até hoje" directly after a verb of
    ``marker_persistive_state.voc``: "a tradição continua até hoje" (still
    goes on) and "a promoção continua até hoje" (ends today) both occur."""
    if match.construction != "named_day" or set(match.slots) != {"DAY_WORD"}:
        return False
    u = _until_today(tokens, match.slots["DAY_WORD"].index, spec)
    return (u is not None and u > 0 and not tokens[u].break_before
            and tokens[u - 1].text in spec.connectors.get("persistive_state",
                                                          ()))

def _concessive_season_veto(tokens, match, spec) -> bool:
    """True for a bare season governed by a concessive focus particle.

    "même en plein été" and "even in midsummer" say the season is the
    unlikely case, not a point in time.  The particle (``marker_concessive.voc``)
    must precede the season directly, with only prepositions, articles and the
    intensifiers of ``marker_concessive_lead.voc`` between, and must not follow
    a word of ``marker_concessive_not_after.voc`` ("quand même" is "anyway").
    A clause opener (``marker_concessive_clause.voc``: "ook al", "चाहे") governs
    every season word up to the next punctuation or line break.  A season with
    a year or a relative marker ("even this summer") keeps its reading.
    """
    if match.construction != "season_ref" or set(match.slots) != {"SEASON"}:
        return False
    b = match.span[0]
    if not any(t.text in spec.seasons for t in tokens[b:match.span[1]]):
        return False
    c = spec.connectors
    particles = c.get("concessive", ())
    openers = c.get("concessive_clause", ())
    lead = (c.get("concessive_lead", frozenset()) | c.get("in", frozenset())
            | c.get("during", frozenset()) | c.get("article", frozenset())
            | c.get("of", frozenset()))
    k = b
    while k > 0 and not tokens[k].break_before:
        n = _phrase_len_before(tokens, k, particles)
        if n:
            return not _phrase_len_before(tokens, k - n,
                                          c.get("concessive_not_after", ()))
        if tokens[k - 1].text not in lead:
            break
        k -= 1
    k = b
    while k > 0 and not tokens[k].break_before:
        if _phrase_len_before(tokens, k, openers):
            return True
        if not tokens[k].one_space_before:
            break
        k -= 1
    return False


def _num_preamble_named_day_idiom_veto(tokens, match, spec) -> bool:
    """True for a ``named_day_after``/``named_day_before`` match immediately
    preceded by a NUMBER token ("two days after tomorrow", "3 days before
    yesterday", "deux jours après demain").

    The idiom's own grammar order ("DAYUNIT after/before DAY_WORD", see
    ``base_grammar.BASE_GRAMMAR``) has no ``NUM`` slot -- it is a fixed
    +-1-day idiom ("the day after tomorrow" == tomorrow+1 == anchor+2, a
    lexicalised whole, not "N days after"). Left unvetoed, the idiom's
    longer span still wins the overlap contest against the generic offset
    reading even when a numeral heads the phrase, so the numeral is
    stranded in the remainder and the idiom's fixed +-1 answers instead of
    the numeral-scaled one ("two days after tomorrow" resolved to
    tomorrow+1 instead of tomorrow+2, with "two" stranded).

    Vetoing here makes the matcher fall back to the bare ``named_day`` match
    for the ``DAY_WORD`` alone, leaving "N days after"/"N days before"
    completely unconsumed as a pre-amble -- exactly the shape the generic
    anchored-offset composition pass (``apply_anchored_offset``) already
    knows how to fold onto a resolved date reference ("two weeks after
    easter"). That is the same path Spanish and other locales whose
    "after"/"before" idiom takes an intervening preposition ("despues DE
    mañana") already take -- the idiom's own order never matches there
    (the preposition breaks the required contiguous order), so the numeral
    always composes correctly through the generic pass. This veto makes
    en/fr/de (and any other locale with a bare-contiguous idiom order) take
    the identical route whenever a numeral is present.
    """
    if match.construction not in ("named_day_after", "named_day_before"):
        return False
    b = match.span[0]
    if b == 0:
        return False
    return tokens[b - 1].is_number


def _subday_named_day_idiom_veto(match, spec) -> bool:
    """True for a ``named_day_span_idiom`` match whose unit is sub-day
    ("an hour today").

    The idiom shifts a named day by whole days, so its resolver declines a
    sub-day unit.  Left unvetoed, the idiom still wins the overlap contest
    against the general offset reading, the resolver then drops it, and
    "in an hour today" loses both the offset and the day.  Vetoing it lets
    the matcher read "in an hour" and "today" as two references, which
    :func:`_compose` joins.
    """
    if match.construction != "named_day_span_idiom":
        return False
    return spec.units.get(match.slots["UNIT"].text) in _SUBDAY_OFFSET_UNITS


def _skip_one_idiom_veto(tokens, match, spec) -> bool:
    """True for an "after next" / "before last" idiom whose marker modifies
    the word after it: in "the day after next summer" the idiom would read
    "the day after next" and strand "summer".  Without it, "next summer"
    reads as the reference and "the day after" as the offset."""
    return (match.construction in ("after_next", "before_last")
            and marker_names_a_reference(tokens, match.span[1] - 1, spec))


def _cued_day_veto(tokens, match, spec) -> bool:
    """True for a match that holds a ``named_day_cued_<off>.voc`` surface with
    no cue word directly beside it.

    pl "dzisiejszy", el "σημερινός" and es "hodierno" mean "today's" and,
    more often, "present-day" ("dzisiejsza młodzież").  The day sense needs a
    cue: the next word is a unit, a daypart or a word of
    ``marker_cued_day_cue.voc`` ("dzisiejszy dzień", "dzisiejsze spotkanie"),
    or the word before is a word of ``marker_cued_day_cue_before.voc`` or a
    unit, for a locale that ships that file ("la sesión hodierna").
    """
    words = spec.connectors.get("cued_day")
    if not words:
        return False
    after = spec.connectors.get("cued_day_cue", frozenset())
    before = spec.connectors.get("cued_day_cue_before", frozenset())
    b, e = match.span
    for i in range(b, e):
        if tokens[i].text not in words:
            continue
        if i + 1 < len(tokens):
            nxt = tokens[i + 1].text
            if (nxt in after or nxt in spec.units or nxt in spec.singular_units
                    or nxt in spec.dayparts):
                continue
        if before and i > 0:
            prev = tokens[i - 1].text
            if prev in before or prev in spec.units or prev in spec.singular_units:
                continue
        return True
    return False


def _ranked_month_veto(tokens, match, spec) -> bool:
    """True for a month name of ``marker_homograph_month.voc`` between a rank or
    a count and another word: ro "al 2-lea mai mare oraș" (the second largest
    city), "cele 3 mai mari orașe" (the three largest cities).

    A rank is an ordinal behind a word of ``marker_homograph_month_rank.voc``,
    or itself such a word ("prima mai bună").  A count is a number behind a word
    of ``marker_homograph_month_count.voc``.  Before a number or at the end of
    the clause the name stays the month.
    """
    for k in range(max(match.span[0], 1), min(match.span[1], len(tokens) - 1)):
        number, name, behind = tokens[k - 1:k + 2]
        if (name.text not in spec.homograph_months or not number.is_number
                or behind.is_number or behind.break_before):
            continue
        apart = k < 2 or number.break_before or tokens[k - 2].trailing_symbol
        front = "" if apart else tokens[k - 2].text
        if front in spec.homograph_month_counts or number.ordinal and (
                front in spec.homograph_month_ranks
                or number.spelled in spec.homograph_month_ranks):
            return True
    return False


def _month_homograph_veto(tokens, match, spec) -> bool:
    """True for a month name of ``marker_homograph_month.voc`` that is the other
    word: ro "nu mai avem" (no more), da "Maj" the name, uk "лютий мороз"
    (fierce).

    A cue makes it the month: the cues of :func:`_homograph_veto`, and beside
    those a relative marker or a word of ``marker_homograph_month_cue.voc`` in
    front (da "næste maj", "senest maj"), the word for "month" on either side
    (uk "місяць лютий", da "maj måned"), a month next to it or behind one "and",
    "or", "to" or "until" ("maj eller juni"), and a colon in front of a month
    that ends its clause ("frist: maj").  Right behind a word of
    ``marker_homograph_month_no_cue.voc`` it is the other word: ro "cel mai bun"
    (the best).  A cue word makes no month of a name: da "det handler omkring
    Maj" (it is about Maj).

    A short form of ``marker_homograph_month_short.voc`` is the month only next
    to another month ("oct - noi") or as the whole input: ro "la noi" is "at our
    place", hr "za svi" "for everyone".  Its date ("15 noi") is a longer match.
    A short form is no cue for the name beside it: ro "noi mai avem" (we still
    have), unless a mark stands between them: "mai - noi".
    """
    b, e = match.span
    short = tokens[b].text in spec.homograph_month_shorts
    if e - b != 1 or not (short or tokens[b].text in spec.homograph_months):
        return False
    words = [t.text for t in tokens]
    # bg "24-ти май": the number of the day with its written ending
    if (b > 1 and words[b - 1] in spec.homograph_month_day_endings
            and tokens[b - 2].is_number and tokens[b - 2].trailing_hyphen):
        return False
    months = spec.months.keys() - spec.homograph_month_shorts
    if short:
        months -= spec.homograph_months
    for side, step, gap in ((words[e:], 1, e), (words[:b][::-1], -1, b)):
        marked = 0 < gap < len(tokens) and not tokens[gap].one_space_before
        if _behind_joined_month(side, spec, step, spec.months if marked else months):
            return False
    if short:
        return len(tokens) > 1
    if b and words[b - 1] in spec.homograph_month_no_cues:
        return True
    if (b and (words[b - 1] in spec.rel_markers
               or words[b - 1] in spec.homograph_month_cues
               and not tokens[b].break_before
               and (tokens[b - 1].cap or not tokens[b].cap))
            or tokens[b].colon_before and (
                e == len(tokens) or tokens[e].break_before)
            or any(spec.units.get(w) == "month"
                   for w in words[max(0, b - 1):b] + words[e:e + 1])):
        return False
    return _homograph_veto(tokens, match, spec)


def _homograph_veto(tokens, match, spec) -> bool:
    """True for a match made only of surfaces in ``marker_homograph.voc`` or
    ``marker_homograph_month.voc`` with no time cue beside it.

    Some date words are homographs of a more frequent word: pt "verão" is
    also "they will see", sv "vår" is also "our".  Alone, such a word takes
    its frequent sense.  A cue keeps the date sense: a connector right before
    it (a preposition, a demonstrative, an article, not "and"), a relative marker right
    after it ("vara trecută"), a word from ``marker_homograph_cue.voc`` on
    either side (Kabyle "deg tafsut", "lḥedd-agi"), a daypart right after it
    ("lḥedd ṣṣbeḥ"), a day word, weekday, month or word of
    ``marker_landmark_cue.voc`` right before a clock landmark (da "i morgen
    middag", "ved middag"), or a number on either side.  A cue that the match
    consumes ("no verão", "verão de 2027") makes a longer match, which this
    veto leaves alone.  A word that is the whole input keeps the date sense.
    """
    words = (spec.connectors.get("homograph", frozenset())
             | spec.homograph_months)
    if not words:
        return False
    b, e = match.span
    if e - b == len(tokens) or any(t.text not in words for t in tokens[b:e]):
        return False
    if b > 0:
        prev = tokens[b - 1]
        if prev.is_number or any(prev.text in v for k, v in spec.connectors.items()
                                 if k not in ("and", "homograph", "landmark_cue",
                                              "day_count_only")
                                 and not k.startswith("cued_day")):
            return False
        if all(t.text in spec.clock_landmarks for t in tokens[b:e]):
            if (prev.text in spec.named_days or prev.text in spec.weekdays
                    or prev.text in spec.months):
                return False
            # a daypart before the cue names another part of the day ("i
            # aften ved middag" is the evening)
            if (prev.text in spec.connectors.get("landmark_cue", ())
                    and not (b > 1 and tokens[b - 2].text in spec.dayparts)):
                return False
    if e < len(tokens):
        nxt = tokens[e]
        if (nxt.is_number or nxt.text in spec.rel_markers
                or nxt.text in spec.dayparts
                or nxt.text in spec.connectors.get("homograph_cue", ())):
            return False
    return True


def _indefinite_frame_veto(tokens, match, spec) -> bool:
    """True for a reading inside a frame that an indefinite article opens.

    "Numa manhã de inverno", "una mattina d'inverno" and "op een koude
    ochtend in de herfst" set a scene and name no date.  The frame is an
    article from ``marker_frame_indef.voc`` (or the spelled numeral 1 that
    the tokenizer folds it into), at most one adjective, and a word from
    ``marker_frame_noun.voc``.  The veto drops the
    daypart itself, the article read as a clock hour ("uma manhã" as 1 am),
    the article read as an ordinal ("um dia útil" as day 1), and a bare
    season or month glued to the frame by "of" or "in".  A number or a
    relative marker in the reading keeps it, and so does a relative day or a
    weekday between the article and the noun ("j'en ai un demain matin").  A
    glue and a demonstrative from ``marker_frame_demonstrative.voc`` may stand
    between the noun and the month, with one adjective after it.  A language
    with no such file is untouched.
    """
    articles = spec.connectors.get("frame_indef")
    if not articles:
        return False
    heads = spec.connectors.get("frame_noun", frozenset())
    glue = spec.connectors.get("of", frozenset()) | spec.connectors.get("in", frozenset())
    demonstratives = spec.connectors.get("frame_demonstrative", frozenset())
    b, e = match.span
    c = match.construction

    def article(t):
        # a word lent to a range endpoint has no place in the text
        spelled = (None not in (t.char_start, t.char_end)
                   and t.char_end - t.char_start != len(t.raw))
        return t.raw.lower() in articles or (t.value == 1 and spelled)

    def frame_head(i):
        if not (0 <= i < len(tokens)) or tokens[i].text not in heads:
            return False
        for j in (i - 1, i - 2):
            if j < 0:
                return False
            if article(tokens[j]):
                return True
            if (tokens[j].is_number or tokens[j].text in glue
                    or tokens[j].text in spec.named_days
                    or tokens[j].text in spec.weekdays
                    or tokens[j].text in spec.rel_markers):
                return False
        return False

    if c == "daypart_ref" and e - b == 1:
        return frame_head(b)
    # a head that is also a day word ("una mañana"): only the article
    # directly before it, since "una cita mañana" is tomorrow
    if c == "named_day" and e - b == 1:
        return (b > 0 and tokens[b].text in heads and article(tokens[b - 1])
                and not tokens[b].break_before)
    if c in ("clock_time", "scoped_ordinal") and e - b == 2:
        return article(tokens[b]) and frame_head(b + 1)
    if c in ("season_ref", "calendar_date"):
        if c == "calendar_date" and set(match.slots) != {"MONTH"}:
            return False
        if any(t.is_number or t.text in spec.rel_markers for t in tokens[b:e]):
            return False
        # back over the glue and its article ("in de", "de", "d"), then over
        # at most one adjective after the head ("manhã fria de inverno")
        skip = glue | spec.connectors.get("article", frozenset())
        i, glued = b, False
        while i < e and tokens[i].text in skip:
            glued, i = glued or tokens[i].text in glue, i + 1
        i = b - 1
        while i >= 0 and b - i <= 2 and tokens[i].text in skip:
            glued, i = glued or tokens[i].text in glue, i - 1
        # a partitive frame ("una noche de esas largas de diciembre"): the
        # glue and a demonstrative, then at most one adjective, before the head
        k = i
        for step in (0, 1):
            if (k - step - 1 >= 0 and tokens[k - step].text in demonstratives
                    and tokens[k - step - 1].text in glue):
                i = k - step - 2
                break
        return glued and (frame_head(i) or frame_head(i - 1))
    return False


def _name_cue_veto(tokens, match, spec) -> bool:
    """True for a one-word weekday or month reading written with a capital
    right after a proper-noun cue: a title from ``marker_name_title.voc``
    ("don Domingo") or a possessive from ``marker_name_possessive.voc`` and a
    noun from ``marker_name_relation.voc`` ("mi primo Julio").  A text in
    capitals has no such cue.  The cue and the name are one space apart.
    A clock or a date after the name keeps the date: "el tío Lunes a las 9".
    """
    titles = spec.connectors.get("name_title")
    b, e = match.span
    if not titles or e - b != 1 or b == 0:
        return False
    t = tokens[b]
    if (not t.cap or (t.text not in spec.weekdays and t.text not in spec.months)
            or all(w.cap for w in tokens if w.raw.isalpha())):
        return False
    if not tokens[b].one_space_before or _clock_or_date_follows(tokens, e, spec):
        return False
    prev = tokens[b - 1].text
    return prev in titles or (
        b >= 2 and prev in spec.connectors.get("name_relation", ())
        and tokens[b - 2].text in spec.connectors.get("name_possessive", ())
        and tokens[b - 1].one_space_before)


def _capital_name_veto(tokens, match, spec) -> bool:
    """True for a one-word month reading written with a capital
    inside a sentence, in a language that writes these words in lower case
    (one with ``marker_name_date_head.voc``): "Parce, Julio me dijo", "la
    surface de Mars".  A connector other than "of" before the word keeps the
    date ("en Julio", "depuis Mars").  So does "of" after a connector or a
    word of the file ("antes de Julio", "au mois de Mars").  A text in
    capitals has no such cue.
    """
    heads = spec.connectors.get("name_date_head")
    b, e = match.span
    if not heads or e - b != 1 or b == 0:
        return False
    t = tokens[b]
    if (not t.cap or t.sentence_break_before
            or t.text not in spec.months
            or all(w.cap for w in tokens if w.raw.isalpha())
            or _clock_or_date_follows(tokens, e, spec)):
        return False

    def date_word(w):
        return (w.is_number or w.text in spec.rel_markers or w.text in heads
                or any(w.text in words for kind, words in spec.connectors.items()
                       if kind != "of" and not kind.startswith("name_")))

    prev = tokens[b - 1]
    if prev.text in spec.connectors.get("of", ()):
        return b < 2 or not date_word(tokens[b - 2])
    return not date_word(prev)


def _noun_homograph_veto(tokens, match, spec) -> bool:
    """True for a one-word reading of a word in ``marker_noun_homograph.voc``
    right after a word in ``marker_noun_determiner.voc``.

    Portuguese "mar" is the abbreviation of "março" and the noun "sea".  A
    month takes no article, so "o mar", "do mar" and "ao mar" are the sea.
    Dutch "morgen" is "tomorrow" and the noun "morning": "mijn morgen".
    A word in ``marker_noun_homograph_capital.voc`` is the noun only with a
    capital and one ASCII space after the determiner: German "einen Morgen
    Wiese", but the adverb "ich brauche einen morgen" and the sentence start
    "ich hole meinen. Morgen um 10".  A folded article counts by its word: "einen Morgen" is a
    determiner, the numeral "um eins morgen" is not.
    """
    words = spec.connectors.get("noun_homograph")
    b, e = match.span
    if not words or b == 0 or tokens[b].text not in words:
        return False
    if any(t.text not in spec.connectors.get("of", ()) for t in tokens[b + 1:e]):
        return False        # es "un mar de dudas" is one word and its "de"
    if tokens[b].text in spec.connectors.get("noun_homograph_capital", ()) and (
            not tokens[b].cap or not tokens[b].one_space_before
            or all(w.cap for w in tokens if w.raw.isalpha())):
        return False
    determiners = spec.connectors.get("noun_determiner", frozenset())
    prev = tokens[b - 1]
    return ((prev.text in determiners or prev.spelled in determiners)
            and not _is_month_of_range(tokens, b, e, spec))


def _is_month_not_place(tokens, b, spec) -> bool:
    return (tokens[b].text in spec.months and tokens[b].text
            not in spec.connectors.get("noun_homograph_place", ()))


def _strip_phrase(words, spec, step, *kinds):
    """``words`` without a connector of ``kinds`` at its start, for each that
    is there, with and without an article in front of it.  ``step`` is -1 for
    words that run from right to left."""
    articles = spec.connectors.get("article", frozenset())
    bare = words[1:] if words and words[0] in articles else words
    return [side[len(p):] for side in (words, bare) for kind in kinds
            for p in _phrases(spec.connectors.get(kind, ()))
            if side[:len(p)] == p[::step]]


def _behind_joined_month(words, spec, step, months):
    """The words behind one of ``months`` at the start of ``words``, or behind
    one "and", "or", "to" or "until": it "al nov", "e il nov"."""
    articles = spec.connectors.get("article", frozenset())
    sides = [words] + _strip_phrase(words, spec, step, "and", "to", "until")
    if words and words[0] in spec.month_or:
        sides.append(words[1:])
    sides += [side[1:] for side in sides if side and side[0] in articles]
    return [side[1:] for side in sides if side and side[0] in months]


def _is_month_of_range(tokens, b, e, spec) -> bool:
    """Whether ``[b, e)`` is a month that opens or ends a range or a bound,
    articles aside: it "tra il set e il nov", "entro il set", "dal set fino al
    nov".  A place is none: es "vamos al mar hasta junio" goes to the sea."""
    words = [t.text for t in tokens]
    before = words[:b][::-1]
    return _is_month_not_place(tokens, b, spec) and bool(
        _behind_joined_month(words[e:], spec, 1, spec.months)
        or _behind_joined_month(before, spec, -1, spec.months)
        or _strip_phrase(before, spec, -1, "until", "since", "by"))


def _is_place_in_month_range(tokens, b, e, spec) -> bool:
    """Whether a place name ``[b, e)`` is a month for once: with a word that
    opens a range before it and a second month at the other end, ca "del mar al
    jun", it "dal gen al mar"."""
    words = [t.text for t in tokens]
    before = words[:b][::-1]
    if _behind_joined_month(words[e:], spec, 1, spec.months):
        return bool(_strip_phrase(before, spec, -1, "from", "between"))
    return any(_strip_phrase(rest, spec, -1, "from", "between")
               for rest in _behind_joined_month(before, spec, -1, spec.months))


def _month_noun_veto(tokens, match, spec) -> bool:
    """:func:`_ranked_month_veto`, :func:`_month_homograph_veto`, and
    :func:`_noun_homograph_veto` for a month name."""
    b, e = match.span
    return _ranked_month_veto(tokens, match, spec) or _month_homograph_veto(
            tokens, match, spec) or (
        tokens[b].text in spec.months
        and _noun_homograph_veto(tokens, match, spec)
        and (_is_month_not_place(tokens, b, spec)
             or not _is_place_in_month_range(tokens, b, e, spec)))


def _article_month_veto(tokens, match, spec) -> bool:
    """True for a date that starts at a spelled word of
    ``marker_article_not_day.voc`` before a month name, or that is that month
    name alone.

    The tokenizer folds the article "en" into the number 1, so Danish "en
    august skikkelse" reads as 1 August, or as August after the article.  The
    language writes a day as an ordinal ("den 1. august", "den første
    august"), so the spelled article is no day, and the month after it is the
    adjective.  A digit 1 has no spelled form and keeps its reading.
    """
    words = spec.connectors.get("article_not_day")
    b = match.span[0]
    if not words:
        return False
    if tokens[b].spelled in words and b + 1 < len(tokens) and tokens[b + 1].text in spec.months:
        return True
    return (b > 0 and match.span[1] - b == 1 and tokens[b - 1].spelled in words
            and tokens[b].text in spec.months)


def _land_measure_veto(tokens, match, spec) -> bool:
    """True for a one-word reading that names a land measure.

    Dutch "morgen" is also a land measure.  It is the measure when a
    determiner or "in" stands directly before it and a word of
    ``marker_land_noun.voc`` follows it, directly or after a word of
    ``marker_and.voc``: "een morgen weiland", "in morgen en roeden".  A number
    is no cue ("om 3 morgen land ik"), but the tokenizer folds a spelled
    "een" to 1, so a spelled 1 is the article.  Punctuation breaks the phrase.
    """
    land = spec.connectors.get("land_noun")
    words = spec.connectors.get("noun_homograph")
    b, e = match.span
    if not land or e - b != 1 or b == 0 or tokens[b].text not in words:
        return False
    cues = (spec.connectors.get("indef", frozenset())
            | spec.connectors.get("noun_determiner", frozenset())
            | spec.connectors.get("land_determiner", frozenset())
            | spec.connectors.get("in", frozenset())
            | spec.connectors.get("ordlast", frozenset()))
    rest = tokens[e:e + 2]
    prev = tokens[b - 1]
    spelled_one = (prev.value == 1 and prev.char_start is not None
                   and prev.char_end - prev.char_start > 1)
    if (not tokens[b].one_space_before or not (spelled_one or prev.text in cues)
            or not rest or not rest[0].one_space_before):
        return False
    if rest[0].text in land:
        return True
    return (len(rest) == 2 and rest[0].text in spec.connectors.get("and", ())
            and rest[1].one_space_before and rest[1].text in land)


def _refused_reason_veto(tokens, match, spec) -> bool:
    """True for a reading with a refused reason, and for any reading that
    takes part of the day, month or year run of a refused place name
    ("avenida 25 de abril de 1974"), so that no part of the name is read."""
    refused = _refused.get()
    if not refused:
        return False
    span = set(range(*match.span))
    if match.reasons & refused:
        _mark(tokens, span, match.reasons & refused, True)
        return True
    if Reason.LOCATION_NAME not in refused:
        return False
    of = spec.connectors.get("of", ())
    first = match.span[0]
    if not is_date_part(tokens[first], spec):
        return False
    while first > 0 and not tokens[first].break_before:
        if is_date_part(tokens[first - 1], spec):
            first -= 1
        elif (first > 1 and tokens[first - 1].text in of
                and is_date_part(tokens[first - 2], spec)):
            first -= 2
        else:
            break
    if follows_place_noun(tokens, first, spec):
        _mark(tokens, span, {Reason.LOCATION_NAME}, True)
        return True
    return False


def _interjection_weekday_veto(tokens, match, spec) -> bool:
    """True for a bare weekday of ``marker_interjection.voc`` that opens an
    exclamation and is followed, after a comma, by a pronoun sequence: a word
    of ``marker_interjection_follow.voc`` and then a word of
    ``marker_interjection_dative.voc``.  es "¡Miércoles, se me regó el
    tinto!" is the minced oath, not Wednesday: "se me" is the accidental
    "se" of a mishap.

    Any other clause after the comma ("¡Miércoles, se juega el partido!"),
    a sentence break ("¡Miércoles! Hay reunión") or a lead word keeps the
    date.
    """
    b, e = match.span
    if (e - b != 1 or e + 1 >= len(tokens)
            or tokens[b].text not in spec.interjections
            or not tokens[b].exclaim_before):
        return False
    nxt = tokens[e]
    return (nxt.break_before and not nxt.sentence_break_before
            and nxt.text in spec.interjection_follow
            and not tokens[e + 1].break_before
            and tokens[e + 1].text in spec.interjection_dative)


def _greeting_veto(tokens, match, spec) -> bool:
    """True for a reading that takes a word of a greeting or a farewell of
    ``marker_greeting.voc``: "good night, tomorrow at 9" names no night.

    The phrase greets at the start of the text or after a break, and at the
    end of a clause directly behind a reading ("tomorrow at 9 good night").
    Everywhere else it names the part of the day ("a good night at 9").
    """
    b, e = match.span
    words = [t.text for t in tokens]
    for phrase in spec.connectors.get("greeting", ()):
        size = phrase.count(" ") + 1
        for i in range(max(0, b - size + 1), e):
            # one token can hold two words (fr "après midi")
            stop = next((j for j in range(i + 1, i + size + 1)
                         if " ".join(words[i:j]) == phrase), 0)
            if stop > b and (i == 0 or tokens[i].break_before
                             or (stop == len(tokens) or tokens[stop].break_before)
                             and _reading_ends(tokens[:i], spec)):
                return True
    return False


def _reading_ends(tokens, spec) -> bool:
    """Whether a reading ends with the last of ``tokens``."""
    from chronologia.extract.timespan import _timespan_engine
    return any(m.span[1] == len(tokens)
               for m in _timespan_engine(spec.lang).matcher.match(tokens))


def _era_mark_before_unit_veto(tokens, match, spec) -> bool:
    """True when the number after a BC mark counts another unit than the year:
    "MÖ 3. yüzyılda", "eramızdan əvvəl 18-ci əsrdə", "İsa'dan önce 3 gün".

    The case forms of the century and millennium nouns are in
    ``marker_century_case.voc``.  A month word is no sign of a count, because
    it has other senses: eu "hil" is "died", tr "ay" is "moon".
    """
    e = match.span[1]
    if match.construction != "era_bc" or not tokens[e - 1].is_number:
        return False
    if e + 1 < len(tokens) and tokens[e - 1].trailing_hyphen:
        e += 1                  # the ordinal suffix of "18-ci"
    if e >= len(tokens):
        return False
    noun = tokens[e]
    return (noun.text in spec.connectors.get("century_case", ())
            or spec.scope_units.get(noun.text) in ("century", "millennium")
            or (not noun.break_before
                and spec.units.get(noun.text, "year")
                not in ("year", "month")))


def part_of_day_clock(tokens, match, spec) -> bool:
    """A clock after "на", "к" or "около": "на 6 вечера", or with a half that
    the fold put in the form of the word list: "на половину седьмого"."""
    leads = frozenset().union(*(spec.connectors.get(k, ())
                                for k in ("na", "by", "hour_approx")))
    return (bool(spec.counted_meridiems)
            and match.construction == "clock_time"
            and (tokens[match.span[0]].text in leads
                 or any(t.text in spec.clock_fractions and t.text != t.raw
                        for t in tokens[match.span[0]:match.span[0] + 2])))


def _words(spec, *keys) -> frozenset:
    return frozenset().union(*(spec.connectors.get(k, ()) for k in keys))


#: Connectors that make "3 дня" behind them 15:00: "в", "к", "с", "между" and
#: "после".  ru "от" is in "from" only, and "от 3 дня рождения" is no clock.
_CLOCK_LEADS = ("at", "by", "since", "between", "after")


def _is_part_of_day_count(tokens, b, spec) -> bool:
    """Whether "3 дня" at ``b`` has the form of a count, three days: a word for
    a day and the words of ``clause_counted_meridiem.voc``, after 1 to 4."""
    return (b + 1 < len(tokens) and tokens[b].is_number
            and tokens[b].value in (1, 2, 3, 4)
            and (tokens[b + 1].text in spec.counted_meridiems
                 or spec.units.get(tokens[b + 1].text) == "day"))


def _opens_clock(tokens, i, spec) -> bool:
    """Whether a clock that cannot be a count starts at ``tokens[i]``: "18:00",
    "9 утра", "18 часов", "в 3 дня", "с 10" before "до"."""
    led = tokens[i].text in _words(spec, *_CLOCK_LEADS)
    i += led
    if i == len(tokens):
        return False
    hour, part = tokens[i], tokens[i + 1].text if i + 1 < len(tokens) else None
    if not hour.is_number:
        return (":" in hour.text or hour.text in spec.clock_landmarks
                or led and hour.text in spec.meridiems)
    return (part in spec.connectors.get("oclock", ())
            or part is None and led
            or part in spec.meridiems
            and (led or not _is_part_of_day_count(tokens, i, spec)))


def counts_days(tokens, b, spec, left, right) -> bool:
    """Whether "3 дня" at ``b``, an end of a range, is three days and not 15:00.
    It is a clock only behind "в", "к", "с" or "после", before a weekday ("3
    ночи субботы"), or when the other end, in the tokens ``left`` or ``right``
    of it, is a clock.  In "осталось 3 дня до 18:00" the clock behind it does
    not decide."""
    alone = not b or tokens[b - 1].text in _words(spec, "from", "between")
    return (_is_part_of_day_count(tokens, b, spec)
            and not (b + 2 < len(tokens)
                     and tokens[b + 2].text in spec.weekdays)
            and not (b and tokens[b - 1].text in _words(spec, *_CLOCK_LEADS))
            and not any(_opens_clock(left, i, spec) for i in range(len(left)))
            and not (alone and right and _opens_clock(right, 0, spec)))


def ends_clock_range(tokens, b, spec) -> bool:
    """Whether "6 вечера" at ``b`` starts or ends a range, so that it needs no
    "в"."""
    before = tokens[b - 1].text if b else ""
    ends = _words(spec, "to", "until")
    opens = b + 2 < len(tokens) and tokens[b + 2].text in ends
    right = tokens[b + 3:] if opens else ()
    if before in _words(spec, "from", "between"):
        return not counts_days(tokens, b, spec, (), right)
    if before in ends or (before in _words(spec, "and") and any(
            t.text in _words(spec, "between") for t in tokens[:b])):
        # "по 2 дня" is two days each
        left = tokens[:b - 1] if before in _words(spec, "until", "and") else ()
        return not counts_days(tokens, b, spec, left, ())
    return opens and not counts_days(tokens, b, spec, (), right)


def _bare_part_of_day_veto(tokens, match, spec, ends_range) -> bool:
    """ru "6 вечера" with no "в" is a clock only where a range starts or ends.
    "С 10 до 12 дня" starts at 10:00, so "10 дня" is no clock."""
    if (not spec.counted_meridiems or match.construction != "clock_time"
            or "MERIDIEM" not in match.slots):
        return False
    b = match.span[0]
    hour, part = tokens[b], tokens[b + 1]
    if not hour.is_number or part.text not in spec.meridiems:
        return False
    return (not ends_range
            or ranks_day(hour, spec)
            or spec.units.get(part.text) == "day" and 7 <= hour.value <= 11)


def _length_behind_clock_veto(tokens, match, spec) -> bool:
    """nl "om 9 uur voor een uur": behind a clock with "at" and a word that also
    means "for", an hour is the length of the event and no second clock."""
    if match.construction != "clock_time":
        return False
    i = match.span[0] - 1
    if i < 3 or tokens[i].text not in spec.connectors.get("recur_for", ()) \
            or not any(t.text in spec.units for t in tokens[i:match.span[1]]):
        return False
    hour, number = tokens[i - 1], tokens[i - 2]
    at = i - 3
    while at > 0 and tokens[at].text in spec.connectors.get("article", ()):
        at -= 1
    return (hour.text in spec.connectors.get("oclock", ()) and number.is_number
            and tokens[at].text in spec.connectors.get("at", ()))


def _opens_minutes_to(tokens, count, spec) -> bool:
    """Whether "ten minutes to six", with its number at ``count``, is a clock time.

    It is one at the start of a clause, behind a day, and behind a word of
    ``marker_minutes_to_after.voc``. "delayed 30 minutes to 8 pm" is a length.
    """
    if not count or tokens[count].break_before:
        return True
    before = tokens[count - 1].text
    return (before in spec.weekdays or before in spec.named_days
            or any([t.text for t in tokens[:count]][-len(lead.split()):] == lead.split()
                   for lead in spec.minutes_to_after))


def _minute_noun_veto(tokens, match, spec) -> bool:
    """nl "tien minuten voor vier personen" and "tien minuten voor 5 juni": minutes with
    their noun (``marker_minute.voc``) before a number are a length, and no clock.

    They are a clock behind "om", before a half hour, and where the hour ends the clause
    or only a part of the day or a day follows it: "tien minuten voor vier op vrijdag".
    A half hour is less than 30 minutes away.
    """
    slots = match.slots
    count, direction = slots.get("MINUTE"), slots.get("CLOCKDIR")
    if (match.construction != "clock_time"
            or count is None or direction is None
            or count.index + 2 != direction.index
            or tokens[count.index + 1].text not in spec.connectors.get("minute", ())):
        return False
    if (spec.minutes_to_after
            and spec.clock_dirs.get(tokens[direction.index].text, 0) < 0
            and tokens[direction.index].text not in spec.connectors.get("before", ())
            and not _opens_minutes_to(tokens, count.index, spec)):
        return True
    if "HOUR" not in slots:
        return False
    if "HALF" in slots:
        return count.value >= 30
    begin, end = match.span
    if ("MERIDIEM" in slots or begin
            and tokens[begin - 1].text in spec.connectors.get("at", ())):
        return False
    if end == len(tokens) or tokens[end].break_before:
        return False
    k = end
    every = spec.connectors.get("every", ())
    glue = {*every, *(word for name in ("on", "in", "article")
                      for word in spec.connectors.get(name, ()))}
    while k < len(tokens) - 1 and tokens[k].text in glue:
        k += 1
    word = tokens[k].text
    return not (word in spec.weekdays or word in spec.named_days
                or word in spec.dayparts
                or tokens[k - 1].text in every and (
                    spec.units.get(word) == "day"
                    or word in spec.connectors.get("business", ()))
                or word in spec.connectors.get("oclock", ())
                or tokens[k].is_number and k + 1 < len(tokens)
                and tokens[k + 1].text in spec.months)


def _candidate_veto(tokens, match, spec, endpoint=False) -> bool:
    """Combined pre-selection veto: readings whose surrounding context makes
    them the WRONG parse ("the new year" is the period not the holiday; a
    non-clause-final "be" is the verb not the era; a plain year stranding a
    capitalized "BE"/"AM" is a declined era, not a confident year; "in year"
    stranding a bare "0" is the original stranding hole reopened for the
    one value SMALLYEAR refuses; a bare Scandinavian "jul" is Christmas, not
    the month of July; Spanish/Galician "mañana" after "antes"/"después" is
    "tomorrow", not "[in] the morning").  Applied before the overlap contest
    so the shorter correct reading (a year_ref, a named_day, or nothing)
    survives.
    """
    return (_refused_reason_veto(tokens, match, spec)
            or _new_year_definite_article_veto(tokens, match, spec)
            or _bare_be_trailing_veto(tokens, match, spec)
            or _stray_capitalized_be_veto(tokens, match, spec)
            or _stray_capitalized_am_veto(tokens, match, spec)
            or _stray_year_zero_veto(tokens, match, spec)
            or _era_mark_before_unit_veto(tokens, match, spec)
            or _month_holiday_collision_veto(tokens, match, spec)
            or (not endpoint and _festival_month_veto(tokens, match, spec))
            or _relday_daypart_homograph_veto(tokens, match, spec)
            or _ranked_month_veto(tokens, match, spec)
            or _participle_season_veto(tokens, match, spec)
            or _every_season_veto(tokens, match, spec)
            or _season_modifier_veto(tokens, match, spec)
            or _season_argument_veto(tokens, match, spec)
            or _concessive_season_veto(tokens, match, spec)
            or _planted_season_veto(tokens, match, spec)
            or _verb_season_veto(tokens, match, spec)
            or _cued_day_veto(tokens, match, spec)
            or _persistive_today_veto(tokens, match, spec)
            or _persistive_until_today_veto(tokens, match, spec)
            or (not endpoint and (
                _month_homograph_veto(tokens, match, spec)
                if tokens[match.span[0]].text
                in spec.homograph_months | spec.homograph_month_shorts
                else _homograph_veto(tokens, match, spec)))
            # "с понедельника до пятницы на 7 утра" does not end at 7
            or (endpoint and part_of_day_clock(tokens, match, spec))
            or _bare_part_of_day_veto(
                tokens, match, spec, endpoint and (
                    match.span[0] == 0
                    # "завтра 10 утра | до ...", but "до среды 3 дня" is days
                    or match.span[1] == len(tokens)
                    and any(tokens[match.span[0] - 1].text in days for days in (
                        spec.named_days, spec.weekdays, spec.months))
                    and not _is_part_of_day_count(tokens, match.span[0], spec)))
            or _interjection_weekday_veto(tokens, match, spec)
            or _greeting_veto(tokens, match, spec)
            or _num_preamble_named_day_idiom_veto(tokens, match, spec)
            or _subday_named_day_idiom_veto(match, spec)
            or _stranded_year_veto(tokens, match, spec)
            or _skip_one_idiom_veto(tokens, match, spec)
            or _part_marker_veto(tokens, match, spec)
            or _bare_holiday_modifier_veto(tokens, match, spec)
            or _indefinite_frame_veto(tokens, match, spec)
            # the end of a range is read without its range word
            or (_noun_homograph_veto(tokens, match, spec) and not (
                endpoint and _is_month_not_place(tokens, match.span[0], spec)))
            or _land_measure_veto(tokens, match, spec)
            or _article_month_veto(tokens, match, spec)
            or _length_behind_clock_veto(tokens, match, spec)
            or _minute_noun_veto(tokens, match, spec))


def _habitual_holiday_veto(tokens, match, spec) -> bool:
    """True for a bare holiday name after a plain time preposition in a clause
    with a word of ``marker_habitual_adverb.voc`` or a generic predicate.

    "o bacalhau nunca falta na consoada" states a custom, not the date of the
    next Christmas Eve.  A name with a year, a demonstrative or an offset has
    more slots than HOLIDAY, or a word of "of" or a relative marker after it,
    and keeps its reading, as does a name after "para", an adverb followed by a word of
    ``marker_habitual_adverb_follow.voc`` ("nunca mais"), a clause with the
    adverb in another clause and an utterance with a number.
    """
    adverbs = spec.connectors.get("habitual_adverb", frozenset())
    if (not (adverbs or spec.connectors.get("generic_copula"))
            or match.construction != "holiday_ref" or set(match.slots) != {"HOLIDAY"}):
        return False
    cues = spec.connectors.get("on", frozenset()) | spec.connectors.get("in", frozenset())
    i = match.slots["HOLIDAY"].index - 1
    # "na consoada" is one cue word; "em a consoada" has an article after it
    if i >= 0 and tokens[i].text not in cues and tokens[i].text in spec.connectors.get("article", ()):
        i -= 1
    if i < 0 or tokens[i].text not in cues:
        return False
    # a number may be a clock time or a date that the clause then dates
    if any(c.isdigit() for t in tokens for c in t.text):
        return False
    first, last = match.span
    # "natal de 2018", "consoada deste ano": the year or relative word that
    # follows is composed onto the holiday
    if last < len(tokens) and (tokens[last].text in spec.connectors.get("of", ())
                               or tokens[last].text in spec.rel_markers):
        return False
    while first > 0 and not tokens[first].break_before:
        first -= 1
    while last < len(tokens) and not tokens[last].break_before:
        last += 1
    after = spec.connectors.get("habitual_adverb_follow", frozenset())
    if any(t.text in adverbs and not (k + 1 < len(tokens) and tokens[k + 1].text in after)
           for k, t in enumerate(tokens[first:last], first)):
        return True
    return _generic_predicate(tokens, i, cues, spec)


def _generic_predicate(tokens, i, cues, spec) -> bool:
    """Whether the time cue at ``i`` follows a copula of
    ``marker_generic_copula.voc`` and one predicate word: "é sagrado no
    Natal", "são obrigatórias na consoada".

    The clause states a property, not an event on one date.  A copula
    followed by the cue ("a festa é no Natal"), an article or a word of
    ``marker_time_adverb.voc`` ("o jantar é cedo no Natal") dates the
    holiday, and so does a plan with more words between the copula and the
    cue ("a ideia é reunir a família no Natal").
    """
    if i < 2 or tokens[i].break_before or tokens[i - 1].break_before:
        return False
    pred = tokens[i - 1].text
    return (tokens[i - 2].text in spec.connectors.get("generic_copula", ())
            and pred not in cues
            and pred not in spec.connectors.get("article", frozenset())
            and pred not in spec.connectors.get("time_adverb", ()))


def _dated_by_predicate(tokens, match, spec) -> bool:
    """Whether a copula of ``marker_date_copula.voc`` and a named day follow
    the holiday: "a consoada é amanhã" dates the dinner tomorrow, so the
    holiday is the subject and names no date.  A name after a plain time
    preposition ("no Natal é hoje ...") keeps its reading.
    """
    i = match.slots["HOLIDAY"].index - 1
    if i >= 0 and tokens[i].text in (spec.connectors.get("on", frozenset())
                                     | spec.connectors.get("in", frozenset())):
        return False
    k = match.span[1]
    if not (k < len(tokens) and not tokens[k].break_before
            and tokens[k].text in spec.connectors.get("date_copula", ())):
        return False
    if not (k + 1 < len(tokens) and tokens[k + 1].text in spec.named_days):
        return False
    # the day ends the clause or takes a time: "é hoje uma festa" does not
    after = k + 2
    return (after >= len(tokens) or tokens[after].break_before
            or (tokens[after].text in spec.connectors.get("at", ())
                and after + 1 < len(tokens) and tokens[after + 1].is_number))


def _bare_holiday_modifier_veto(tokens, match, spec) -> bool:
    """True for a bare holiday name with no time cue next to it.

    A holiday name with no preposition of time, no relative marker and no
    year is a noun modifier, not a date: "the christmas spirit", "chanson
    de noël", "ovos de páscoa".  The cue stands just before the name, or
    before its article ("on the easter weekend"), or before an "of" that
    follows an offset word or a part of the day ("antes do natal", "le
    matin du 14 juillet"), or just after the name, for
    a locale with postpositions.  A name that ends a short query ("when
    is easter", "jul") with no "of" before it or stands before a part of the day ("christmas
    morning") is kept.
    A name made with a weekday or the word for
    day ("easter sunday", "dia de natal") names a day as a weekday does and
    needs no cue; so does a name that is a day and a month ("25 de abril")
    with a year after it, where it is a date; without a year it may be a
    street or a bridge.
    """
    if match.construction != "holiday_ref":
        return False
    if any(k != "HOLIDAY" for k in match.slots):
        return False
    if any(w in spec.weekdays or spec.units.get(w) == "day"
           for w in match.slots["HOLIDAY"].text.split()):
        return False
    if _holiday_weekday_question(tokens, match, spec):
        return False
    if _dated_by_predicate(tokens, match, spec):
        return True
    cues, of, offsets = _holiday_cues(spec)
    end = match.span[1]
    i = match.slots["HOLIDAY"].index - 1
    # "chanson de noël à la radio": a name after a genitive particle that
    # follows a content noun modifies that noun, so a cue after the name
    # belongs to the noun phrase
    if (i > 0 and tokens[i].text in spec.connectors.get("genitive", ())
            and tokens[i - 1].text
            in spec.connectors.get("holiday_noun_veto", ())):
        return True
    if (_is_day_month_name(match.slots["HOLIDAY"].text, spec)
            and _year_follows(tokens, end, spec)):
        return False
    if end == len(tokens):
        if (len(tokens) <= _HOLIDAY_QUERY_TOKENS
                and (i < 0 or tokens[i].text not in of)):
            return False
    elif (tokens[end].text in cues or tokens[end].text in spec.dayparts
          or tokens[end].text in spec.connectors.get("holiday_postcue", ())):
        return False
    # a range or recurrence endpoint is a slice whose connector ("from",
    # "antes") stands before it, outside the slice
    # an endpoint can open with a word lent by the other one, which has no
    # place in the text
    sliced = tokens[0].char_start != 0
    if i < 0:
        return not sliced
    prev = tokens[i].text
    if prev in cues:
        return False
    if i == 0:
        # "de navidad" is the bound a recurrence cut from "antes de navidad"
        return not (sliced or prev in of)
    before = tokens[i - 1].text
    if prev in spec.connectors.get("article", frozenset()):
        if before in cues:
            return False
    return not (prev in of and (before in offsets or before in spec.dayparts))


def _part_marker_veto(tokens, match, spec) -> bool:
    """True for a part of a month whose year marker cannot be a year marker.

    A part of a month reads a marker after its month as the month's year
    ("fin janvier dernier", "late january last year").  No clause break may
    stand inside that phrase: "fin janvier, dernier délai" closes the date at
    the comma.  A lone marker word ("dernier", "pasado", "próximo") is also an
    adjective or a participle, and before another word it qualifies that word:
    "dernier délai" (final deadline), "dernière minute", "pasado el plazo"
    (past the deadline).  So a lone marker reads as the year only at the end of
    its clause, before a subject or object pronoun that opens the next clause
    ("fin janvier dernier je suis parti"), or before a word that opens another
    phrase (a preposition or a conjunction the locale lists, never an
    article).
    """
    if match.construction not in _MONTH_PART_CONSTRUCTIONS:
        return False
    month_tok = match.slots.get("MONTH")
    if month_tok is None:
        return False
    tail = tokens[month_tok.index + 1:match.span[1]]
    # one order takes the marker on either side of the year word ("last
    # year", "del año que viene"): a year word needs exactly one marker
    if ("YEAR" not in match.slots and "GYEAR" not in match.slots
            and any(t.text in spec.connectors.get("year_word", ())
                    for t in tail)
            and sum(t.text in spec.rel_markers for t in tail) != 1):
        return True
    rel_tok = match.slots.get("REL_MARKER")
    if rel_tok is None or rel_tok.index <= month_tok.index:
        return False
    if any(tokens[i].break_before
           for i in range(month_tok.index + 1, match.span[1])):
        return True
    if rel_tok.index != month_tok.index + 1 or match.span[1] != rel_tok.index + 1:
        return False                                # a year phrase
    # a lone marker agrees with the month, a masculine noun in the Romance
    # locales: "dernière" in "fin janvier dernière je pense" or "pasada" in
    # "enero pasada la fecha" qualifies the next word (marker_month_marker.voc)
    agree = spec.connectors.get("month_marker")
    if agree and rel_tok.text not in agree:
        return True
    nxt = match.span[1]
    if nxt >= len(tokens) or tokens[nxt].break_before:
        return False
    word = tokens[nxt].text
    # a subject or object pronoun opens the next clause ("fin janvier
    # dernier je suis parti", "j'étais"): the locale's
    # ``marker_year_marker_follow.voc``, elided forms matched as a prefix
    follow = spec.connectors.get("year_marker_follow", frozenset())
    if word in follow or any(
            w[-1:] in "'’" and len(w) > 1 and word.startswith(w)
            for w in follow):
        return False
    articles = (spec.connectors.get("article", frozenset())
                | spec.connectors.get("defart", frozenset()))
    return word in articles or not any(
        word in spec.connectors.get(kind, ()) for kind in _MARKER_FOLLOW_KINDS)


def _indefinite_daypart_veto(tokens, consumed, text, spec) -> bool:
    """True for a reading next to an indefinite daypart phrase (see
    :func:`_indefinite_daypart_phrase`)."""
    return _indefinite_daypart_phrase(tokens, consumed, text, spec) is not None


def _core_veto(tokens, consumed, rep, engine, anchor, text):
    """Whether the composed winner strands a tail that shows it is the wrong
    reading of an unsupported compound."""
    if text is not None and _indefinite_daypart_veto(tokens, consumed, text,
                                                     engine.spec):
        return True
    # a bare relative period ("os últimos dias") that strands an "of? <SCOPE_UNIT>"
    # tail ("do ano", "roku") is the unsupported "last <plural-unit> of <period>"
    if (rep.construction == "rel_period"
            and _trailing_scope_veto(tokens, consumed, engine.spec)):
        return True
    # a weekend reading that strands an "of the Nth month" scope tail is the
    # unsupported ordinal-month weekend compound
    if (rep.construction in ("weekend_ref", "rel_span_weekend")
            and _stranded_ordinal_scope_veto(tokens, consumed, engine.spec)):
        return True
    # a present-anchored reading that strands a "from <date>" tail is the
    # unsupported "N units/quarters from <date>" compound
    if (text is not None
            and rep.construction in ("rel_span", "rel_period", "rel_span_quarter")
            and _stranded_explicit_anchor_veto(tokens, consumed, text,
                                               engine.spec, anchor)):
        return True
    # a named-month reading that strands a leading "ORD half/quarter of?" prefix
    # is the unsupported "first half of LEAP february 2028" shape
    if (rep.construction == "calendar_date"
            and _stranded_fraction_prefix_veto(tokens, consumed, engine.spec)):
        return True
    # a century scoped_ordinal that strands a token beside its ORD slot is a
    # partly folded compound ordinal ("abad kedua puluh" = twentieth, not 2nd)
    if (rep.construction == "scoped_ordinal"
            and _stranded_compound_ordinal_veto(tokens, rep, engine.spec)):
        return True
    return False


#: the rules that give a reading a reason from its neighbour tokens:
#: ``(predicate, reason)``, where ``predicate(tokens, match, spec) -> bool``
_REASON_RULES = (
    (_habitual_holiday_veto, Reason.HABITUAL),
    (_persistive_present, Reason.HABITUAL),
    (_persistive_until_today, Reason.HABITUAL),
    (_name_cue_veto, Reason.PROPER_NAME),
    (_capital_name_veto, Reason.PROPER_NAME),
)


# Sentence ends: the Latin ".!?;", the ellipsis, the Greek question mark
# (U+037E), the Armenian full stop (U+0589), the Arabic question mark and
# full stop (U+061F, U+06D4), the Devanagari danda and double danda (U+0964,
# U+0965), and the line breaks.
_SENTENCE_ENDS = frozenset(
    ".!?;\u2026\u037e\u0589\u061f\u06d4\u0964\u0965\n\r\u2028\u2029")


def _sentence_boundary_between(text, start, end) -> bool:
    """True when a sentence end (see ``_SENTENCE_ENDS``) sits in the raw gap
    ``text[start:end]`` separating two adjacent tokens."""
    if start is None or end is None or end <= start:
        return False
    return any(c in _SENTENCE_ENDS for c in text[start:end])


_veto_active: ContextVar[bool] = ContextVar("veto_active", default=False)


def _ordish_scope_word(text, spec):
    """Whether ``text`` is a scope/unit noun the "Nth <unit> of <scope>"
    construction selects ("week", "weekend", "month", "quarter", a weekday
    name, ...) -- used only to recognise a stranded "<ordinal> <unit> of"
    prefix immediately before an unrelated winning reading, below.

    Deliberately excludes plural surfaces ("weeks", "quarters", "weekends"):
    a plural names a COUNT, not a scoped ordinal (``_resolve_scoped_ordinal``
    refuses a plural selected unit the same way), so "3 weeks of vacation in
    July" must not be mistaken for a stranded ordinal-scope attempt.
    """
    if text in spec.plural_units or text in ("weekends", "quarters"):
        return False
    return (text in spec.units or text in spec.scope_units
            or text in spec.weekend_words
            or text in spec.connectors.get("quarter_word", frozenset())
            or text in spec.weekdays)


def _is_scope_noun(text, spec):
    """Whether ``text`` is a scope noun the ``scoped_ordinal`` frame's outer
    ``SCOPE_UNIT`` slot accepts -- a decade/century/millennium word or a
    calendar unit above the sub-day scale (year/month/week/day).  This is the
    exact surface test the matcher applies for ``SCOPE_UNIT`` (see
    :func:`chronologia.extract.matcher` slot matching), reused here so the veto
    recognises the same scope words the grammar does."""
    if text in spec.scope_units:
        return True
    kind = spec.units.get(text)
    return kind is not None and kind not in ("hour", "minute", "second")


#: Scandinavian month surfaces that collide with the "jul" spelling of
#: Christmas: Danish, Swedish, Norwegian Bokmal and Nynorsk all name the
#: month "juli" but also list the bare abbreviation "jul" in their MONTH
#: vocab (needed for in-context abbreviated dates like "15. jul. 2026" / "jul
#: 2026"). Standing alone, "jul" overwhelmingly means Christmas in all four
#: languages -- see :func:`_month_holiday_collision_veto`.
_MONTH_HOLIDAY_COLLISIONS = {
    "da": frozenset({"jul"}),
    "sv": frozenset({"jul"}),
    "nb": frozenset({"jul"}),
    "nn": frozenset({"jul"}),
}


def _phrase_len_before(tokens, k, phrases) -> int:
    """Word count of the phrase in ``phrases`` that ends just before token
    ``k``, or 0."""
    for phrase in phrases:
        words = phrase.split()
        if k >= len(words) and [t.text for t in tokens[k - len(words):k]] == words:
            return len(words)
    return 0


def _clock_or_date_follows(tokens, i, spec) -> bool:
    """True when a number, or an "at"/"of" connector run that ends in a
    number or a month, starts at ``tokens[i]``: "Lunes a las 9", "Viernes
    3", "Lunes de marzo".  A clause break does not stop it, so "el tío
    Lunes. A las 9 vamos" keeps the date too."""
    links = spec.connectors.get("at", frozenset()) | spec.connectors.get("of", frozenset())
    j = i
    while j < len(tokens):
        t = tokens[j]
        if t.is_number or (j > i and t.text in spec.months):
            return True
        if t.text not in links or j - i >= 2:
            return False
        j += 1
    return False


#: the reasons the caller of ``extract_timespan`` refuses
_refused: ContextVar[frozenset] = ContextVar("refused_reasons",
                                             default=frozenset())


#: ``(pieces, reasons, refused)`` of each reading with reasons that the
#: current :func:`~chronologia.extract.reading.read` met: the offsets of the
#: words it claims, its reasons, and whether ``refuse`` dropped it.  A range
#: takes the reasons of the readings its bounds keep from it.
_marks: ContextVar[Optional[list]] = ContextVar("reason_marks", default=None)


def _mark(tokens, consumed, reasons, refused=False) -> None:
    marks = _marks.get()
    if marks is not None and reasons:
        marks.append((consumed_pieces(tokens, consumed), frozenset(reasons),
                      refused))


#: connectors that mark the holiday next to them as a time ("on/at/during
#: christmas", Turkish postposed "noel'de").  ``holiday_cue`` holds the time
#: prepositions a locale has in no other connector ("pour noël").
_HOLIDAY_TIME_CONNECTORS = ("on", "at", "in", "during", "holiday_cue")


#: connectors that are a time cue only when they are not also the genitive
#: "of" (French "de" is both "from" and "of").
_HOLIDAY_BOUND_CONNECTORS = ("for_date", "before", "after", "until", "since",
                             "from", "to")


#: the most tokens a query that ends on a holiday name has ("when is easter")
_HOLIDAY_QUERY_TOKENS = 4


def _holiday_cues(spec):
    def union(names):
        return frozenset().union(*(spec.connectors.get(n, frozenset())
                                   for n in names))
    of = spec.connectors.get("of", frozenset())
    cues = (union(_HOLIDAY_TIME_CONNECTORS)
            | (union(_HOLIDAY_BOUND_CONNECTORS) - of)
            | frozenset(spec.rel_markers))
    return cues, of, union(("before", "after"))


#: the most tokens between a holiday name and the article before a weekday
#: ("christmas is on a friday")
_HOLIDAY_SUBJECT_GAP = 2


def _holiday_weekday_question(tokens, match, spec) -> bool:
    """Whether the holiday name is the subject of a question about its day:
    "is christmas on a saturday", "onko uudenvuodenaatto torstaina",
    "Weihnachten ist an einem Freitag".

    A weekday or a relative date word ("este año") follows the name in its
    clause, and the weekday stands just after the name, or an indefinite
    article stands before it.  A name inside an object ("play christmas music on
    friday") or after the weekday ("remind me on friday about christmas")
    stays a noun modifier.
    """
    start, end = match.span
    if _has_weekday_question_phrase(tokens, start, end, spec):
        return True
    for k in range(end, len(tokens)):
        if k > end and tokens[k].break_before:
            return False
        if not (tokens[k].text in spec.weekdays
                or (tokens[k].text in spec.rel_markers and k + 1 < len(tokens)
                    and tokens[k + 1].text in spec.units)):
            continue
        prev = tokens[k - 1]
        # "repas de noël vendredi": a name after "of" modifies a noun
        of = spec.connectors.get("of", frozenset())
        after_of = tokens[start].text in of or (
            start > 0 and tokens[start - 1].text in of)
        # the number fold reads Swedish "en torsdag" as "1 torsdag"
        # at most a verb and a preposition stand between the name and the
        # article: "the christmas party is on a friday" is about the party
        subject = k - 1 - end <= _HOLIDAY_SUBJECT_GAP
        return not after_of and (
            k == end
            or (subject and (prev.text in spec.connectors.get("indef", frozenset())
                             or (prev.is_number and prev.value == 1))))
    return False


def _has_weekday_question_phrase(tokens, start, end, spec) -> bool:
    """Whether a phrase that asks for a weekday ("what day of the week",
    "چه روزی از هفته") stands in the clause of the holiday name at
    tokens[start:end]."""
    texts = [t.text for t in tokens]
    question_words = spec.connectors.get("question_word", frozenset())
    for phrase in spec.connectors.get("weekday_question", ()):
        words = phrase.split()
        n = len(words)
        for i in range(len(texts) - n + 1):
            if texts[i:i + n] != words:
                continue
            # "what day of the week is christmas": a name before the phrase
            # ends its clause; after it, only a verb, a preposition and a question
            # word stand between ("christmas falls on which day"), never a noun
            # ("what day of the week is the christmas party").
            if i < start:
                if end < len(tokens) and not tokens[end].break_before:
                    continue
            elif i - end > _HOLIDAY_QUESTION_GAP:
                continue
            lo, hi = (i + n, start) if i < start else (end, i)
            if any(tokens[k].break_before for k in range(lo + 1, hi + 1)
                   if k < len(tokens)):
                continue
            # "any day of the week" states no question; a question word
            # must stand in the clause of the phrase.
            first, last = min(i, start), max(i + n, end)
            while first > 0 and not tokens[first].break_before:
                first -= 1
            while last < len(tokens) and not tokens[last].break_before:
                last += 1
            if any(texts[k] in question_words for k in range(first, last)):
                return True
    return False


def _is_day_month_name(name, spec) -> bool:
    """True for a holiday surface that is a day and a month ("25 de abril")."""
    words = name.split()
    return words[0].isdigit() and any(w in spec.months for w in words[1:])


def _year_follows(tokens, end, spec) -> bool:
    """True when a four-digit year stands at ``end``, or after one "of" word."""
    if end < len(tokens) and tokens[end].text in spec.connectors.get("of", ()):
        end += 1
    return (end < len(tokens) and tokens[end].is_number
            and len(tokens[end].text) == 4 and tokens[end].text.isdigit())


#: sub-day offset units -- a ``relative_offset`` bound to one of these is
#: already a clock-level point ("2 saat əvvəl" == an hour-wide span, not a
#: day), so :func:`_compose` never treats it as a composable date; only a
#: day-or-coarser offset ("3 gün əvvəl") is a whole day a trailing clock can pin a minute on.
_SUBDAY_OFFSET_UNITS = frozenset({"second", "minute", "hour"})


#: The constructions that name a part of a named month (ruling 1).
_MONTH_PART_CONSTRUCTIONS = frozenset({
    "month_fuzzy", "half_period", "quarter_of_month", "weekend_of_month",
    "scoped_ordinal"})


#: The connector kinds that may follow a lone marker after the month of a
#: part ("fin janvier dernier à Paris"): words that start another temporal or
#: prepositional phrase, never a word the marker could qualify as a noun.
_MARKER_FOLLOW_KINDS = ("at", "to", "until", "since", "and", "from", "in",
                        "during", "between", "before", "after")


def _indefinite_daypart_phrase(tokens, consumed, text, spec):
    """The token indices of the indefinite daypart phrase that a season,
    daypart or clock reading sits next to, or ``None`` when there is none.

    Hindi "सर्दियों की एक सुबह" and Kabyle "yiwet n tṣebḥit n tegrest" are
    "one winter morning": the marker makes the morning indefinite, so the
    phrase names no date.  The test reads the written surface, because the
    number fold turns the marker into 1.  It looks from three tokens before
    the consumed tokens to three tokens after them, and lets one word stand
    between the marker and the daypart ("एक धुंधली सुबह", "yiwet n tṣebḥit").
    A marker behind an "at" word is a clock hour ("ɣef yiwet n tmeddit").
    A locale with no ``marker_indef_daypart.voc`` is untouched.
    """
    indef = spec.connectors.get("indef_daypart")
    if not indef or not consumed:
        return None

    # "One day" opening a story names no date: Kabyle "deg yiwen wass"
    # (Hanoteau 1906, "iioun ouass", "Un jour").  The shapes are a locale
    # fact (``marker_story_opener.voc``).
    # The opener either ends on the reading ("deg yiwen wass") or stands
    # right before it ("yiwen wass deg ccetwa", one day in winter).
    opener = spec.connectors.get("story_opener")
    if opener:
        ends = set(consumed) | {min(consumed) - 1}
        for i in ends:
            if i >= 2 and all(tokens[k].char_start is not None
                              for k in (i - 2, i)):
                said = " ".join(text[tokens[k].char_start:tokens[k].char_end]
                                .lower() for k in range(i - 2, i + 1))
                if said in opener:
                    return frozenset(range(i - 2, i + 1))

    # ``marker_indef_daypart_noun.voc`` holds daypart nouns that are not
    # daypart readings, such as German "Morgen", which also means tomorrow.
    # They count only when written with a capital: "morgen" is tomorrow.
    nouns = spec.connectors.get("indef_daypart_noun", frozenset())

    def part(t):
        return (t.text in spec.dayparts or t.text in spec.meridiems
                or (t.text in nouns and t.char_start is not None
                    and text[t.char_start].isupper()))
    if not any(tokens[i].text in spec.seasons or tokens[i].text in spec.months
               or part(tokens[i]) for i in consumed):
        return None
    at = spec.connectors.get("at", frozenset())
    n = len(tokens)
    for k in range(max(0, min(consumed) - 3), min(n, max(consumed) + 4)):
        t = tokens[k]
        if (t.char_start is not None
                and text[t.char_start:t.char_end].lower() in indef
                and not (k > 0 and tokens[k - 1].text in at)):
            for j in range(k + 1, min(n, k + 3)):
                if part(tokens[j]):
                    return frozenset(range(k, j + 1))
    return None


#: the most tokens between a holiday name and a weekday-question phrase
#: after it ("christmas falls on which day of the week")
_HOLIDAY_QUESTION_GAP = 3
