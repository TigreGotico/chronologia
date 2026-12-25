"""Versioned structural checker for the locale grammar (``lang.json`` + ``*.voc``).

The locale grammar is a small, implicit contract: every ``lang.json`` states
construction *orders* (slot/connector sequences over a fixed slot alphabet),
conventions, quantifiers, guards, a hook and per-construction flags, and every
order is only reachable if the vocabulary its slots bind against actually ships
in that locale.  Nothing enforced that contract -- a typo'd slot name, a
non-numeric quantifier key or an order referencing a ``.voc`` file that was
never translated simply produced a silently dead construction.

This module derives the *actual* schema from two authorities and checks a
loaded locale against it, LOUDLY (private repo: bad data should break, not
degrade):

* the **slot alphabet** is read straight from :mod:`chronologia.extract.matcher`
  (the ``_bind`` dispatch is the only place that decides what a slot name
  means), so the schema can never drift from the matcher;
* the **known construction names** come from
  :data:`chronologia.extract.compiler.PRECEDENCE` (plus the declared-but-
  unresolved set), the single precedence table every construction is ranked in.

Two entry points:

``validate_config(cfg, lang)``
    Pure structural check over the parsed JSON -- unknown keys, malformed order
    strings (unknown slots, bad optional syntax), non-numeric quantifier keys,
    unknown construction names/groups.  Needs no vocabulary.

``validate_reachability(spec, cfg, lang)``
    Given a loaded :class:`~chronologia.extract.model.LangSpec`, checks that
    every slot / connector of every order has non-empty backing vocabulary in
    the locale -- i.e. the order can actually fire.  Optional slots and the
    optional connectors of the shared base grammar may lack vocabulary; any
    other ``.voc`` an order names but the locale lacks is a defect.

``validate(cfg, lang, spec)`` runs both and raises
:class:`LocaleSchemaError` aggregating all findings with locale + field
context.  The loader calls it on load.
"""
from __future__ import annotations

import re
from pathlib import Path
from string import Formatter
from typing import Dict, FrozenSet, List, Tuple

from chronologia.extract.base_grammar import (BASE_GRAMMAR,
                                              MARKER_POSTFIX_ORDERS,
                                              MONTH_PART_POSTFIX_ORDERS,
                                              SEASON_YEAR_FIRST_ORDERS)
from chronologia.extract.compiler import PRECEDENCE, UNIMPLEMENTED
from chronologia.extract.numlayer import NUMBER_FOLD_KEYS, NUMBER_FOLD_ROWS

#: bump when the checker's accepted shape changes.
SCHEMA_VERSION = 1


class LocaleSchemaError(ValueError):
    """Raised when a locale violates the derived grammar schema.

    Carries the full list of findings so a single load reports every defect at
    once, each already prefixed with locale + field context.
    """

    def __init__(self, lang: str, errors: List[str]):
        self.lang = lang
        self.errors = list(errors)
        super().__init__(
            f"locale {lang!r} fails the grammar schema (v{SCHEMA_VERSION}):\n"
            + "\n".join(f"  - {e}" for e in self.errors))


def _derive_slot_alphabet() -> FrozenSet[str]:
    """The uppercase slot names the matcher's ``_bind`` recognises.

    Parsed from ``matcher.py`` so the alphabet is exactly what the engine binds
    -- there is no second, hand-maintained list to fall out of sync.
    """
    src = (Path(__file__).with_name("matcher.py")).read_text(encoding="utf-8")
    names = set(re.findall(r'name == "([A-Z_]+)"', src))
    for group in re.findall(r"name in \(([^)]*)\)", src):
        names.update(re.findall(r'"([A-Z_]+)"', group))
    return frozenset(names)


#: every uppercase slot the matcher can bind (derived from matcher.py).
SLOT_ALPHABET: FrozenSet[str] = _derive_slot_alphabet()

#: slots whose value is a numeric / regex literal -- always reachable, they
#: bind no per-locale vocabulary.
NUMERIC_SLOTS: FrozenSet[str] = frozenset({
    "NUM", "DNUM", "DAY", "YEAR", "YEARANY", "GYEAR", "ORD", "SORD", "DORD", "WORDORD",
    "SUBH", "SUBM", "SUBS",
    "HOUR", "MINUTE", "MINZERO", "QUARTS", "MILTIME", "MILTIMEZ", "MILTIMENZ",
    "CLOCK", "ISO", "ISOWEEK", "NUMDATE", "DAYMONTH", "PADDAYMONTH",
    "SPDAY", "SPMONTH", "SPYEAR", "SPDAYMONTH", "ZEROPAD"})

#: uppercase slots that actually bind a *connector* surface set, not a value map.
CONNECTOR_SLOTS: Dict[str, str] = {
    "PRIDIE": "pridie",
    "NTOLAST": "ordlast",
    "PENULT": "penult",
    "HOURSPAN": "hour_span",
}

#: slots reachable if *either* the scope-unit or the plain-unit map is present.
DUAL_UNIT_SLOTS: FrozenSet[str] = frozenset({"SEL_UNIT", "SCOPE_UNIT"})

#: slot -> the :class:`LangSpec` attribute holding its vocabulary.  A slot maps
#: here iff it is backed by a ``.voc`` file convention; slots absent from every
#: table above and this map (currently only ``HOLIDAY``, whose surfaces are
#: derived from the holidays engine, not a ``.voc``) are not reachability-checked.
SLOT_VOCAB_ATTR: Dict[str, str] = {
    "UNIT": "units",
    "USG": "singular_units",
    "MARKER": "directions",
    "DIRECTION_MARKER": "directions",
    "DAY_WORD": "named_days",
    "WEEK_IDIOM": "week_idioms",
    "REL_MARKER": "rel_markers",
    "WEEKEND": "weekend_words",
    "WEEKDAY": "weekdays",
    "WEEKDAYFULL": "weekday_full",
    "MONTH": "months",
    "LANDMARK": "clock_landmarks",
    "DAYPART": "dayparts",
    "ZONE": "clock_zones",
    "QUANT": "quantifiers",
    "FRACTION": "clock_fractions",
    "HALF": "clock_fractions",
    "CLOCKMIN": "clock_dir_minutes",
    "CLOCKDIR": "clock_dirs",
    "CLOCKTO": "clock_dirs",
    "MERIDIEM": "meridiems",
    "SEASON": "seasons",
    "EVENT": "solar_events",
    "SOLARQUAL": "solar_quals",
    "CMUNIT": "scope_units",
    "DCUNIT": "scope_units",
    "CYCLE_DAY": "cycle_positions",
    "ERANAME": "regnal_names",
    "ANCHOR_DAY": "roman_anchors",
    "ARCHON": "archon_names",
    "PERIOD": "periods",
    "SCALE": "scales",
    "PART": "period_parts",
    "DECADE": "decade_words",
}

#: slots the matcher binds but whose surfaces are not shipped as ``.voc`` in the
#: locale (engine-derived), so an order using one is never counted unreachable.
_NON_VOC_SLOTS: FrozenSet[str] = frozenset({"HOLIDAY"})

#: connector names the shared base grammar uses.  An optional one a locale has
#: no vocabulary for is how a language without it (``article?``) shares the
#: order; any other optional connector without vocabulary is a typo.
_SHARED_CONNECTORS: FrozenSet[str] = frozenset(
    tok.rstrip("?")
    for orders in (BASE_GRAMMAR, MARKER_POSTFIX_ORDERS,
                   MONTH_PART_POSTFIX_ORDERS, SEASON_YEAR_FIRST_ORDERS)
    for raws in orders.values() for raw in raws for tok in raw.split()
    if not tok.rstrip("?").isupper())

#: known construction names -- the precedence table plus the declared-but-
#: unresolved set are the only names the engine understands.
KNOWN_CONSTRUCTIONS: FrozenSet[str] = frozenset(PRECEDENCE) | UNIMPLEMENTED

#: construction group tags the group gate recognises (see
#: ``extract.__init__``: a tagged construction is OFF unless its group is
#: enabled; ``classical`` is the raw-Latin date family).
KNOWN_GROUPS: FrozenSet[str] = frozenset({"classical"})

#: per-construction flag keys (everything besides ``orders``).
CONSTRUCTION_FLAG_KEYS: FrozenSet[str] = frozenset(
    {"prefer_future", "group", "calendar", "calendar_year_range",
     "lead_orders", "closed_orders", "alone_orders", "hour_word_orders"})

TOP_LEVEL_KEYS: FrozenSet[str] = frozenset({
    "tokenizer", "constructions", "conventions", "quantifiers", "guards",
    "hook", "pre_hook", "post_hook", "number_fold", "lemmas", "suffix_strip", "day_subdivision",
    "positions", "base_grammar", "region_conventions"})

#: marker roles whose POSITIONALITY may be declared -- the open-range and
#: recurrence-bound framing words the engine scans for around a date.  Each maps
#: to a per-locale ``marker_<role>.voc`` surface set.
KNOWN_POSITION_ROLES: FrozenSet[str] = frozenset({"until", "since", "for", "from"})

#: where a marker sits relative to its date: ``pre`` leads it (default),
#: ``post`` trails it as a separate bound word, ``affix`` is a suffix fused onto
#: the date's final surface token.
KNOWN_POSITIONS: FrozenSet[str] = frozenset({"pre", "post", "affix"})
TOKENIZER_KEYS: FrozenSet[str] = frozenset({"split_contractions", "ordinal_dot",
                                          "ordinal_dot_max_digits",
                                          "dotted_date", "decimal_comma",
                                          "dotted_clock", "dotted_clock_cued"})
CONVENTION_KEYS: FrozenSet[str] = frozenset({
    "week_start", "dmy", "hemisphere", "prefer_future", "bare_half_to",
    "bare_quarter_to", "toward_hour_12h", "bare_half_past",
    "bare_quarter_past", "weekend_start", "night_pm_floor", "night_am_until",
    "daypart_proper_noun_guard", "bare_daypart_initial", "since_directional",
    "bare_at_markers", "lone_twelve_noon", "clock_word_24h",
    "clock_word_minutes_24h",
    "landmark_minute_closes", "landmark_dir_minute_closes",
    "duration_count_follows_unit",
    "clock_of_recurrence", "second_ends_phrase",
    "business_article_skips_word_classes", "business_article_needs_lead"})
#: convention keys a region subtag may override (``region_conventions``).
REGION_CONVENTION_KEYS: FrozenSet[str] = frozenset({"hemisphere", "season_year"})
GUARD_KEYS: FrozenSet[str] = frozenset({"bare_year_min_digits",
                                        "day_and_clock_apart",
                                        "bare_number_counts_centuries"})


def _configured_orders(cfg: dict, ctx: str):
    """Every ``(where, raw)`` order a locale declares: the inline
    ``constructions`` orders and the ``base_grammar`` override/extend orders."""
    for name, body in cfg.get("constructions", {}).items():
        if isinstance(body, dict) and isinstance(body.get("orders"), list):
            for raw in body["orders"]:
                if isinstance(raw, str):
                    yield f"{ctx} construction {name!r} order {raw!r}", raw
    bg = cfg.get("base_grammar", {})
    for section in ("override", "extend"):
        for name, orders in (bg.get(section, {}) if isinstance(bg, dict)
                             else {}).items():
            for raw in orders if isinstance(orders, list) else ():
                if isinstance(raw, str):
                    yield (f"{ctx} base_grammar {section} {name!r} "
                           f"order {raw!r}"), raw


def _order_slots(raw: str, errors: List[str], where: str
                 ) -> List[Tuple[str, bool]]:
    """Parse an order string into its ``(name, optional)`` elements, recording
    malformations.

    Appends a message per malformed / unknown token.
    """
    names: List[Tuple[str, bool]] = []
    for tok in raw.split():
        if tok.count("?") > 1 or ("?" in tok and not tok.endswith("?")):
            errors.append(f"{where}: token {tok!r} has malformed optional "
                          f"suffix (a single trailing '?' only)")
            continue
        optional = tok.endswith("?")
        name = tok[:-1] if optional else tok
        if not name:
            errors.append(f"{where}: empty token in order {raw!r}")
            continue
        if name.isupper():
            if name not in SLOT_ALPHABET:
                errors.append(f"{where}: unknown slot {name!r} in order "
                              f"{raw!r} (not bound by matcher)")
                continue
        elif not re.fullmatch(r"[a-z][a-z_]*", name):
            errors.append(f"{where}: malformed connector literal {name!r} in "
                          f"order {raw!r}")
            continue
        names.append((name, optional))
    return names


def validate_config(cfg: dict, lang: str) -> List[str]:
    """Structural findings over the parsed ``lang.json`` (no vocabulary needed)."""
    errors: List[str] = []
    ctx = f"[{lang}]"

    for key in cfg:
        if key not in TOP_LEVEL_KEYS:
            errors.append(f"{ctx} unknown top-level key {key!r}")
    for key in cfg.get("tokenizer", {}):
        if key not in TOKENIZER_KEYS:
            errors.append(f"{ctx} unknown tokenizer key {key!r}")
    for key in cfg.get("conventions", {}):
        if key not in CONVENTION_KEYS:
            errors.append(f"{ctx} unknown conventions key {key!r}")
    for region, conv in cfg.get("region_conventions", {}).items():
        for key in conv:
            if key not in REGION_CONVENTION_KEYS:
                errors.append(
                    f"{ctx} unknown region_conventions key {key!r} for {region!r}")
        if conv.get("hemisphere", "south") not in ("north", "south"):
            errors.append(
                f"{ctx} region_conventions {region!r} hemisphere must be 'north' or 'south'")
        if conv.get("season_year", "start") not in ("start", "end"):
            errors.append(
                f"{ctx} region_conventions {region!r} season_year must be 'start' or 'end'")
    for key in cfg.get("guards", {}):
        if key not in GUARD_KEYS:
            errors.append(f"{ctx} unknown guards key {key!r}")
    for key, value in cfg.get("number_fold", {}).items():
        if key not in NUMBER_FOLD_KEYS:
            errors.append(f"{ctx} unknown number_fold key {key!r}")
        for row in value if key in NUMBER_FOLD_ROWS else ():
            required, optional = NUMBER_FOLD_ROWS[key]
            errors.extend(f"{ctx} number_fold {key} row has unknown key {k!r}"
                          for k in row if k not in required + optional)
            errors.extend(f"{ctx} number_fold {key} row lacks {k!r}"
                          for k in required if k not in row)
    if "number_fold" in cfg and ("hook" in cfg or "pre_hook" in cfg):
        errors.append(f"{ctx} 'number_fold' replaces 'hook' and 'pre_hook'")

    bg = cfg.get("base_grammar", {})
    if not isinstance(bg, dict):
        errors.append(f"{ctx} 'base_grammar' must be an object")
    else:
        from chronologia.extract.base_grammar import (BASE_GRAMMAR,
                                                          BASE_GRAMMAR_KEYS,
                                                          KNOB_SCHEMA)
        for key in bg:
            if key not in BASE_GRAMMAR_KEYS:
                errors.append(f"{ctx} unknown base_grammar key {key!r} "
                              f"(known: {sorted(BASE_GRAMMAR_KEYS)})")
        for name in bg.get("disable", []):
            if name not in BASE_GRAMMAR:
                errors.append(f"{ctx} base_grammar disable names non-base "
                              f"construction {name!r}")
        for section in ("override", "extend"):
            for name in bg.get(section, {}):
                if name not in BASE_GRAMMAR:
                    errors.append(f"{ctx} base_grammar {section} names non-base "
                                  f"construction {name!r}")
        for knob, val in KNOB_SCHEMA.items():
            if knob not in bg:
                continue
            knobval = bg[knob]
            if knob == "marker_position" and isinstance(knobval, dict):
                # per-construction mapping {construction: pre|post|both}
                for name, pos in knobval.items():
                    if name not in BASE_GRAMMAR:
                        errors.append(f"{ctx} base_grammar[{knob!r}] names "
                                      f"non-base construction {name!r}")
                    if pos not in val:
                        errors.append(f"{ctx} base_grammar[{knob!r}][{name!r}]="
                                      f"{pos!r} unknown (known: {sorted(val)})")
            elif knobval not in val:
                errors.append(f"{ctx} base_grammar[{knob!r}]={knobval!r} "
                              f"unknown (known: {sorted(val)})")

    positions = cfg.get("positions", {})
    if not isinstance(positions, dict):
        errors.append(f"{ctx} 'positions' must be an object")
    else:
        for role, pos in positions.items():
            if role not in KNOWN_POSITION_ROLES:
                errors.append(f"{ctx} positions: unknown marker role {role!r} "
                              f"(known: {sorted(KNOWN_POSITION_ROLES)})")
            if pos not in KNOWN_POSITIONS:
                errors.append(f"{ctx} positions[{role!r}]: unknown position "
                              f"{pos!r} (known: {sorted(KNOWN_POSITIONS)})")

    for name, body in cfg.get("constructions", {}).items():
        where = f"{ctx} construction {name!r}"
        if name not in KNOWN_CONSTRUCTIONS:
            errors.append(f"{where}: unknown construction name")
        if not isinstance(body, dict):
            errors.append(f"{where}: body must be an object")
            continue
        orders = body.get("orders")
        if not isinstance(orders, list) or not orders:
            errors.append(f"{where}: 'orders' must be a non-empty list")
        else:
            for raw in orders:
                if not isinstance(raw, str):
                    errors.append(f"{where}: order {raw!r} is not a string")
                    continue
        for key, val in body.items():
            if key == "orders":
                continue
            if key not in CONSTRUCTION_FLAG_KEYS:
                errors.append(f"{where}: unknown flag {key!r}")
            elif (key in ("lead_orders", "closed_orders", "alone_orders",
                          "hour_word_orders")
                  and not set(val) <= set(orders or ())):
                errors.append(f"{where}: a {key} entry is not in 'orders'")
            elif key == "group" and val not in KNOWN_GROUPS:
                errors.append(f"{where}: unknown construction group {val!r} "
                              f"(known: {sorted(KNOWN_GROUPS)})")

    for where, raw in _configured_orders(cfg, ctx):
        _order_slots(raw, errors, where)

    for key, forms in cfg.get("quantifiers", {}).items():
        try:
            float(key)
        except (TypeError, ValueError):
            errors.append(f"{ctx} quantifier key {key!r} is not a numeric string")
        if not isinstance(forms, list):
            errors.append(f"{ctx} quantifier {key!r} value must be a list")

    return errors


#: The keys of ``phrase`` in ``spoken.json``.
SPOKEN_PHRASE_KEYS: FrozenSet[str] = frozenset({
    "articles", "before", "before_minutes", "fractions", "half",
    "hour_endings", "hour_gender", "noon_fractions", "on_the_hour",
    "ordinal", "table"})
#: The keys of an entry of ``phrase.table`` and ``digits.table``.
SPOKEN_ENTRY_KEYS: FrozenSet[str] = frozenset({
    "at", "from", "to", "text", "named", "n", "n_case", "n_gender",
    "hour_case", "hour_texts", "ord_case", "refuse_hour", "refuse_next"})
#: The keys of ``digits`` in ``spoken.json``.
SPOKEN_DIGITS_KEYS: FrozenSet[str] = frozenset({
    "bare_hours", "hour_case", "hour_prefix", "hour_word", "hour_word_24h",
    "hour_word_clocks", "hour_word_minutes", "hour_zero_24h", "minute_and",
    "minute_noun", "minute_zero", "refuse_hours", "refuse_minutes", "table",
    "whole_hour"})
#: The keys of ``at_form`` in ``spoken.json``.
SPOKEN_AT_KEYS: FrozenSet[str] = frozenset({
    "templates", "hour_words", "digits", "entries", "refuse_minutes"})
#: The keys of ``at_date`` in ``spoken.json``.
SPOKEN_AT_DATE_KEYS: FrozenSet[str] = frozenset({
    "templates", "case", "weekdays", "months", "day_endings"})
#: The fields that a template of ``at_date`` can name.
SPOKEN_DATE_FIELDS: FrozenSet[str] = frozenset({"date", "Date", "weekday"})
#: The fields that a date can have, as ``at_date`` and ``date_time`` name them.
SPOKEN_DATE_SHAPES: FrozenSet[str] = frozenset({
    "weekday", "weekday day", "weekday day month", "day",
    "day month", "month", "month year", "year"})


def _at_date_errors(at_date: dict) -> List[str]:
    """The errors in one ``at_date`` block."""
    errors = [f"unknown at_date key {key!r}"
              for key in at_date if key not in SPOKEN_AT_DATE_KEYS]
    if "templates" not in at_date:
        errors.append("at_date has no templates")
    errors.extend(f"at_date.{key} has {len(at_date[key])} names, not {count}"
                  for key, count in (("weekdays", 7), ("months", 12))
                  if key in at_date and len(at_date[key]) != count)
    for shape, template in at_date.get("templates", {}).items():
        where = f"at_date.templates {shape!r}"
        if shape not in SPOKEN_DATE_SHAPES:
            errors.append(f"at_date.templates has unknown shape {shape!r}")
        forms = template if isinstance(template, dict) else {"default": template}
        if "default" not in forms:
            errors.append(f"{where} has no 'default'")
        errors.extend(f"{where} key {key!r} is not a number"
                      for key in forms if key != "default" and not key.isdecimal())
        errors.extend(f"{where} has unknown field {field!r}"
                      for text in forms.values()
                      for _, field, _, _ in Formatter().parse(text)
                      if field is not None and field not in SPOKEN_DATE_FIELDS)
    return errors


def validate_spoken(rules: dict, lang: str) -> List[str]:
    """The errors in the phrase, table, ``at_form``, ``at_date`` and ``date_time``
    keys of one ``spoken.json``."""
    errors: List[str] = []
    # A region with the data of another region holds its tag, not a block.
    regions = {tag: region for tag, region in rules.get("regions", {}).items()
               if isinstance(region, dict)}
    for tag, block in {lang: rules, **regions}.items():
        ctx = f"[{tag}]"
        phrase = block.get("phrase", {})
        at_form = block.get("at_form", {})
        errors.extend(f"{ctx} unknown phrase key {key!r}"
                      for key in phrase if key not in SPOKEN_PHRASE_KEYS)
        for where, digits in (("digits", block.get("digits", {})),
                              ("at_form.digits", at_form.get("digits", {}))):
            errors.extend(f"{ctx} unknown {where} key {key!r}"
                          for key in digits if key not in SPOKEN_DIGITS_KEYS)
        errors.extend(f"{ctx} unknown at_form key {key!r}"
                      for key in at_form if key not in SPOKEN_AT_KEYS)
        if "at_form" in block and "default" not in at_form.get("templates", {}):
            errors.append(f"{ctx} at_form.templates has no 'default'")
        texts = {entry["text"]
                 for entry in {**rules, **block}.get("phrase", {}).get("table", ())}
        for text, changes in at_form.get("entries", {}).items():
            if text not in texts:
                errors.append(f"{ctx} at_form entry {text!r} is not in phrase.table")
            errors.extend(f"{ctx} at_form entry {text!r} has unknown key {key!r}"
                          for key in changes if key not in SPOKEN_ENTRY_KEYS)
            errors.extend(f"{ctx} at_form entry {text!r} hour_texts {hour!r} is null"
                          for hour, form in changes.get("hour_texts", {}).items()
                          if form is None)
        if "at_date" in block:
            errors.extend(f"{ctx} {error}" for error in _at_date_errors(block["at_date"]))
        errors.extend(f"{ctx} date_time has unknown shape {shape!r}"
                      for shape in block.get("date_time", {})
                      if shape not in SPOKEN_DATE_SHAPES | {"day word"})
        for style, table in (("phrase", phrase.get("table", ())),
                             ("digits", block.get("digits", {}).get("table", ())),
                             ("at_form.digits",
                              at_form.get("digits", {}).get("table", ()))):
            errors.extend(f"{ctx} {style}.table entry {n} has unknown key {key!r}"
                          for n, entry in enumerate(table) for key in entry
                          if key not in SPOKEN_ENTRY_KEYS)
            errors.extend(f"{ctx} {style}.table entry {n} hour_texts {hour!r} is null"
                          for n, entry in enumerate(table)
                          for hour, form in entry.get("hour_texts", {}).items()
                          if form is None)
    return errors


def _slot_reachable(name: str, spec) -> bool:
    """Whether a required slot / connector name has backing vocabulary in *spec*."""
    if name.isupper():
        if name in NUMERIC_SLOTS or name in _NON_VOC_SLOTS:
            return True
        if name in CONNECTOR_SLOTS:
            return bool(spec.connectors.get(CONNECTOR_SLOTS[name]))
        if name == "CAL_MONTH":
            return bool(spec.calendar_months)
        if name in DUAL_UNIT_SLOTS:
            return bool(spec.scope_units) or bool(spec.units)
        attr = SLOT_VOCAB_ATTR.get(name)
        if attr is None:
            return True  # slot the matcher binds without locale vocab
        return bool(getattr(spec, attr))
    # a lowercase connector literal binds ``spec.connectors[name]``
    return bool(spec.connectors.get(name))


def validate_reachability(spec, cfg: dict, lang: str) -> List[str]:
    """Findings for orders that name a slot or connector with no vocabulary.

    Optional slots and the optional connectors of the shared base grammar are
    exempt.  Any other missing or empty ``.voc`` is a defect: dead data that
    silently disables a construction, or a typo in a connector name.
    """
    errors: List[str] = []
    ctx = f"[{lang}]"
    for where, raw in _configured_orders(cfg, ctx):
        missing = [name for name, optional in _order_slots(raw, [], where)
                   if not _slot_reachable(name, spec)
                   and not (optional and (name.isupper()
                                          or name in _SHARED_CONNECTORS))]
        if missing:
            errors.append(f"{where}: unreachable -- no vocabulary for "
                          f"{', '.join(sorted(set(missing)))}")

    # a declared marker positionality is dead unless the locale actually ships
    # the role's marker surfaces (``marker_<role>.voc``): a ``post``/``affix``
    # ``until`` with no ``marker_until`` vocabulary can never fire.
    for role, pos in cfg.get("positions", {}).items():
        if role in KNOWN_POSITION_ROLES and pos in KNOWN_POSITIONS \
                and not spec.connectors.get(role):
            errors.append(f"{ctx} positions[{role!r}]={pos!r}: unreachable -- "
                          f"no marker_{role} vocabulary in this locale")
    return errors


def validate(cfg: dict, lang: str, spec=None) -> None:
    """Validate a locale, raising :class:`LocaleSchemaError` on any finding.

    ``spec`` is a loaded :class:`LangSpec`; when given, reachability is checked
    too.  The loader passes it, so every load is LOUDLY validated.
    """
    errors = validate_config(cfg, lang)
    if spec is not None:
        errors += validate_reachability(spec, cfg, lang)
    if errors:
        raise LocaleSchemaError(lang, errors)
