"""Plot the share of benchmark rows that read correctly for each leader locale.

    python docs/img/plot_outcomes.py

The numbers come from test/benchmark/floors.json. The script adds the rows of
every date bench for a locale and writes docs/img/outcomes.json,
docs/img/outcomes.svg and docs/img/outcomes-dark.svg.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import save  # noqa: E402

#: leader locales in leader order, as the language coverage page lists them
LEADERS = ["pt-PT", "pt-BR", "es-CO", "fr", "it", "de", "nl", "da", "kab", "hi", "bn", "mwr"]
#: benches whose rows are not a per-locale date reading
SKIPPED = {"corpus_tests", "date_missing_langs", "date_month_part", "no_date_false_dates"}
#: outcome counts that partition the rows of a bench; false_date is a subset of wrong
OUTCOMES = ("correct", "wrong", "none", "eaten", "leftover", "edge", "error")


def rows():
    with open(os.path.join(ROOT, "test", "benchmark", "floors.json"), encoding="utf-8") as f:
        floors = json.load(f)
    out = []
    for code in LEADERS:
        counts = [bench[code] for name, bench in floors.items() if name not in SKIPPED and code in bench]
        correct = sum(c["correct"] for c in counts)
        total = sum(c[o] for c in counts for o in OUTCOMES)
        out.append({"locale": code, "benches": len(counts), "rows": total,
                    "correct_percent": round(100 * correct / total, 1)})
    return out


def draw(fig, theme, data):
    ax = fig.subplots()
    labels = [f"{row['locale']} ({row['rows']})" for row in data]
    values = [row["correct_percent"] for row in data]
    ax.barh(labels, values, color=theme["series"][0])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("rows read correctly (%)")
    for y, value in enumerate(values):
        ax.text(value + 1, y, f"{value:.1f}", va="center", fontsize=8, color=theme["text"])
    ax.set_title("Benchmark rows read correctly, by leader locale (rows in brackets)")


if __name__ == "__main__":
    save(os.path.join(ROOT, "docs", "img", "outcomes"), draw, rows(), width=7.0, height=4.0)
