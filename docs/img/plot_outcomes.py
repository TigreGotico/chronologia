"""Plot the benchmark outcomes for each leader locale.

    python docs/img/plot_outcomes.py

The numbers come from test/benchmark/floors.json. The script writes two
figures, each as .json, .svg and -dark.svg in docs/img/: outcomes, the share
of the date-bench rows that read correctly, and false_dates, the
no_date_false_dates count of each locale.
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


def floors():
    with open(os.path.join(ROOT, "test", "benchmark", "floors.json"), encoding="utf-8") as f:
        return json.load(f)


def rows():
    floors_ = floors()
    out = []
    for code in LEADERS:
        counts = [bench[code] for name, bench in floors_.items() if name not in SKIPPED and code in bench]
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


def false_date_rows():
    counts = floors()["no_date_false_dates"]
    return [{"locale": code, "false_dates": counts[code]} for code in LEADERS]


def draw_false_dates(fig, theme, data):
    ax = fig.subplots()
    labels = [row["locale"] for row in data]
    values = [row["false_dates"] for row in data]
    ax.barh(labels, values, color=theme["series"][1])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("no-date rows that got a date (count)")
    for y, value in enumerate(values):
        ax.text(value + 0.2, y, str(value), va="center", fontsize=8, color=theme["text"])
    ax.set_title("False dates on no-date rows, by leader locale")


if __name__ == "__main__":
    save(os.path.join(ROOT, "docs", "img", "outcomes"), draw, rows(), width=7.0, height=4.0)
    save(os.path.join(ROOT, "docs", "img", "false_dates"), draw_false_dates, false_date_rows(),
         width=7.0, height=4.0)
