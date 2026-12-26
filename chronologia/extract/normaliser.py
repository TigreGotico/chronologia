"""Temporal-lemma normalisation: pure ``Token -> Token``.

The lemma map of the locale gives the canonical surface of an inflected form
(``tygodni -> tydzien``).

Numbers pass through untouched -- morphology never rewrites a numeral.
Only ``Token.text`` changes; ``Token.raw`` is preserved for remainder
reconstruction.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Tuple

from chronologia.extract.model import LangSpec, Token


class TemporalNormaliser:
    """Configured once from a :class:`LangSpec`."""

    def __init__(self, spec: LangSpec):
        self.lemmas = spec.lemmas

    def normalise_token(self, token: Token) -> Token:
        if token.is_number:
            return token
        if token.text in self.lemmas:
            return replace(token, text=self.lemmas[token.text])
        return token

    def normalise(self, tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
        return tuple(self.normalise_token(t) for t in tokens)
