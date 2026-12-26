"""Plot the test rows that pass for each feature of each leader locale.

    python docs/img/plot_support.py

The script runs the test files of the leader locales and counts the rows that
pass. It writes docs/img/support_rows.json and docs/img/support_rows.png.
"""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from language_support import COLUMNS as FEATURES, test_files  # noqa: E402
from plot_style import save  # noqa: E402

#: leader locales in leader order, as the language coverage page lists them
LEADERS = ["pt", "es", "fr", "it", "de", "nl", "da", "kab", "hi", "bn", "mwr"]


def passed(paths):
    """{test file name: rows that pass} from one pytest run of the files."""
    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        xml = os.path.join(tmp, "junit.xml")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        f"--junitxml={xml}", *paths],
                       cwd=ROOT, stdout=subprocess.DEVNULL, check=False)
        for case in ET.parse(xml).iter("testcase"):
            name = next(m for m in case.get("classname").split(".") if m.startswith("test_"))
            failed = any(c.tag in ("failure", "error", "skipped") for c in case)
            counts[name + ".py"] = counts.get(name + ".py", 0) + (not failed)
    return counts


def rows():
    out = []
    for code in LEADERS:
        files = test_files(code)
        counts = passed(sorted({p for ps in files.values() for p in ps}))
        out.append({"locale": code, **{
            feature: sum(counts.get(os.path.basename(p), 0) for p in files[feature])
            for feature in FEATURES}})
    return out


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
