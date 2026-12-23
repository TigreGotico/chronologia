# -*- coding: utf-8 -*-
"""Dictionary scan of unspaced Han and kana text, for Chinese and Japanese.

Chinese and Japanese write no spaces between words, so the shared tokenizer
hands a whole clause over as ONE token.  This module cuts each Han or kana
token into the words the engine reads.

The scan goes left to right.  At each position it takes the longest
dictionary surface that starts there.  Characters where no surface starts
collect into one filler token per unmatched span.  A filler binds no slot:
its ``text`` starts with a private-use character that no vocabulary holds,
and its ``raw`` keeps the source characters for the remainder.

Han numeral characters form a third class.  Where no blocklist word and no
dictionary surface starts, a maximal run of the locale's numeral characters
becomes one word token, so the number fold sees ``二十五`` as one token.  The
run stops where a dictionary surface starts.

A unit word reads only directly after a numeral run or at the start of the
token, where a digit token can precede it.  Elsewhere it is filler, so the 天
of 天气 does not add a day to an offset before it.

A marker word directly after a unit word wins over a longer surface that
starts at the same place: in 三天后天气 the marker 后 binds to 三天, and 后天
("the day after tomorrow") does not read.

A numeral after 第 is an ordinal, not a count: the numeral run, or the digit
token after it, is filler.

A relative marker word (本, 下, 来, 今度) reads only directly before a week
word, or before a connector and a weekday word (今度の土曜日).  A week word
reads only directly after a relative marker.  Elsewhere both are filler, so
周 the surname and 先 of 先生 bind nothing.  When a weekday word after a
marker starts with a week word (下周一), the scan cuts the week word off and
the weekday token keeps the whole weekday surface as its ``text``.

A connector (の) is a word only directly after a week word or a marker, or
directly after a named day, a weekday or a meridiem word when a meridiem word
or a numeral follows it, or the token ends (明日の午後3時, 朝の7時); elsewhere
it is filler.  When
a run ends with a past ending (``past_endings.txt``), a marker with a
connector and a weekday after it (今度の日曜日に行った) is filler: there
the marker means "recently", not "next".

A range word (``marker_to.voc``: 到) is a word only between two weekdays.  It
stays filler behind a "this" or "last" week marker, whose range end would
resolve from the anchor, and behind a month.  It also stays filler where one
clock or number follows in the same clause, since a clock there takes the
place of the range end.  A clock range and an "every" word before the clock
keep the range.

A per-locale blocklist (``segment_blocklist.txt``, one word per line) is
matched before the dictionary.  A blocklist word becomes filler, so a
dictionary surface inside it never reads.

The dictionary is the locale's own ``.voc`` surfaces, so a surface cannot be
segmentable but unmatchable.  A token longer than :data:`MAX_RUN` is prose,
and it becomes one filler without a scan.
"""
from __future__ import annotations

import dataclasses
import functools
import glob
import os
import re
from typing import Callable, FrozenSet, List, Optional, Tuple

from numtag import Form, tag_numbers

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import numeric, reindex

_LOCALE_ROOT = os.path.join(os.path.dirname(__file__), os.pardir, "locale")

#: the first character of every filler ``text``; Unicode private use, so no
#: locale surface can equal a filler.
FILLER_MARK = ""

#: a token longer than this is prose and is not scanned.
MAX_RUN = 256

_RANGES = ((0x3005, 0x3005),    # the iteration mark 々
           (0x3040, 0x30FF),    # hiragana, katakana, the prolonged sound mark
           (0x3400, 0x4DBF),    # CJK extension A
           (0x4E00, 0x9FFF),    # CJK unified ideographs
           (0xF900, 0xFAFF),    # CJK compatibility ideographs
           (0x20000, 0x2FA1F))  # CJK extensions B and later


#: the characters of a numeral run, per locale.  两 is Chinese only.
NUMERALS = {
    "zh": frozenset("〇零一二三四五六七八九十百千万两"),
    "ja": frozenset("〇零一二三四五六七八九十百千万"),
}

# CC-CEDICT 第 «prefix indicating ordinal number»: 第三天 is "the third day",
# not a count of three days.
ORDINAL_PREFIX = "第"


def is_cjk(text: str) -> bool:
    """Whether every character of ``text`` is Han or kana."""
    return bool(text) and all(
        any(lo <= ord(ch) <= hi for lo, hi in _RANGES) for ch in text)


def _read_words(path: str) -> FrozenSet[str]:
    words = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip().lower()
            if line and not line.startswith("#") and is_cjk(line):
                words.add(line)
    return frozenset(words)


@functools.cache
def dictionary(lang: str) -> FrozenSet[str]:
    """Every Han or kana surface in the ``.voc`` files of ``lang`` and in its
    ``clock_unread_after.txt``."""
    words = set()
    for path in glob.glob(os.path.join(_LOCALE_ROOT, lang, "*.voc")):
        words |= _read_words(path)
    path = os.path.join(_LOCALE_ROOT, lang, "clock_unread_after.txt")
    if os.path.exists(path):
        words |= _read_words(path)
    # the month word of 7月 is a word, so that a digit can join it
    words |= {m.lstrip("0123456789") for m in digit_months(lang)}
    return frozenset(words)


@functools.cache
def blocklist(lang: str) -> FrozenSet[str]:
    """The words of ``lang`` that always become filler."""
    path = os.path.join(_LOCALE_ROOT, lang, "segment_blocklist.txt")
    return _read_words(path)


@dataclasses.dataclass(frozen=True)
class WeekWords:
    """The relative markers, week words, connectors and weekdays of a locale."""
    markers: FrozenSet[str] = frozenset()
    weeks: FrozenSet[str] = frozenset()
    connectors: FrozenSet[str] = frozenset()
    weekdays: FrozenSet[str] = frozenset()
    past_endings: Tuple[str, ...] = ()
    #: the named days and weekdays a clock can follow, and the words that
    #: open a clock reading.
    day_words: FrozenSet[str] = frozenset()
    clock_openers: FrozenSet[str] = frozenset()
    range_words: FrozenSet[str] = frozenset()
    #: the markers that open no weekday range
    range_blockers: FrozenSet[str] = frozenset()
    every_words: FrozenSet[str] = frozenset()
    month_words: FrozenSet[str] = frozenset()
    #: the text of the tokens before the run, and the tokens after it
    before: str = ""
    after: Tuple[Token, ...] = ()


NO_WEEK_WORDS = WeekWords()


def _longest(run: str, i: int, words: FrozenSet[str], longest: int) -> int:
    """The length of the longest word of ``words`` at ``run[i:]``, or 0."""
    for j in range(min(len(run), i + longest), i, -1):
        if run[i:j] in words:
            return j - i
    return 0


_CLOCK = (r"(?:\d{1,2}[:：]\d\d|[\d零一二两兩三四五六七八九十]+ ?[点點时時]"
          r"(?:半|[\d零一二三四五六七八九十]+分?)?)")


def _lone_clock(rest: str, week: "WeekWords") -> bool:
    """Whether the clause after a weekday range holds one clock or number.

    The clause is ``rest`` of the run and the tokens after it, up to the first
    break that follows a word other than a day period.
    """
    clause, numbered = rest, False
    for tok in week.after:
        words = clause
        for opener in week.clock_openers:
            words = words.replace(opener, "")
        # the dash of "09:00—18:00" is a break too: two clocks stay together
        if tok.break_before and words.strip() and not (
                re.search(_CLOCK + "$", words) and re.match(_CLOCK, tok.text)):
            break
        clause += " " + tok.text.lstrip(FILLER_MARK)
        numbered = numbered or tok.is_number
    found = re.search(_CLOCK, clause)
    if not found:
        return numbered
    if any(w in clause[:found.start()] for w in week.every_words):
        return False
    openers = "|".join(map(re.escape, sorted(week.clock_openers, key=len,
                                             reverse=True)))
    span = rf"{_CLOCK} ?(?:[-~～—―–－到至] ?)?(?:(?:{openers}) ?)?{_CLOCK}"
    return not re.search(span, clause)


def _opens_week(run: str, j: int, week: WeekWords, words: FrozenSet[str],
                longest: int) -> bool:
    """Whether a week word, or a connector and a weekday word, starts at j."""
    if _longest(run, j, week.weeks, longest):
        return True
    link = _longest(run, j, week.connectors, longest)
    size = link and _longest(run, j + link, words, longest)
    return bool(size) and run[j + link:j + link + size] in week.weekdays


def scan(run: str, words: FrozenSet[str],
         blocked: FrozenSet[str] = frozenset(),
         numerals: FrozenSet[str] = frozenset(),
         units: FrozenSet[str] = frozenset(),
         markers: FrozenSet[str] = frozenset(),
         week: WeekWords = NO_WEEK_WORDS) -> List[Tuple[int, int, bool]]:
    """Cut ``run`` into ``(start, end, is_word)`` spans that cover it.

    ``is_word`` is ``False`` for a filler span.  Adjacent filler merges.
    A run of ``numerals`` is one word span.  A word of ``units`` is filler
    unless it opens the run or follows a numeral run.  Directly after a word of
    ``units``, a word of ``markers`` wins over the longest surface.
    """
    if len(run) > MAX_RUN:
        return [(0, len(run), False)]
    max_word = max(map(len, words), default=0)
    max_block = max(map(len, blocked), default=0)
    max_marker = max(map(len, markers), default=0)
    spans: List[Tuple[int, int, bool]] = []
    i, n = 0, len(run)
    while i < n:
        size = _longest(run, i, blocked, max_block)
        is_word = False
        if not size and spans and spans[-1][2] and \
                run[spans[-1][0]:spans[-1][1]] in units:
            size = _longest(run, i, markers, max_marker)
            is_word = bool(size)
        if not size:
            size = _longest(run, i, words, max_word)
            # 日間違えた: the blocked 間違 cuts 日間 down to the word 日
            for k in range(1, size):
                if _longest(run, i + k, blocked, max_block) > size - k \
                        and run[i:i + k] in words:
                    size = k
                    break
            is_word = bool(size)
            word = run[i:i + size]
            prev = run[spans[-1][0]:spans[-1][1]] \
                if spans and spans[-1][2] else ""
            if is_word and (word in week.weekdays or word in week.weeks):
                after_marker = prev in week.markers
                cut = after_marker and word in week.weekdays and \
                    _longest(run, i, week.weeks, size - 1)
                if cut:
                    spans.append((i, i + cut, True))
                    i += cut
                    size -= cut
                    word = ""
                elif word in week.weeks and not after_marker:
                    is_word = False
            elif is_word and word in week.range_words:
                after = _longest(run, i + size, words, max_word)
                # in 下周一 the week word is its own span before 一
                lent = run[spans[-2][0]:spans[-1][1]] if len(spans) > 1 else ""
                rest = run[i + size + after:]
                head = [run[a:b] for a, b, w in spans[-3:] if w]
                is_word = (prev in week.weekdays or lent in week.weekdays) \
                    and run[i + size:i + size + after] in week.weekdays \
                    and not week.range_blockers.intersection(head) \
                    and not any(w in week.before + run[:i]
                                for w in week.month_words) \
                    and not numerals.intersection(rest) \
                    and not any(w in rest for w in week.clock_openers) \
                    and not _lone_clock(rest, week)
            elif is_word and word in week.connectors:
                is_word = prev in week.weeks or prev in week.markers or (
                    (prev in week.day_words or prev in week.clock_openers)
                    and (i + size == n or run[i + size] in numerals
                         or _longest(run, i + size, week.clock_openers,
                                     max_word)))
            elif is_word and word in week.markers:
                is_word = _opens_week(run, i + size, week, words, max_word)
                if is_word and run.endswith(week.past_endings) and \
                        not _longest(run, i + size, week.weeks, max_word):
                    link = _longest(run, i + size, week.connectors, max_word)
                    size += link + _longest(run, i + size + link, words,
                                            max_word)
                    is_word = False
            if is_word and i and word in units and not (
                    spans[-1][2] and run[spans[-1][1] - 1] in numerals):
                is_word = False
            if not size and run[i] in numerals:
                j = i + 1
                while (j < n and run[j] in numerals
                       and not _longest(run, j, blocked, max_block)
                       and not _longest(run, j, words, max_word)):
                    j += 1
                size = j - i
                is_word = not (i and run[i - 1] == ORDINAL_PREFIX)
            size = size or 1
        if not is_word and spans and not spans[-1][2]:
            spans[-1] = (spans[-1][0], i + size, False)
        else:
            spans.append((i, i + size, is_word))
        i += size
    return spans


def _piece(tok: Token, run: str, start: int, end: int, is_word: bool) -> Token:
    text = run[start:end]
    base = tok.char_start
    return Token(text=text if is_word else FILLER_MARK + text,
                 raw=tok.raw[start:end] if len(tok.raw) == len(run) else text,
                 index=tok.index,
                 char_start=None if base is None else base + start,
                 char_end=None if base is None else base + end)


def segment_tokens(tokens: Tuple[Token, ...], words: FrozenSet[str],
                   blocked: FrozenSet[str] = frozenset(),
                   numerals: FrozenSet[str] = frozenset(),
                   units: FrozenSet[str] = frozenset(),
                   markers: FrozenSet[str] = frozenset(),
                   week: WeekWords = NO_WEEK_WORDS) -> Tuple[Token, ...]:
    """Replace each Han or kana token by its scanned words and fillers."""
    out: List[Token] = []
    changed = False
    for k, tok in enumerate(tokens):
        if tok.is_number and out and out[-1].text.endswith(ORDINAL_PREFIX):
            changed = True
            out.append(dataclasses.replace(tok, text=FILLER_MARK + tok.text,
                                           is_number=False, value=None))
            continue
        if tok.is_number or not is_cjk(tok.text):
            out.append(tok)
            continue
        spans = scan(tok.text, words, blocked, numerals, units, markers,
                     dataclasses.replace(
                         week, after=tokens[k + 1:],
                         before="".join(t.text for t in tokens[:k])
                         .replace(" ", "")))
        if len(spans) == 1 and spans[0][2]:
            out.append(tok)
            continue
        changed = True
        for span in spans:
            piece = _piece(tok, tok.text, *span)
            lent = out[-1].text + piece.text if out else ""
            if span[2] and lent in week.weekdays and out[-1].text in week.weeks:
                piece = dataclasses.replace(piece, text=lent)
            out.append(piece)
    return reindex(out) if changed else tokens


def segment_zh(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return segment_tokens(tokens, dictionary("zh"), blocklist("zh"),
                          NUMERALS["zh"], units("zh"), markers("zh"),
                          week_words("zh"))


def segment_ja(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return segment_tokens(tokens, dictionary("ja"), blocklist("ja"),
                          NUMERALS["ja"], units("ja"), markers("ja"),
                          week_words("ja"))


def _words_of(lang: str, *patterns: str) -> FrozenSet[str]:
    words = set()
    for pattern in patterns:
        for path in glob.glob(os.path.join(_LOCALE_ROOT, lang, pattern)):
            words |= _read_words(path)
    return frozenset(words)


@functools.cache
def units(lang: str) -> FrozenSet[str]:
    """The counted unit words of ``lang``; a week word is not one."""
    return _words_of(lang, "unit_*.voc", "unit1_*.voc") - \
        _words_of(lang, "unit_week.voc")


@functools.cache
def week_words(lang: str) -> WeekWords:
    connectors = _words_of(lang, "marker_of.voc")
    past = os.path.join(_LOCALE_ROOT, lang, "past_endings.txt")
    every = os.path.join(_LOCALE_ROOT, lang, "range_every.txt")
    month = os.path.join(_LOCALE_ROOT, lang, "range_month.txt")
    return WeekWords(
        _words_of(lang, "marker_this.voc", "marker_next.voc",
                  "marker_last.voc", "marker_after_next.voc",
                  "marker_before_last.voc"),
        _words_of(lang, "unit_week.voc"),
        connectors,
        _words_of(lang, "weekday_[0-6].voc"),
        # Past endings only matter after a connector; zh has neither.
        tuple(_read_words(past)) if connectors else (),
        _words_of(lang, "named_day_*.voc", "weekday_[0-6].voc"),
        _words_of(lang, "clock_meridiem_*.voc"),
        _words_of(lang, "marker_to.voc"),
        _words_of(lang, "marker_this.voc", "marker_last.voc"),
        frozenset(_read_words(every)) if os.path.exists(every) else frozenset(),
        _words_of(lang, "month_*.voc") | digit_months(lang)
        | (_read_words(month) if os.path.exists(month) else frozenset()))


@functools.cache
def markers(lang: str) -> FrozenSet[str]:
    """The postposed offset markers of ``lang``: future and past."""
    return _words_of(lang, "marker_future.voc", "marker_past.voc")


@functools.cache
def binders(lang: str) -> FrozenSet[str]:
    """The surfaces after which a numeral folds: the units and clock words."""
    return units(lang) | _words_of(lang, "marker_oclock.voc",
                                   "marker_minute_word.voc",
                                   "marker_day_word.voc")


@functools.lru_cache(maxsize=4096)
def read_numeral(text: str, lang: str) -> Optional[int]:
    """The value numtag reads for the whole of ``text``, or ``None``.

    numtag holds the numeral grammar of ``lang``: its digits, place words and
    accepted spellings.  A text that numtag reads as more than one number, or
    only in part, is no numeral.
    """
    found = tag_numbers(text, lang)
    if (len(found) != 1 or found[0].form is not Form.WORDS
            or found[0].char_span != (0, len(text))
            or not found[0].value.isdigit()):
        return None
    return int(found[0].value)


@functools.cache
def hour_guard(lang: str) -> Tuple[FrozenSet[str], ...]:
    """The numeral-and-clock-word pairs that are also a quantity, the words
    that make one of them a clock reading, and the day-period words after
    which no hour reads."""
    return (_words_of(lang, "clock_ambiguous.txt"),
            _words_of(lang, "clock_meridiem_*.voc", "clock_fraction_*.voc"),
            _words_of(lang, "clock_unread_after.txt"))


@functools.cache
def digit_months(lang: str) -> FrozenSet[str]:
    """The month surfaces of ``lang`` that open with digits (``7月``)."""
    words = set()
    for path in glob.glob(os.path.join(_LOCALE_ROOT, lang, "month_*.voc")):
        with open(path, encoding="utf-8") as fh:
            words |= {line.strip() for line in fh
                      if line[:1].isdigit()}
    return frozenset(words)


def unread_era_months(tokens: Tuple[Token, ...], suffixes: FrozenSet[str],
                      year_words: FrozenSet[str]) -> Tuple[Token, ...]:
    """Make the number of a month filler after a year of fewer than four digits.

    An era year (令和5年) or a count (3年) names no year of the calendar, so
    the 7月 behind it must not read as a month of the anchor's year.
    """
    out = list(tokens)
    for i in range(2, len(tokens) - 1):
        if (tokens[i].is_number and tokens[i - 1].text in year_words
                and tokens[i - 2].is_number and len(tokens[i - 2].text) < 4
                and tokens[i + 1].text in suffixes):
            out[i] = dataclasses.replace(tokens[i],
                                         text=FILLER_MARK + tokens[i].text,
                                         is_number=False, value=None)
    return tuple(out)


def numeral_fold(lang: str) -> Callable[[Tuple[Token, ...]], Tuple[Token, ...]]:
    """The hook that folds the numerals of ``lang`` that numtag reads."""
    def fold(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
        folded = fold_numerals(tokens,
                               functools.partial(read_numeral, lang=lang),
                               binders(lang), *hour_guard(lang))
        return unread_era_months(
            folded, frozenset(m.lstrip("0123456789") for m in digit_months(lang)),
            _words_of(lang, "marker_year_word.voc"))
    return fold


fold_zh = numeral_fold("zh")
fold_ja = numeral_fold("ja")


def fold_numerals(tokens: Tuple[Token, ...], read: Callable[[str], Optional[int]],
                  bind: FrozenSet[str], ambiguous: FrozenSet[str] = frozenset(),
                  clock_words: FrozenSet[str] = frozenset(),
                  unread_after: FrozenSet[str] = frozenset()
                  ) -> Tuple[Token, ...]:
    """Fold each numeral token that ``read`` accepts into a digit token.

    A numeral folds only when the next token is one of ``bind``.  Everywhere
    else it stays a word, so 一共 or 一起 never yields a number.  A pair in
    ``ambiguous`` (一点 «a bit» or «1 o'clock») folds only behind a word of
    ``clock_words`` or before one.  No numeral folds behind a word of
    ``unread_after``.
    """
    out = list(tokens)
    changed = False
    for i, tok in enumerate(tokens[:-1]):
        if tokens[i + 1].text not in bind:
            continue
        if i and tokens[i - 1].text in unread_after:
            out[i] = dataclasses.replace(tok, text=FILLER_MARK + tok.text,
                                         is_number=False, value=None)
            changed = True
            continue
        if tok.text + tokens[i + 1].text in ambiguous and not (
                i and tokens[i - 1].text in clock_words
                or i + 2 < len(tokens) and tokens[i + 2].text in clock_words):
            continue
        value = read(tok.text)
        if value is not None:
            out[i] = numeric(tok, value)
            changed = True
    return tuple(out) if changed else tokens
