"""The natural-language corpus contract, enforced across languages.

Every language that opts into span-native extraction ships a **corpus
package** ``test/nl_corpus_<code>/`` -- a directory of parametrised
``test_nl_*.py`` modules, each a real sentence a human would say asserting
the exact span, with expected values derived by hand (never pinned from the
engine).  This module is the structural guard over that convention:

* a corpus package is discovered by its directory name -- there is no
  hardcoded language list, so a new language family lands its package and is
  validated automatically, with zero edits here (parallel branches never
  conflict on this file);
* every discovered corpus collects **at least 100 test cases**;
* every non-reference corpus exposes a **semantic-parity block** -- a set of
  meaning-equivalent phrases (tomorrow, in two weeks, June 5th 2027, half
  past nine, 44 BC, ...) asserting the *same* spans the English reference
  corpus asserts.  That block is the cross-language contract: the same
  meaning resolves to the same span in every language.

The reference language (``en``) is exempt from the parity-block requirement
-- it *is* the reference the others are measured against.  Languages whose
locale predates this contract (no corpus package) are simply not discovered;
adding their package opts them in.
"""
import importlib.util
import os

import pytest
from ruling17 import moved

from benchmark.adapter import collect_package

_TEST_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_TEST_DIR)
_LOCALE_DIR = os.path.join(_REPO_ROOT, "chronologia", "locale")

#: the reference language; the parity blocks of every other corpus assert
#: the same spans this language's corpus does.
REFERENCE_LANG = "en"

#: minimum collected cases every corpus package must reach.
MIN_CASES = 100

#: minimum size of the shared semantic-parity block per non-reference corpus.
MIN_PARITY = 25


def _corpus_packages():
    """Discover ``nl_corpus_<code>`` packages under ``test/`` -> {code: path}."""
    out = {}
    for name in sorted(os.listdir(_TEST_DIR)):
        path = os.path.join(_TEST_DIR, name)
        if (name.startswith("nl_corpus_") and os.path.isdir(path)
                and os.path.exists(os.path.join(path, "__init__.py"))):
            out[name[len("nl_corpus_"):]] = path
    return out


_PACKAGES = _corpus_packages()
_LANGS = sorted(_PACKAGES)


def test_at_least_one_corpus_exists():
    # the reference corpus must always be present; without it there is no
    # contract to hold the others to.
    assert REFERENCE_LANG in _PACKAGES, \
        "the reference nl_corpus_en package is missing"


@pytest.mark.parametrize("lang", _LANGS)
def test_corpus_backs_a_real_locale(lang):
    assert os.path.exists(os.path.join(_LOCALE_DIR, lang, "lang.json")), \
        f"nl_corpus_{lang} has no matching locale/{lang}/lang.json"


@pytest.mark.parametrize("lang", _LANGS)
def test_corpus_has_enough_cases(lang):
    n, _ = collect_package(lang, _PACKAGES[lang])
    assert n >= MIN_CASES, \
        f"nl_corpus_{lang} collects only {n} cases (need >= {MIN_CASES})"


@pytest.mark.parametrize(
    "lang", [l for l in _LANGS if l != REFERENCE_LANG])
def test_non_reference_corpus_has_parity_block(lang):
    parity_file = os.path.join(_PACKAGES[lang], "parity.py")
    assert os.path.exists(parity_file), \
        f"nl_corpus_{lang} has no parity.py semantic-parity block"
    spec = importlib.util.spec_from_file_location(
        f"_parity_{lang}", parity_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    parity = getattr(mod, "PARITY")
    assert len(parity) >= MIN_PARITY, \
        (f"nl_corpus_{lang}.parity.PARITY has {len(parity)} cases "
         f"(need >= {MIN_PARITY})")


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parity_cases():
    """Every semantic-parity pair across every non-reference corpus.

    Yields ``(lang, a, b, anchor)`` tuples.  ``a`` and ``b`` are the two
    phrases of a parity pair; one is the native phrase, the other the English
    staple.  The corpus packages are historically inconsistent about which
    slot holds which (some ship ``(native, english)``, some
    ``(english, native)``), so the semantic guard below is deliberately
    order-agnostic and does not depend on the convention.
    """
    cases = []
    for lang in _LANGS:
        if lang == REFERENCE_LANG:
            continue
        pkg = _PACKAGES[lang]
        parity_file = os.path.join(pkg, "parity.py")
        corpus_file = os.path.join(pkg, "_corpus.py")
        if not (os.path.exists(parity_file) and os.path.exists(corpus_file)):
            continue
        pmod = _load_module(f"_parity_sem_{lang}", parity_file)
        cmod = _load_module(f"_corpus_sem_{lang}", corpus_file)
        anchor = getattr(cmod, "ANCHOR")
        for a, b in getattr(pmod, "PARITY"):
            cases.append((lang, a, b, anchor))
    return cases


_PARITY_CASES = _parity_cases()


def _span(text, lang, anchor):
    from chronologia import extract_timespan
    r = extract_timespan(text, lang, anchor)
    return None if r is None else (r[0].start, r[0].end)


@pytest.mark.parametrize(
    "lang,a,b,anchor", _PARITY_CASES,
    ids=[f"{c[0]}:{c[1]}|{c[2]}" for c in _PARITY_CASES])
def test_parity_pair_resolves_to_same_span(lang, a, b, anchor):
    """The semantic teeth of the parity contract.

    A parity pair is a native phrase and its English staple that *mean the
    same thing*; the contract is that they resolve to the **same span** --
    the same ``start`` AND the same ``end``, under the same anchor.  A
    language that returns garbage (or ``None``, or a different span) for a
    phrase it claims parity on must fail here, not slip through on a mere
    case count.

    The pair's slot order is not fixed across corpora, so we accept either
    assignment of (native, english): one side must parse under ``lang`` and
    the *other* under ``en`` to the identical span.  Garbage matches neither
    assignment and fails.
    """
    a_lang = _span(a, lang, anchor)
    b_en = _span(b, REFERENCE_LANG, anchor)
    b_lang = _span(b, lang, anchor)
    a_en = _span(a, REFERENCE_LANG, anchor)

    forward = a_lang is not None and a_lang == b_en
    reverse = b_lang is not None and b_lang == a_en
    assert forward or reverse, (
        f"parity broken for nl_corpus_{lang}: {a!r} / {b!r} do not resolve "
        f"to the same span.\n"
        f"  {a!r} as {lang} -> {a_lang}\n"
        f"  {b!r} as en     -> {b_en}\n"
        f"  {b!r} as {lang} -> {b_lang}\n"
        f"  {a!r} as en     -> {a_en}")


def test_parity_cases_were_discovered():
    # guard the guard: if discovery silently yields nothing, the semantic
    # test above would vacuously pass.  A real corpus set must produce cases.
    assert len(_PARITY_CASES) >= MIN_PARITY, \
        f"semantic-parity discovery collected only {len(_PARITY_CASES)} pairs"


def test_guard_flags_an_empty_corpus(tmp_path):
    """Adversarial test of the guard mechanism itself.

    A corpus package with no ``test_nl_*`` modules must collect zero cases
    and therefore trip the ``MIN_CASES`` threshold.
    """
    fake_pkg = tmp_path / "nl_corpus_fake"
    fake_pkg.mkdir()
    (fake_pkg / "__init__.py").write_text("")
    # deliberately no test_nl_*.py files inside -- this is the broken fixture

    n, _ = collect_package("fake", str(fake_pkg))

    assert n == 0
    assert n < MIN_CASES
