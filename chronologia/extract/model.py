"""Frozen value types shared by every stage of the declarative engine.

These mirror the object model in
``docs/design/declarative-datetime-engine.md``.  Every value type is a
frozen dataclass so each pipeline stage consumes and produces immutable,
hashable, comparable values and can be unit-tested in isolation.

Deviations from the design doc (recorded here as the doc requires):

* ``LangSpec.vocab: Mapping[str, frozenset[str]]`` in the doc is split
  into several **typed, value-bearing** maps (``months`` surface->int,
  ``units`` surface->kind, ``named_days`` surface->offset, ``directions``
  surface->sign, ...).  A bare ``frozenset`` of surface forms cannot carry
  the month number, day offset or direction sign a slot needs; those
  values are facts encoded via the loader's filename convention
  (``month_6.voc``, ``named_day_+1.voc``, ``marker_past.voc``), so no
  behaviour leaks into the JSON.  See ``loader.py``.
* ``Resolution.value`` is a :class:`~chronologia.astrodate.DateSpan`
  (endpoints are always ``AstroDate``); the ``DateTimeResolution`` is derived
  from the span's width, not stored, per the doc's reckoning model.
* ``SlotOrder`` is expanded into a tuple of parsed ``SlotElement`` (the
  doc names it as an opaque type); optionality (``DAY?``) and the
  slot/connector distinction are pre-parsed so the matcher stays a plain
  walk.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Callable, FrozenSet, Mapping, Optional, Tuple

from chronologia.astrodate import DateSpan

if TYPE_CHECKING:
    from numtag import NumberMention


class Direction(Enum):
    """Declared direction of an offset marker.

    The *sign* of a ``relative_offset`` comes from the marker's declared
    direction, engine-side -- never re-derived per language.  This is what
    makes the "N units ago" sign-flip bug class unwritable.
    """
    PAST = -1
    FUTURE = 1


@dataclass(frozen=True)
class Token:
    """A single lexical unit.

    ``text`` is the normalised form the matcher sees; ``raw`` is the
    original surface form kept for remainder reconstruction.
    """
    text: str
    raw: str
    index: int
    is_number: bool = False
    value: Optional[float] = None
    # half-open character extent ``[char_start, char_end)`` into the ORIGINAL
    # utterance the tokenizer read, recorded from the regex match offsets.
    # ``None`` on tokens the engine synthesised (a folded spelled number keeps
    # the extent of the surface run it replaced).  Never recovered by string
    # search -- it rides along from the one place that knows it, the tokenizer.
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    # Whether the token's FIRST character was upper-case in the original
    # utterance (``text``/``raw`` are lower-cased for matching, so the case is
    # recorded here at tokenise time).  Read for the proper-noun positional
    # guard on the bare-daypart reading; ``False`` on synthesised tokens.
    cap: bool = False
    # Whether the token IMMEDIATELY PRECEDING this one (in the original
    # utterance, before number folding) opened with a capital.  Recorded at
    # tokenise time so it survives the fold that would otherwise turn a spelled
    # capitalised predecessor into a bare digit ("Twelfth" -> "12"), letting the
    # proper-noun guard fire on "Twelfth Night" as well as "Bonfire Night".
    prev_cap: bool = False
    # Whether a number token was IMMEDIATELY preceded by an apostrophe in the
    # original utterance ("'42", "the '90s").  The tokenizer drops the leading
    # apostrophe from ``raw`` (it is a separator, not part of the digit run),
    # so this flag is the only surviving record that the digits carried the
    # apostrophe cue -- the strong signal that licenses a bare two-digit year
    # even when its value is below the year matcher's usual >=32 threshold.
    apostrophe: bool = False
    # Whether a full stop followed this token IMMEDIATELY in the original
    # utterance, with no space between ("b." in "b.c.").  The tokenizer treats
    # the dot as a separator and drops it, so -- like ``apostrophe`` above --
    # this flag is the only surviving record that the letter was written as an
    # abbreviation rather than as a bare word.
    trailing_dot: bool = False
    # Whether a hyphen followed this token IMMEDIATELY in the original
    # utterance ("15-én", "17:30-kor").  The tokenizer drops the hyphen, so
    # this flag is the only record that the next token is a suffix written
    # onto this one, not a separate word ("15 a" with the article "a").
    trailing_hyphen: bool = False
    # Whether a currency symbol (Unicode category Sc) followed this token in
    # the original utterance, with only spaces between ("three thousand $").
    # The tokenizer drops the symbol, so this flag is the only record that a
    # currency measures the number.
    trailing_currency: bool = False
    # Whether a percent, degree, slash, star or dash followed this token with
    # only spaces between ("5 %", "5 -10").
    trailing_symbol: bool = False
    # Whether a percent sign followed this token ("30%", "20 %").
    trailing_percent: bool = False
    # Whether the token was written in capitals ("USD") in an utterance that
    # also holds lower-case letters.  ``text`` and ``raw`` are lower-cased, so
    # this flag is the only record that a three letter word is an ISO 4217
    # code and not a word ("all", "try").  In an all-capitals utterance every
    # word is in capitals, so none of them is read as a code.
    upper: bool = False
    # Whether this number token was composed from an INDEFINITE ARTICLE deep-time
    # magnitude ("a million years ago", "a hundred thousand years ago") rather
    # than a spoken numeral.  The article form is a colloquial count-from-now
    # offset -- a single-year point at ``anchor - count*scale`` -- while the
    # numeral form ("66 million", "two thousand") is the geological
    # Before-Present measurement with its sig-fig span.  Set by
    # ``_fold_article_magnitude`` and read by the deep-time resolver, which is
    # the only place that tells the two readings apart once the count is a digit.
    article: bool = False
    # The lower-case source word of a number token folded from one spelled
    # word ("einen" for the 1 of "einen Morgen"); empty on other tokens.
    spelled: str = ""
    # Whether clause punctuation (, . ; : ? !) stood between the previous
    # token and this one in the original utterance.  The tokenizer drops
    # punctuation, so this flag is the only record that two adjacent tokens
    # sat in different clauses; constructions that join neighbouring words
    # ("friday, next week ...") read it to refuse a join across the break.
    break_before: bool = False
    # Whether a sentence end (. ! ? ; or an ellipsis) stood between the
    # previous token and this one.  A comma sets ``break_before`` only.  A dot
    # after digits ("a las 7. Esta noche") counts too, as the number token
    # keeps that dot; a German ordinal dot ("am 3. Abend") also sets it.
    sentence_break_before: bool = False
    # Whether the utterance ends behind this token, or a break follows it.  A
    # reader that gets a cut of the tokens cannot see the word behind.
    ends_clause: bool = False
    # a colon stands between the previous token and this one
    colon_before: bool = False
    # Whether an inverted exclamation mark "¡" stood between the previous
    # token (or the start of the utterance) and this one: the token opens
    # an exclamation.
    exclaim_before: bool = False
    # Whether exactly one ASCII space, and nothing else, stood between the
    # previous token and this one.  A newline, a tab or a dropped dash,
    # ellipsis or punctuation mark clears it.
    one_space_before: bool = False
    # Whether this number token was folded from an ORDINAL ("second", "2nd",
    # Danish "2.", "terceira").  The value alone cannot tell "the second
    # week" (which week) from "two weeks" (how long), so the duration reader
    # reads this flag and refuses an ordinal as a count.
    ordinal: bool = False
    # Whether this number token was folded from a declined day-of-month
    # ordinal WORD ("двадцатого", "двадцять третього").  The Slavic day fold
    # turns the word into a bare digit, so this flag is the only record that an
    # ordinal, not a cardinal, was spoken: "двадцатого числа" names a day,
    # "три числа" ("three numbers") does not.
    day_ordinal: bool = False
    # Whether this number token counts what a unit word after it names ("mil e
    # quinhentas horas", "two thousand five hundred minutes").  A count is no
    # year and no clock, so the year and military-hour slots refuse it.  Set by
    # ``numlayer.mark_counts``, and by the pre-match pipeline for "1000 people".
    count: bool = False
    # Whether the utterance holds a word of ``clause_zone_word.voc``.  Set on
    # every token by ``pipeline.pretokens``, so a range endpoint read on its
    # own knows the words outside its slice.
    zone_said: bool = False
    # Whether this word opens the clock of the date before it ("5 giugno alle
    # 9").  Set by ``pipeline.pretokens`` from the whole utterance.
    dated_clock: bool = False
    # Whether the whole utterance makes this word of ``marker_count_and.voc`` a
    # clock direction: the "d" of kab "seg 5 d 10 n ddqayeq ar 6" (from 5:10 to
    # 6).  Set by ``pipeline.pretokens`` in a range and by
    # ``pipeline.fold_tokens`` for the other signs, because a part of the
    # utterance that is read on its own does not hold the word that is the sign.
    joins_clock: bool = False
    # The numtag mention this token sits inside, for the languages numtag
    # reads (``numlayer.NUMTAG_LANGS``).  A word token keeps its word and
    # carries the mention beside it; a number token folded from a mention
    # carries the mention it stands for.
    mention: Optional["NumberMention"] = field(default=None, compare=False)
    # The texts of the up to three tokens before the first token of a numtag
    # mention, in its clause of the whole utterance; ``None`` on every other
    # token.  After another mention it holds that mention's words, a place
    # mark and the words between the two.  Set by ``numlayer.attach``, so a
    # range endpoint folded on its own still sees the word that makes the
    # mention a year: "since two thousand and ten I have lived here".
    before: Optional[Tuple[str, ...]] = field(default=None, compare=False)
    # On the first token of a mention one or two words before another mention:
    # the last of those words, a place mark for the second mention, and the
    # word after it, in the same clause.  Set by ``numlayer.attach``, so a
    # unit after the second number of a range measures the first one too:
    # "between two thousand and three thousand dollars".
    after: Optional[Tuple[str, ...]] = field(default=None, compare=False)


@dataclass(frozen=True)
class TokenizerModes:
    """Per-language tokenizer switches (facts from ``lang.json``)."""
    split_contractions: bool = False
    ordinal_dot: bool = False
    # the widest digit run ``ordinal_dot`` folds the trailing dot onto.
    # ``None`` (default) is unbounded -- a locale like Hungarian legitimately
    # writes a dotted YEAR that opens a year-first dotted date ("2026.
    # június 20.": the dot after the 4-digit year is a real part of that
    # construction, not a stray sentence period).  German ordinals never run
    # past 2 digits (a day-of-month, a two-digit count), so capping there
    # keeps a bare 4-digit year's trailing SENTENCE period ("Jahr 2027. Es
    # ...") from being folded into the year token as if it were an ordinal
    # dot.  A per-locale fact, not shared logic: the two languages disagree
    # on how wide a genuine ordinal-dot number gets.
    ordinal_dot_max_digits: Optional[int] = None
    # the language writes its everyday numeric date with dots
    # ("15.06.2020"), so that surface is read as one date literal instead of
    # as loose numbers.  Off by default: a language with no dotted
    # convention -- English above all -- must keep reading those digits as
    # the numbers they are.
    dotted_date: bool = False
    # the language groups thousands with a dot and marks the decimal with a
    # comma ("1.234,5" == 1234.5), the Continental-European convention shared
    # by de/es/it/fr/pt/nl/pl/ru/... .  Off by default -- the dot-decimal
    # convention of English (and Hebrew, Malay), where the comma groups
    # thousands ("1,234.5" == 1234.5).  A fact, not logic: the tokenizer reads
    # it to decide which of ',' / '.' inside a digit run is the decimal point
    # and which merely groups thousands, so the SAME two characters are read
    # oppositely per locale instead of silently splitting the number.
    decimal_comma: bool = False
    # the language writes the wall clock with a dot instead of a colon
    # ("klo 9.15", "kello 15.30").  Finnish is the case this exists for:
    # Kielikello's rule on writing clock times prescribes the period
    # ("kellonajan tunnit ja minuutit erotetaan toisistaan pisteellä") and
    # CLDR 47's fi short time pattern is "H.mm", so the dotted form is the
    # standard written one, not a variant.  Off by default, and only safe to
    # turn on together with ``decimal_comma``: it is the comma-decimal
    # convention that frees the dot from ever marking a decimal point, so
    # "15.30" cannot be the number 15.3 in such a locale.  Where the dot IS
    # the decimal point (English), the dotted clock stays cue-licensed
    # through the ``DOTCLOCK``/``PADCLOCK`` slots instead.
    dotted_clock: bool = False
    # the dotted clock binds as one token that keeps its dot spelling, so only
    # a ``DOTCLOCK`` slot reads it and a bare "11.00" (a price, a version)
    # never meets the colon ``CLOCK`` slot.  For a comma-decimal locale whose
    # dotted clock needs a clock word beside it ("11.00 uur").
    dotted_clock_cued: bool = False


@dataclass(frozen=True)
class Conventions:
    """Non-translatable calendar conventions for a language."""
    week_start: str = "monday"
    dmy: bool = True
    hemisphere: Optional[str] = None
    # Year a summer named with one year belongs to: "start" is the year it
    # begins in, "end" the year it ends in (a southern summer spans New Year).
    season_year: str = "start"
    prefer_future: bool = True
    # First day of the two-day weekend, as a Python weekday() index
    # (Monday=0).  The default 5 (Saturday) gives the Sat-Sun weekend of most
    # Western locales; Israel and much of the Arab world rest Friday-Saturday,
    # so their locales set 4 (Friday).  A fact, not logic -- the resolver
    # reads it when building a weekend span.
    weekend_start: int = 5
    # Continental-Germanic clock convention: a bare half-fraction names the
    # half *before* the stated hour ("halb neun" == 08:30, "half negen",
    # "halv nio"), the opposite of English "half nine" == 09:30.  A fact,
    # not logic -- the resolver reads it when a FRACTION binds with no
    # explicit CLOCKDIR.
    bare_half_to: bool = False
    # Finno-Ugric "counting-toward-the-hour" clock convention: a bare
    # fraction names that fraction *of the way toward* the stated (coming)
    # hour, so the quarter forms are unambiguous -- Hungarian "negyed
    # kilenc" == 08:15, "haromnegyed kilenc" == 08:45; Estonian "veerand
    # uheksa" == 08:15, "kolmveerand uheksa" == 08:45 -- alongside the half
    # ("fel kilenc"/"pool uheksa" == 08:30).  Distinct from bare_half_to:
    # the Continental-Germanic family shares the half but a bare quarter
    # ("viertel neun") is regionally ambiguous there, so only these
    # full-system locales opt in.  A fact, not logic -- the resolver reads
    # it when a FRACTION binds with no explicit CLOCKDIR.
    bare_quarter_to: bool = False
    # Twelve-hour reckoning for the toward-hour clock: when a bare toward-hour
    # fraction counts toward the *first* hour ("pol enih" == half toward one),
    # the previous hour is spoken as twelve, not zero -- so the reading is
    # 12:30, not 00:30.  Slovenian, Russian, Polish and Czech colloquial speech
    # all render it this way ("pol enih"/"половина первого"/"wpol do pierwszej"/
    # "pul prvni" == 12:30).  The 24h-reckoning Germanic locales (Danish "halv
    # et" == 00:30, Frisian "healwei ienen") leave it off.  A fact, not logic --
    # the resolver reads it only when the toward-hour subtraction hits zero.
    toward_hour_12h: bool = False
    # A lone spoken twelve is noon, not the next of noon and midnight.  German
    # "12 Uhr" with no day-part word names noon: DWDS, "Mittag", 1a: "Mitte des
    # Tages, (etwa) 12 Uhr".  Midnight takes a night word ("zwölf Uhr nachts").
    lone_twelve_noon: bool = False
    # A clock with the clock word ("Uhr") reads on the 24-hour clock. DIN 5008
    # covers the written digit form only; spelled forms follow the benchmark
    # gold, and spoken German also uses "Uhr" with the 12-hour count.
    clock_word_24h: bool = False
    # The same for a clock with the clock word and minutes added after it
    # ("les vint hores i cinc minuts": IEC, Criteris lingüístics 5.1.2).
    clock_word_minutes_24h: bool = False
    # Bare minutes after a named hour ("midi vingt") end the phrase: a word
    # after them makes the number a count ("midi deux amis").
    landmark_minute_closes: bool = False
    # The same for minutes with a direction word ("mezzogiorno e venti").
    landmark_dir_minute_closes: bool = False
    # The numbers that count minutes in front of a word of
    # ``marker_clock_minutes_first`` and an hour with no article: "dez para
    # sete", and not "às oito para quatro", a table for four.
    bare_to_minutes: Tuple[int, ...] = ()
    # British-colloquial additive bare half: a bare half-fraction names the half
    # *past* the stated hour ("half nine" == 09:30), the OPPOSITE direction of
    # the Continental-Germanic bare_half_to ("halb neun" == 08:30).  Only the
    # half takes this colloquial form -- "quarter nine" is not English, so a
    # bare quarter is rejected.  Distinct from bare_half_to (toward the hour)
    # and from the explicit "half past nine" (which the CLOCKDIR path already
    # handles).  A fact, not logic -- the resolver reads it when a bare FRACTION
    # binds with no CLOCKDIR.  Source: Cambridge Dictionary, "half past";
    # British native-speaker consensus that "half nine" == "half past nine".
    bare_half_past: bool = False
    # Additive bare QUARTER, the past-side mirror of bare_quarter_to: a bare
    # quarter-fraction names the quarter *past* the stated hour ("सवा एक" ==
    # 01:15).  English rejects a bare quarter because "quarter nine" is not
    # English; a locale whose quarter word is as ordinary as its half word
    # opts in here rather than having the reading guessed.  Read only
    # alongside bare_half_past, which owns the additive branch.
    bare_quarter_past: bool = False
    # Positional licensing for the bare-daypart reading: refuse to read a bare
    # DAYPART word ("Night") as a time-of-day band when it is the CAPITALISED
    # tail of a capitalised multi-word phrase -- a proper-noun holiday name such
    # as "Guy Fawkes Night", "Bonfire Night", "Twelfth Night".  Without this the
    # daypart hijacks the noun, stranding the rest of the name and returning
    # tonight's band for a phrase that names no daypart at all.  Set only for
    # languages that capitalise proper nouns but NOT common nouns (English);
    # noun-capitalising languages (German) leave it off, since there a leading
    # capital does not distinguish a proper noun.  A fact, not logic -- the
    # matcher reads it, mirroring the es/gl/pt bare-daypart drop for "mañana".
    daypart_proper_noun_guard: bool = False
    # A bare day part reads only at the start of a sentence or next to a
    # date or clock word: "রাতে ... আসর বসবে" is tonight, while "বর্ষার ভেজা
    # সকালে" (on a wet monsoon morning) names no day.
    bare_daypart_initial: bool = False
    # "since A until B" is a DIRECTIONAL range: "since" past-anchors the start
    # (its most recent past occurrence) while "until" places the end at-or-after
    # that start, so "since monday until friday" reads [last monday, next
    # friday] rather than the both-forward [next monday, next friday] of a plain
    # "from A to B".  Set ONLY for languages whose "since" marker is genuinely
    # past-anchored AND distinct from the forward "from" (English "since").
    # Left off by default because many languages spell "from" and "since" with
    # ONE word that opens a FORWARD closed range (Persian «از», Mirandese "zde",
    # the Romance "desde"/"de") -- there "since A until B" is an ordinary forward
    # interval and must NOT be past-anchored.  A linguistic fact, not logic.
    since_directional: bool = False
    # The count FOLLOWS its unit noun ("siku tano" == day five == five days,
    # "dakika thelathini" == thirty minutes) instead of leading it.  Swahili,
    # like Bantu generally, is head-initial in the noun phrase: the numeral is
    # a modifier and modifiers follow their head, so the count-then-unit order
    # every other locale in the tree spells is simply not available.  Without
    # this the duration reader never starts -- it scans for a count and finds a
    # unit -- and every bare duration in the language returns None while the
    # anchored relative forms built on the same words ("saa tatu zilizopita")
    # resolve normally.  A word-order fact, not logic; a locale whose numeral
    # precedes its noun leaves it off and is untouched.
    duration_count_follows_unit: bool = False
    # "at" surfaces that carry NO fused/agreeing article -- the bare
    # preposition, as opposed to a form that already bakes the article in
    # ("la"/"las"/"al" for Spanish, "à"/"às"/"ao" for Portuguese). A bare-hour
    # clock reading (no CLOCKDIR/FRACTION/MINUTE/MERIDIEM evidence) immediately
    # after one of these is not a licensed clock time: Spanish and Portuguese
    # always name the hour with its agreeing article ("a la una", "às três"),
    # never the bare preposition plus a spelled/digit hour ("a un", "a um" --
    # indistinguishable at the token from the everyday indefinite article/
    # count, so it fabricates a time out of "a un rato" / "a um acordo").
    # A fact, not logic -- the matcher reads it to veto that one reading;
    # languages that mark clock hours without articles at all leave it empty.
    bare_at_markers: FrozenSet[str] = frozenset()
    # The locale joins a clock to the recurrence that follows it with its "of"
    # word ("às dez de cada sábado", "a las diez de cada sábado"), so that
    # word is part of the clock whatever the text after the recurrence is.
    # Where it is off ("at 9 of every monday meeting"), the "of" belongs to
    # the words before the clock unless the recurrence ends the text.
    clock_of_recurrence: bool = False
    # A ``habitual_weekday_<n>.voc`` form after the habitual preposition can also
    # name one certain day (da "om mandagen, da ..."), so it is a rule only with a
    # clock in the text or as the whole text.
    habitual_weekday_ambiguous: bool = False
    # The singular word for the second is also the ordinal ("un segundo puesto",
    # "a second place"), so it is the unit only after one and at the end of the
    # phrase or before a word of ``marker_postposed_direction.voc``.
    second_ends_phrase: bool = False
    # A word from a noun or adjective connector file (``*_noun.voc``,
    # ``*_adjective.voc``) right before an indefinite business-day count does
    # not make it a count: "com tanto sol, um dia útil custa mais".
    business_article_skips_word_classes: bool = False
    # An indefinite article before a business-day unit counts one day only
    # after a lead word (``in``, ``after``, a future direction word, ``marker_business_lead.voc``)
    # within two tokens, or before a word from ``marker_business_trail.voc``
    # ("einen Werktag später"): "depois de um dia útil tão cansativo" names a
    # kind of day.
    business_article_needs_lead: bool = False
    # The lowest spoken hour a NIGHT word moves into the evening half.  The
    # default 6 keeps the Arabic band split (ليل: 1-5 the small hours, 6-11
    # the late evening).  A locale whose night word does not reach that far
    # into the evening sets it higher: in Danish "klokken seks om natten" is
    # not said and 18:00-22:00 is "om aftenen", so da sets 11 and a spoken
    # hour from 6 up to the floor beside a night word names no time.
    night_pm_floor: int = 6
    # the first spoken hour that a night word does not leave in the morning
    night_am_until: int = 6


@dataclass(frozen=True)
class SlotElement:
    """One element of a construction order.

    ``is_slot`` distinguishes an uppercase placeholder (``MONTH``, ``NUM``)
    from a lowercase literal connector (``of``) matched against a vocab
    set.  ``optional`` is the trailing ``?`` in the order string.
    """
    name: str
    optional: bool
    is_slot: bool


@dataclass(frozen=True)
class SlotOrder:
    """A parsed construction order, e.g. ``"MONTH DAY? YEAR?"``."""
    construction: str
    elements: Tuple[SlotElement, ...]
    raw: str


@dataclass(frozen=True)
class LangSpec:
    """Parsed ``lang.json`` plus every loaded vocabulary for a language."""
    lang: str
    months: Mapping[str, int]
    weekdays: Mapping[str, int]
    units: Mapping[str, str]            # surface -> unit kind
    named_days: Mapping[str, int]       # surface -> offset in days
    directions: Mapping[str, int]       # surface -> +1 / -1
    rel_markers: Mapping[str, int]      # surface -> week offset (next=1,...)
    connectors: Mapping[str, frozenset]  # connector name -> surface forms
    # calendar key -> (surface -> month number) for non-Gregorian calendars;
    # fed by the ``month_<calendar>_<n>.voc`` filename convention.  A surface
    # is unique across calendars within a language (loader enforces).
    calendar_months: Mapping[str, Mapping[str, int]]
    lemmas: Mapping[str, str]
    orders: Mapping[str, Tuple[SlotOrder, ...]]
    construction_flags: Mapping[str, Mapping]
    conventions: Conventions
    tokenizer: TokenizerModes
    guards: Mapping[str, int]
    hook: Optional[Callable] = None
    # applied to the raw pretoken stream, before range/connector detection
    # reads it -- unlike ``hook`` (spelled-number fold), which only runs on
    # the post-range fold pass so a range connector never gets swallowed into
    # a folded number.  For token SPLITS a connector needs to see (e.g. a
    # fused proclitic), not number folds.
    pre_hook: Optional[Callable] = None
    # called as ``post_hook(tokens, spec)`` on the folded stream, after the
    # number fold has run on every segment around a held-out second word, so
    # a rewrite that reads the unit after a count sees the whole stream.
    post_hook: Optional[Callable] = None
    # The language tag the number layer reads with, when a region reads its
    # numbers in its own way: ``pt-BR`` counts the short scale ("dois bilhões"
    # is 2*10^9).  ``None`` reads with ``lang``.
    number_lang: Optional[str] = None
    # clock_time slot vocab (surface -> value), all facts from filename convention
    clock_fractions: Mapping[str, int] = field(default_factory=dict)  # -> minutes
    # fraction surfaces (a SUBSET of clock_fractions, so the FRACTION slot still
    # binds them) whose bare reading sits in the hour BEFORE the one spoken:
    # Hindi "पौने दस" is 09:45, a quarter short of the ten it names, while the
    # same locale's "साढ़े तीन" and "सवा एक" count forward from theirs.  The
    # direction is therefore a property of the WORD, not of the locale, which is
    # what separates this from the whole-locale bare_half_to / bare_half_past
    # conventions.  Value is the minute of that earlier hour.
    clock_fractions_prev: Mapping[str, int] = field(default_factory=dict)
    # a spelled genitive-cardinal minute count that only ever names the
    # subtractive CLOCKDIR direction ("без пяти" == without five) -- unlike
    # clock_fractions it carries no bare toward-hour idiom of its own, so it
    # cannot ride the FRACTION slot's bare "FRACTION HOUR" order.
    clock_dir_minutes: Mapping[str, int] = field(default_factory=dict)  # -> minutes
    meridiems: Mapping[str, int] = field(default_factory=dict)        # -> hour offset
    # NIGHT meridiem surfaces (ar ليل, az gecə): the night daypart is a BAND
    # that crosses midnight, not a uniform +12 PM shift.  Small hours stay AM,
    # evening hours go PM, twelve is midnight -- the band-split lives in the
    # resolver (_clock_hms).  A surface here is also present in ``meridiems`` so
    # the MERIDIEM slot binds it; its numeric offset there is unused.
    night_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # Night words on the am half of the 12-hour clock ("drei nachts" is 03:00)
    # that keep an explicit 24-hour clock from 18:00 as written ("23:30
    # nachts").  A surface here is also present in ``meridiems`` with 0.
    am_night_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # The international "am" and "pm" in a language with words of its own; also
    # present in ``meridiems``.
    digit_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # pm-side day-part words whose band a usage source pins: over an explicit
    # 24-hour clock they hold only an hour in that band ("22h da tarde" names
    # no time).  A surface here is also present in ``meridiems`` with 12.
    band_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # pm-side day-part words with a start and no end in a dictionary: they
    # hold each hour from 13 (ro "la ora 18 după-amiaza").  A surface here is
    # also present in ``meridiems`` with 12.
    open_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # Noon words: "zwölf Uhr mittags" is noon.  Beside any other hour the
    # word decides nothing, and the hour reads as if it stood alone.  A
    # surface here is also present in ``meridiems`` with 12.
    noon_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # Noon words of a band ("del mediodía"): the hour is the one nearest
    # noon.  A surface here is also present in ``meridiems`` with 12.
    around_noon_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # Morning words after which twelve is noon, not midnight.
    twelve_noon_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # Words that start a contrasting clause ("but").  A day before one and a
    # clock after it belong to different clauses.
    contrast_words: FrozenSet[str] = field(default_factory=frozenset)
    # Subordinators and relative words ("that", "que", "dat").  A clock after
    # one belongs to the subordinate clause, not to a day before it.
    subordinators: FrozenSet[str] = field(default_factory=frozenset)
    # pt cues of "até hoje" as "to this day": verbs after a fronted "até
    # hoje", memory verbs directly before it, and the clause words that
    # make a fronted "até hoje" a limit.
    persistive_verbs: FrozenSet[str] = field(default_factory=frozenset)
    persistive_memory_verbs: FrozenSet[str] = field(default_factory=frozenset)
    persistive_blockers: FrozenSet[str] = field(default_factory=frozenset)
    # Singular articles after a clock preposition ("a la" in es, ca): they
    # time the hour one only, so a bare number above one behind them is no clock.
    singular_at: FrozenSet[str] = field(default_factory=frozenset)
    # phrases that end like a clock and mean "at the first try"
    first_try: FrozenSet[str] = field(default_factory=frozenset)
    # for a labelled day with no month (``closed_orders``): the words that
    # refuse it in front, the phrases that may follow it, and the phrases that
    # may follow it only before a number
    day_blockers: FrozenSet[str] = field(default_factory=frozenset)
    day_followers: FrozenSet[str] = field(default_factory=frozenset)
    day_leads: FrozenSet[str] = field(default_factory=frozenset)
    # The words directly before a numbered day with no month that leave it out
    # (ca "cada dia menys el 24").  Kept out of ``exclusion_triggers``, because
    # "menys" is also "minus".
    day_excluders: FrozenSet[str] = field(default_factory=frozenset)
    # Words that make a lone hour a clock only behind an article or a clock
    # lead ("20 aquest matí" is a count and a day part), and no ordinal: sr
    # "3. čas", the third lesson.
    clock_led: FrozenSet[str] = field(default_factory=frozenset)
    clock_articles: FrozenSet[str] = field(default_factory=frozenset)
    # The article of an hour above one, alone or joined to its preposition
    # (gl "as", "ás")
    hour_articles: FrozenSet[str] = field(default_factory=frozenset)
    #: forms of "one" that never name the hour: ru "в одном | магазине"
    article_ones: FrozenSet[str] = field(default_factory=frozenset)
    # The endings of an ordinal that is the hour behind "after" (pl "po piątej",
    # and not "po piętnastym", the fifteenth)
    hour_ordinal_endings: FrozenSet[str] = field(default_factory=frozenset)
    # Words behind a number that make it the day of the month (lt "15 dienos")
    day_number_tails: FrozenSet[str] = field(default_factory=frozenset)
    # The article joined to the front of a number word that is the day of the
    # month (he "החמישה עשר", the fifteenth)
    day_number_articles: FrozenSet[str] = field(default_factory=frozenset)
    # Clock prepositions that hold an article and open a clock after a day of
    # the month (it "alle")
    dated_at: FrozenSet[str] = field(default_factory=frozenset)
    # A range word joined to the article of an hour, alone or with the hour one
    # (it "dalle", "dall una")
    hour_leads: FrozenSet[str] = field(default_factory=frozenset)
    # Words that can follow a clock time with minutes and that no number counts
    clock_follow: FrozenSet[str] = field(default_factory=frozenset)
    # Words that join two numbers which count the same thing ("treinta o
    # cuarenta personas")
    number_joins: FrozenSet[str] = field(default_factory=frozenset)
    # Words that end a count after a joining word ("20 por ciento", "treinta y
    # pico invitados")
    count_tails: FrozenSet[str] = field(default_factory=frozenset)
    # Articles that open no clock with minutes: the clock article is another
    # ("el 3 y el 10" are two days).
    clock_not_article: FrozenSet[str] = field(default_factory=frozenset)
    # Night words that need one of ``meridiem_of`` in front, or an at-word in
    # the clock ("5 di notte", never "hotel 5 notte").
    meridiem_needs_of: FrozenSet[str] = field(default_factory=frozenset)
    meridiem_of: FrozenSet[str] = field(default_factory=frozenset)
    # For an hour after a preposition that is no clock preposition ("на 6
    # утра"): the parts of the day that two, three and four count ("на 3 дня"
    # is three days), the endings of an hour said as an ordinal ("на шосту
    # ранку"), and the prepositions and words that can name a time zone ("по
    # Киеву", "6 вечера мск"), and the words of a day that no reader takes
    # ("к среде").
    counted_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    # The parts of the day that two, three and four count behind a minute, each
    # with the hours said with it ("3 дня", never "7 дня")
    counted_meridiem_hours: FrozenSet[str] = field(default_factory=frozenset)
    hour_endings: FrozenSet[str] = field(default_factory=frozenset)
    # Number words that are no hour of a clock (ro "o seara", "a doua seara")
    not_hours: FrozenSet[str] = field(default_factory=frozenset)
    # The same with no minutes and no part of the day beside them (pl "na 5")
    not_lone_hours: FrozenSet[str] = field(default_factory=frozenset)
    # The endings of an ordinal hour behind ``clock_lead`` (pl "na piątą")
    lead_hour_endings: FrozenSet[str] = field(default_factory=frozenset)
    zone_words: FrozenSet[str] = field(default_factory=frozenset)
    unread_days: FrozenSet[str] = field(default_factory=frozenset)
    # Words that may stand between a range word and the end that it opens
    range_end_leads: FrozenSet[str] = field(default_factory=frozenset)
    # Words that say that an end follows; they keep the range behind a "to"
    range_end_words: FrozenSet[str] = field(default_factory=frozenset)
    # Words that may follow a clock and still belong to the clause the clock
    # closes ("à 21 heures pour voir le film"); any other word after a clock
    # opens a new clause ("Monday he said at 3 o'clock he left").
    clock_tails: FrozenSet[str] = field(default_factory=frozenset)
    # Words that open a phrase of place or company behind a clock: "at 8 in the
    # cinema tonight".  Another word there keeps the clock and the part of the
    # day apart.
    place_leads: FrozenSet[str] = field(default_factory=frozenset)
    # Whole phrases of place or company, where the first word alone can open
    # another one: hr "na trgu" (in the square) beside "na koncert" (to the
    # concert), "za dvoje" (for two).
    place_phrases: FrozenSet[str] = field(default_factory=frozenset)
    # Phrases that also open a relative clause with a day word: German
    # "an dem morgen" ("ein Tisch, an dem morgen gegessen wird").
    relative_phrases: FrozenSet[str] = field(default_factory=frozenset)
    # A verb and its person that open a request whose "to" marks a verb and no
    # range: "remind me at 8 to call mum tonight".
    requests: FrozenSet[str] = field(default_factory=frozenset)
    # Articles and possessives that stand before the noun of such a phrase: "at
    # my place".
    determiners: FrozenSet[str] = field(default_factory=frozenset)
    # Words behind a part of the day that take it off the clock in front of it:
    # tr "bu akşam hariç".
    postpositions: FrozenSet[str] = field(default_factory=frozenset)
    # Words behind that "to" that give the part of the day to a thing: "remind
    # me at 8 to buy wine for tonight".
    request_topics: FrozenSet[str] = field(default_factory=frozenset)
    # Words behind a request to remind that open something to do or a told clause:
    # pt "lembra-me às 9 de ligar à mãe esta noite".
    request_deeds: FrozenSet[str] = field(default_factory=frozenset)
    # The word "or" of a language with no ``marker_month_or.voc``: "at 3 pm or on tuesday".
    choices: FrozenSet[str] = field(default_factory=frozenset)
    # The ending that digits take in the genitive of a day: ru "го" of "24-го".
    day_genitives: FrozenSet[str] = field(default_factory=frozenset)
    #: words behind a day that point away from the speaker: fr "ce jour-là", that day
    distal_words: FrozenSet[str] = field(default_factory=frozenset)
    # Words that open a request to remind: "remind me tonight about the exam".
    reminders: FrozenSet[str] = field(default_factory=frozenset)
    # Words of limit or cause in such a request: "remind me at 6 to shower before
    # the concert tonight".
    reminder_bounds: FrozenSet[str] = field(default_factory=frozenset)
    # Words of an alarm or a reminder, which rings once: "wake me up every
    # weekday 5 to 7 am" is five minutes to seven, and no range.
    rings_once: FrozenSet[str] = field(default_factory=frozenset)
    # Meridiem words that are also the adverb "late" (es, pt, gl "tarde").
    # Before a clock and after another word of its clause such a word is the
    # adverb ("llego tarde a las 6:30").  A surface here is also present in
    # ``meridiems``.
    late_meridiems: FrozenSet[str] = field(default_factory=frozenset)
    clock_dirs: Mapping[str, int] = field(default_factory=dict)       # past +1 / to -1
    # season_ref slot vocab (surface -> canonical season name)
    seasons: Mapping[str, str] = field(default_factory=dict)
    # solar_event slot vocab: EVENT surface -> kind ("solstice"/"equinox");
    # SOLARQUAL surface -> canonical season name for the formal equinox names
    # (vernal -> spring, autumnal -> autumn) that are NOT plain season words
    solar_events: Mapping[str, str] = field(default_factory=dict)
    solar_quals: Mapping[str, str] = field(default_factory=dict)
    # scoped_ordinal unit vocab beyond the day/week/month units map
    # (decade/century/millennium surface -> kind); reuses ``units`` for the rest
    scope_units: Mapping[str, str] = field(default_factory=dict)
    # dual-noun unit vocab (surface -> unit kind): Semitic languages fuse the
    # count "two" with the unit into a single dual noun -- Arabic ساعتان /
    # ساعتين ("two hours"), يومين ("two days"), Hebrew שעתיים, יומיים -- with no
    # separate "two" word anywhere in the number vocabulary.  A surface here is
    # read by the duration engine as exactly (2 x unit); it is deliberately NOT
    # folded into ``units`` so no other grammar order (offset/timespan) sees it.
    dual_units: Mapping[str, str] = field(default_factory=dict)
    # bare-unit implied-one vocab (surface -> unit kind): the case form a
    # relative offset with no count takes when the count is an implied one
    # ("через неделю" = in a/one week).  Languages without an article encode
    # only the grammatical singular here so an inflected plural/genitive
    # near-miss ("через недели") stays unmatched; empty for most languages.
    singular_units: Mapping[str, str] = field(default_factory=dict)
    # unit/scope-unit surfaces that are a grammatical PLURAL of a singular
    # surface of the SAME kind (day/days, hour/hours, fortnight/fortnights).
    # Derived at load time from the vocab (a surface that is another same-kind
    # surface plus an ``-s``/``-es`` ending), never hand-listed, so it is
    # populated only for the ``-s``-plural languages and stays empty elsewhere.
    # A scoped-ordinal selection ("the Nth <unit> of ...") is grammatically
    # singular in every language, so a plural unit in that frame is a COUNT,
    # not an ordinal day-of-month -- the matcher vetoes the scoped_ordinal
    # reading when the bound unit is one of these ("the two days of June" is
    # not June 2).  Empty for a non-``-s`` language leaves that reading
    # untouched, so the derivation can never wrongly veto there.
    plural_units: frozenset = frozenset()
    ordinal_suffixes: Tuple[str, ...] = ()
    # weekday cycle binding: cycle name a weekday_ref order resolves against
    # (default None == the calendar's canonical 7-day week)
    day_cycles: Mapping[str, str] = field(default_factory=dict)  # surface -> cycle key
    cycle_positions: Mapping[str, int] = field(default_factory=dict)  # surface -> index
    # per-calendar day-subdivision name (a lang.json fact); its unit->fraction
    # table lives in cycles.DAY_SUBDIVISIONS (French decimal time: 10h/100m/100s)
    day_subdivision: Optional[str] = None
    # "<day> en huit" (fr): the numeral of a day-counted week idiom ->
    # the number of weeks it adds, from ``week_idiom_<weeks>.voc``.  The
    # named day is day one, so "huit" (eight) is one week on.
    week_idioms: Mapping[str, int] = field(default_factory=dict)
    # Word sets of the week idiom and of the "huit jours" reading, kept out of
    # ``connectors`` because they are function words ("à", "ou", "pour") that
    # must not become link words of other readings: what may follow the idiom
    # (``marker_week_idiom_follow.voc``), what joins a second idiom to it
    # (``marker_week_idiom_join.voc``), and what keeps a count of days
    # literal before the count or after the day noun
    # (``marker_day_count_literal_before/after.voc``).
    week_idiom_follow: FrozenSet[str] = frozenset()
    week_idiom_join: FrozenSet[str] = frozenset()
    day_count_literal_before: FrozenSet[str] = frozenset()
    day_count_literal_after: FrozenSet[str] = frozenset()
    # regnal era surface -> (sequence key, segment name), from the
    # regnal_<seqkey>_<segname>.voc filename convention (Japanese nengō)
    regnal_names: Mapping[str, Tuple[str, str]] = field(default_factory=dict)
    # Roman calendar-anchor surface -> anchor name (kalends/nones/ides)
    roman_anchors: Mapping[str, str] = field(default_factory=dict)
    # Athenian eponymous-archon surface -> archon key (chronologia.archons.ARCHONS),
    # from the archon_<key>.voc filename convention
    archon_names: Mapping[str, str] = field(default_factory=dict)
    # deep-time / era vocab (facts from the filename convention)
    # named-period surface -> chronologia PERIODS key (geological/archaeological)
    periods: Mapping[str, str] = field(default_factory=dict)
    # scale-word surface -> multiplier ("million" -> 1_000_000).  Holds every
    # scale surface (the union across dialect scales) so the SCALE slot binds
    # regardless of the active short/long dialect; a surface whose value is
    # dialect-dependent (the "billion"-cognate) additionally appears in
    # ``scales_by_mode`` and the resolver reads that first.
    scales: Mapping[str, int] = field(default_factory=dict)
    # dialect short/long scale overrides: mode ("short"/"long") -> surface ->
    # multiplier.  The AMBIGUOUS billion-cognate ("billion", "billón",
    # "bilione", "bilião"/"bilhão", "bilió", ...) resolves to 10^9 under the
    # short scale and 10^12 under the long scale; the active mode picks.
    scales_by_mode: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    # subdivision-word surface -> chronologia subdivide part (early/mid/late)
    period_parts: Mapping[str, str] = field(default_factory=dict)
    # spoken-decade surface -> tens digit ("nineties" -> 90)
    decade_words: Mapping[str, int] = field(default_factory=dict)
    # clock-landmark surface -> minutes since midnight ("noon" -> 720)
    clock_landmarks: Mapping[str, int] = field(default_factory=dict)
    # daypart surface -> canonical day-part name ("morning", "night"); the band
    # itself lives in chronologia.dayparts (CLDR-cited), keyed by that name.
    # Facts from the ``daypart_<name>.voc`` filename convention.
    dayparts: Mapping[str, str] = field(default_factory=dict)
    # deictic daypart selector surface -> "past"/"future": a marker that picks
    # the nearest past/future occurrence of a time-of-day band rather than a
    # fixed day offset (Indonesian "tadi"/"nanti").  Facts from the
    # ``marker_daypart_past.voc``/``marker_daypart_future.voc`` filenames.
    daypart_deictics: Mapping[str, str] = field(default_factory=dict)
    # bare daypart surfaces that are lexically fused with TODAY ("tonight",
    # "vanavond") -- unlike a plain band word ("night", "avond"), the future-
    # roll decision on a composed clock reading must not run for these; the
    # civil day is always the anchor's own day.  Facts from the
    # ``marker_dayparttoday.voc`` filename.
    daypart_today_words: FrozenSet[str] = field(default_factory=frozenset)
    # Words for a part of today (hr "večeras") that are read only where the
    # text holds no number and no clock word.  Facts from the
    # ``clockless_daypart_<band>.voc`` filenames.
    clockless_dayparts: Mapping[str, str] = field(default_factory=dict)
    # a word for the coming night that keeps the roll of a plain band word (nl
    # "vannacht"): beside the start of a range it names today.
    tonight_words: FrozenSet[str] = field(default_factory=frozenset)
    # the infinitive marker (da "at"): no connector, since da "at" is also
    # the conjunction "that".
    infinitive_words: FrozenSet[str] = field(default_factory=frozenset)
    # bare daypart surfaces lexically fused with YESTERDAY (da "aftes"): the
    # band and a clock in it fall on the day before the anchor.  Facts from the
    # ``marker_daypartyesterday.voc`` filename.
    daypart_yesterday_words: FrozenSet[str] = field(default_factory=frozenset)
    # quantifier surface -> count ("a" -> 1, "couple" -> 2, "half" -> 0.5)
    quantifiers: Mapping[str, float] = field(default_factory=dict)
    # weekend surface forms ("weekend", "fim de semana", "Wochenende", ...)
    weekend_words: FrozenSet[str] = field(default_factory=frozenset)
    #: negation/exception particles that, when they govern a bare reference to
    #: their right ("not tomorrow", "excepto el lunes"), veto it as a *positive*
    #: date -- the residue-veto safety guard against handing back an excluded
    #: day. Empty for a locale that has not declared them (the guard is then a
    #: no-op there). ``exclusion_bound_guards`` are prepositions whose presence
    #: means the phrase is a *bound* ("before friday"), not an exclusion.
    exclusion_triggers: FrozenSet[str] = field(default_factory=frozenset)
    exclusion_bound_guards: FrozenSet[str] = field(default_factory=frozenset)
    #: coordinating triggers (English "but") that read as an exclusion ONLY when
    #: a scope word governs them ("every day but Tuesday" -> exclude Tuesday);
    #: standing alone they are a clause conjunction or discourse opener ("... but
    #: Tuesday is free", "But Tuesday works") and veto nothing. A subset of
    #: ``exclusion_triggers``.
    exclusion_coord: FrozenSet[str] = field(default_factory=frozenset)
    #: scope/quantifier words ("every", "any", "all", "day", "week", ...) that
    #: license a coordinating trigger to read as "except".
    exclusion_scope: FrozenSet[str] = field(default_factory=frozenset)
    #: closed-class filler (copulas/pronouns) the exclusion idiom skips over when
    #: deciding whether a trigger is adjacent ("unless it is Tuesday").
    exclusion_filler: FrozenSet[str] = field(default_factory=frozenset)
    #: German-type verb-final negation: a trigger before the reference negates
    #: the clause-final verb, not the reference, when the clause ends in a word
    #: with one of ``exclusion_verb_suffixes`` (infinitive endings) and no
    #: ``exclusion_contrast`` word ("sondern") follows in the sentence.
    exclusion_contrast: FrozenSet[str] = field(default_factory=frozenset)
    exclusion_verb_suffixes: FrozenSet[str] = field(default_factory=frozenset)
    #: the exclusion triggers that can negate the verb («nicht»); a
    #: preposition («außer») or a determiner («kein») always excludes.
    exclusion_particles: FrozenSet[str] = field(default_factory=frozenset)
    #: weekday surfaces that are also an interjection ("¡Miércoles!")
    interjections: FrozenSet[str] = field(default_factory=frozenset)
    #: the "se" of "¡Miércoles, se me regó!"
    interjection_follow: FrozenSet[str] = field(default_factory=frozenset)
    #: the dative clitic after it ("me", "te", "le")
    interjection_dative: FrozenSet[str] = field(default_factory=frozenset)
    # Words of the planted-season veto: kept out of ``connectors``, which other
    # rules read as the set of function words.
    planting_verbs: FrozenSet[str] = field(default_factory=frozenset)
    planting_fillers: FrozenSet[str] = field(default_factory=frozenset)
    planting_relatives: FrozenSet[str] = field(default_factory=frozenset)
    planting_possessives: FrozenSet[str] = field(default_factory=frozenset)
    planting_time_cues: FrozenSet[str] = field(default_factory=frozenset)
    planting_adjuncts: FrozenSet[str] = field(default_factory=frozenset)
    plant_seasons: FrozenSet[str] = field(default_factory=frozenset)
    season_quantifiers: FrozenSet[str] = field(default_factory=frozenset)
    # Words of the verb-season veto, also kept out of ``connectors``.
    verb_seasons: FrozenSet[str] = field(default_factory=frozenset)
    verb_season_objects: FrozenSet[str] = field(default_factory=frozenset)
    verb_season_noun_cues: FrozenSet[str] = field(default_factory=frozenset)
    # the clock prepositions that also introduce a counted group ("at", "a",
    # "om"), and the nouns that count people or things a clock never takes
    # ("people", "vecinas", "mensen"); read by the counted-hour test only, so
    # neither joins the connectors
    at_counts: FrozenSet[str] = field(default_factory=frozenset)
    counted_noun: FrozenSet[str] = field(default_factory=frozenset)
    # Nouns that a round year before them counts and that stand in no clock
    # rule, those whose form only a number asks for (ru "жителей"), and the words
    # that open a year and are in no connector of their own (mk "во")
    year_counted_noun: FrozenSet[str] = field(default_factory=frozenset)
    counted_genitive: FrozenSet[str] = field(default_factory=frozenset)
    year_leads: FrozenSet[str] = field(default_factory=frozenset)
    # The month names that alone are another word (ro "mai", more), the short
    # forms that are the month only in a date or a list of months (ro "noi",
    # we), the words in front that make a name the month or the other word, the
    # endings of a day number (bg "24-ти"), and "or" between two months; a
    # connector would join a date to its clock.
    homograph_months: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_shorts: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_cues: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_afters: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_capitals: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_no_dayparts: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_no_cues: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_counts: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_ranks: FrozenSet[str] = field(default_factory=frozenset)
    homograph_month_day_endings: FrozenSet[str] = field(
        default_factory=frozenset)
    month_or: FrozenSet[str] = field(default_factory=frozenset)
    # The words that "ten minutes to six" follows as a clock time: kept out of
    # ``connectors``, which other rules read as the set of function words.
    minutes_to_after: FrozenSet[str] = field(default_factory=frozenset)
    # Every form of the nouns for a day, a week, a month and a year (da "dagen"):
    # kept out of ``units``, where "den dagen" is a length, and of ``connectors``.
    day_or_longer: FrozenSet[str] = field(default_factory=frozenset)
    # The one-word forms of "of the" before a plural (pt "dos"): kept out of
    # ``connectors``, which other rules read as the set of function words.
    of_the_plurals: FrozenSet[str] = field(default_factory=frozenset)
    # the nouns that count a dose: "at 10 two tablets"
    counted_dose: FrozenSet[str] = field(default_factory=frozenset)
    # the forms that only a one counts: "at eight one injection"
    counted_one: FrozenSet[str] = field(default_factory=frozenset)
    upcoming: FrozenSet[str] = field(default_factory=frozenset)
    # the words that join two alarm hours that share one later meridiem, from
    # ``marker_alarm_joiner.voc``
    alarm_joiners: FrozenSet[str] = field(default_factory=frozenset)
    # holiday_ref surface -> well-known holiday key ("christmas", "easter");
    # derived at load time from the holidays engine's i18n tables (native
    # names + translations + curated spoken aliases), never hand-listed here
    holidays: Mapping[str, str] = field(default_factory=dict)
    # well-known holiday key -> provenance label ("PT:Natal"), for explain()
    holiday_sources: Mapping[str, str] = field(default_factory=dict)
    # clock timezone surface -> base UTC offset in minutes ("utc"/"gmt" -> 0);
    # a trailing signed offset on the surface token ("utc+2") is added at
    # resolve time.  Facts from the ``clock_zone_<minutes>.voc`` convention.
    clock_zones: Mapping[str, int] = field(default_factory=dict)
    # weekday forms that name every such day after a word of
    # ``marker_recur_habitual.voc`` (da "om mandagen") -> weekday index.  Facts
    # from the ``habitual_weekday_<n>.voc`` convention.
    habitual_weekdays: Mapping[str, int] = field(default_factory=dict)
    # one word that names every such day by itself (uk "щовівторка") -> weekday
    # index.  Facts from the ``freq_weekday_<n>.voc`` convention.
    freq_weekdays: Mapping[str, int] = field(default_factory=dict)
    # international zone codes ("est", "cet") from ``data/zone_codes.tab``, shared
    # by every locale; read only from a token written in capitals.
    capital_zones: Mapping[str, int] = field(default_factory=dict)
    # "<city> time" surface -> IANA zone name ("new york time" ->
    # "America/New_York"), from ``zone_cities.json``.  The offset is
    # resolved on the target date, so DST applies.
    zone_cities: Mapping[str, str] = field(default_factory=dict)
    # country/region-name surface -> jurisdiction code ("portugal" -> "PT"),
    # from the ``jurisdiction_<code>.voc`` convention. Per-locale opt-in vocab
    # covering only the jurisdictions that locale names; empty for a locale
    # that has not declared any, in which case "every holiday in <X>" simply
    # never matches (never a shared cross-locale list).
    jurisdictions: Mapping[str, str] = field(default_factory=dict)
    # full weekday names only, excluding abbreviations: the bare-weekday order
    # binds against these so short abbreviation surfaces that collide with
    # common words (de "so", nl "zo", es "mar") never resolve without a marker,
    # while marker-ed orders still accept both via ``weekdays``
    weekday_full: Mapping[str, int] = field(default_factory=dict)
    # marker POSITIONALITY: role name (open-range / recurrence-bound marker,
    # e.g. "until", "since", "for") -> where that marker sits relative to the
    # date it frames -- "pre" (leads, the default), "post" (a postposed bound
    # word trailing its date: Finnish "asti", Turkish "kadar", Basque "arte"),
    # or "affix" (a bound suffix fused onto the date's final surface token:
    # Hungarian "-ig", "péntekig" = "péntek" + "ig").  A role absent from this
    # map is "pre".  The engine consults this fact so agglutinative /
    # postpositional languages express these constructions natively instead of
    # being documented exceptions.  Loaded from ``lang.json`` ``positions``.
    positions: Mapping[str, str] = field(default_factory=dict)
    # the spaced form of each surface written with a zero-width non-joiner; its
    # words make one compound only when no punctuation stands between them
    spaced_compounds: FrozenSet[str] = frozenset()


class Reason(str, Enum):
    """Why a reading has a low confidence."""
    # also a place name: "avenida 25 de abril"
    LOCATION_NAME = "location_name"
    # also the name of a holiday or of a thing named for one: "the christmas
    # spirit"
    HOLIDAY_NAME = "holiday_name"
    # also a person's name or another proper name: "don Domingo"
    PROPER_NAME = "proper_name"
    # a number or an ordinal is also the indefinite article: "one day of
    # winter"; the value is numtag's
    ARTICLE = "article"
    # a date word has a more frequent other sense: "o mar"; the value is
    # numtag's
    HOMOGRAPH = "homograph"
    # the words state a custom, not a point in time: "ogni inverno"
    HABITUAL = "habitual"
    # a focus particle makes the date the unlikely case: "même en plein été"
    CONCESSIVE = "concessive"
    # an indefinite frame sets a scene: "numa manhã de inverno"
    SCENE_FRAME = "scene_frame"
    # the number counts the next noun: "a las 5 personas"
    COUNTED_NOUN = "counted_noun"


@dataclass(frozen=True)
class Match:
    """One construction claiming a span of tokens."""
    construction: str
    span: Tuple[int, int]               # (start, end) exclusive
    slots: Mapping[str, Token]
    # which registered calendar a CAL_MONTH slot resolved to, if any
    calendar: Optional[str] = None
    # a bare-hour clock read from a number that more likely counts the word
    # after it ("a las 5 personas", "look at 5 houses"); see
    # ``ConstructionMatcher._flag_counted_hours``
    doubt: bool = False
    # why the reading is weak; never part of equality
    reasons: FrozenSet[Reason] = field(default=frozenset(), compare=False)

    @property
    def length(self) -> int:
        return self.span[1] - self.span[0]


@dataclass(frozen=True)
class Resolution:
    """The semantic value of a match, before any formatting.

    ``value`` is a :class:`DateSpan`: referential width is primitive, and the
    ``DateTimeResolution`` is *derived* from the span's width rather than
    carried as a separate, potentially-inconsistent tag.
    """
    value: DateSpan
    consumed: Tuple[int, ...]
    #: set by the "week of X" post-pass when it widens an inner date to its
    #: seven-day calendar week.  A widened week is a span, not a day: a lone
    #: clock/daypart must NOT compose a pinpoint time onto it ("the week of
    #: June 15 at 3pm" is not a one-minute reading), so the constraint core reads this
    #: flag to keep the week and strand the clock in the remainder instead.
    week_widened: bool = False
