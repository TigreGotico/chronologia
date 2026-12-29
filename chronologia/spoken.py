"""The spoken form of a date, a clock time, a year or a length of time.

Each function takes a BCP 47 tag. A lect tag (``pt-PT-x-lisbon``) falls back
to its base. A region that the data does not list falls back to the language
(RFC 4647 lookup: ``es-GQ`` reads as ``es``). The output is words only. The language rules are data in
``chronologia/locale/<lang>/spoken.json``, and every number word comes from
``numtag.spell``.

A language with no writer raises :class:`UnsupportedForm`, a ``ValueError``.
A value out of range or a date that does not exist raises ``ValueError``.
"""
import calendar
import json
import math
import os
import re
from datetime import date as Date, timedelta
from functools import lru_cache
from typing import Optional, Union

from numtag import SpokenForm, spell

from chronologia.langtag import resolve_tag
from chronologia.version import VERSION_STR

_LOCALE_DIR = os.path.join(os.path.dirname(__file__), "locale")


class UnsupportedForm(ValueError):
    """The language has no reading for this form, field, style or case."""

    def __init__(self, tag: str, form: str, detail: str):
        super().__init__(f"{tag}: no {form} reading for {detail}")
        self.tag = tag
        self.form = form
        self.detail = detail


def _base_tag(tag: str) -> tuple:
    """(language, region) of a tag, with the private-use part removed."""
    language, _, region = resolve_tag(tag, "spoken.json").partition("-")
    return language, region.upper() or None


@lru_cache(maxsize=None)
def _rules_for(language: str) -> Optional[dict]:
    path = os.path.join(_LOCALE_DIR, language, "spoken.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def _tag_rules(language: str, key: str) -> Optional[dict]:
    """The language rules with the regional block of the key over them."""
    rules = _rules_for(language)
    if rules is None or key not in rules["tags"]:
        return None
    regions = rules.get("regions", {})
    block = regions.get(key, {})
    if isinstance(block, str):
        block = regions[block]
    return {**rules, **block}


def _rules(tag: str, form: str) -> tuple:
    """The writer data and the base tag that numtag reads."""
    language, region = _base_tag(tag)
    key = language if region is None else f"{language}-{region}"
    rules = _tag_rules(language, key)
    if rules is None and key != language:
        key = language
        rules = _tag_rules(language, key)
    if rules is None:
        raise UnsupportedForm(tag, form, "this language")
    return rules, key


@lru_cache(maxsize=None)
def _at_rules(tag: str) -> dict:
    """The writer data with the changes of "at_form" over it: the hour that a
    preposition governs, and the phrases that change with it."""
    rules, _ = _rules(tag, "time")
    if "at_form" not in rules:
        raise UnsupportedForm(tag, "time", "at=True")
    form = rules["at_form"]
    rules = {**rules, "hour_words": {**rules.get("hour_words", {}),
                                     **form.get("hour_words", {})}}
    if "digits" in form:
        rules["digits"] = {**rules["digits"], **form["digits"]}
    if "entries" in form:
        table = [{**entry, **form["entries"].get(entry["text"], {})}
                 for entry in rules["phrase"]["table"]]
        rules["phrase"] = {**rules["phrase"], "table": table}
    return rules


def _with_preposition(tag: str, speak: str, lead: Optional[int],
                      templates: dict) -> str:
    """The reading in the template of the whole reading, of a phrase that no
    hour leads ("un cuarto para las diez"), of its first word, or "default"."""
    first = speak.partition(" ")[0]
    keys = (speak, first, "default") if lead is not None \
        else (speak, "phrase", "default")
    template = next(templates[key] for key in keys if key in templates)
    if template is None:
        raise UnsupportedForm(tag, "time", f"at=True with {speak!r}")
    return template.format(speak)


def writes(tag: str) -> bool:
    """True when chronologia has a date, a time and a year writer for the tag."""
    try:
        spoken_date(tag, day=1, month=1, year=2000)
        spoken_time(tag, 13, 30)
        spoken_year(tag, 2000)
    except UnsupportedForm:
        return False
    return True


def revision() -> str:
    """The version string of the writer data."""
    return VERSION_STR


def _number(value: int, tag: str, gender: str,
            form: SpokenForm = SpokenForm.CARDINAL,
            case: Optional[str] = None, reason: Optional[str] = None,
            names: Optional[list] = None) -> str:
    """The spelling whose variant names equal ``names``, else the first one
    with the given reason, else the best spelling."""
    spellings = spell(str(value), tag, form=form, gender=gender, case=case)
    if names is not None:
        wanted = frozenset(names)
        named = next((s.text for s in spellings if s.names == wanted), None)
        if named is not None:
            return named
    return next((s.text for s in spellings if s.reason.value == reason),
                spellings[0].text)


def _count(value: int, unit: str, gender: str, tag: str, rules: dict) -> str:
    singular, plural = rules["units"][unit]
    one = value == 1 or (value == 0 and not rules["zero_is_plural"])
    return f"{_number(value, tag, gender)} {singular if one else plural}"


def _year(year: int, tag: str, rules: dict,
          case: Optional[str] = None) -> str:
    """The year as one cardinal, or as hundreds where the language says so."""
    spec = rules.get("year_hundreds")
    if str(year) in rules.get("year_exact", ()):
        words = rules["year_exact"][str(year)]
    elif "year_form" in rules:
        words = spell(str(year), tag, form=SpokenForm(rules["year_form"]),
                      case=case)[0].text
    elif spec is None or not spec["from"] <= year <= spec["to"] \
            or any(a <= year <= b for a, b in spec.get("skip", [])):
        words = _number(year, tag, rules["year_gender"], case=case,
                        names=rules.get("year_spelling"))
    else:
        high, low = divmod(year, 100)
        words = _number(high, tag, rules["year_gender"]) + spec["word"]
        if low >= spec.get("pair_low", 100):
            words = _number(high, tag, rules["year_gender"]) + " " + \
                _number(low, tag, rules["year_gender"])
        elif low:
            one = _number(1, tag, rules["year_gender"])
            tail = _number(low, tag, rules["year_gender"])
            prefix = spec.get("low_prefix", "") if low < 10 else ""
            words += spec.get("joiner", "") + prefix + (
                spec["one"] if tail == one and "one" in spec else tail)
        else:
            words += spec.get("round", "")
    final = rules.get("year_final")
    if final:
        head, _, last = words.rpartition(" ")
        words = f"{head} {final.get(last, last)}".strip()
    return words


def _decline(words: str, endings: list) -> str:
    """The last word with the first ending pair [old, new] that fits it
    replaced, for a form that numtag does not spell. An empty old ending fits
    every word."""
    head, _, last = words.rpartition(" ")
    old, new = next(e for e in endings if last.endswith(e[0]))
    return f"{head} {last.removesuffix(old)}{new}".strip()


def _drop_final_n(words: str, rules: dict) -> str:
    """The n rule of Luxembourgish: the ending -en keeps its n only before some
    letters, "éischten Abrëll" and "éischte Mäerz"."""
    keep = rules.get("final_n_before")
    return re.sub(f"en (?=[^{keep}])", "e ", words, flags=re.IGNORECASE) \
        if keep else words


def _before_noun(words: str, rules: dict) -> str:
    """The number as it stands before the noun that it counts: hu "kettő" to
    "két", sk "dvadsaťjedna" to "dvadsaťjeden"."""
    endings = rules.get("before_noun")
    return _decline(words, endings) if endings else words


def _ordinal_year(year: int, tag: str, case: Optional[str],
                  rules: dict) -> str:
    """The year as an ordinal in the case, with the noun of that case."""
    spec = rules["year_ordinal"]
    endings = spec.get("endings", {}).get(case)
    try:
        if endings:
            words = _decline(_number(year, tag, spec["gender"],
                                     SpokenForm.ORDINAL), endings)
        else:
            words = _number(year, tag, spec["gender"], SpokenForm.ORDINAL,
                            case)
    except ValueError:
        raise UnsupportedForm(tag, "year", f"case {case!r}") from None
    if spec.get("join_thousands") and year % 1000 == 0:
        words = words.replace(" ", "")
    noun = spec["nouns"].get(case)
    return f"{words} {noun}" if noun else words


def _hour_number(value: int, tag: str, gender: Optional[str], rules: dict,
                 case: Optional[str] = None) -> str:
    """The hour as its own word, an ordinal ("hour_form") or a cardinal. The
    form "ordinal_from_one" has no zero, so the hour 0 stays a cardinal."""
    word = rules.get("hour_words", {}).get(str(value))
    if word:
        return word
    kind = rules.get("hour_form")
    form = SpokenForm.ORDINAL if kind == "ordinal" \
        or kind == "ordinal_from_one" and value else SpokenForm.CARDINAL
    return _number(value, tag, gender, form, case)


def _named_hour(hour: int, rules: dict) -> Optional[str]:
    """The word that replaces the hour and its noun: "midi", "minuit"."""
    return rules.get("hour_names", {}).get(str(hour))


def _hour_noun(value: int, noun, rules: dict) -> str:
    """The noun after an hour: a string, [singular, plural], or a map from
    the plural category of the hour."""
    if isinstance(noun, dict):
        return noun[_plural_category(value, rules)]
    if isinstance(noun, list):
        return noun[0] if value == 1 else noun[1]
    return noun


def _check_year(year: int):
    if not 1 <= year <= 9999:
        raise ValueError(f"year {year} is outside 1 to 9999")


def _check_date(day, month, year, weekday):
    alone = day is None and month is None and year is None
    if alone and weekday is None:
        raise ValueError("a date needs a day, a month, a year or a weekday")
    if year is not None:
        _check_year(year)
    if month is not None and not 1 <= month <= 12:
        raise ValueError(f"month {month} is outside 1 to 12")
    if day is not None:
        if month is None and year is not None:
            raise ValueError("a day and a year need a month")
        # with no year, 29 February exists
        last = calendar.monthrange(year or 2000, month)[1] if month else 31
        if not 1 <= day <= last:
            raise ValueError(f"day {day} does not exist in month {month}")
    if weekday is not None:
        if day is None and not alone:
            raise ValueError("a weekday needs a day")
        if not 0 <= weekday <= 6:
            raise ValueError(f"weekday {weekday} is outside 0 to 6")
        if None not in (day, month, year) \
                and calendar.weekday(year, month, day) != weekday:
            raise ValueError("the weekday does not match the date")


def _refuse(tag: str, form: str, **marks):
    for name, value in marks.items():
        if value is not None:
            raise UnsupportedForm(tag, form, f"{name} {value!r}")


def spoken_date(tag: str, *, day: Optional[int] = None,
                month: Optional[int] = None, year: Optional[int] = None,
                weekday: Optional[int] = None, case: Optional[str] = None,
                declension: Optional[str] = None,
                standalone: bool = False,
                now: Optional[Date] = None, at: bool = False) -> str:
    """The spoken form of a full or partial date.

    A day alone gives the day reading, a month alone the month name and a
    weekday alone the weekday name.
    ``weekday`` is 0 for Monday, as ``datetime.weekday()``.
    ``standalone`` gives the form that fills a sentence slot with no word
    before it: "Mittwoch, vierter März".
    With ``now``, a full date that is the day before, the day of or the day
    after ``now`` gives that day word alone: "tomorrow".
    ``at`` gives the form that says when something happens, with its
    preposition, its article or its case: "on Friday", "am vierten März". A day
    word has none. It takes no ``standalone``, ``case`` or ``declension``.
    """
    rules, base = _rules(tag, "date")
    _check_date(day, month, year, weekday)
    if at:
        if standalone or case is not None or declension is not None:
            raise ValueError("at takes no standalone, case and declension")
        if "at_date" not in rules:
            raise UnsupportedForm(tag, "date", "at=True")
        # Its other keys replace those of the language: the weekdays in a case.
        rules = {**rules, **rules["at_date"]}
        case = rules.get("case")
    if standalone:
        rules = {**rules, **rules.get("standalone_date", {})}
    if standalone and rules.get("refuse_standalone_date") \
            and (day is not None or month is not None or year is not None):
        raise UnsupportedForm(tag, "date", "a standalone date")
    if weekday is not None and rules.get("weekday_alone") \
            and (day, month, year) != (None, None, None):
        raise UnsupportedForm(tag, "date", "a weekday with a date")
    day_case = rules.get("day_case")
    if day_case is None:
        _refuse(tag, "date", case=case, declension=declension)
    elif standalone and declension is None and case is None:
        declension = day_case.get("standalone_declension")
    elif declension is not None and declension not in day_case["declensions"]:
        raise UnsupportedForm(tag, "date", f"declension {declension!r}")
    fields = {}
    if day is not None:
        form = SpokenForm.ORDINAL if day in rules["day_ordinal"] \
            else SpokenForm.CARDINAL
        if str(day) in rules.get("day_words", {}):
            fields["day"] = rules["day_words"][str(day)]
        elif day_case is None:
            # da: "anden maj" beside the neuter year "to tusind og et"
            gender = rules.get("day_gender", rules["year_gender"])
            fields["day"] = _number(day, base, gender, form)
            if "day_endings" in rules:
                # sk declines the ten too: "dvadsiateho prvého"
                parts = fields["day"].split() \
                    if rules.get("day_endings_each") else [fields["day"]]
                fields["day"] = " ".join(
                    _decline(part, rules["day_endings"]) for part in parts)
        else:
            try:
                reason = day_case["declensions"][
                    declension or day_case["default_declension"]]
                fields["day"] = _number(day, base, day_case["gender"], form,
                                        case or day_case["default"], reason)
            except ValueError:
                detail = f"case {case or day_case['default']!r}"
                raise UnsupportedForm(tag, "date", detail) from None
    if month is not None:
        months = rules.get("months_day", rules["months"]) \
            if day is not None else rules["months"]
        if year is not None:
            months = rules.get("months_year", months)
        fields["month"] = months[month - 1]
    if year is not None:
        fields["year"] = _ordinal_year(year, base, rules["year_ordinal"][
            "date_case"], rules) if "year_ordinal" in rules \
            else _year(year, base, rules, rules.get("date_year_case"))
    order = rules.get("date_order", ("day", "month", "year"))
    date = _join_date([(f, fields[f]) for f in order if f in fields], rules)
    day_word = _day_word(_base_tag(tag)[0], day, month, year, now)
    if day_word:
        return day_word
    if at:
        shape = _date_shape(day, month, year, weekday)
        lead = next(value for value in (weekday, day, month, year)
                    if value is not None)
        return _date_template(tag, rules["templates"], shape, lead).format(
            date=date, Date=date[:1].upper() + date[1:],
            weekday=weekday is not None and rules["weekdays"][weekday])
    if weekday is not None:
        name = rules["weekdays"][weekday]
        separator = rules.get("weekday_separator", " ") \
            if standalone and date else " "
        date = f"{date} {name}".lstrip() if rules.get("weekday_last") \
            else f"{name}{separator}{date}".rstrip()
    return _drop_final_n(date, rules)


def _date_shape(day: Optional[int], month: Optional[int], year: Optional[int],
                weekday: Optional[int]) -> str:
    """The names of the fields that a date has, as in "weekday day month". The
    year counts only when there is no day."""
    fields = {"weekday": weekday, "day": day, "month": month,
              "year": year if day is None else None}
    return " ".join(name for name, value in fields.items()
                    if value is not None)


def _date_template(tag: str, templates: dict, shape: str, lead: int) -> str:
    """The template of the shape. A map in its place is keyed by the number of
    the first field: Portuguese "no sábado", "na sexta-feira"."""
    template = templates.get(shape)
    if isinstance(template, dict):
        template = template.get(str(lead), template["default"])
    if template is None:
        raise UnsupportedForm(tag, "date", f"at=True with the {shape}")
    return template


def spoken_date_time(tag: str, hour: int, minute: int = 0, *,
                     day: Optional[int] = None, month: Optional[int] = None,
                     year: Optional[int] = None,
                     weekday: Optional[int] = None,
                     now: Optional[Date] = None, clock: str = "24h",
                     style: str = "digits", period: bool = False,
                     at: bool = False) -> str:
    """The spoken form of a date with a clock time: "Friday at nine o'clock".

    The time has its preposition always. ``at`` gives the date its preposition
    too: "on Friday at nine o'clock". The date needs a weekday or a day. The
    other options are those of ``spoken_date`` and ``spoken_time``.
    """
    if day is None and weekday is None:
        raise ValueError("a date with a time needs a weekday or a day")
    rules, _ = _rules(tag, "date and time")
    if "date_time" not in rules:
        raise UnsupportedForm(tag, "date and time", "this language")
    date = spoken_date(tag, day=day, month=month, year=year, weekday=weekday,
                       now=now, at=at)
    time = spoken_time(tag, hour, minute, clock=clock, style=style,
                       period=period, at=True)
    shape = "day word" if _day_word(_base_tag(tag)[0], day, month, year, now) \
        else _date_shape(day, month, year, weekday)
    return date + rules["date_time"].get(shape, " ") + time


def _day_word(language: str, day: Optional[int], month: Optional[int],
              year: Optional[int], now: Optional[Date]) -> Optional[str]:
    """The word for the day before, of or after ``now``: the first surface of
    the reader's ``named_day_<away>.voc``, which is the standard form, or
    ``near_days`` in a language with no reader."""
    if now is None or None in (day, month, year):
        return None
    away = (Date(year, month, day) - Date(now.year, now.month, now.day)).days
    if away not in (-1, 0, 1):
        return None
    rules = _rules_for(language)
    if rules and "near_days" in rules:
        return rules["near_days"][away + 1]
    path = os.path.join(_LOCALE_DIR, language, f"named_day_{away}.voc")
    with open(path, encoding="utf-8") as fh:
        return next(line.strip() for line in fh
                    if line.strip() and not line.startswith("#"))


def _join_date(fields: list, rules: dict) -> str:
    """The (name, words) fields with the joiner, elided before a vowel when the
    language says so ("d'abril"). A joiner given as a map is keyed by the two
    field names ("day month") and is empty for the other pairs."""
    joiner = rules["date_joiner"]
    elision = rules.get("joiner_elision")
    date, last = "", None
    for name, word in fields:
        if last is None:
            date = word
        elif elision and word[0] in elision["before"]:
            date += elision["form"] + word
        else:
            between = joiner if isinstance(joiner, str) \
                else joiner.get(f"{last} {name}", "")
            date += f" {between} {word}" if between else f" {word}"
        last = name
    return date


def _day_period(hour: int, minute: int, rules: dict) -> str:
    """The last period that starts at or before the time. An entry is
    [hour, word] or [hour, word, minute]."""
    return [word for start, word, *at in rules["day_periods"]
            if (hour, minute) >= (start, *at)][-1]


class _Words(dict):
    """The words a phrase template can name, spelled when first used."""

    def __init__(self, hour: int, minute: int, entry: dict, tag: str,
                 rules: dict, shown: Optional[int] = None):
        super().__init__()
        self.hour, self.minute, self.entry = hour, minute, entry
        self.shown = hour % 12 or 12 if shown is None else shown
        self.tag, self.rules = tag, rules
        self.named = False
        self.lead = None
        self.names_next = False

    def _in_case(self, case: Optional[str], spell_in) -> str:
        """The hour in the case: numtag spells it, or the endings of the data
        change the plain number."""
        endings = self.rules.get("phrase", {}).get("hour_endings", {}).get(case)
        return _decline(spell_in(None), endings) if endings \
            else spell_in(case)

    def _hour(self, value: int) -> str:
        phrase = self.rules.get("phrase", {})
        gender = phrase["hour_gender"] if "hour_gender" in phrase \
            else self.rules["hour_gender"]
        return self._in_case(
            self.entry.get("hour_case"),
            lambda case: _hour_number(value, self.tag, gender, self.rules,
                                      case))

    def _ordinal(self, value: int) -> str:
        spec = self.rules["phrase"]["ordinal"]
        # sk "pol jednej": the hour 1 is a cardinal among the ordinals
        form = SpokenForm.CARDINAL if value in spec.get("cardinal_hours", ()) \
            else SpokenForm.ORDINAL
        return self._in_case(
            self.entry.get("ord_case", spec["case"]),
            lambda case: _number(value, self.tag, spec["gender"], form, case))

    def _hours(self, hour: int, shown: int) -> str:
        """The named hour, or the number and the noun."""
        named = _named_hour(hour, self.rules)
        if named:
            self.named = True
            return named
        noun = _hour_noun(shown, self.rules["digits"]["hour_word"],
                          self.rules)
        number = _number(shown, self.tag, self.rules["hour_gender"])
        return f"{_before_noun(number, self.rules)} {noun}"

    def __missing__(self, key: str) -> str:
        shown = self.shown
        following = shown % 12 + 1
        if self.lead is None and key in (
                "hour", "next", "hours", "ord", "next_ord", "next_hours",
                "half"):
            self.lead = following if key.startswith("next") else shown
        if key in ("next", "next_ord", "next_hours", "half", "article_next"):
            self.names_next = True
        if key == "hour":
            words = self._hour(shown)
        elif key == "next":
            words = self._hour(following)
        elif key == "hours":
            words = self._hours(self.hour, shown)
        elif key == "ord":
            words = self._ordinal(shown)
        elif key == "next_ord":
            words = self._ordinal(following)
        elif key == "next_hours":
            words = self._hours((self.hour + 1) % 24, following)
        elif key == "half":
            half = self.rules["phrase"]["half"]
            next_hour = self._hour(following)
            words = half["prefix"] + half["fuse"].get(next_hour, next_hour)
        elif key in ("article", "article_next"):
            articles = self.rules["phrase"]["articles"]
            number = shown if key == "article" else following
            words = articles.get(str(number), articles["default"])
        else:
            scale, offset = self.entry["n"]
            words = _number(scale * self.minute + offset, self.tag,
                            self.entry.get("n_gender",
                                           self.rules["count_gender"]),
                            case=self.entry.get(
                                "n_case", self.rules.get("count_case")))
            words = _before_noun(words, self.rules)
        self[key] = words
        return words


def _table_entry(minute: int, table: list) -> dict:
    """The first entry that lists the minute, spans it, or has neither key."""
    for entry in table:
        if "at" in entry:
            if minute in entry["at"]:
                return entry
        elif "from" in entry:
            if entry["from"] <= minute <= entry["to"]:
                return entry
        else:
            return entry
    raise ValueError(f"no phrase entry for minute {minute}")


def _entry_text(entry: dict, hour: int, shown: int, rules: dict) -> str:
    """The template of a table entry at the hour."""
    text = entry["named"] if "named" in entry \
        and _named_hour(hour, rules) else entry["text"]
    return entry.get("hour_texts", {}).get(str(shown), text)


def _on_the_hour(speak: str, phrase: dict, tag: str) -> str:
    if "on_the_hour" not in phrase:
        raise UnsupportedForm(tag, "time", "the whole hour in the phrase"
                              " style without a day period")
    return f"{speak} {phrase['on_the_hour']}" if phrase["on_the_hour"] \
        else speak


def _phrase_table(hour: int, minute: int, period: bool, tag: str,
                  rules: dict) -> tuple:
    """A phrase from the first table entry that holds the minute, and the
    hour that leads it (None when the phrase holds its article)."""
    phrase = rules["phrase"]
    entry = _table_entry(minute, phrase["table"])
    shown = hour % 12 or 12
    named = {"refuse_hour": shown, "refuse_next": shown % 12 + 1}
    for key, value in named.items():
        if value in entry.get(key, ()):
            raise UnsupportedForm(tag, "time", f"the phrase style at {hour}:"
                                  f"{minute:02}, which names the hour {value}")
    if entry["text"] is None:
        raise UnsupportedForm(tag, "time", f"at=True in the phrase style at"
                              f" {hour}:{minute:02}, which no source shows")
    words = _Words(hour, minute, entry, tag, rules)
    speak = _entry_text(entry, hour, shown, rules).format_map(words)
    if minute == 0 and not period:
        speak = _on_the_hour(speak, phrase, tag)
    if period and not words.named:
        if words.names_next and rules.get("period_of") == "named_hour":
            hour, minute = (hour + 1) % 24, 0
        word = _day_period(hour, minute, rules)
        speak = f"{word} {speak}" if rules.get("period_first") \
            else f"{speak} {word}"
    held = "article" in words or "article_next" in words
    # A text of "hour_texts" can name its hour with no field.
    return speak, None if held else words.lead or shown


def _phrase(hour: int, minute: int, period: bool, tag: str,
            rules: dict) -> tuple:
    """The conversational 12-hour reading: "duas e meia da tarde", and the
    hour that leads it."""
    phrase = rules["phrase"]
    if "table" in phrase:
        return _phrase_table(hour, minute, period, tag, rules)
    spoken_hour = hour
    clock_minute = minute
    if minute in phrase["before_minutes"]:
        minute -= 60
        spoken_hour = (hour + 1) % 24
    fractions = phrase["fractions"]
    if spoken_hour == 0:
        speak = rules["midnight"]
    elif spoken_hour == 12:
        speak = rules["noon"]
        fractions = {**fractions, **phrase.get("noon_fractions", {})}
    else:
        speak = _number(spoken_hour % 12, tag, rules["hour_gender"])
    if str(minute) in fractions:
        speak += " " + fractions[str(minute)]
    elif minute > 0:
        speak += f" {rules['and']} " + _number(minute, tag,
                                               rules["count_gender"])
    elif minute < 0:
        speak += f" {phrase['before']} " + _number(-minute, tag,
                                                   rules["count_gender"])
    if minute == 0 and not period:
        speak = _on_the_hour(speak, phrase, tag)
    if period and spoken_hour not in (0, 12):
        if spoken_hour != hour and rules.get("period_of") == "named_hour":
            speak += " " + _day_period(spoken_hour, 0, rules)
        else:
            speak += " " + _day_period(hour, clock_minute, rules)
    return speak, spoken_hour % 12 or 12


def _digits(hour: int, shown: int, minute: int, clock: str, tag: str,
            rules: dict, case: Optional[str] = None) -> str:
    """The clock as numbers when the language names the hour: "veertien uur
    dertig", "diecinueve horas", "catorce cero cuatro", "midi cinq"."""
    digits = rules["digits"]
    if shown in digits.get("refuse_hours", ()) \
            or minute in digits.get("refuse_minutes", ()):
        raise UnsupportedForm(tag, "time", f"the digits style at {shown}:"
                              f"{minute:02}, which no source reads")
    if "table" in digits:
        entry = _table_entry(minute, digits["table"])
        if shown in entry.get("refuse_hour", ()):
            raise UnsupportedForm(tag, "time", f"the digits style at {shown}:"
                                  f"{minute:02}, which names another time")
        return _entry_text(entry, hour, shown, rules).format_map(
            _Words(hour, minute, entry, tag, rules, shown))
    speak = _named_hour(hour, rules)
    if speak is None:
        try:
            speak = _hour_number(shown, tag, rules["hour_gender"], rules,
                                 case or digits.get("hour_case"))
        except ValueError:
            raise UnsupportedForm(tag, "time", f"case {case!r}" if case
                                  else f"the hour {shown}") from None
        if clock == "24h" and shown < 10 and "hour_zero_24h" in digits:
            speak = digits["hour_zero_24h"] + " " + speak
        if clock in digits["hour_word_clocks"] \
                and shown not in digits["bare_hours"] \
                and (minute == 0 or digits["hour_word_minutes"]):
            noun = digits["hour_word_24h"] if clock == "24h" \
                and "hour_word_24h" in digits else digits["hour_word"]
            speak += " " + _hour_noun(shown, noun, rules)
        prefix = digits.get("hour_prefix", "")
        if isinstance(prefix, dict):
            prefix = prefix.get(str(shown), "")
        speak = prefix + speak
    if minute:
        if "minute_and" in digits:
            speak += " " + digits["minute_and"]
        if minute < 10 and digits["minute_zero"]:
            speak += " " + digits["minute_zero"]
        speak += " " + _number(minute, tag, rules["count_gender"], case=case)
        if "minute_noun" in digits:
            speak += " " + digits["minute_noun"]
    elif "whole_hour" in digits:
        speak += " " + digits["whole_hour"]
    return speak


def spoken_time(tag: str, hour: int, minute: int = 0,
                second: Optional[int] = None, *, clock: str = "24h",
                style: str = "digits", period: bool = False,
                case: Optional[str] = None,
                standalone: bool = False, at: bool = False) -> str:
    """The spoken form of a clock time.

    ``style`` is "digits" (the clock as numbers), "units" (where the language has it, with the words
    for hour, minute and second) or "phrase" (the 12-hour conversational
    reading). ``period`` says the part of the day on the 12h clock.
    ``standalone`` gives the form that fills a sentence slot with no word
    before it: "las siete y cinco".
    ``at`` gives the form that says when something happens, with its
    preposition or its case: "a las siete y cinco", "hét órakor". It takes no
    ``standalone`` and no ``case``.
    """
    if at and (standalone or case is not None):
        raise ValueError("at takes no standalone and no case")
    speak, lead, rules = _time(tag, hour, minute, second, clock, style,
                               period, case, at)
    speak = _drop_final_n(speak, rules)
    if at:
        if minute in rules["at_form"].get("refuse_minutes", ()):
            raise UnsupportedForm(tag, "time", f"at=True with the minute"
                                  f" {minute}")
        return _with_preposition(tag, speak, lead,
                                 rules["at_form"]["templates"])
    articles = rules.get("time_article")
    # hour_names is keyed by the 24-hour number, as hour is. A reading led
    # by a named hour takes no article: Mirandese meidie, meia nuite.
    if standalone and articles and lead is not None \
            and str(hour) not in rules.get("hour_names", {}):
        article = articles.get(speak.partition(" ")[0],
                               articles.get(str(lead), articles["default"]))
        gap = "" if article.endswith("'") else " "
        speak = (article + gap + speak).lstrip()
    return speak


def _time(tag: str, hour: int, minute: int, second: Optional[int],
          clock: str, style: str, period: bool, case: Optional[str],
          at: bool) -> tuple:
    """The reading, the hour number that leads it, and the rules."""
    rules, base = _rules(tag, "time")
    if at:
        rules = _at_rules(tag)
    if not 0 <= hour <= 23 or not 0 <= minute <= 59 \
            or (second is not None and not 0 <= second <= 59):
        shown = f"{hour}:{minute:02}" + (
            "" if second is None else f":{second:02}")
        raise ValueError(f"{shown} is not a clock time")
    if clock not in ("24h", "12h"):
        raise ValueError(f"unknown clock {clock!r}")
    if style not in ("digits", "units", "phrase"):
        raise ValueError(f"unknown style {style!r}")
    if period and clock != "12h":
        raise ValueError("a day period needs the 12h clock")
    if any(h == hour and first <= minute <= last
           for h, first, last in rules.get("refuse_times", ())):
        raise UnsupportedForm(tag, "time", f"{hour}:{minute:02}, which no"
                              " source reads")
    if period and "day_periods" not in rules:
        raise UnsupportedForm(tag, "time", "a day period")
    if "time_case" not in rules or style != "digits":
        _refuse(tag, "time", case=case)
    if style != "digits" and style not in rules:
        raise UnsupportedForm(tag, "time", f"the {style} style")
    if clock == "12h" and period and minute == 0 and second is None \
            and str(hour) in rules.get("exact_periods", {}):
        return rules["exact_periods"][str(hour)], hour % 12 or 12, rules
    if style == "phrase":
        if clock != "12h" or second is not None:
            detail = f"the phrase style on the {clock} clock"
            raise UnsupportedForm(tag, "time", detail if second is None
                                  else detail + " with seconds")
        return (*_phrase(hour, minute, period, base, rules), rules)
    shown = hour if clock == "24h" else hour % 12 or 12
    if style == "units":
        hours = _count(shown, "hour", rules["hour_gender"], base, rules)
        parts = [hours]
        if minute:
            parts.append(_count(minute, "minute", rules["count_gender"],
                                base, rules))
        if second is not None:
            parts.append(_count(second, "second", rules["count_gender"],
                                base, rules))
        joiner = f" {rules['and']} "
        speak = joiner.join(parts) if len(parts) < 3 \
            else f"{parts[0]} {parts[1]}{joiner}{parts[2]}"
    else:
        if second is not None:
            raise UnsupportedForm(tag, "time",
                                  f"the digits style on the {clock} clock"
                                  " with seconds")
        if "digits" in rules:
            try:
                speak = _digits(hour, shown, minute, clock, base, rules, case)
            except ValueError:
                if case is None:
                    raise
                raise UnsupportedForm(tag, "time", f"case {case!r}") from None
        elif minute:
            speak = _number(shown, base, rules["hour_gender"]) \
                + f" {rules['and']} " \
                + _number(minute, base, rules["count_gender"])
        elif rules["hour_noun"]:
            speak = _count(shown, "hour", rules["hour_gender"], base, rules)
        else:
            speak = _number(shown, base, rules["hour_gender"])
    if clock == "12h" and period:
        if "midnight" in rules and minute == 0 and second is None \
                and hour in (0, 12):
            return rules["midnight"] if hour == 0 else rules["noon"], \
                hour % 12 or 12, rules
        if not _named_hour(hour, rules):
            period = _day_period(hour, minute, rules)
            speak = f"{period} {speak}" if rules.get("period_first") \
                else f"{speak} {period}"
    return speak, shown, rules


def spoken_year(tag: str, year: int, *, ordinal: bool = False,
                case: Optional[str] = None,
                declension: Optional[str] = None,
                era: Optional[str] = None) -> str:
    """The spoken form of a year from 1 to 9999.

    ``era`` "bc" adds the name of the era before Christ, on its side of the year.
    """
    rules, base = _rules(tag, "year")
    _check_year(year)
    if era is not None:
        if era != "bc":
            raise ValueError(f"unknown era {era!r}")
        if "year_era" not in rules:
            raise UnsupportedForm(tag, "year", f"the era {era!r}")
        return rules["year_era"][era].format(year=spoken_year(
            tag, year, ordinal=ordinal, case=case, declension=declension))
    if ordinal:
        raise UnsupportedForm(tag, "year", "an ordinal year")
    if "year_ordinal" in rules:
        _refuse(tag, "year", declension=declension)
        return _ordinal_year(year, base, case or rules["year_ordinal"][
            "default"], rules)
    _refuse(tag, "year", case=case, declension=declension)
    return _year(year, base, rules)


def _plural_category(count: int, rules: dict) -> str:
    """The CLDR plural category of a whole count.  ``plural`` lists
    ``[category, condition]`` pairs; a count that meets no condition takes
    ``other``.  A language without the list counts one and other.  With
    ``million_of`` a whole number of millions is ``many``.
    """
    if (rules["duration"].get("million_of") and count
            and count % 1000000 == 0):
        return "many"
    plural = rules["duration"].get("plural")
    if plural is None:
        one = count == 1 or (count == 0 and not rules.get("zero_is_plural", True))
        return "one" if one else "other"
    for category, test in plural:
        value = count % test["mod"] if "mod" in test else count
        if any(low <= value <= high for low, high in test["in"]) \
                and count % 100 not in test.get("not_mod_100", ()) \
                and count >= test.get("min", 0):
            return category
    return "other"


def _length(count: int, unit: str, tag: str, rules: dict) -> str:
    """One unit of a length: the CLDR unit pattern of the plural category, with
    the number in the gender of the unit noun.  A category with no pattern is
    a count whose wording has no source.
    """
    noun = rules["duration"]["units"][unit]
    pattern = noun.get(_plural_category(count, rules))
    if pattern is None:
        raise UnsupportedForm(tag, "duration", f"{count} {unit}")
    if "{0}" not in pattern:  # ar: the singular and the dual carry the count
        return pattern
    number = _before_noun(_number(count, tag, noun.get("gender")), rules)
    # ar "مئتان يوم": a dual before its noun drops the nun, which numtag keeps
    if number.endswith(tuple(rules["duration"].get("refuse_ending", ()))):
        raise UnsupportedForm(tag, "duration", f"{count} {unit}")
    return pattern.replace("{0}", number)


def _seconds(length: Union[int, float, timedelta]) -> Union[int, float]:
    """``length`` in seconds.  A length that fits no float is a ``ValueError``."""
    if isinstance(length, timedelta):
        return length.total_seconds()
    try:
        finite = math.isfinite(length)
    except OverflowError:
        raise ValueError("not a length of time: an integer over the largest float") from None
    if not finite:
        raise ValueError(f"not a length of time: {length}")
    return length


def spoken_duration(tag: str, seconds: Union[int, float, timedelta], *,
                    speech: bool = True) -> str:
    """A length of time: "two minutes forty-three seconds", or "2:43" with
    ``speech=False``.

    The words give the size of the length only: the sentence around them says
    its direction.  The display form of a negative length starts with "-".
    """
    seconds = _seconds(seconds)
    rules, base = _rules(tag, "duration")
    if "duration" not in rules:
        raise UnsupportedForm(tag, "duration", "this language")
    whole = abs(seconds)
    if rules["duration"].get("rounding") != "truncate":
        whole += 0.5
    whole = int(whole)
    days, rest = divmod(whole, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if not speech:
        sign = "-" if seconds < 0 and whole else ""
        if days:
            return f"{sign}{days}d {hours}:{minutes:02}:{secs:02}"
        if hours:
            return f"{sign}{hours}:{minutes:02}:{secs:02}"
        return f"{sign}{minutes}:{secs:02}"
    parts = [_length(count, unit, base, rules)
             for count, unit in ((days, "day"), (hours, "hour"),
                                 (minutes, "minute"), (secs, "second"))
             if count]
    if not parts:
        parts = [_length(0, "second", base, rules)]
    return _drop_final_n(rules["duration"].get("joiner", " ").join(parts),
                         rules)
