"""Date words over the numtag number layer, shared by the Slavic folds.

numtag reads the numbers of Belarusian, Bulgarian, Croatian, Czech,
Macedonian, Polish, Russian, Slovak, Slovene and Ukrainian in every case
form: "двадцать третьего", "dwudziestego trzeciego", "pěti", "petimi".  The
count, scale and year rules are those of
:mod:`chronologia.extract.numlayer`.  This module adds the date words of the
Slavic grammars:

- a clock or period fraction that numtag reads as a fraction stays a word:
  "půl deváté" is 8:30, "pierwsza połowa 2020" is the first half of 2020, and
  "осем и половина" is 8:30;
- a decade word stays a word: "девяностые" names the 1990s, not the number 90;
- an ordinal or a count of millions before a word that no date rule reads
  ranks or counts things, so it stays words: "ve druhém patře" is the second
  floor, not two o'clock, and "milion důvodů" keeps its word in an event
  summary.  In Polish, Slovak and Ukrainian the feminine ordinal after the
  clock preposition is the hour: "o dziewiątej zadzwoń", "о сьомій подзвони";
- an ordinal word from 1 to 31 can name a day of the month ("двадцатого
  числа"), so its number token carries :attr:`Token.day_ordinal`.

The folds of the ten languages close the module.  Each one names the
words that numtag does not read yet, through a spelling that it reads.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from itertools import takewhile
from typing import Callable, Collection, Dict, List, Optional, Set, Tuple

from numtag import Form, Kind, NumberMention, Role

from chronologia.extract.model import Token
from chronologia.extract.numfold_engine import reindex
from chronologia.extract.numlayer import (Claims, DateWords, count_words,
                                          ends_mention, fold, locale_words,
                                          mention_end, reread)

Fold = Callable[[Tuple[Token, ...]], Tuple[Token, ...]]


def _names_things(mention: NumberMention) -> bool:
    """Whether ``mention`` can rank or count things: an ordinal, or a count
    that ends in a scale word of a million or more ("milion", "два
    миллиона").  A thousand is left out, because a year ends in one: "v roce
    dva tisíce"."""
    if mention.kind is Kind.ORDINAL:
        return True
    return (mention.kind is Kind.CARDINAL and bool(mention.parts)
            and mention.parts[-1].role is Role.SCALE
            and Fraction(mention.value) >= 10 ** 6)


# The clock preposition of the languages that name the hour with an ordinal:
# "o ósmej", "o ôsmej", "о сьомій".  Czech takes "o" for the half-hour
# fraction only ("o půl deváté").
_CLOCK_PREPOSITION = {"be": ("а", "аб"), "cs": ("o",), "pl": ("o",), "sk": ("o",),
                      "uk": ("о", "об")}

# The ending of the feminine locative ordinal that agrees with the elided
# "godzina", "hodina", "година" or "гадзіна".  Czech has no ordinal hour.
_ORDINAL_HOUR_ENDING = {"be": ("ай", "ой", "яй"), "pl": "ej", "sk": "ej", "uk": "ій"}


def _date_words(lang: str) -> Callable[[Tuple[Token, ...]], Claims]:
    fractions = locale_words(lang, "clock_fraction_", "marker_half",
                             "period_part_")
    decades = locale_words(lang, "decade_word_")
    # The names of things in these files are no words of a date.
    vocabulary = locale_words(lang, "") - locale_words(
        lang, "marker_counted_", "marker_year_counted_noun")
    prepositions = _CLOCK_PREPOSITION.get(lang, ())
    ending = _ORDINAL_HOUR_ENDING.get(lang)
    toward = fractions | locale_words(lang, "marker_na.voc")

    def claims(tokens: Tuple[Token, ...]) -> Claims:
        claimed: Set[int] = set()
        n = len(tokens)
        for i, tok in enumerate(tokens):
            m = tok.mention
            if m is None or tok.is_number:
                continue
            if tok.text in fractions:
                if ends_mention(tok) and m.kind is Kind.FRACTION:
                    claimed.add(i)
            elif tok.text in decades:
                claimed.add(i)
            elif ends_mention(tok) and _names_things(m):
                first = i
                while first and tokens[first - 1].mention is m:
                    first -= 1
                lead = first
                while lead and tokens[lead - 1].text in toward:
                    lead -= 1
                if (m.kind is Kind.ORDINAL and lead
                        and not tokens[lead].break_before
                        and tokens[lead - 1].text in prepositions
                        and (lead < first
                             or ending and tok.text.endswith(ending))):
                    continue
                end = mention_end(tokens, i)
                nxt = tokens[end] if end < n else None
                if (nxt is not None and not nxt.is_number
                        and nxt.mention is None and not nxt.break_before
                        and nxt.text.isalpha()
                        and nxt.text not in vocabulary):
                    claimed.update(range(first, i + 1))
        return claimed, set(), {}

    return claims


def _day_ordinals(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    return tuple(replace(t, day_ordinal=True)
                 if (t.is_number and t.ordinal and t.mention is not None
                     and t.mention.form is Form.WORDS
                     and 1 <= t.value <= 31) else t
                 for t in tokens)


def _read(run: Tuple[Token, ...], lang: str) -> Optional[Token]:
    """The one number token numtag reads over all of ``run``, or ``None``."""
    read = reread(run, lang)
    return read[0] if len(read) == 1 and read[0].is_number else None


def _number_before(out: List[Token], t: Token) -> int:
    """The index in ``out`` where the mention before ``t`` starts, through
    one joiner word ("dvadeset i trećega"), or ``len(out)``."""
    k = len(out)
    if t.break_before or not k:
        return k
    joiner = out[k - 1]
    if (k > 1 and joiner.mention is None and not joiner.is_number
            and not joiner.break_before):
        k -= 1
    m = out[k - 1].mention
    if m is None:
        return len(out)
    while k and out[k - 1].mention is m:
        k -= 1
    return k


def read_unread(tokens: Tuple[Token, ...], lang: str,
                spelling: Callable[[str], str]) -> Tuple[Token, ...]:
    """Read each word that numtag does not read through the spelling that
    it does read.  ``spelling`` maps a word to that spelling, or to the word
    itself.  The word is read with the mention before it when the two name
    one number ("dvadeset trećega" is 23), else alone."""
    out = []
    changed = False
    for t in tokens:
        twin = t.text if t.is_number or t.mention else spelling(t.text)
        if twin == t.text:
            out.append(t)
            continue
        word = replace(t, raw=twin)
        start = _number_before(out, t)
        read = (_read(tuple(out[start:]) + (word,), lang)
                if start < len(out) else None)
        if read is None:
            start = len(out)
            read = _read((word,), lang)
        if read is None:
            out.append(t)
            continue
        run = out[start:] + [t]
        del out[start:]
        out.append(replace(read, raw=" ".join(x.raw for x in run),
                           char_start=run[0].char_start, char_end=t.char_end,
                           before=run[0].before, after=run[0].after))
        changed = True
    return reindex(tuple(out)) if changed else tokens


def split_year_adverbs(tokens: Tuple[Token, ...],
                       adverbs: Dict[str, Tuple[str, str]]
                       ) -> Tuple[Token, ...]:
    """Split a one-word year deictic into the relative marker and the year
    noun of ``adverbs``, so it reads as the phrase of two words does."""
    out = []
    for t in tokens:
        if t.text not in adverbs:
            out.append(t)
            continue
        marker, noun = adverbs[t.text]
        out.append(Token(text=marker, raw=t.raw, index=t.index,
                         char_start=t.char_start, char_end=t.char_start,
                         cap=t.cap, prev_cap=t.prev_cap))
        out.append(Token(text=noun, raw="", index=t.index,
                         char_start=t.char_start, char_end=t.char_end))
    return reindex(tuple(out)) if len(out) != len(tokens) else tokens


def make_fold(lang: str, pre: Optional[Fold] = None,
              spelling: Optional[Callable[[str], str]] = None,
              stays: Optional[Callable[[NumberMention, str, Tuple[str, ...]],
                                       bool]] = None,
              single_years: Collection[str] = ()
              ) -> Fold:
    """The number fold of the Slavic locale ``lang``.  ``pre`` runs on the
    tokens before the fold, and ``spelling`` names the spelling numtag reads
    for a word it does not read (:func:`read_unread`).  ``stays`` says
    whether a mention names no date and keeps its words, from the word before
    it and the words after it up to a clause mark.
    ``single_years`` are those of :class:`CountWords`."""
    words = DateWords(lang=lang, fractions=frozenset(),
                      counts=replace(
                          count_words(lang),
                          years=locale_words(lang, "marker_year_word"),
                          single_years=single_years))
    date_words = _date_words(lang)

    def extra(tokens: Tuple[Token, ...]) -> Claims:
        claimed, kept, scales = date_words(tokens)
        for i, t in enumerate(tokens if stays is not None else ()):
            if t.mention is None or t.is_number:
                continue
            end = mention_end(tokens, i)
            after = tuple(w.text for w in takewhile(
                lambda w: not w.break_before, tokens[end:]))
            # the end of a range is folded on its own
            before = tokens[i - 1].text if i else (t.before or ("",))[-1]
            if stays(t.mention, before, after):
                claimed.update(range(i, end))
        return claimed, kept, scales

    def run(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
        if pre is not None:
            tokens = pre(tokens)
        if spelling is not None:
            tokens = read_unread(tokens, lang, spelling)
        return _day_ordinals(fold(tokens, words, extra=extra))

    return run


# -- The half hour in words, Polish and Russian ----------------------------
# "Half past seven" names the hour that comes: pl "wpół do ósmej", ru "половина
# восьмого".  It becomes the clock "7:30", which every range rule reads.
_MONTHS = {lang: locale_words(lang, "month_") for lang in ("pl", "ru")}
_PERIODS = {lang: locale_words(lang, "unit_week", "unit_month",
                               "special_weekend", "season_")
            for lang in ("pl", "ru")}
# "po południu" by its last word
_DAY_PARTS = {lang: {part.split()[-1] for part in locale_words(lang, "daypart_")}
              for lang in ("pl", "ru")}
_EVENING_NOUNS = frozenset({"wieczór", "вечер"})
_PAST_DAYS = {lang: locale_words(lang, "named_day_-") for lang in ("pl", "ru")}
_FROM = {lang: locale_words(lang, "marker_from", "marker_since", "marker_between")
         for lang in ("pl", "ru")}
_TO = {lang: locale_words(lang, "marker_to", "marker_until")
       for lang in ("pl", "ru")}
# "wpół do ósmej", "половины восьмого" and "часа" (one o'clock)
_HOUR_STARTS = frozenset({"wpół", "половины", "часа"})


def _coming_hour(tokens: Tuple[Token, ...], at: int, lang: str) -> int:
    """The hour from 1 to 12 that ``tokens[at]`` names with an ordinal or
    digits, or 0."""
    if at >= len(tokens) or tokens[at].break_before:
        return 0
    read = _read((tokens[at],), lang)
    if (read is None or not 1 <= read.value <= 12
            or not (read.ordinal or tokens[at].text.isdigit())):
        return 0
    return int(read.value)


def _loses_its_period(tokens: Tuple[Token, ...], at: int, lang: str) -> bool:
    """Whether a range with a bound at ``at`` leaves a period of the text
    unread, so that its hours are today: a week or longer, or a part of the
    day in front of other words.  "5 lipca" is a day, not a month."""
    if any(t.text in _PERIODS[lang] or t.text in _MONTHS[lang]
           and not (i and _read((tokens[i - 1],), lang))
           for i, t in enumerate(tokens)):
        return True
    before = {t.text for t in tokens[:at]}
    # The range reader reads "7 do wpół do ósmej" again without the "od" and
    # the words in front of it.  An end in the past gives no reading.
    if not before & _FROM[lang] and tokens[at].text not in _FROM[lang] and (
            _read(tokens[:1], lang) or tokens[0].text in _HOUR_STARTS
            or any(t.text in _PAST_DAYS[lang] for t in tokens)):
        return True
    parts = _DAY_PARTS[lang]
    return (bool(before & (parts | _EVENING_NOUNS))
            and tokens[at - 1].text not in parts)


def _write_half_clocks(tokens: Tuple[Token, ...], lang: str,
                       is_half: Callable[[int], bool],
                       size: int) -> Tuple[Token, ...]:
    """Write each half hour as a clock.  ``is_half`` knows its first word, and
    the hour is ``size`` words behind that one."""
    out: List[Token] = []
    in_range = False
    i = 0
    while i < len(tokens):
        coming = is_half(i) and _coming_hour(tokens, i + size, lang)
        opens = i > 0 and tokens[i - 1].text in _FROM[lang] | _TO[lang]
        run = tokens[i:i + size + 1]
        if coming and (not opens or in_range
                       or not _loses_its_period(tokens, i - 1, lang)):
            in_range = in_range or opens
            out.append(replace(run[0], text=f"{coming - 1 or 12}:30",
                               raw=" ".join(t.raw for t in run),
                               char_end=run[-1].char_end, after=run[-1].after))
            i += size + 1
        else:
            out.append(tokens[i])
            i += 1
    return reindex(tuple(out)) if len(out) != len(tokens) else tokens


# -- Russian ---------------------------------------------------------------
# The genitive units that "пол" (half) joins into one word: "полчаса" is half
# an hour, "полминуты", "полдня", "полнедели" (unit_hour.voc, unit_minute.voc,
# unit_day.voc, unit_week.voc).  The split gives the two words of the spaced
# spelling "пол часа", which the grammar reads.
_RU_HALF_UNITS = frozenset({"часа", "минуты", "дня", "недели"})


# The words that no hour stands before: a unit, a month, "шестого десятка".
# "дня" after the hour is the afternoon: "на половину третьего дня" is 14:30.
_RU_NOT_AFTER_HALF = (locale_words("ru", "unit_", "month_") | {"десятка"}) - {"дня"}


def _ru_half_after_na(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read the accusative "половину" as the clock fraction "половина" between
    "на" and an ordinal hour: "на половину седьмого" is 6:30.  Anywhere else
    it is the half of a thing or a length: "половину дня" is 12 hours.  A
    zone in words is not read, so a text that can name one keeps its words."""
    for i in range(1, len(tokens) - 1):
        t, hour = tokens[i], tokens[i + 1]
        if (t.text != "половину" or tokens[i - 1].text != "на"
                or t.break_before or hour.break_before
                or not hour.text.endswith(("ого", "его"))):
            continue
        read = _read((hour,), "ru")
        if (read is None or not read.ordinal or not 1 <= read.value <= 12
                or i + 2 < len(tokens) and not tokens[i + 2].break_before
                and tokens[i + 2].text in _RU_NOT_AFTER_HALF
                or t.zone_said):
            continue
        half = replace(t, text="половина", mention=None)
        return tokens[:i] + (half,) + tokens[i + 1:]
    return tokens


_RU_BEFORE_HALF = _FROM["ru"] | _TO["ru"] | {"после", "около"}
# An ordinal before any other word ranks a thing: "до половины третьего тома".
_RU_AFTER_HOUR = locale_words("ru", "") - _RU_NOT_AFTER_HALF


def ru_half_clocks(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Russian ``pre_hook``: "до половины шестого" ends at 5:30.  A zone in
    words is not read, so a text that can name one keeps its words."""
    def is_half(i: int) -> bool:
        after = tokens[i + 2:i + 3]
        return (tokens[i].text == "половины" and not tokens[i].zone_said
                and i > 0 and tokens[i - 1].text in _RU_BEFORE_HALF
                and all(t.break_before or t.text.isdigit()
                        or t.text in _RU_AFTER_HOUR for t in after))
    return _write_half_clocks(tokens, "ru", is_half, 1)


def _split_ru_half(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Split the Russian "пол" compounds.

    "полчаса" becomes "пол" and "часа".  "полдевятого" is half toward the
    ninth hour, 8:30: it becomes the clock fraction "половина" and the
    ordinal hour, which numtag reads.  "полдень" and "полночь" stay whole,
    because no number follows "пол" in them.
    """
    out = []
    changed = False
    for t in tokens:
        tail = t.text[3:] if t.text.startswith("пол") and not t.is_number else ""
        if tail not in _RU_HALF_UNITS and not tail.endswith(("ого", "его")):
            tail = ""
        if tail in _RU_HALF_UNITS:
            half_text, rest = "пол", None
        elif tail:
            hour = _read((replace(t, raw=tail),), "ru")
            if hour is None or not hour.ordinal or not 1 <= hour.value <= 12:
                out.append(t)
                continue
            half_text, rest = "половина", hour
        else:
            out.append(t)
            continue
        mid = t.char_start + 3
        out.append(Token(text=half_text, raw=half_text, index=t.index,
                         char_start=t.char_start, char_end=mid))
        out.append(replace(rest, index=t.index, char_start=mid,
                           char_end=t.char_end) if rest is not None else
                   Token(text=tail, raw=tail, index=t.index,
                         char_start=mid, char_end=t.char_end))
        changed = True
    return reindex(tuple(out)) if changed else tokens


# -- Czech -----------------------------------------------------------------
def _glue_cs_three_quarters(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Join the spaced "tři čtvrtě" into the solid "třičtvrtě" of the clock
    fractions.  Internetová jazyková příručka (ÚJČ AV ČR), "Vyjadřování
    času", writes the example spaced: "tři čtvrtě na sedm" is 6:45."""
    out = []
    i = 0
    n = len(tokens)
    while i < n:
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < n else None
        if (nxt is not None and not t.is_number and t.text == "tři"
                and nxt.text == "čtvrtě"):
            out.append(Token(text="třičtvrtě", raw=t.raw + " " + nxt.raw,
                             index=t.index, char_start=t.char_start,
                             char_end=nxt.char_end, cap=t.cap,
                             prev_cap=t.prev_cap))
            i += 2
            continue
        out.append(t)
        i += 1
    return reindex(tuple(out)) if len(out) != n else tokens


# The bookish day ordinal "prvého" beside "prvního" (Slovník spisovného jazyka
# českého: "prvý", the bookish form of "první").
def _cs_spelling(word: str) -> str:
    return "prvního" if word == "prvého" else word


# -- Polish ----------------------------------------------------------------
def pl_half_clocks(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Polish ``pre_hook``: the "do" of "wpół do trzeciej" ends no range."""
    def is_half(i: int) -> bool:
        return (tokens[i].text == "wpół" and i + 1 < len(tokens)
                and tokens[i + 1].text == "do" and not tokens[i + 1].break_before)
    return _write_half_clocks(tokens, "pl", is_half, 2)


# -- Croatian --------------------------------------------------------------
_HR_ORDINAL_ENDINGS = ("toga", "moga", "voga", "goga", "ćega")


def _hr_spelling(word: str) -> str:
    """The short form of a Croatian ordinal with the movable "a" (navezak):
    "trećega" is "trećeg", "prvoga" is "prvog" (Hrvatski jezični portal:
    sklonidba rednih brojeva, "-og(a)", "-eg(a)").  The ordinal stems end in
    "-t", "-m", "-v", "-g" or "-ć" before the ending, and the shortest ordinal
    has six letters, so the pronouns "toga", "svoga", "nekoga" and "nečega"
    stay as they are."""
    return word[:-1] if len(word) > 5 and word.endswith(_HR_ORDINAL_ENDINGS) else word


# -- Bulgarian -------------------------------------------------------------
# The teens and the tens 20 and 30 have a long and a contracted spelling:
# "единадесети" and "единайсети", "двадесети" and "двайсети".  en.wiktionary
# lists each contracted form as an alternative form of the long one.
_BG_CONTRACTIONS = (("надесет", "найсет"), ("двадесет", "двайсет"),
                    ("тридесет", "трийсет"))


def _bg_spelling(word: str) -> str:
    for long, short in _BG_CONTRACTIONS:
        if long in word:
            return word.replace(long, short)
    return word


# -- Slovene ---------------------------------------------------------------
# The hour one in the genitive plural of the clock: "ob enih" is at one, "pol
# enih" is 12:30 (Fran, SSKJ2: "en").
def _sl_spelling(word: str) -> str:
    return "ena" if word == "enih" else word


# -- Belarusian ------------------------------------------------------------
# CLDR gives летась and сёлета as the relative types -1 and 0 of the be year
# field, and en.wiktionary glosses them with the phrases of two words.
_BE_YEAR_ADVERBS = {"летась": ("мінулым", "годзе"),
                    "сёлета": ("гэтым", "годзе")}
# "у першай палове мая" is the half of a period.
_BE_PERIODS = locale_words("be", "unit_", "month_")
_BE_DAY_PARTS = locale_words("be", "clock_meridiem_")


def _be_half_after_a(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Read the locative "палове" as "палова" behind the clock words "а" and
    "аб" and before a month or a unit: "А палове восьмай раніцы ў нашым аддзеле
    міліцыі мы бачым дакументы" (Tatoeba).  Elsewhere it is the half of a
    thing, "у палове трэцяй кнігі"; "аб" is also "about", so no noun follows
    its hour.  A zone in words is not read, so a text that can name one keeps
    its words."""
    out = list(tokens)
    for i, t in enumerate(tokens):
        if t.text != "палове" or t.zone_said:
            continue
        lead = tokens[i - 1].text if i else ""
        after = tokens[i + 1:i + 3]
        if (lead == "а" or after and after[0].text in _BE_PERIODS
                or lead == "аб" and (len(after) < 2 or after[1].break_before
                                     or after[1].text in _BE_DAY_PARTS)):
            out[i] = replace(t, text="палова")
    return tuple(out)


_BE_SHORT_OF = ("без", "бяз")


def _be_minutes_to_hour(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """Part the minutes from the hour after "без": numtag reads "дзесяці
    першая" as the 11th, and "без дзесяці першая" is 12:50 (Вячорка,
    "Каторая гадзіна?", Радыё Свабода)."""
    for i, t in enumerate(tokens):
        if t.text not in _BE_SHORT_OF:
            continue
        j = i + 1
        while (j < len(tokens) and tokens[j].mention is not None
               and not tokens[j].text.endswith(("ая", "яя"))):
            j += 1
        if j == i + 1 or j == len(tokens) or tokens[j].mention is None:
            continue
        minutes, hour = _read(tokens[i + 1:j], "be"), _read((tokens[j],), "be")
        if (minutes is None or hour is None or minutes.ordinal
                or not hour.ordinal or not 1 <= hour.value <= 12):
            continue
        return reindex(tokens[:i + 1] + (minutes, hour) + tokens[j + 1:])
    return tokens


# "у аднаго", "адным словам": these forms of one name no hour.
_BE_ONE = frozenset({"аднаго", "аднаму", "адным", "адны", "адных", "аднымі"})
_BE_RANGE = locale_words("be", "marker_since", "marker_until")
_BE_UNITS = locale_words("be", "unit")


def _be_stays(mention: NumberMention, before: str,
              after: Tuple[str, ...]) -> bool:
    """A count in the locative names no hour: "у двух словах", "у сямі
    гарадах".  The hour is an ordinal, "а сёмай".  So is the year, and "з" is
    "with" and "of" as well as "since": "з тысячай студэнтаў" is a count."""
    said = mention.text.lower()
    if said in _BE_ONE:
        return True
    if mention.kind is not Kind.CARDINAL:
        return False
    return (before in _BE_RANGE and Fraction(mention.value) >= 1000
            and not (after and after[0] in _BE_UNITS)
            or before in ("у", "ў") and said.endswith(("і", "х")))


# -- Macedonian ------------------------------------------------------------
# CLDR gives лани and догодина as the relative types -1 and 1 of the mk year
# field.
_MK_YEAR_ADVERBS = {"лани": ("минатата", "година"),
                    "догодина": ("следната", "година")}
_MK_MONTHS = locale_words("mk", "month_")
_MK_WEEKDAYS = locale_words("mk", "weekday_")
_MK_RELATIVE = locale_words("mk", "marker_last", "marker_next", "marker_this")
_MK_EVERY = locale_words("mk", "marker_every")
_MK_REPEATED = (_MK_WEEKDAYS | locale_words("mk", "unit", "marker_quarter_word")
                - locale_words("mk", "unit_hour", "unit1_hour"))
_MK_RANKED = _MK_WEEKDAYS | locale_words("mk", "unit_day", "unit1_day",
                                         "unit_week", "unit1_week")
_MK_MONTH_OR_YEAR = locale_words("mk", "unit_month", "unit1_month",
                                 "unit_year", "unit1_year")


def _mk_rank_in_a_date(after: Tuple[str, ...]) -> bool:
    """Whether the words after an ordinal make it the rank of a date: "мај",
    "петок на мај", "половина на 2027".  In front of any other word the ordinal
    after "во" would be a clock: "во петтата минута", "во вториот петок"."""
    if after and after[0] in _MK_MONTHS:
        return True
    if len(after) < 3:
        return False
    part, link, whole = after[:3]
    if part in _MK_RANKED:
        return link == "на" and (
            whole in _MK_MONTHS or whole == "годината"
            or len(whole) == 4 and whole.isdigit()
            or whole in _MK_RELATIVE | _MK_EVERY
            and bool(_MK_MONTH_OR_YEAR & set(after[3:4])))
    return (part in ("половина", "половината") and link in ("на", "од")
            and (whole in _MK_MONTHS or whole == "годината"
                 or len(whole) == 4 and whole.isdigit()
                 or whole in _MK_RELATIVE and after[3:4] == ("година",)))


def _mk_stays(mention: NumberMention, before: str,
              after: Tuple[str, ...]) -> bool:
    """An ordinal names a day or a year and no hour: "прв час" is a first
    lesson.  In "секој втор петок" it is the interval.  A cardinal with the
    article counts known things: "двата правца"."""
    if mention.kind is Kind.ORDINAL:
        return not (Fraction(mention.value) > 1000 or _mk_rank_in_a_date(after)
                    or before in _MK_EVERY and after
                    and after[0] in _MK_REPEATED)
    return (mention.kind is Kind.CARDINAL and Fraction(mention.value) < 100
            and mention.text.lower().endswith(("та", "те")))


_mk_numbers = make_fold(
    "mk", pre=lambda t: split_year_adverbs(t, _MK_YEAR_ADVERBS),
    stays=_mk_stays, single_years=("година", "г"))


def fold_mk(tokens: Tuple[Token, ...]) -> Tuple[Token, ...]:
    """The Macedonian fold.  "пет" is five and short for Friday, and in the
    words of a count it is five: "пет илјади луѓе"."""
    return tuple(replace(t, text=t.mention.text)
                 if (t.text in _MK_WEEKDAYS and not t.is_number
                     and t.mention is not None and " " in t.mention.text)
                 else t for t in _mk_numbers(tokens))


fold_be = make_fold("be", pre=lambda t: split_year_adverbs(
    _be_minutes_to_hour(_be_half_after_a(t)), _BE_YEAR_ADVERBS),
                    stays=_be_stays)
fold_bg = make_fold("bg", spelling=_bg_spelling)
fold_cs = make_fold("cs", pre=_glue_cs_three_quarters,
                    spelling=_cs_spelling)
fold_hr = make_fold("hr", spelling=_hr_spelling)
fold_pl = make_fold("pl")
fold_ru = make_fold("ru", pre=lambda t: _split_ru_half(_ru_half_after_na(t)))
fold_sk = make_fold("sk")
fold_sl = make_fold("sl", spelling=_sl_spelling)
fold_uk = make_fold("uk")
