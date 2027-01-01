"""Cross-view harness: one phrase through the five extractors, two trees compared.

Every phrase-like string of every ``test/nl_corpus_<lang>/`` package, plus generated
grids of ordinal, impossible-date and bound phrases, runs through
``extract_timespan``, ``extract_timespans``, ``extract_candidates``,
``extract_recurrence`` and ``extract_event`` in default and raise mode at two fixed anchors.  One TSV row
per call holds a normalised result and the call time in microseconds.

    python -m benchmark.crossview run out.tsv [--chunk 0/4] [--lang en,pt] [--rows FILE...]
    python -m benchmark.crossview diff --base base.tsv... --head head.tsv...
    python -m benchmark.crossview score CASES... --base base.tsv... --head head.tsv...
    python -m benchmark.crossview disagree out.tsv... [--limit 20]

``run`` writes sorted rows, so two runs of one tree differ only in the time
column.  ``diff`` compares two trees on every column except the time and
reports per-view timing.  ``disagree`` lists phrases whose views contradict
each other on one tree.

``--rows`` reads the rows of these files in place of the corpora.  A ``.tsv`` file has
a header with ``text`` and, optionally, ``lang`` and ``anchor``; without ``lang`` the
file name is the language, and a row with no anchor is read at both anchors.
``score`` takes files of that form with a column ``expected`` and counts the rows that
each tree reads right.  ``expected`` is one ``start/end`` for each event, joined by
" + ", or ``none``; ``open`` stands for an event that nobody settled, and
``not:start/end`` is any other reading.
"""
from __future__ import annotations

import argparse
import ast
import collections
import csv
import glob
import os
import re
import statistics
import sys
from datetime import datetime
from time import perf_counter_ns
from typing import Dict, Iterable, List, Set, Tuple

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)
from chronologia.extract.impossible import ImpossibleDateError

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ANCHORS = (datetime(2026, 11, 22, 9, 0), datetime(2017, 6, 27, 13, 4))
MODES = ("none", "raise")
MINUTE = "%Y-%m-%dT%H:%M"
VIEWS = {
    "timespan": extract_timespan,
    "timespans": extract_timespans,
    "candidates": extract_candidates,
    "recurrence": extract_recurrence,
    "event": extract_event,
}
# ``extract_timespans`` refuses nothing, so it has no raise mode.
CALLS = tuple((view, mode) for view in VIEWS for mode in MODES
              if (view, mode) != ("timespans", "raise"))
PARTS = {
    "timespan": ("span", "remainder"),
    "timespans": ("timespans",),
    "candidates": ("candidates",),
    "recurrence": ("rule", "remainder"),
    "event": ("summary", "span", "duration", "rule", "confidence"),
}
HEADER = ("lang", "text", "view", "mode", "anchor", "result", "micros")

Row = Tuple[str, ...]
Key = Tuple[str, str, str, str, str]

# The phrases the four views read differently.
SEEDS = (
    ("de", "de jeden Montag von Juni bis August"),
)

# from, until, between, to, and, every, month pair, weekday pair
BOUND_WORDS = {
    "en": ("from", "until", "between", "to", "and", "every", ("june", "august"), ("monday", "friday")),
    "pt": ("de", "até", "entre", "a", "e", "toda", ("junho", "agosto"), ("segunda-feira", "sexta-feira")),
    "es": ("de", "hasta", "entre", "a", "y", "cada", ("junio", "agosto"), ("lunes", "viernes")),
    "de": ("von", "bis", "zwischen", "bis", "und", "jeden", ("Juni", "August"), ("Montag", "Freitag")),
    "fr": ("de", "jusqu'à", "entre", "à", "et", "chaque", ("juin", "août"), ("lundi", "vendredi")),
    "it": ("da", "fino a", "tra", "a", "e", "ogni", ("giugno", "agosto"), ("lunedì", "venerdì")),
    "nl": ("van", "tot", "tussen", "tot", "en", "elke", ("juni", "augustus"), ("maandag", "vrijdag")),
    "ca": ("de", "fins a", "entre", "a", "i", "cada", ("juny", "agost"), ("dilluns", "divendres")),
    "gl": ("de", "ata", "entre", "a", "e", "cada", ("xuño", "agosto"), ("luns", "venres")),
}

# A third month, apart from the range's two, for the until date of "from A to B until C".
UNTIL_MONTH = {"en": "december", "pt": "dezembro", "es": "diciembre", "de": "Dezember",
               "fr": "décembre", "it": "dicembre", "nl": "december", "ca": "desembre",
               "gl": "decembro"}

# A duration bound after a range: "every day from june until august for 5 weeks".
FOR_WEEKS = {"en": "for 5 weeks", "pt": "durante 5 semanas", "es": "durante 5 semanas",
             "de": "für 5 Wochen", "fr": "pendant 5 semaines", "it": "per 5 settimane",
             "nl": "gedurende 5 weken", "ca": "durant 5 setmanes", "gl": "durante 5 semanas"}

# "every day" and a weekday pair written with the locale's abbreviations.
ABBREVIATED_WEEKDAYS = {
    "en": ("every day", ("mon", "fri")),
    "pt": ("todos os dias", ("seg", "sex")),
    "es": ("todos los días", ("lun", "vie")),
    "de": ("jeden Tag", ("Mo", "Fr")),
    "fr": ("tous les jours", ("lun", "ven")),
    "it": ("ogni giorno", ("lun", "ven")),
    "nl": ("elke dag", ("ma", "vr")),
    "ca": ("cada dia", ("dl", "dv")),
    "gl": ("cada día", ("lun", "ven")),
}

# A date range with an inner "de": "from 3 de junho until 5 de agosto".
INNER_DE_RANGES = {"pt": "de 3 de junho até 5 de agosto",
                   "es": "del 3 de junio hasta el 5 de agosto"}

# A rule, a left bound, an until word with an article and a day number:
# ca "cada dia de dilluns fins al 5 de desembre", pt "todo dia de junho até o
# dia 5 de agosto".
DAY_NUMBER_RANGES = {
    "ca": ("cada dia", "cada divendres", "de", ("dilluns", "juny", "3 de juny"),
           ("fins al", "fins a", "fins al dia"),
           ("5 de desembre", "24 de desembre", "1 de gener", "5 d'agost")),
    "pt": ("todo dia", "toda sexta", "de", ("segunda", "junho", "3 de junho"),
           ("até o dia", "até dia", "até ao dia", "até"),
           ("5 de agosto", "15 de junho", "5 de dezembro", "dia 5 de agosto")),
}

MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")
SPELLED = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh",
           "eighth", "ninth", "tenth")


# URLs, printf-style assert messages, "a,b" parametrize headers, snake_case names
NOT_A_PHRASE = re.compile(r"://|%[rsd]|^\w+(,\w+)+$|^[a-z0-9]+(_[a-z0-9]+)+$")


SPAN = re.compile(r"(?:^| ; )(\d\S*?)/(\S+) \S+ \| ")


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def corpus_inputs() -> Set[Tuple[str, str]]:
    """Every phrase-like string literal in the nl_corpus packages, per language."""
    found = set()
    for path in glob.glob(os.path.join(_REPO_ROOT, "test", "nl_corpus_*", "*.py")):
        lang = os.path.basename(os.path.dirname(path))[len("nl_corpus_"):]
        tree = ast.parse(open(path, encoding="utf-8").read())
        docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                      if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
                      and node.body and isinstance(node.body[0], ast.Expr)
                      and isinstance(node.body[0].value, ast.Constant)}
        fragments = {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr)
                     for part in node.values}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings and id(node) not in fragments
                    and 3 <= len(node.value) <= 90
                    and "\n" not in node.value and "\t" not in node.value
                    and any(ch.isalnum() for ch in node.value)
                    and not NOT_A_PHRASE.search(node.value)):
                found.add((lang, node.value))
    return found


def grid_inputs() -> Set[Tuple[str, str]]:
    found = set(SEEDS)

    ordinals = [_ordinal(n) for n in range(1, 61)] + list(SPELLED) + ["last", "second to last"]
    scopes = ("of every month", "of the month", "of every quarter", "of the quarter",
              "of every year", "of the year", "of march", "of march 2027")
    for ordinal in ordinals:
        for kind in ("monday", "sunday", "weekday", "business day"):
            found.add(("en", f"every {ordinal} {kind}"))
            for scope in scopes:
                found.add(("en", f"the {ordinal} {kind} {scope}"))

    for day in range(29, 33):
        for month in MONTHS:
            for tail in ("", " 2027", " 2028"):
                found.add(("en", f"the {_ordinal(day)} of {month}{tail}"))
            found.add(("en", f"{month} {day}"))
        found.add(("en", f"every {_ordinal(day)} of the month"))
        found.add(("en", f"on the {_ordinal(day)}"))

    for lang, (frm, until, between, to, and_, every, months, weekdays) in BOUND_WORDS.items():
        pairs = (months, weekdays, (f"3 {months[0]}", f"5 {months[0]}"))
        for first, last in pairs:
            bounds = (f"{frm} {first} {until} {last}", f"{frm} {first} {to} {last}",
                      f"{between} {first} {and_} {last}", f"{first} {to} {last}",
                      f"{until} {last}", f"{frm} {first}")
            for bound in bounds:
                found.add((lang, bound))
                for weekday in weekdays:
                    found.add((lang, f"{every} {weekday} {bound}"))
        for bound in (f"{frm} {months[0]} {to} {months[1]} {until} {UNTIL_MONTH[lang]}",
                      f"{frm} 2027 {until} 2030"):
            found.add((lang, bound))
            for weekday in weekdays:
                found.add((lang, f"{every} {weekday} {bound}"))

        every_day, (first_day, last_day) = ABBREVIATED_WEEKDAYS[lang]
        month_range = f"{frm} {months[0]} {until} {months[1]}"
        for bound in (f"{month_range} {FOR_WEEKS[lang]}",
                      f"{FOR_WEEKS[lang]} {month_range}",
                      f"{between} {months[0]} {and_} {months[1]} {until} {UNTIL_MONTH[lang]}",
                      f"{between} {weekdays[0]} {and_} {weekdays[1]} {until} {UNTIL_MONTH[lang]}"):
            found.add((lang, bound))
            found.add((lang, f"{every_day} {bound}"))
            for weekday in weekdays:
                found.add((lang, f"{every} {weekday} {bound}"))
        for connector in (to, until):
            bound = f"{frm} {first_day} {connector} {last_day}"
            found.add((lang, bound))
            found.add((lang, f"{every_day} {bound}"))
            for weekday in weekdays:
                found.add((lang, f"{every} {weekday} {bound}"))
        if lang in INNER_DE_RANGES:
            found.add((lang, INNER_DE_RANGES[lang]))
            for weekday in weekdays:
                found.add((lang, f"{every} {weekday} {INNER_DE_RANGES[lang]}"))
    for lang, (daily, weekly, frm, lefts, untils, rights) in DAY_NUMBER_RANGES.items():
        for rule in (daily, weekly):
            for left in lefts:
                for until in untils:
                    for right in rights:
                        found.add((lang, f"{rule} {frm} {left} {until} {right}"))
    return found


def span_text(span) -> str:
    return f"{span.start}/{span.end} {span.basis}"


def normalise(view: str, result) -> str:
    """One line per result; fields in PARTS order joined by ' | '."""
    if view == "candidates":
        return " ; ".join(f"{span_text(c.span)} | {c.remainder} | {c.construction} | {c.confidence:.4f}"
                          for c in result) or "[]"
    if view == "timespans":
        return " ; ".join(f"{span_text(m.span)} | {m.text} | {m.confidence:.4f}"
                          for m in result) or "[]"
    if result is None:
        return "none"
    if view == "timespan":
        return f"{span_text(result.span)} | {result.remainder}"
    if view == "recurrence":
        return f"{result.recurrence} | {result.remainder}"
    return " | ".join((result.summary, span_text(result.span), str(result.duration),
                       str(result.recurrence), f"{result.confidence:.4f}"))


def call(view: str, text: str, lang: str, anchor: datetime, mode: str) -> Tuple[str, int]:
    start = perf_counter_ns()
    try:
        refusal = {} if view == "timespans" else {"impossible": mode}
        out = normalise(view, VIEWS[view](text, lang, anchor, **refusal))
    except ImpossibleDateError as err:
        out = f"raise {err.reason} | {err.lang} | {err.text}"
    except Exception as err:
        out = f"error {type(err).__name__} {err}"
    return out.replace("\t", " ").replace("\n", " "), (perf_counter_ns() - start) // 1000


def run(inputs: Iterable[Tuple[str, str]], anchors=ANCHORS) -> List[Row]:
    return run_at((lang, text, anchor) for lang, text in inputs for anchor in anchors)


def run_at(inputs: Iterable[Tuple[str, str, datetime]]) -> List[Row]:
    rows = []
    warm = set()
    for lang, text, anchor in sorted(inputs):
        if lang not in warm:
            warm.add(lang)
            for view in VIEWS:
                call(view, "today", lang, anchor, "none")
        for view, mode in CALLS:
            out, micros = call(view, text, lang, anchor, mode)
            rows.append((lang, flat(text), view, mode, anchor.strftime(MINUTE),
                         out, str(micros)))
    return sorted(rows, key=lambda row: row[:5])


def flat(text: str) -> str:
    return " ".join(text.split())


def file_rows(paths: List[str]) -> List[Dict[str, str]]:
    """The rows of ``.tsv`` files with a header; ``lang`` is the file name by default."""
    found = []
    for path in paths:
        with open(path, encoding="utf-8", newline="") as f:
            stem = os.path.splitext(os.path.basename(path))[0]
            found += [{"lang": stem, **row}
                      for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)]
    return found


def file_inputs(paths: List[str]) -> Set[Tuple[str, str, datetime]]:
    """A row whose anchor is ``none`` holds a length, which no view here reads."""
    return {(row["lang"], row["text"].replace("\\n", "\n"), anchor)
            for row in file_rows(paths) if row.get("anchor") != "none"
            for anchor in ([datetime.fromisoformat(row["anchor"])] if row.get("anchor")
                           else ANCHORS)}


def events(result: str) -> List[str]:
    """Each span of a normalised result as ``start/end``, to the minute."""
    return [f"{start[:16]}/{end[:16]}" for start, end in SPAN.findall(result)]


def is_right(expected: str, first: List[str], spans: List[str]) -> bool:
    """Beside an open event only the first event counts."""
    if expected.startswith("not:"):
        return first != [expected[len("not:"):]]
    parts = expected.split(" + ")
    if parts == ["none"]:
        return not first
    if parts[0] == "open":
        return set(parts) - {"open"} <= set(spans)
    return first == parts[:1] and (len(parts) == 1 or "open" in parts or set(parts) == set(spans))


def score(cases: List[Dict[str, str]], base: List[Row], head: List[Row]) -> int:
    """Print the rows that only the base reads right, then the counts; return how many.

    A row with ``held`` 1 is counted and never printed."""
    sides = [{row[:5]: row[5] for row in side} for side in (base, head)]
    counts = collections.defaultdict(collections.Counter)
    lost = 0
    for row in cases:
        # a rule or a length has views of its own
        if (row["expected"] in ("", "-", "open") or row["anchor"] == "none"
                or row["expected"].startswith(("RRULE:", "rule:", "DURATION:"))):
            continue
        when = datetime.fromisoformat(row["anchor"]).strftime(MINUTE)
        text = flat(row["text"].replace("\\n", "\n"))
        read = [[events(side[row["lang"], text, view, "none", when])
                 for view in ("timespan", "timespans")] for side in sides]
        right = tuple(is_right(row["expected"], *views) for views in read)
        counts[row["lang"]][right] += 1
        if right == (True, False):
            lost += 1
            if row.get("held") != "1":
                print("lost", row["lang"], when, text, row["expected"],
                      " + ".join(read[1][0]) or "none", sep="\t")
    print("lang", "rows", "base right", "head right", "gained", "lost", sep="\t")
    for lang, n in [*sorted(counts.items()), ("all", sum(counts.values(), collections.Counter()))]:
        print(lang, sum(n.values()), n[True, True] + n[True, False], n[True, True] + n[False, True],
              n[False, True], n[True, False], sep="\t")
    print(f"{len(cases)} cases, {sum(sum(n.values()) for n in counts.values())} scored")
    return lost


def read_rows(paths: List[str]) -> List[Row]:
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            next(f)
            rows += [tuple(line.rstrip("\n").split("\t")) for line in f]
    return sorted(rows, key=lambda row: row[:5])


def write_rows(path: str, rows: List[Row]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write("\t".join(HEADER) + "\n")
        f.writelines("\t".join(row) + "\n" for row in rows)


def kind(result: str) -> str:
    if result in ("none", "[]"):
        return result
    return result.split(" ", 1)[0] if result.startswith(("raise ", "error ")) else "read"


def change_class(view: str, before: str, after: str) -> str:
    a, b = kind(before), kind(after)
    if a == "read" and b == "read":
        parts = (before.split(" | ") if len(PARTS[view]) > 1 else [before],
                 after.split(" | ") if len(PARTS[view]) > 1 else [after])
        names = [name for name, x, y in zip(PARTS[view], *parts) if x != y]
        return "read>read " + "+".join(names)
    return f"{a}>{b}"


def percentile(values: List[int], q: float) -> int:
    return sorted(values)[min(len(values) - 1, int(q * len(values)))]


def timing(rows: List[Row]) -> Dict[str, List[int]]:
    per_view = collections.defaultdict(list)
    for row in rows:
        per_view[row[2]].append(int(row[6]))
    return per_view


def diff(base: List[Row], head: List[Row], limit: int,
         heading=lambda key, cls: f"{key[2]} {key[3]} {cls}", timings: bool = True) -> int:
    """Print the comparison; return how many rows changed, are missing or are duplicated."""
    before = {row[:5]: row[5] for row in base}
    after = {row[:5]: row[5] for row in head}
    print(f"{len(base)} in, {len(head)} out")
    duplicates = (len(base) - len(before)) + (len(head) - len(after))
    if duplicates:
        print(f"{len(base) - len(before)} duplicate keys in base, {len(head) - len(after)} in head")
        for key in sorted({k for rows in (base, head) for k, n in collections.Counter(r[:5] for r in rows).items() if n > 1}):
            print(f"  duplicate {key}")
    only_base, only_head = sorted(before.keys() - after.keys()), sorted(after.keys() - before.keys())
    for name, keys in (("base", only_base), ("head", only_head)):
        if keys:
            print(f"{len(keys)} rows only in {name}")
            for key in keys[:limit or None]:
                print(f"  {key}")
    changed = collections.defaultdict(list)
    for key in sorted(before.keys() & after.keys()):
        if before[key] != after[key]:
            changed[heading(key, change_class(key[2], before[key], after[key]))].append(key)
    total = sum(map(len, changed.values()))
    print(f"{total} changed rows")
    for title, keys in sorted(changed.items()):
        print(f"\n{title}: {len(keys)}")
        for key in keys[:limit or None]:
            print(f"  {key[0]}\t{key[1]}\t{key[4]}\n    base: {before[key]}\n    head: {after[key]}")
    if timings:
        print("\nmicroseconds per call: median / p95")
        base_times, head_times = timing(base), timing(head)
        for view in VIEWS:
            if view in base_times and view in head_times:
                print(f"  {view:<11} base {statistics.median(base_times[view]):.0f} / {percentile(base_times[view], .95)}"
                      f"   head {statistics.median(head_times[view]):.0f} / {percentile(head_times[view], .95)}")
    return total + len(only_base) + len(only_head) + duplicates


def words(text: str) -> Set[str]:
    return {word.strip(".,;:!?\"'()").lower() for word in text.split()} - {""}


def left_over(result: str) -> Set[str]:
    """Words a timespan or recurrence reading leaves unclaimed."""
    return words(result.split(" | ")[-1])


def disagreements(rows: List[Row]) -> Dict[str, List[Key]]:
    """Group phrases by the way their views contradict each other."""
    cells = collections.defaultdict(dict)
    for lang, text, view, mode, anchor, result, _ in rows:
        cells[(lang, text, anchor)][(view, mode)] = result
    found = collections.defaultdict(list)
    for (lang, text, anchor), cell in sorted(cells.items()):
        span, cands = cell.get(("timespan", "none"), "none"), cell.get(("candidates", "none"), "[]")
        rule, event = cell.get(("recurrence", "none"), "none"), cell.get(("event", "none"), "none")
        rule_raise = cell.get(("recurrence", "raise"), "none")
        reasons = {cell[(view, "raise")] for view in VIEWS
                   if kind(cell.get((view, "raise"), "")) == "raise"}
        classes = []
        if kind(span) == "read":
            if kind(rule_raise) == "raise":
                classes.append("timespan reads, recurrence refuses with a reason")
            if cands == "[]":
                classes.append("timespan reads, candidates empty")
            if kind(event) == "none":
                classes.append("timespan reads, event none")
        elif kind(cands) == "read":
            classes.append("candidates read, timespan none")
        if kind(span) == "read" and kind(rule) == "read":
            only_span, only_rule = left_over(span) - left_over(rule), left_over(rule) - left_over(span)
            if only_span and only_rule:
                classes.append("timespan and rule each leave words the other claims")
            elif len(only_span) >= 2:
                classes.append("timespan leaves 2+ words the rule claims")
            elif len(only_rule) >= 2:
                classes.append("rule leaves 2+ words the timespan claims")
        if kind(rule) == "read" and kind(span) == "none" and cands == "[]" and len(left_over(rule)) >= 2:
            classes.append("rule leaves 2+ words, timespan and candidates read nothing")
        if len(reasons) > 1:
            classes.append("views refuse with different reasons")
        for name in classes:
            found[name].append((lang, text, anchor))
    return found


def report(found: Dict[str, List[Key]], limit: int) -> None:
    for name, keys in sorted(found.items()):
        print(f"{name}: {len(keys)}")
        for lang, text, anchor in keys[:limit or None]:
            print(f"  {lang}\t{text}\t{anchor}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="write the TSV for this tree")
    run_cmd.add_argument("out")
    run_cmd.add_argument("--chunk", default="0/1", help="i/n: run every n-th input from i")
    run_cmd.add_argument("--lang", help="comma-separated languages to keep")
    run_cmd.add_argument("--rows", nargs="+", metavar="FILE", help="read these .tsv files instead")
    score_cmd = sub.add_parser("score", help="count the cases that each tree reads right")
    score_cmd.add_argument("cases", nargs="+")
    score_cmd.add_argument("--base", nargs="+", required=True)
    score_cmd.add_argument("--head", nargs="+", required=True)
    diff_cmd = sub.add_parser("diff", help="compare two trees")
    diff_cmd.add_argument("--base", nargs="+", required=True)
    diff_cmd.add_argument("--head", nargs="+", required=True)
    diff_cmd.add_argument("--limit", type=int, default=5, help="examples per class, 0 for all")
    disagree_cmd = sub.add_parser("disagree", help="list cross-view contradictions")
    disagree_cmd.add_argument("tsv", nargs="+")
    disagree_cmd.add_argument("--limit", type=int, default=20, help="examples per class, 0 for all")
    args = parser.parse_args(argv)

    if args.command == "run":
        index, total = map(int, args.chunk.split("/"))
        inputs = sorted(file_inputs(args.rows) if args.rows else
                        {(lang, text, anchor) for lang, text in corpus_inputs() | grid_inputs()
                         for anchor in ANCHORS})
        if args.lang:
            langs = args.lang.split(",")
            inputs = [item for item in inputs if item[0] in langs]
        mine = inputs[index::total]
        write_rows(args.out, run_at(mine))
        print(f"{len(mine)} inputs, {len(mine) * len(CALLS)} rows -> {args.out}")
    elif args.command == "score":
        sys.exit(1 if score(file_rows(args.cases), read_rows(args.base), read_rows(args.head)) else 0)
    elif args.command == "diff":
        sys.exit(1 if diff(read_rows(args.base), read_rows(args.head), args.limit) else 0)
    else:
        report(disagreements(read_rows(args.tsv)), args.limit)


if __name__ == "__main__":
    main()
