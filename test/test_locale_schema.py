"""Schema + linter for the locale grammar (``lang.json`` + ``*.voc``).

Three layers:

* **schema unit tests** -- the derived checker itself catches the defect
  classes it claims to (unknown slot, malformed optional syntax, non-numeric
  quantifier key, unknown group/construction, an unreachable order);
* **every shipped locale validates** -- all 40 locales pass
  :func:`chronologia.extract.schema.validate` (structural + reachability),
  loudly, one parametrised case per locale;
* **the linter** -- deeper data-quality checks reported as per-locale failures:
  duplicate surfaces within a ``.voc``, surfaces that normalise to empty, and
  placeholder-English left in a non-English ``period_part_*`` file (the
  early/mid/late bug class).
"""
import glob
import json
import os
from pathlib import Path

import pytest
from ovos_spec_tools import LocaleResources, expand, read_resource_file

from chronologia.extract.loader import LOCALE_DIR, load_lang_spec
from chronologia.extract.schema import (KNOWN_GROUPS, SLOT_ALPHABET,
                                        LocaleSchemaError, validate,
                                        validate_config, validate_reachability,
                                        validate_spoken)

LOCALES = sorted(os.path.basename(os.path.dirname(f))
                 for f in glob.glob(os.path.join(LOCALE_DIR, "*", "lang.json")))
REFERENCE = "en"


def _cfg(lang):
    with open(os.path.join(LOCALE_DIR, lang, "lang.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _voc_surfaces(lang, base, vocab_map):
    """Expanded, lower-cased surfaces of ``<lang>/<base>.voc`` (empty if absent)."""
    path = Path(LOCALE_DIR) / lang / (base + ".voc")
    if not path.exists():
        return []
    out = []
    for template in read_resource_file(path):
        for sample in expand(template, vocab_map):
            out.append(sample.lower())
    return out


# --------------------------------------------------------------------------- #
# schema unit tests -- the checker catches what it claims to
# --------------------------------------------------------------------------- #

def test_slot_alphabet_derived_from_matcher():
    # a non-trivial alphabet, read live from matcher._bind, covering a spread
    # of slot families so a matcher rename can never silently shrink it
    assert len(SLOT_ALPHABET) >= 40
    for slot in ("MONTH", "NUM", "SEASON", "ERANAME", "PERIOD", "ANCHOR_DAY"):
        assert slot in SLOT_ALPHABET


def test_unknown_slot_is_flagged():
    cfg = {"constructions": {"named_day": {"orders": ["BOGUS_SLOT"]}}}
    errs = validate_config(cfg, "xx")
    assert any("unknown slot 'BOGUS_SLOT'" in e for e in errs)


def test_malformed_optional_suffix_is_flagged():
    cfg = {"constructions": {"named_day": {"orders": ["MO?NTH DAY"]}}}
    errs = validate_config(cfg, "xx")
    assert any("malformed optional suffix" in e for e in errs)


def test_non_numeric_quantifier_key_is_flagged():
    cfg = {"quantifiers": {"lots": ["many"]}}
    errs = validate_config(cfg, "xx")
    assert any("not a numeric string" in e for e in errs)


def test_unknown_number_fold_key_is_flagged():
    errs = validate_config({"number_fold": {"word_numbres": {}}}, "xx")
    assert errs == ["[xx] unknown number_fold key 'word_numbres'"]


def test_misspelt_number_fold_row_key_is_flagged():
    cfg = {"number_fold": {
        "compounds": [{"heads": {"a": "a"}, "tail": ["b"]}],
        "fraction_counts": [{"word": "halv", "value": 0.5, "uint": "timme"}]}}
    assert validate_config(cfg, "xx") == [
        "[xx] number_fold compounds row has unknown key 'tail'",
        "[xx] number_fold compounds row lacks 'tails'",
        "[xx] number_fold fraction_counts row has unknown key 'uint'"]


def test_number_fold_row_takes_a_source():
    cfg = {"number_fold": {"phrase_numbers": [
        {"words": "een paar", "value": 2, "source": "Van Dale"}]}}
    assert validate_config(cfg, "xx") == []


def test_number_fold_with_hook_is_flagged():
    cfg = {"number_fold": {}, "hook": "a.b:c"}
    assert any("replaces 'hook'" in e for e in validate_config(cfg, "xx"))


def test_unknown_spoken_keys_are_flagged():
    rules = {
        "phrase": {"tabel": [], "table": [{"at": [0], "text": "{hour}"},
                                          {"at": [30], "text": "pol {next}",
                                           "endings": [["ť", "tej"]]}]},
        "digits": {"table": [{"zero": "nula", "text": "{hour}"}]},
        "regions": {"xx-YY": {"phrase": {"endings": []}}}}
    assert validate_spoken(rules, "xx") == [
        "[xx] unknown phrase key 'tabel'",
        "[xx] phrase.table entry 1 has unknown key 'endings'",
        "[xx] digits.table entry 0 has unknown key 'zero'",
        "[xx-YY] unknown phrase key 'endings'"]


def test_unknown_keys_of_the_at_form_are_flagged():
    phrase = {"table": [{"at": [0], "text": "{hour}"}]}
    rules = {
        "phrase": phrase,
        "at_form": {"templates": {"noon": "at {}"}, "refuse_minute": [1],
                    "entries": {"{hour}": {"case": "locative"},
                                "half {next}": {"text": None}},
                    "digits": {"table": [{"at": [0], "txt": "{hour}"}]}},
        "regions": {"xx-YY": {"at_form": {"template": {"default": "at {}"}}},
                    "xx-ZZ": {"at_form": {"templates": {"default": "at {}"},
                                          "entries": {"{hour}": {}}}}}}
    assert validate_spoken(rules, "xx") == [
        "[xx] unknown at_form key 'refuse_minute'",
        "[xx] at_form.templates has no 'default'",
        "[xx] at_form entry '{hour}' has unknown key 'case'",
        "[xx] at_form entry 'half {next}' is not in phrase.table",
        "[xx] at_form.digits.table entry 0 has unknown key 'txt'",
        "[xx-YY] unknown at_form key 'template'",
        "[xx-YY] at_form.templates has no 'default'"]


@pytest.mark.parametrize("path", sorted(Path(LOCALE_DIR).glob("*/spoken.json")),
                         ids=lambda path: path.parent.name)
def test_every_spoken_file_has_known_keys(path):
    rules = json.loads(path.read_text(encoding="utf-8"))
    assert validate_spoken(rules, path.parent.name) == []


def test_unknown_construction_group_is_flagged():
    cfg = {"constructions": {"named_day": {"orders": ["DAY_WORD"],
                                           "group": "made_up"}}}
    errs = validate_config(cfg, "xx")
    assert any("unknown construction group" in e for e in errs)


def test_unknown_construction_name_is_flagged():
    cfg = {"constructions": {"not_a_construction": {"orders": ["NUM"]}}}
    errs = validate_config(cfg, "xx")
    assert any("unknown construction name" in e for e in errs)


def test_unknown_top_level_key_is_flagged():
    assert any("unknown top-level key 'wat'" in e
               for e in validate_config({"wat": 1}, "xx"))


def test_reachability_flags_missing_vocabulary():
    # en genuinely has no archon vocabulary competitor problem, but a locale
    # declaring an archon order with no archon_*.voc is dead: build such a case
    spec = load_lang_spec("en")
    cfg = {"constructions": {"deep_time": {"orders": ["NUM SCALE year_word ago"]}}}
    from dataclasses import replace
    stripped = replace(spec, scales={})       # remove the SCALE vocabulary
    errs = validate_reachability(stripped, cfg, "en")
    assert any("unreachable" in e and "SCALE" in e for e in errs)


def test_reachability_flags_optional_connector_without_vocabulary():
    spec = load_lang_spec("en")
    cfg = {"constructions": {"clock_time": {"orders": ["at? ofd? HOUR"]}}}
    errs = validate_reachability(spec, cfg, "en")
    assert any("unreachable" in e and "ofd" in e for e in errs)


def test_optional_shared_connector_may_lack_vocabulary():
    # "article?" is a base-grammar connector; a language without articles
    # shares the order and ships no article vocabulary
    from dataclasses import replace
    spec = load_lang_spec("en")
    stripped = replace(spec, connectors={k: v for k, v in spec.connectors.items()
                                         if k != "article"})
    cfg = {"constructions": {"weekend_ref": {"orders": ["article? WEEKEND"]}}}
    assert validate_reachability(stripped, cfg, "en") == []


@pytest.mark.parametrize("section", ["override", "extend"])
def test_base_grammar_orders_are_checked(section):
    spec = load_lang_spec("en")
    for order, expected in (("REL_MARKER WEEKDAYY", "unknown slot 'WEEKDAYY'"),
                            ("ofd WEEKDAY", "no vocabulary for ofd"),
                            ("ofd? WEEKDAY", "no vocabulary for ofd")):
        cfg = {"base_grammar": {section: {"weekday_ref": [order]}}}
        errs = validate_config(cfg, "en") + validate_reachability(spec, cfg, "en")
        assert any(expected in e and section in e for e in errs), (order, errs)


def test_positions_unknown_role_is_flagged():
    errs = validate_config({"positions": {"nope": "post"}}, "xx")
    assert any("unknown marker role 'nope'" in e for e in errs)


def test_positions_unknown_position_is_flagged():
    errs = validate_config({"positions": {"until": "sideways"}}, "xx")
    assert any("unknown position 'sideways'" in e for e in errs)


def test_positions_reachability_flags_missing_marker_vocab():
    # declaring until=affix without any marker_until.voc surface is dead data
    spec = load_lang_spec("en")
    from dataclasses import replace
    stripped = replace(spec, connectors={k: v for k, v in spec.connectors.items()
                                          if k != "until"})
    errs = validate_reachability(stripped, {"positions": {"until": "affix"}}, "en")
    assert any("positions['until']" in e and "unreachable" in e for e in errs)


def test_hu_declares_affix_and_post_positions():
    # the flipped Hungarian exceptions: -ig is an affix until, óta a postposed
    # since, both first-class facts on the loaded spec
    spec = load_lang_spec("hu")
    assert spec.positions.get("until") == "affix"
    assert spec.positions.get("since") == "post"


def test_validate_raises_loudly_with_context():
    with pytest.raises(LocaleSchemaError) as exc:
        validate({"constructions": {"named_day": {"orders": ["NOPE"]}}}, "xx")
    assert exc.value.lang == "xx" and exc.value.errors


# --------------------------------------------------------------------------- #
# every shipped locale validates (structural + reachability), loudly
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("lang", LOCALES)
def test_locale_validates(lang):
    # load_lang_spec itself runs validate(); calling it here surfaces the exact
    # findings in the assertion message rather than a bare load traceback
    spec = load_lang_spec(lang)
    errors = validate_config(_cfg(lang), lang)
    errors += validate_reachability(spec, _cfg(lang), lang)
    assert not errors, "\n".join(errors)


# --------------------------------------------------------------------------- #
# linter -- data-quality defects reported per locale
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("lang", LOCALES)
def test_no_duplicate_or_empty_surfaces(lang):
    vocab_map = LocaleResources(LOCALE_DIR).vocabularies(lang)
    defects = []
    for path in sorted(glob.glob(os.path.join(LOCALE_DIR, lang, "*.voc"))):
        base = os.path.basename(path)[:-len(".voc")]
        surfaces = _voc_surfaces(lang, base, vocab_map)
        seen, dups = set(), set()
        for s in surfaces:
            (dups if s in seen else seen).add(s)
        if dups:
            defects.append(f"{base}.voc duplicate surface(s): {sorted(dups)}")
        if any(not s.strip() for s in surfaces):
            defects.append(f"{base}.voc has surface(s) normalising to empty")
    assert not defects, "\n".join(defects)


@pytest.mark.parametrize("lang", [l for l in LOCALES if l != REFERENCE])
def test_no_english_placeholder_period_parts(lang):
    # the early/mid/late bug class: a non-English period_part_*.voc left byte-
    # identical to English is almost never a real cognate set (unlike unit
    # abbreviations "min"/"sec", which legitimately coincide across languages,
    # so this heuristic is deliberately scoped to period_part_* only)
    en_vocab = LocaleResources(LOCALE_DIR).vocabularies(REFERENCE)
    vocab_map = LocaleResources(LOCALE_DIR).vocabularies(lang)
    suspects = []
    for path in sorted(glob.glob(os.path.join(LOCALE_DIR, lang, "period_part_*.voc"))):
        base = os.path.basename(path)[:-len(".voc")]
        mine = set(_voc_surfaces(lang, base, vocab_map))
        theirs = set(_voc_surfaces(REFERENCE, base, en_vocab))
        if mine and theirs and mine == theirs:
            suspects.append(f"{base}.voc identical to en: {sorted(mine)}")
    assert not suspects, "\n".join(suspects)


# --------------------------------------------------------------------------- #
# regression probes -- de-duplicating a .voc must never drop its surface
# (locks the surfaces whose files had duplicate lines removed)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("lang,attr,surface", [
    ("ro", "seasons", "toamna"),        # autumn (also the diacritic "toamnă")
    ("ro", "seasons", "vara"),          # summer
    ("ro", "seasons", "iarna"),         # winter
    ("sk", "units", "hodín"),           # hour (genitive plural)
    ("an", "scales", "millons"),        # million (Aragonese)
    ("bg", "rel_markers", "тази"),      # "this" (feminine)
    ("oc", "rel_markers", "aqueste"),   # "this" (Occitan)
])
def test_deduped_surface_still_binds(lang, attr, surface):
    assert surface in getattr(load_lang_spec(lang), attr)


def test_deduped_connectors_still_bind():
    assert "olympiads" in load_lang_spec("en").connectors.get("olympiad")


def test_deduped_era_year_ref_surface_retained():
    # era_year_ref.voc is read by the eras subsystem, not the span loader, so
    # assert the surface survived the de-duplication at the file level
    surfaces = {ln.strip().lower() for ln in
                (Path(LOCALE_DIR) / "fr" / "era_year_ref.voc")
                .read_text(encoding="utf-8").splitlines() if ln.strip()}
    assert "l'an" in surfaces


def test_a_misspelt_digits_key_is_flagged():
    rules = {"digits": {"minute_zeros": "nula"},
             "at_form": {"templates": {"default": "v {}"},
                         "digits": {"refuse_hour": [0, 21]}}}
    assert validate_spoken(rules, "xx") == [
        "[xx] unknown digits key 'minute_zeros'",
        "[xx] unknown at_form.digits key 'refuse_hour'"]


def test_unknown_names_of_the_date_forms_are_flagged():
    rules = {"at_date": {"template": {}, "templates": {
                 "day month": "il {date}", "month day": "il {date}",
                 "day": {"8": "l'{date}"}}},
             "date_time": {"day word": " ", "weekday": ", ", "date": ", "}}
    assert validate_spoken(rules, "xx") == [
        "[xx] unknown at_date key 'template'",
        "[xx] at_date.templates has unknown shape 'month day'",
        "[xx] at_date.templates 'day' has no 'default'",
        "[xx] date_time has unknown shape 'date'"]


def test_wrong_values_of_the_date_forms_are_flagged():
    rules = {
        "phrase": {"table": [{"text": "{hour}", "hour_texts": {"1": None}}]},
        "at_form": {"templates": {"default": "at {}"},
                    "entries": {"{hour}": {"hour_texts": {"12": None}}}},
        "at_date": {"weekdays": ["on Monday"], "months": ["May"], "templates": {
            "day": "on {dat}", "weekday month": "in {date}",
            "weekday": {"5": "no {weekday}", "sat": "no {day}",
                        "default": "na {weekday}"}}},
        "regions": {"xx-YY": {"at_date": {"case": "genitive"}}}}
    assert validate_spoken(rules, "xx") == [
        "[xx] at_form entry '{hour}' hour_texts '12' is null",
        "[xx] at_date.weekdays has 1 names, not 7",
        "[xx] at_date.months has 1 names, not 12",
        "[xx] at_date.templates 'day' has unknown field 'dat'",
        "[xx] at_date.templates has unknown shape 'weekday month'",
        "[xx] at_date.templates 'weekday' key 'sat' is not a number",
        "[xx] at_date.templates 'weekday' has unknown field 'day'",
        "[xx] phrase.table entry 0 hour_texts '1' is null",
        "[xx-YY] at_date has no templates"]
