"""Language-tag resolution: every public entry point reads a tag through here."""
from __future__ import annotations

import os
from functools import lru_cache

from linguatag import (LanguageTagError, closest_lang, default_member,
                       macrolanguage_members, parse_tag, standardize_lang)

_LOCALE_DIR = os.path.join(os.path.dirname(__file__), "locale")


@lru_cache(maxsize=None)
def locales(marker: str) -> frozenset:
    """Locale directories that ship the file ``marker``."""
    return frozenset(d for d in os.listdir(_LOCALE_DIR)
                     if os.path.exists(os.path.join(_LOCALE_DIR, d, marker)))


def _served_by(language: str, available: frozenset):
    """The shipped locale that serves ``language``, or ``None``.

    A locale of a macrolanguage serves only its default member: ``mwr``
    serves ``rwr``, not ``dhd``, as ``ar`` serves ``arb`` and not ``arz``.
    """
    if language in available:
        return language
    near = closest_lang(language, available, max_distance=0,
                        within_language=True)
    if near is not None and (language not in macrolanguage_members(near)
                             or default_member(near) == language):
        return near
    member = default_member(language)  # no -> nb
    if member in available:
        return member
    return next((m for m in sorted(available)
                 if default_member(m) == language), None)


@lru_cache(maxsize=4096)
def resolve_tag(tag: str, marker: str = "lang.json") -> str:
    """The lower-case ``<locale>[-<region>]`` key of any spelling of a tag.

    ``<locale>`` is the shipped locale directory that serves the language
    (``iw`` -> ``he``, ``tl`` -> ``fil``, ``no`` -> ``nb``). When the language
    has none, the first subtag that the caller wrote is used, so ``ar-arz``
    reads as ``ar`` and a bare ``arz`` is refused. Script, variant and
    extension subtags drop out; a region stays, because region tables key on
    it (``en-GB-SoniaNeural`` -> ``en-gb``). A tag that names no language
    keeps its own lower-case spelling, so the caller refuses it.
    """
    spelled = tag.strip().replace("_", "-").lower()
    try:
        parsed = parse_tag(standardize_lang(tag), strict=False)
    except LanguageTagError:
        return spelled
    language = (parsed.language or "und").lower()
    available = locales(marker)
    own = spelled.partition("-")[0]
    language = _served_by(language, available) \
        or (own if own in available else language)
    return language if parsed.region is None \
        else f"{language}-{parsed.region.lower()}"
