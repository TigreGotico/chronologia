"""The change gate: what does a tree read that is different, and which marks pass.

    python scripts/gate.py                      # readings, then marks
    python scripts/gate.py readings [--write] [--lang LANG]
    python scripts/gate.py marks [pytest options]

``readings`` reads each sentence of ``test/probes/readings/<lang>.tsv`` and
prints the rows that differ from the file.  ``marks`` runs each test file that
has an xfail mark.  ``--tree DIR`` takes the code and the tests from another
checkout; the probe files stay those of this one.
"""
import argparse
import csv
import os
import subprocess
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "test" / "probes" / "readings"
ANCHOR = datetime(2017, 6, 27, 13, 4)
COLUMNS = ("text", "start", "end", "remainder", "note")


def load(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def result(row):
    return f"{row['start']}/{row['end']} | {row['remainder']}"


def readings(write, langs=None):
    # chronologia comes from --tree and is imported first; crossview from here.
    from chronologia import extract_timespan
    sys.path.insert(0, str(ROOT))
    from benchmark.crossview import diff

    base, head, raised, total = [], [], [], 0
    for path in sorted(PROBES.glob("*.tsv")):
        lang = path.stem
        if langs and lang not in langs:
            continue
        rows = load(path)
        total += len(rows)
        lines = ["\t".join(COLUMNS)]
        for row in rows:
            new = row
            try:
                got = extract_timespan(row["text"], lang, ANCHOR)
            except Exception as err:
                raised.append(f"{lang}\t{row['text']}\t{type(err).__name__}: {err}")
            else:
                new = {"start": "none", "end": "", "remainder": ""} if got is None else {
                    "start": got.span.start.isoformat(), "end": got.span.end.isoformat(),
                    "remainder": got.remainder.replace("\t", " ").replace("\n", " ")}
            key = (lang, row["text"], "timespan", "none", ANCHOR.isoformat())
            base.append(key + (result(row), "0"))
            head.append(key + (result(new), "0"))
            stale = row["note"] in ("wrong", "wrong?") and result(new) != result(row)
            lines.append("\t".join((row["text"], new["start"], new["end"],
                                    new["remainder"], "" if stale else row["note"])))
        if write:
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not total:
        sys.exit(f"no probe rows in {PROBES}")
    changed = diff(base, head, 0, heading=lambda key, cls: key[0], timings=False)
    if raised:
        print(f"\n{len(raised)} rows raised:", *raised, sep="\n  ")
    return 1 if raised or (changed and not write) else 0


def marks(tree, options):
    files = [str(p.relative_to(tree)) for p in sorted((tree / "test").rglob("test_*.py"))
             if "mark.xfail" in p.read_text(encoding="utf-8")]
    print(f"{len(files)} test files with an xfail mark", flush=True)
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONSAFEPATH="1")
    return subprocess.call([sys.executable, "-m", "pytest", "-q", *options, *files],
                           cwd=tree, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("part", nargs="?", choices=("readings", "marks"))
    parser.add_argument("--write", action="store_true", help="record the current readings")
    parser.add_argument("--lang", action="append", help="read this locale only; repeat for more")
    parser.add_argument("--tree", type=Path, default=ROOT, help="checkout to test")
    args, options = parser.parse_known_args()
    if options and args.part != "marks":
        parser.error(f"unknown arguments: {' '.join(options)}")
    tree = args.tree.resolve()
    code = 0
    sys.path.insert(0, str(tree))
    import chronologia
    if Path(chronologia.__file__).resolve() != tree / "chronologia" / "__init__.py":
        sys.exit(f"{chronologia.__file__} is not under the tree {tree}")
    if args.part != "marks":
        print(f"reading with {chronologia.__file__}, numtag {version('numtag')}")
        code = readings(args.write, args.lang)
    if args.part != "readings":
        code = marks(tree, options) or code
    sys.exit(code)


if __name__ == "__main__":
    main()
