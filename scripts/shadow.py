"""Compare the readings of this tree with those of another compose function.

    python scripts/shadow.py ROWS... [--core | --compose MODULE:NAME] [--lone-hour MODULE:NAME]
                             [--anchor ISO]... [--lang LANG]... [--part K/N]
    python scripts/shadow.py --cases test/constraints_cases.tsv [--core] [--held | --record]

``--compose`` replaces ``timespan._compose`` and ``--lone-hour`` replaces
``timespan._lone_spoken_hour``, in memory and in every module that imports them.
``--core`` is the constraint core.
Without them the replacement calls the original, and no row may differ.
``--store FILE`` keeps the readings of a tree, and ``--stored FILE`` compares with
them, also from another tree.

A ``.tsv`` file has a header with ``text`` and, optionally, ``lang`` and
``anchor``; without ``lang`` the file name is the language.  A ``.json`` file
holds objects with the same keys, or lists ``[lang, id, text, ...]``.  A row with
no anchor is read at each ``--anchor``.

``--cases`` scores both sides against expected readings.  Rows with ``held`` 1 show
whether a compose works on sentences that it was not built on: ``--held`` counts
them alone and prints none of them.  ``--record`` stores what this tree reads right in
the column ``dev``.

Standard output has one TSV row for each reader that differs.  Standard error has
the counts, the call sites that reached a replacement and the time.
"""
import argparse
import csv
import json
import sys
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

import chronologia
from chronologia import extract_candidates, extract_timespan, extract_timespans
from chronologia.extract import timespan
from chronologia.extract.constraints.compose import compose
from numtag import UnsupportedLanguageError

ANCHOR = "2017-06-27T13:04:00"
#: languages that show whether a compose works where it was not built
HELD_BACK = {"es", "fr", "it", "nl", "pl"}
COLUMNS = ("lang", "anchor", "text", "reader", "original", "replacement")
READERS = (extract_timespan, extract_timespans, extract_candidates)
def core_compose(resolved, engine, tokens, anchor=None, text=None, endpoint=False,
                 from_joins=True, no_range=False):
    """The constraint core behind the passes that make one date of two matches ("friday
    in two weeks").  The end of a range stays with the original."""
    if endpoint:
        return ORIGINALS["_compose"](resolved, engine, tokens, anchor, text, True,
                                     from_joins, no_range)
    spec = engine.spec
    resolved = timespan._fold_year_holiday(resolved, engine, tokens)
    resolved, apposed = timespan._fold_apposed_weekday(resolved, spec, tokens, text)
    if resolved is None:
        return None, set(), None
    resolved, counted = timespan._fold_count_weekday(resolved, spec, tokens, text, no_range)
    if resolved is None:
        return None, set(), None
    winner, joining, match = compose(resolved, spec, tokens, anchor, text)
    return winner, joining | apposed | counted, match


ORIGINALS = {name: vars(timespan)[name] for name in ("_compose", "_lone_spoken_hour")}
# the modules that hold a function by name must be there before it is replaced
for reader_module in ("reading", "nseries"):
    import_module(f"chronologia.extract.{reader_module}")


def holders(function):
    """Each loaded chronologia module and name that is bound to ``function``."""
    return [(module, name) for key, module in sorted(sys.modules.items())
            if key.split(".")[0] == "chronologia"
            for name, value in vars(module).items() if value is function]


@contextmanager
def replaced(replacements, sites):
    """Bind each replacement in every module that holds its original, and count
    the calls of each call site in ``sites``."""
    bound = []
    for name, function in replacements.items():
        def counted(*args, _name=name, _function=function, **kwargs):
            caller = sys._getframe(1)
            sites[f"{_name} from {caller.f_globals['__name__']}."
                  f"{caller.f_code.co_qualname}"
                  f"{', end of a range' if kwargs.get('endpoint') or args[5:6] == (True,) else ''}"] += 1
            return _function(*args, **kwargs)
        bound += [(module, attribute, ORIGINALS[name], counted)
                  for module, attribute in holders(ORIGINALS[name])]
    for module, attribute, _original, counted in bound:
        setattr(module, attribute, counted)
    try:
        yield
    finally:
        for module, attribute, original, _counted in bound:
            setattr(module, attribute, original)


def _shown(item):
    """Everything that a caller sees of one result."""
    parts = [f"{item.span.start.isoformat()}/{item.span.end.isoformat()}"]
    if isinstance(item, timespan.DateSpanResult):
        parts += [item.remainder]
    elif isinstance(item, timespan.Candidate):
        parts += [item.remainder, item.construction, item.char_span, item.confidence]
    else:
        parts += [item.text, item.token_span, item.char_span, item.confidence]
    parts.append("+".join(sorted(map(str, item.reasons))))
    return " | ".join(map(str, parts))


def shown(reader, text, lang, anchor):
    """The result of ``reader`` as one line, and whether it raised."""
    try:
        got = reader(text, lang, anchor)
    except UnsupportedLanguageError:
        raise
    except Exception as err:
        return f"ERROR {type(err).__name__}: {err}", True
    if not got:
        return "none", False
    items = [got] if reader is extract_timespan else got
    return " ;; ".join(map(_shown, items)), False


def load(path, anchors):
    """``(lang, text, anchor)`` of each row of ``path`` at each anchor."""
    with path.open(encoding="utf-8", newline="") as f:
        if path.suffix == ".json":
            rows = [row if isinstance(row, dict) else {"lang": row[0], "text": row[2]}
                    for row in json.load(f)]
        else:
            rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    return [(row.get("lang") or path.stem, row["text"], datetime.fromisoformat(anchor))
            for row in rows
            for anchor in ([row["anchor"]] if row.get("anchor") else anchors)]


def store(path, rows):
    """Write what each reader of this tree gives for each row."""
    path.write_text(json.dumps(
        [[lang, text, anchor.isoformat(), [shown(reader, text, lang, anchor)
                                           for reader in READERS]]
         for lang, text, anchor in rows], ensure_ascii=False), encoding="utf-8")


def load_stored(path):
    return {(lang, text, datetime.fromisoformat(anchor)): lines
            for lang, text, anchor, lines in json.loads(path.read_text(encoding="utf-8"))}


def compare(rows, replacements, sites, stored=None):
    """The rows that differ, as tuples of ``COLUMNS``, and the number of errors."""
    differences, errors = [], 0
    for lang, text, anchor in rows:
        before = (stored[lang, text, anchor] if stored else
                  [shown(reader, text, lang, anchor) for reader in READERS])
        with replaced(replacements, sites):
            after = [shown(reader, text, lang, anchor) for reader in READERS]
        errors += sum(raised for _line, raised in before + after)
        differences += [(lang, anchor.isoformat(), text, reader.__name__, old, new)
                        for reader, (old, _), (new, _) in zip(READERS, before, after)
                        if old != new]
    return differences, errors


def _events(text, lang, anchor):
    """The first span, and the set of all spans, to the minute."""
    def key(span):
        return f"{span.start.isoformat()[:16]}/{span.end.isoformat()[:16]}"
    first = extract_timespan(text, lang, anchor)
    return (first and key(first.span),
            {key(mention.span) for mention in extract_timespans(text, lang, anchor)})


def _is_right(expected, events):
    """``expected`` holds one span for each event of the text, ``open`` for an
    event that nobody settled, or ``none``.  Beside an open event only the first
    event counts."""
    first, spans = events
    parts = expected.split(" + ")
    if parts == ["none"]:
        return first is None
    if parts[0] == "open":
        return set(parts) - {"open"} <= spans
    return first == parts[0] and (len(parts) == 1 or "open" in parts or set(parts) == spans)


def _is_scored(row):
    """A rule or a length has readers of its own, which call no compose."""
    return (row["check"] != "open" and row["anchor"] != "none"
            and not row["expected"].startswith(("RRULE:", "DURATION:")))


def _case(row):
    return row["text"], row["lang"], datetime.fromisoformat(row["anchor"])


def _load_cases(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def record(path):
    """Write whether this tree reads each row right into its column ``dev``."""
    cases = _load_cases(path)
    for row in cases:
        row["dev"] = "" if not _is_scored(row) else (
            "right" if _is_right(row["expected"], _events(*_case(row))) else "wrong")
    lines = ["\t".join(cases[0]), *("\t".join(row.values()) for row in cases)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{path.name}: {len(cases)} rows,",
          dict(Counter((row["held"], row["dev"]) for row in cases)), file=sys.stderr)


def print_score(path, held, replacements, sites):
    """The rows that are not right with the replacement, then the counts."""
    cases = _load_cases(path)
    asked = [row for row in cases if (row["held"] == "1") == held]
    rows = [row for row in asked if _is_scored(row)]
    if not held:
        print("issue", "lang", "anchor", "text", "expected", "original", "replacement", sep="\t")
    pairs = Counter()
    for row in rows:
        before = row["dev"] == "right"
        with replaced(replacements, sites):
            first, spans = _events(*_case(row))
        after = _is_right(row["expected"], (first, spans))
        pairs[before, after] += 1
        if not (after or held):
            print(row["issue"], row["lang"], row["anchor"], row["text"], row["expected"],
                  "right" if before else "wrong",
                  " ; ".join([str(first), *sorted(spans)]), sep="\t")
    print(f"{path.name}: cases {len(cases)}, held {held}: {len(asked)}, "
          f"scored {len(rows)}, skipped {len(asked) - len(rows)}, "
          f"original right {pairs[True, True] + pairs[True, False]}, "
          f"replacement right {pairs[True, True] + pairs[False, True]}, "
          f"gained {pairs[False, True]}, lost {pairs[True, False]}", file=sys.stderr)


def named(target):
    module, _, name = target.partition(":")
    return vars(import_module(module))[name]


def part(value):
    k, n = map(int, value.split("/"))
    if not 1 <= k <= n:
        raise argparse.ArgumentTypeError(f"no part {value}")
    return k, n


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rows", nargs="*", type=Path)
    parser.add_argument("--cases", type=Path, help="score against these rows instead")
    parser.add_argument("--held", action="store_true",
                        help="count the held cases; for the final check only")
    parser.add_argument("--record", action="store_true",
                        help="write what this tree reads right into the cases")
    parser.add_argument("--store", type=Path, help="write the readings of this tree here")
    parser.add_argument("--stored", type=Path, help="compare with these readings")
    parser.add_argument("--core", dest="compose", action="store_const",
                        const=core_compose, default=ORIGINALS["_compose"], help="the constraint core")
    parser.add_argument("--compose", type=named, default=ORIGINALS["_compose"])
    parser.add_argument("--lone-hour", type=named, default=ORIGINALS["_lone_spoken_hour"])
    parser.add_argument("--anchor", action="append", help=f"repeat for more; {ANCHOR}")
    parser.add_argument("--lang", action="append", help="read this language only")
    parser.add_argument("--part", type=part, default=(1, 1), metavar="K/N")
    parser.add_argument("--held-back", action="store_true",
                        help=f"also compare {', '.join(sorted(HELD_BACK))}")
    args = parser.parse_args()
    replacements = {"_compose": args.compose, "_lone_spoken_hour": args.lone_hour}
    sites = Counter()
    if args.record:
        record(args.cases)
        return 0
    if args.cases:
        print_score(args.cases, args.held, replacements, sites)
        return 0
    started = time.perf_counter()
    k, n = args.part
    rows = [row for path in args.rows for row in load(path, args.anchor or [ANCHOR])
            if not args.lang or row[0] in args.lang][k - 1::n]
    if not rows:
        parser.error("no rows")
    # the original beside itself shows nothing of a new compose
    hide = replacements != ORIGINALS and not args.held_back
    read = [row for row in rows if not (hide and row[0].split("-")[0] in HELD_BACK)]
    if args.store:
        store(args.store, read)
        print(f"{chronologia.__file__}: stored {len(read)} rows", file=sys.stderr)
        return 0
    differences, errors = compare(read, replacements, sites,
                                  load_stored(args.stored) if args.stored else None)

    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n",
                        quoting=csv.QUOTE_NONE, quotechar=None)
    writer.writerow(COLUMNS)
    writer.writerows([" ".join(cell.split()) for cell in row] for row in differences)
    print(f"{chronologia.__file__}, numtag {version('numtag')}, part {k}/{n}: "
          f"in {len(rows)}, out {len(read)}, held back {len(rows) - len(read)}, "
          f"different {len({row[:3] for row in differences})}, errors {errors}, "
          f"{time.perf_counter() - started:.0f} s", file=sys.stderr)
    for site, calls in sorted(sites.items()):
        print(f"  {site}: {calls}", file=sys.stderr)
    return 1 if differences or errors else 0


if __name__ == "__main__":
    sys.exit(main())
