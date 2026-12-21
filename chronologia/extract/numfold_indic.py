# -*- coding: utf-8 -*-
"""Pre-pass for Hindi.

numtag reads the spelled Hindi numbers (see ``NUMTAG_LANGS`` in
:mod:`chronologia.extract.numlayer`).  Four passes compose into
:data:`fold_hi`, in this order:

* the **Devanagari digit** pass, which rewrites a numeral written in the native
  digits to its ASCII spelling so a slot bound by a digit pattern (the ``CLOCK``
  literal, the ISO and slash dates) reads ``१५:३०`` exactly as it reads
  ``15:30``;
* the **number** pass, which folds each numtag mention into one number token
  (:func:`chronologia.extract.numlayer.fold`), except the words the date
  grammar reads as words (:func:`_date_claims`);
* the **कल** pass, which reads the direction of कल (yesterday or tomorrow)
  from the tense of a verb after it ("कल की दावत कैसी थी" is yesterday,
  "कल की दावत में आना ज़रूर" is tomorrow).  Source: native answer,
  chronologia#1484 (comment 7209012484).  The verb lists are the locale files
  ``marker_tense_past.voc`` and ``marker_tense_future.voc``;
* the **holiday genitive** pass, which hides a holiday name that का, की or
  के follows.  The genitive makes the name an attribute of the next noun
  ("क्रिसमस के गीत", Christmas songs) or of a written eve form that the
  native answer rejects ("क्रिसमस की पूर्व संध्या"), not a date.

Hindi nouns counted by a numeral take the OBLIQUE case, which for the -आ stems
is a plain -ए ("दो घंटे", "तीन हफ़्ते"); that is a fact of the noun and lives in
the ``unit_*.voc`` surfaces, not here.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Callable, Tuple

from ovos_spec_tools import read_resource_file

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import reindex
from chronologia.extract.numlayer import (DateWords, count_words, fold,
                                          locale_words)

# ---------------------------------------------------------------------------
# Devanagari digits.  ०-९ (U+0966..U+096F) are ordinary decimal digits and are
# used interchangeably with the ASCII ones in Hindi writing; CLDR 47 ships the
# locale with the ASCII default, so the native spelling is folded to it.
# Source: Unicode 16.0, Devanagari block chart (U+0900), DIGIT ZERO..NINE.
# ---------------------------------------------------------------------------
_DEV_DIGITS = str.maketrans({chr(0x0966 + d): str(d) for d in range(10)})


def _devanagari_digits(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Rewrite a token containing Devanagari digits to its ASCII spelling."""
    out, changed = [], False
    for t in tokens:
        folded = t.text.translate(_DEV_DIGITS)
        if folded == t.text:
            out.append(t)
            continue
        out.append(Token(text=folded, raw=t.raw, index=t.index,
                         is_number=t.is_number,
                         value=int(folded) if folded.isdigit() else t.value,
                         char_start=t.char_start, char_end=t.char_end))
        changed = True
    return reindex(out) if changed else tokens



def _compose(*passes: Callable) -> Callable:
    def run(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
        for p in passes:
            tokens = p(tokens)
        return tokens
    return run


_HI_DIR = Path(__file__).resolve().parent.parent / "locale" / "hi"


def _surfaces(name: str) -> frozenset:
    return frozenset(read_resource_file(_HI_DIR / name))


_PAST_VERBS = _surfaces("marker_tense_past.voc")
_FUTURE_VERBS = _surfaces("marker_tense_future.voc")
_FUTURE_SUFFIXES = tuple(_surfaces("marker_tense_future_suffix.voc"))
_PROSPECTIVE = _surfaces("marker_tense_prospective.voc")
_PROSPECTIVE_STEM = tuple(_surfaces("marker_tense_prospective_stem.voc"))
_PRESENT_AUX = _surfaces("marker_tense_present_aux.voc")
_NECESSITY = _surfaces("marker_tense_necessity.voc")
_INFINITIVE_SUFFIX = tuple(_surfaces("marker_tense_infinitive_suffix.voc"))
_DATIVE = _surfaces("marker_tense_dative.voc")
_AGENT = _surfaces("marker_tense_agent.voc")
_PROGRESSIVE = _surfaces("marker_tense_progressive.voc")
_PREPARATION = _surfaces("marker_tense_preparation.voc")
_AVERT = _surfaces("marker_tense_avert.voc")
_PERFECTIVE = _surfaces("marker_tense_perfective.voc")
_NOUN_LINK = _surfaces("marker_relative.voc") | _surfaces("marker_noun_link.voc")
_READY = _surfaces("marker_tense_ready.voc")
_MAKE_READY = _surfaces("marker_tense_make_ready.voc")
_DAYPARTS = frozenset(
    w for part in ("morning", "afternoon", "evening", "night")
    for w in _surfaces(f"daypart_{part}_hi.voc"))
_ON = _surfaces("marker_on.voc")
_SPAN_MARKERS = _surfaces("marker_since.voc") | _surfaces("marker_until.voc")
#: the named_day surfaces the pass writes for कल; one line in each file.
_YESTERDAY = next(iter(_surfaces("named_day_-1.voc")))
_TOMORROW = next(iter(_surfaces("named_day_1.voc")))


#: कल is also the noun "ease, peace, relief" (en.wiktionary.org, entry "कल",
#: etymology 4), as in "दिल को कल नहीं पड़ रही थी".  A form of पड़ना right
#: after कल (or after its नहीं) marks that noun.
_EASE_VERBS = frozenset(("पड़", "पड़ा", "पड़ी", "पड़े", "पड़ता", "पड़ती",
                         "पड़ते", "पड़ना"))


def _is_ease_noun(tokens: Tuple[Token, ...], i: int) -> bool:
    j = i + 1
    if j < len(tokens) and tokens[j].text == "नहीं":
        j += 1
    return j < len(tokens) and tokens[j].text in _EASE_VERBS


_GENITIVE = frozenset(("का", "की", "के"))
_JOINED = tuple(stem + p for stem in _PROSPECTIVE_STEM for p in _PROSPECTIVE)


def _is_prospective(words) -> bool:
    """A verb stem in -ने, वाला and a present auxiliary: "about to".

    The suffix is written apart ("जाने वाला हूँ") or joined ("जानेवाला हूँ").
    """
    for i in range(len(words) - 1):
        if words[i + 1] not in _PRESENT_AUX:
            continue
        w = words[i]
        if w.endswith(_JOINED) and w not in _JOINED:
            return True
        if w in _PROSPECTIVE and i and words[i - 1].endswith(_PROSPECTIVE_STEM):
            return True
    return False


def _clause(tokens: Tuple[Token, ...], i: int):
    """Start index and words of the clause around tokens[i]: punctuation and
    कि end it."""
    lo = i
    while lo and not tokens[lo].break_before and tokens[lo - 1].text != "कि":
        lo -= 1
    hi = i + 1
    while (hi < len(tokens) and not tokens[hi].break_before
           and tokens[hi].text != "कि"):
        hi += 1
    return lo, tuple(t.text for t in tokens[lo:hi])


def _is_necessity(tokens: Tuple[Token, ...], i: int) -> bool:
    """चाहिए without a past auxiliary, or a dative with an infinitive and है.

    Both must stand in the clause of कल, and an agent in ने there means a
    perfective past verb.  The infinitive is the noun ("खाना है", "कल का खाना
    है") unless the clause has a dative, and a genitive before it also marks
    the noun.
    """
    lo, words = _clause(tokens, i)
    if _AGENT.intersection(words):
        return False
    dative = any(w in _DATIVE for w in words)
    for j in range(i - lo + 1, len(words)):
        nxt = words[j + 1] if j + 1 < len(words) else ""
        w = words[j]
        if w in _NECESSITY and nxt not in _PAST_VERBS:
            return True
        if (dative and nxt in _PRESENT_AUX and w.endswith(_INFINITIVE_SUFFIX)
                and w not in _INFINITIVE_SUFFIX and words[j - 1] not in _GENITIVE):
            return True
    return False


def _is_progressive(tokens: Tuple[Token, ...], i: int) -> bool:
    """A present progressive ("जा रही है") with कल as its adverb.

    कल is an adverb when a day part (and को) or the verb's clause follows it
    directly.  A genitive or a relative pronoun after it makes कल part of a
    noun phrase ("कल का अख़बार", "कल जो हुआ"), and से or तक after कल or its
    day part opens or closes a span ("कल रात से").  A past participle or an
    agent in ने in the clause marks a past event.
    """
    j = i + 1
    if j < len(tokens) and tokens[j].text in _DAYPARTS:
        j += 1
        if j < len(tokens) and tokens[j].text in _ON:
            j += 1
    if j < len(tokens) and tokens[j].text in _GENITIVE | _NOUN_LINK | _SPAN_MARKERS:
        return False
    lo, words = _clause(tokens, i)
    if _PERFECTIVE.intersection(words) or _AGENT.intersection(words):
        return False
    return any(w in _PROGRESSIVE and words[k + 1] in _PRESENT_AUX
               for k, w in enumerate(words[:-1]) if k > i - lo)


def _is_prepared_for(tokens: Tuple[Token, ...], i: int) -> bool:
    """A genitive कल, "के लिए", a present auxiliary and a word of getting
    ready in one clause: "कल की बैठक के लिए ... तैयार कर ली हैं"."""
    if i + 1 >= len(tokens) or tokens[i + 1].text not in _GENITIVE:
        return False
    _, words = _clause(tokens, i)
    ready = any(w in _PREPARATION or (w in _READY and nxt in _MAKE_READY)
                for w, nxt in zip(words, words[1:] + ("",)))
    return "लिए" in words and ready and bool(_PRESENT_AUX.intersection(words))


def _is_averted(tokens: Tuple[Token, ...], i: int) -> bool:
    """A genitive कल and "से बचाने के लिए" in a present-tense clause: "कल
    की धूप से बचाने के लिए किसान फसल ढक रहे हैं".

    A perfective main verb ("हम दुकान में रुके") fits a hazard of either
    day, and its forms are an open set, so the clause must hold a present
    auxiliary and no agent in ने or past participle of होना.
    """
    if i + 1 >= len(tokens) or tokens[i + 1].text not in _GENITIVE:
        return False
    lo, words = _clause(tokens, i)
    if (not _PRESENT_AUX.intersection(words) or _AGENT.intersection(words)
            or _PERFECTIVE.intersection(words)):
        return False
    return any(words[k - 1:k + 3] == ("से", w, "के", "लिए")
               for k, w in enumerate(words) if k > i - lo + 1 and w in _AVERT)


_IRREALIS = frozenset(("होता", "होती", "होते", "होतीं"))
_CONJUNCTIONS = frozenset(("और", "तथा", "एवं"))


def _is_guarded(tokens: Tuple[Token, ...], i: int) -> bool:
    """A genitive कल whose noun is what a purpose clause protects an object
    in को from: "पौधों को कल की तेज़ धूप से बचाने के लिए माली ने जाली डाल दी".

    The precaution names what it protects, so the hazard has not come yet,
    whatever the tense of the main verb.  Without the object ("कल की बारिश
    से बचने के लिए हम रुके") the clause can tell of shelter from a past
    hazard, and _is_averted needs a present auxiliary.  Only transitive
    बचाने takes the object; a को before intransitive बचने marks a dative
    subject.  The noun of कल, with at most one modifier, must stand right
    before से: in "कल की बारिश से हुए नुकसान से बचाने" the hazard is damage
    already done.  A past contingent (देखा होता, Greaves 1921, §202) or अगर
    marks an unreal past, and a को before और belongs to another clause.
    """
    if i + 1 >= len(tokens) or tokens[i + 1].text not in _GENITIVE:
        return False
    lo, words = _clause(tokens, i)
    at = i - lo
    if words[0] == "अगर" or _IRREALIS.intersection(words):
        return False
    before = words[:at]
    for k in range(len(before) - 1, -1, -1):
        if before[k] in _CONJUNCTIONS:
            before = before[k + 1:]
            break
    if "को" not in before:
        return False
    return any(words[k:k + 4] in (("से", "बचाने", "के", "लिए"),
                                  ("से", "बचाव", "के", "लिए"))
               for k in (at + 3, at + 4))


def _kal_direction(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Rewrite कल to yesterday or tomorrow by the tense of the verbs after it.

    Only one tense may follow: no verb, or a verb of each tense, keeps the
    bare कल, which the locale refuses.  A hyphen after कल makes it the noun
    "machine, part" of a compound (कल-पुर्ज़े; en.wiktionary.org, entry
    "कल", etymology 3), never a day.
    """
    out, changed = list(tokens), False
    for i, t in enumerate(tokens):
        if t.text != "कल" or t.trailing_hyphen or _is_ease_noun(tokens, i):
            continue
        after = {tok.text for tok in tokens[i + 1:]}
        past = bool(after & _PAST_VERBS)
        future = bool(after & _FUTURE_VERBS) or _is_prospective(
            [tok.text for tok in tokens[i + 1:]]) or (
            not past and _is_necessity(tokens, i)
        ) or (
            not past and (_is_progressive(tokens, i)
                          or _is_prepared_for(tokens, i)
                          or _is_averted(tokens, i)
                          or _is_guarded(tokens, i))
        ) or any(
            w.endswith(s) and len(w) > len(s)
            for w in after for s in _FUTURE_SUFFIXES)
        if past != future:
            out[i] = replace(t, text=_YESTERDAY if past else _TOMORROW)
            changed = True
    return tuple(out) if changed else tokens


def _hindi_holiday_names() -> Tuple[Tuple[str, ...], ...]:
    path = Path(__file__).resolve().parent.parent / "holiday_data" / "i18n" / "well_known.tab"
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) == 3 and cells[1] == "hi":
            names.update(tuple(n.split()) for n in cells[2].split(";;"))
    return tuple(sorted(names, key=len, reverse=True))


_HOLIDAY_NAMES = _hindi_holiday_names()


def _holiday_genitive(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Hide a holiday name that a genitive postposition follows."""
    out, changed, texts = list(tokens), False, [t.text for t in tokens]
    i = 0
    while i < len(tokens):
        name = next((n for n in _HOLIDAY_NAMES
                     if tuple(texts[i:i + len(n)]) == n), None)
        if name is None:
            i += 1
            continue
        end = i + len(name)
        if end < len(tokens) and texts[end] in _GENITIVE:
            for j in range(i, end):
                out[j] = replace(tokens[j], text=tokens[j].text + "_attr")
            changed = True
        i = end
    return tuple(out) if changed else tokens


_DATE_WORDS = DateWords(lang="hi",
                        fractions=locale_words("hi", "clock_fraction_"),
                        counts=count_words("hi"))
_AGO = locale_words("hi", "marker_past")
_CLOCK_LANDMARKS = locale_words("hi", "clock_landmark_")


def _date_claims(tokens: Tuple[Token, ...]):
    """The numtag mentions the date grammar reads as words.

    पहले is the oblique of the ordinal पहला, and also the adverb "before,
    ago" of marker_past.voc ("तीन दिन पहले").  Source: en.wiktionary.org,
    entry "पहले".  डेढ़ and ढाई name the clock times 01:30 and 02:30 of the
    clock_landmark_*.voc files, but before a unit they are the counts 1.5 and
    2.5 ("ढाई दिन").
    """
    claimed = set()
    for i, t in enumerate(tokens):
        if t.mention is None:
            continue
        nxt = tokens[i + 1].text if i + 1 < len(tokens) else None
        if t.text in _AGO or (t.text in _CLOCK_LANDMARKS
                              and nxt not in _DATE_WORDS.counts.units):
            claimed.add(i)
    return claimed, set(), {}


def _numtag_fold(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return fold(tokens, _DATE_WORDS, extra=_date_claims)


fold_hi = _compose(_devanagari_digits, _numtag_fold, _kal_direction,
                   _holiday_genitive)
