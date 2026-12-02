"""Plot the test rows that pass for each feature of each leader locale.

    python docs/img/plot_support.py

The numbers come from docs/languages/support.json. The script writes
docs/img/support_rows.json, docs/img/support_rows.svg and
docs/img/support_rows-dark.svg.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import save  # noqa: E402

#: leader locales in leader order, as the language coverage page lists them
LEADERS = ["pt", "es", "fr", "it", "de", "nl", "da", "kab", "hi", "bn", "mwr"]
FEATURES = ["dates", "clock", "durations", "relative days", "ranges", "recurrence", "holidays", "spoken"]


def rows():
    with open(os.path.join(ROOT, "docs", "languages", "support.json"), encoding="utf-8") as f:
        support = json.load(f)
    return [{"locale": code, **{feature: support[code][feature][0] for feature in FEATURES}}
            for code in LEADERS]


def draw(fig, theme, data):
    import math

    import matplotlib.pyplot as plt

    ax = fig.subplots()
    grid = [[math.log10(1 + row[f]) for f in FEATURES] for row in data]
    image = ax.imshow(grid, cmap=plt.get_cmap(theme["sequential"]), aspect="auto", vmin=0,
                      vmax=math.log10(1 + 1200))
    ax.set_xticks(range(len(FEATURES)), FEATURES, rotation=30, ha="right")
    ax.set_yticks(range(len(data)), [row["locale"] for row in data])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for y, row in enumerate(data):
        for x, feature in enumerate(FEATURES):
            r, g, b, _ = image.cmap(image.norm(grid[y][x]))
            dark_cell = 0.299 * r + 0.587 * g + 0.114 * b < 0.5
            ax.text(x, y, str(row[feature]), ha="center", va="center", fontsize=8,
                    color="#ffffff" if dark_cell else "#191919")
    ax.set_title("Test rows that pass, by feature and leader locale")


if __name__ == "__main__":
    save(os.path.join(ROOT, "docs", "img", "support_rows"), draw, rows(), width=7.0, height=4.4)
