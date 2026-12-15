"""Language-tag resolution: every public entry point reads a tag through here."""
from __future__ import annotations

import os
from functools import lru_cache

from linguatag import (LanguageTagError, closest_lang, default_member,
                       parse_tag, standardize_lang)

_LOCALE_DIR = os.path.join(os.path.dirname(__file__), "locale")


@lru_cache(maxsize=None)
def locales(marker: str) -> frozenset:
    """Locale directories that ship the file ``marker``."""
    return frozenset(d for d in os.listdir(_LOCALE_DIR)
                     if os.path.exists(os.path.join(_LOCALE_DIR, d, marker)))


@lru_cache(maxsize=4096)
def resolve_tag(tag: str, marker: str = "lang.json") -> str:
    """The lower-case ``<locale>[-<region>]`` key of any BCP-47 spelling.

    ``<locale>`` is the shipped locale directory that serves the language
    (``iw`` -> ``he``, ``tl`` -> ``fil``, ``no`` -> ``nb``).
    Script, variant and extension subtags drop out; a region stays, because
    region tables key on it (``en-GB`` -> ``en-gb``).  A language without a
    shipped locale, and a malformed tag, keep their own lower-case spelling, so the
    caller reports them as unsupported.
    """
    try:
        parsed = parse_tag(standardize_lang(tag))
    except LanguageTagError:
        return tag.strip().lower().replace("_", "-")
    language = (parsed.language or "und").lower()
    available = locales(marker)
    if language not in available:
        # Distance 0 reaches aliases (tl -> fil, cmn -> zh); the default member
        # serves a macrolanguage (no -> nb).  A dialect (arz) has no locale.
        member = closest_lang(language, available, max_distance=0,
                              within_language=True) or default_member(language)
        if member in available:
            language = member
    return language if parsed.region is None else f"{language}-{parsed.region.lower()}"
