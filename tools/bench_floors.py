"""Measure the chronologia-benchmark counts and compare them with test/benchmark/floors.json.

The pin (REVISION in test/benchmark/score.py) is a full 40-character dataset
commit sha. Move the pin only in a pull request that also re-measures the
floors with --write.

Usage:
  python tools/bench_floors.py            print the delta per (bench, lang)
  python tools/bench_floors.py --write    write the measured counts as the floors
  python tools/bench_floors.py --bench date_ranges   limit to some benches
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "test" / "benchmark"))
import score  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--write", action="store_true", help="write the measured counts to floors.json")
    p.add_argument("--bench", action="append", help="score only this bench (repeatable)")
    args = p.parse_args()

    by_bench = defaultdict(list)
    for r in score.load_rows():
        by_bench[r["bench"]].append(r)
    floors = json.loads(score.FLOORS.read_text(encoding="utf-8")) if score.FLOORS.exists() else {}
    rows_in = rows_out = 0
    for bench in sorted(args.bench or by_bench):
        rows_in += len(by_bench[bench])
        counts = score.score(by_bench[bench])
        missing = {r["lang"] for r in by_bench[bench] if r["locale_missing"]}
        old = floors.get(bench, {})
        new = {}
        for lang in sorted(counts):
            c = counts[lang]
            rows_out += sum(c[o] for o in score.OUTCOMES)
            new[lang] = score.floor_row(c)
            if lang in missing:
                new[lang]["locale_missing"] = True
            o = old.get(lang, {"correct": 0, "wrong": 0})
            dc, dw = c["correct"] - o["correct"], c["wrong"] - o["wrong"]
            if dc or dw:
                print(f"{bench}\t{lang}\tcorrect {o['correct']}->{c['correct']} ({dc:+d})"
                      f"\twrong {o['wrong']}->{c['wrong']} ({dw:+d})")
        floors[bench] = new
    if not args.bench:
        no_date = defaultdict(int)
        for bench, by_lang in floors.items():
            if bench != score.NO_DATE:
                for lang, f in by_lang.items():
                    no_date[lang] += f[score.FALSE_DATE] if not f.get("locale_missing") else 0
        floors[score.NO_DATE] = dict(sorted(no_date.items()))
    print(f"rows in {rows_in}, scored {rows_out}", file=sys.stderr)
    if args.write:
        score.FLOORS.write_text(json.dumps(floors, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                                encoding="utf-8")
        print(f"wrote {score.FLOORS}", file=sys.stderr)


if __name__ == "__main__":
    main()
